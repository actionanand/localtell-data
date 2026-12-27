#!/usr/bin/env python3
"""Prepare a single reviewed UK/JK manifest delta to prevent one update overwriting the other."""
import argparse
from contextlib import closing
import copy
import datetime
import json
from pathlib import Path
import shutil
import tempfile

from apply_india_name_corrections import require, read_db, integrity
from state_tools import sha256, gzip_matches
import stage_uttarakhand_final_names as uk
import stage_jammu_kashmir_final_names as jk

KNOWN_UK_SHA="201bd5fb1aeb321ad49998f41060999c5745569ba3cf9131363e6b6bc25a7190"
MUTABLE_FIELDS={"version","sha256","compressedBytes","uncompressedBytes"}
COUNTS={
    "UK":{"sourceRecords":14510,"records":14508,"changedRecords":29,"unchangedRecords":14479,
          "removedRecords":2,"sourceGeometryRows":211,"geometryRows":209,"districtChanges":26,
          "nameChanges":13,"coordinateRegressions":38},
    "JK":{"sourceRecords":4826,"records":4825,"changedRecords":167,"unchangedRecords":4658,
          "removedRecords":1,"sourceGeometryRows":313,"geometryRows":312,"districtChanges":128,
          "nameChanges":39,"coordinateRegressions":173},
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def pack_entry(manifest,pack):
    matches=[e for e in manifest["packs"] if e["id"]==pack]
    require(len(matches)==1,f"Missing or duplicate manifest entry: {pack}")
    return matches[0]


def validate_delta(baseline,candidate,pack):
    require({k:v for k,v in candidate.items() if k not in {"generatedAt","packs"}}==
            {k:v for k,v in baseline.items() if k not in {"generatedAt","packs"}},f"{pack}: top-level manifest changed")
    require([x["id"] for x in baseline["packs"]]==[x["id"] for x in candidate["packs"]],f"{pack}: pack ordering differs")
    require([x for x in candidate["packs"] if x["id"]!=pack]==
            [x for x in baseline["packs"] if x["id"]!=pack],f"{pack}: other entries changed")
    before=pack_entry(baseline,pack); after=pack_entry(candidate,pack)
    require({k:v for k,v in before.items() if k not in MUTABLE_FIELDS}==
            {k:v for k,v in after.items() if k not in MUTABLE_FIELDS},f"{pack}: unexpected entry field")
    require(before["version"]==3 and after["version"]==4,f"{pack}: unexpected version")
    return after


def verify_candidate(release,baseline,folder,pack,mod):
    before=pack_entry(baseline,pack)
    source=release/f"{pack}.db.gz"
    require(before["sha256"]==mod.SOURCE==sha256(source) and before["compressedBytes"]==source.stat().st_size,
            f"{pack}: baseline archive mismatch")
    after=validate_delta(baseline,read(folder/"manifest.json"),pack)
    r=read(folder/"name-correction-report.json")
    require(r["packId"]==pack and r["sourceVersion"]==3 and r["candidateVersion"]==4
            and r["sourceSha256"]==mod.SOURCE and r["sourceManifestSha256"]==mod.MANIFEST
            and r["boundaryReportSha256"]==mod.BOUNDARY and r["osmReportSha256"]==mod.OSM
            and r["referenceSha256"]==mod.SOI,f"{pack}: wrong QA report")
    require(all(r[k]==v for k,v in COUNTS[pack].items()),f"{pack}: unexpected QA counts")
    require(all(r[k] is True for k in ("stateBoundaryUnchanged","retainedCoordinatesAndGeometriesUnchanged",
            "schemaAndOtherRowsUnchanged","geographicValidatorPassed","gzipRoundTripPassed","reviewOnly"))
            and r["remainingSuspectLabels"]==r["remainingGenericLabels"]==0
            and r["releasePublished"] is False and r["releaseReady"] is False,f"{pack}: QA gate failed")
    regressions=read(folder/"coordinate-regressions.json")
    require(len(regressions)==len({x["label"] for x in regressions})==COUNTS[pack]["coordinateRegressions"],
            f"{pack}: coordinate review missing")
    arc=folder/f"{pack}.db.gz"; db=folder/f"{pack}.db"
    require(sha256(arc)==r["candidateSha256"]==after["sha256"] and after["compressedBytes"]==arc.stat().st_size
            and after["uncompressedBytes"]==db.stat().st_size and gzip_matches(db,arc),f"{pack}: candidate bytes mismatch")
    if pack=="UK": require(after["sha256"]==KNOWN_UK_SHA,"UK differs from submitted validated candidate")
    with closing(read_db(db)) as conn:
        integrity(conn)
        meta=dict(conn.execute("SELECT key,value FROM pack_meta"))
        require((meta["pack_id"],meta["pack_version"],meta["schema_version"])==(pack,"4","3"),f"{pack}: candidate metadata mismatch")
        for table,expected in (("place",r["records"]),("place_geometry",r["geometryRows"]),("place_geometry_rtree",r["geometryRows"])):
            require(conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]==expected,f"{pack}: candidate row count mismatch")
    return after,{"entry":after,"qaReportSha256":sha256(folder/"name-correction-report.json"),
                  "coordinateReportSha256":sha256(folder/"coordinate-regressions.json"),**COUNTS[pack]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","uk-candidate-dir","jk-candidate-dir","output-dir"):
        p.add_argument("--"+arg,required=True,type=Path)
    a=p.parse_args()
    require(not a.output_dir.exists(),"Choose a fresh output directory")
    require(sha256(a.release_dir/"manifest.json")==uk.MANIFEST==jk.MANIFEST,"Wrong pinned baseline manifest")
    base=read(a.release_dir/"manifest.json")
    require(len(base["packs"])==len({x["id"] for x in base["packs"]})==36,"Unexpected pack inventory")
    merged=copy.deepcopy(base); reports={}
    dirs={"UK":a.uk_candidate_dir,"JK":a.jk_candidate_dir}
    for pack,mod in (("UK",uk),("JK",jk)):
        entry,report=verify_candidate(a.release_dir,base,dirs[pack],pack,mod)
        pack_entry(merged,pack).update(entry); reports[pack]=report
        print(f"PASS {pack} candidate archive and QA checks",flush=True)
    merged["generatedAt"]=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
    require([e["id"] for e,f in zip(merged["packs"],base["packs"]) if e!=f]==
            [e["id"] for e in base["packs"] if e["id"] in dirs],"Unexpected combined manifest delta")
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".uk-jk-bundle-",dir=a.output_dir.parent) as tmp:
        dest=Path(tmp)/"bundle"; dest.mkdir()
        for pack,folder in dirs.items():
            arc=dest/f"{pack}.db.gz"
            shutil.copyfile(folder/f"{pack}.db.gz",arc)
            require(sha256(arc)==pack_entry(merged,pack)["sha256"],"Copied archive mismatch")
        (dest/"manifest.json").write_text(json.dumps(merged,indent=2)+"\n",encoding="utf-8")
        report={"sourceManifestSha256":uk.MANIFEST,"candidateManifestSha256":sha256(dest/"manifest.json"),
                "changedPackIds":["UK","JK"],"unchangedPackCount":34,"packs":reports,
                "prepublicationChecksPassed":True,"reviewOnly":True,"releasePublished":False,
                "note":"Local bundle only; compare current live release to pinned baseline before upload."}
        (dest/"publication-review.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        dest.rename(a.output_dir)
        print(json.dumps(report,indent=2),flush=True)


if __name__=="__main__":
    main()
