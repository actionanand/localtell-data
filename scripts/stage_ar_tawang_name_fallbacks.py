#!/usr/bin/env python3
"""Stage evidence-pinned Tawang display fallbacks on the unpublished AR v7."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require, read_db, integrity, verify_unchanged
from check_india_name_lookup import lookup
from review_ar_tawang_reconciliation import ARCHIVE, MANIFEST, INVENTORY, QA, OSM, read, write, stored_polygons
from stage_uttarakhand_final_names import rows, winning_id, expected_lookup
from state_tools import sha256, gzip_deterministic, gzip_matches

NAME_REPORT = "b39348af0e0bb422f2324f82bf6da375c01c7e6934d6e27eb0e31f029bfba1a3"
OSM_RAW = "022ddc0fc65b5a421ccfb77e0cfa4fd5c6d6a7541ec5a66a33b456b73a365917"
RECON = "b67082d35ed7c59eb0f7d514c4c8744f1d22a6eec7dee4f1f105ba99b8318c96"
SOI = "4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
LIVE_ARCHIVE = "1a317c966d682fc221ba5e7877394c2bf0b11fb9144242ed023e12a7ed843426"
LIVE_MANIFEST = "b65b263f4c655a97a458f30630b13f0b57a3640f19f650a90ee73a4014e4a251"
FALLBACK = "Administrative area: Tawang district"
# Do not infer nationality or official status solely from an OSM name:zh tag.
# These specific display labels follow the uncorroborated source transcription
# or are generic descriptors; retain the physical point and all hierarchy fields.
TARGETS = {
    56: ("BR1",342098244), 59: ("Trailhead",342098286),
    2105: ("Redeng",13363738087), 2106: ("Kangmujuece",13363738088),
    2107: ("Bulaisen",13417214332), 2108: ("Jieluduisong",13417214333),
    2109: ("Saierdinggong",13417214334), 2110: ("Dangleng",13417214335),
    2111: ("Duola",13417214336), 2113: ("Bangde",13449278990),
    2114: ("Geibi",13449278992), 2115: ("Aodong",13449278993),
    2117: ("Sazhe",13449278995), 2164: ("Ajidong",14161801594),
    2165: ("Xiongbaze",14161801595),
}
RETAIN = {2112: ("Beghar",13449278989),2116: ("Khrimu",13449278994),
          2118: ("Yabab",13449278996)}
GENERIC = {56,59}
REFERENCES = [
    "https://tawang.nic.in/village-panchayats/",
    "https://censusindia.gov.in/nada/index.php/catalog/6436",
    "https://censusindia.gov.in/nada/index.php/catalog/182/download/378/DH_2011_1201_PART_A_DCHB_TAWANG.pdf",
    OSM,
]
CONTROLS = [("Tawang",27.5879186,91.863733),("Itanagar",27.0844,93.6053),
            ("Guwahati outside",26.1806,91.7539),("Kolkata outside",22.5726,88.3639)]


def verify_evidence(inv, name_path, raw_path, recon_path):
    require(sha256(name_path)==NAME_REPORT and sha256(raw_path)==OSM_RAW and
            sha256(recon_path)==RECON, "Reviewed evidence hash mismatch")
    n,raw,r=read(name_path),read(raw_path),read(recon_path)
    require(n["source"]==OSM and n["sha256"]==OSM_RAW and
            n["osmBaseTimestamp"]==raw["osm3s"]["timestamp_osm_base"] and not raw.get("remark"),
            "Source provenance differs")
    require(r["candidateSha256"]==ARCHIVE and r["candidateManifestSha256"]==MANIFEST and
            r["priorInventorySha256"]==INVENTORY and r["priorQASha256"]==QA and
            r["reviewOnly"] and not r["databaseModified"] and not r["releasePublished"] and
            r["summary"]["referenceCircleCount"]==r["summary"]["lgdVillageCount"]==0 and
            "boundary" in r["sourceErrors"] and len(r["historicalDisagreements"])==7,
            "Unexpected reconciliation provenance")
    all_targets=TARGETS|RETAIN
    by={x["record"]["id"]:x for x in n["records"]}
    nodes={x["id"]:x for x in raw["elements"]}
    inventory={x["record"]["id"]:x["record"] for x in inv["tawangSettlementInventory"]}
    require(len(by)==len(n["records"])==len(nodes)==len(raw["elements"])==18 and
            set(by)==set(all_targets) and set(nodes)=={i for _,i in all_targets.values()},
            "Unexpected source IDs")
    evidence=[]
    for i,(name,node_id) in sorted(all_targets.items()):
        x=by[i]; rec=x["record"]; node=nodes[node_id]; tags=node["tags"]
        require(rec==inventory[i] and rec["name"]==tags["name"]==name and
                rec["place_type"]==tags["place"] and rec["state_code"]=="IN-AR" and
                rec["district"]=="Tawang district" and rec["admin_level"] is None and
                x["exactCoordinateNodes"]==[node] and node["type"]=="node" and
                (node["lat"],node["lon"])==(rec["latitude"],rec["longitude"]) and
                ("name:zh" in tags)==(i not in GENERIC),
                f"Source row or node differs: {i}")
        method=("retained_independently_recorded_name" if i in RETAIN else
                "generic_label_fallback" if i in GENERIC else "unverified_transcription_fallback")
        evidence.append({"record":rec,"osmSource":node,"method":method,
                         "displayName":name if i in RETAIN else FALLBACK})
    return evidence,n["osmBaseTimestamp"]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("candidate-dir","name-report","osm-response","reconciliation-report","soi-states","output-dir"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    require(not a.output_dir.exists(),"Choose fresh output dir")
    root=a.candidate_dir; original=root/"AR.db"
    require(sha256(root/"AR.db.gz")==ARCHIVE and sha256(root/"manifest.json")==MANIFEST and
            gzip_matches(original,root/"AR.db.gz") and
            sha256(root/"tawang-circle-reference-review.json")==INVENTORY and
            sha256(root/"geometry-correction-report.json")==QA and sha256(a.soi_states)==SOI,
            "Pinned candidate/reference mismatch")
    inv=read(root/"tawang-circle-reference-review.json")
    oldqa=read(root/"geometry-correction-report.json")
    evidence,stamp=verify_evidence(inv,a.name_report,a.osm_response,a.reconciliation_report)
    from shapely.geometry import Point
    from review_india_cross_state_districts import reference_for, feature_list
    soi=reference_for(feature_list(a.soi_states),"Arunachal Pradesh")
    manifest=read(root/"manifest.json")
    entry=next(x for x in manifest["packs"] if x["id"]=="AR")
    require(len(manifest["packs"])==len({x["id"] for x in manifest["packs"]})==36 and
            entry["version"]==7 and entry["sha256"]==ARCHIVE and
            oldqa["records"]==2779 and oldqa["geometryRows"]==374 and
            oldqa["preservedPreviousNameCorrections"]==14 and oldqa["removedRecords"]==7,
            "Candidate counts differ")
    changes={i:FALLBACK for i in TARGETS}
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ar-tawang-stage-",dir=a.output_dir.parent) as temp:
        dest=Path(temp)/"candidate"; dest.mkdir(); db=dest/"AR.db"
        with closing(read_db(original)) as before:
            integrity(before); old=rows(before); _,district,state=stored_polygons(before,old)
            require(len(old)==2779 and before.execute("SELECT COUNT(*) FROM place_geometry").fetchone()[0]==374,
                    "Unexpected original counts")
            for e in evidence:
                r=e["record"]; i=r["id"]; pt=Point(r["longitude"],r["latitude"])
                require(old[i]==r and not before.execute("SELECT 1 FROM place_geometry WHERE place_id=?",(i,)).fetchone(),
                        f"Source row or geometry differs: {i}")
                require(district.covers(pt) and state.covers(pt) and soi.covers(pt),
                        f"Point not corroborated within Tawang/stored AR/SOI AR: {i}")
                e["containingStoredDistrict"]= "Tawang district"
                e["insideStoredAndSOIState"]=True
            print("[15%] 18 exact source nodes and district/state containment verified",flush=True)
            shutil.copyfile(original,db)
            expected={i:dict(r,name=changes.get(i,r["name"])) for i,r in old.items()}
            with closing(sqlite3.connect(db)) as after:
                after.execute("PRAGMA foreign_keys=ON"); after.execute("PRAGMA secure_delete=ON")
                with after:
                    for i,value in changes.items():
                        require(after.execute("UPDATE place SET name=? WHERE id=? AND name=?",
                                              (value,i,old[i]["name"])).rowcount==1,f"Update failed: {i}")
                integrity(after); verify_unchanged(before,after,changes,7)
                require(rows(after)==expected and not {name for name,_ in TARGETS.values()} &
                        {r["name"] for r in expected.values()}, "Unexpected place change or old label retained")
                print("[50%] 15 fallback labels; all other logical data unchanged",flush=True)
                checks=0
                for r in old.values():
                    y,x=r["latitude"],r["longitude"]
                    if y is None or x is None: continue
                    require(winning_id(before,y,x)==winning_id(after,y,x),f"Representative winner changed: {r['id']}")
                    checks+=1
                tests=[(f"AR:{i}",old[i]["latitude"],old[i]["longitude"]) for i in sorted(TARGETS|RETAIN)]+CONTROLS
                regressions=[]
                for label,y,x in tests:
                    winner=winning_id(before,y,x)
                    require(winner==winning_id(after,y,x),f"Winner changed: {label}")
                    first,last=lookup(original,y,x).strip(),lookup(db,y,x).strip()
                    require(first==expected_lookup(first,winner,old) and
                            last==expected_lookup(first,winner,expected),f"Unexpected lookup display: {label}")
                    if label.endswith("outside"):
                        require(winner is None and last=="resolution_method: outside_pack",f"Outside check failed: {label}")
                    regressions.append({"label":label,"latitude":y,"longitude":x,"winnerId":winner,
                                        "before":first,"after":last})
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                        "--expected-pack-id","AR","--expected-state-code","IN-AR"],check=True)
        archive=dest/"AR.db.gz"; gzip_deterministic(db,archive)
        require(gzip_matches(db,archive),"Gzip round trip failed")
        entry.update(sha256=sha256(archive),compressedBytes=archive.stat().st_size,uncompressedBytes=db.stat().st_size)
        require([x for x in manifest["packs"] if x["id"]!="AR"]==
                [x for x in read(root/"manifest.json")["packs"] if x["id"]!="AR"],"Other pack entries changed")
        manifest["generatedAt"]=datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        write(dest/"manifest.json",manifest)
        write(dest/"changes.json",evidence); write(dest/"coordinate-regressions.json",regressions)
        qa={"packId":"AR","sourceVersion":7,"candidateVersion":7,"publishedPredecessorVersion":6,
            "publishedPredecessorSha256":LIVE_ARCHIVE,"publishedPredecessorManifestSha256":LIVE_MANIFEST,
            "sourceSha256":ARCHIVE,"sourceManifestSha256":MANIFEST,"candidateSha256":sha256(archive),
            "candidateManifestSha256":sha256(dest/"manifest.json"),"entry":entry,
            "nameReportSha256":NAME_REPORT,"osmResponseSha256":OSM_RAW,"reconciliationReportSha256":RECON,
            "osmBaseTimestamp":stamp,"soiReferenceSha256":SOI,"references":REFERENCES,
            "records":2779,"changedRecords":15,"unchangedRecords":2764,"removedRecords":0,
            "geometryRows":374,"unverifiedTranscriptionFallbacks":13,"genericFallbacks":2,
            "retainedIndependentNames":[x[0] for x in RETAIN.values()],
            "remainingReviewedOldLabels":0,"priorGeometryCandidateRemovals":7,"preservedPreviousNameCorrections":14,
            "historicalCircleReferenceDisagreements":7,"referenceCircleCount":0,"lgdVillageCount":0,
            "representativeIdentityChecks":checks,"coordinateRegressions":len(regressions),
            "changesReportSha256":sha256(dest/"changes.json"),
            "coordinateReportSha256":sha256(dest/"coordinate-regressions.json"),
            "geometryAndRTreeUnchanged":True,"schemaAndOtherRowsUnchanged":True,
            "geographicValidatorPassed":True,"gzipRoundTripPassed":True,"reviewOnly":True,
            "releasePublished":False,"releaseReady":False,
            "note":"District display fallbacks, not verified settlement names. Circle reconciliation remains open."}
        write(dest/"tawang-name-correction-report.json",qa)
        print(json.dumps(qa,indent=2,ensure_ascii=False),flush=True)
        dest.rename(a.output_dir)


if __name__=="__main__": main()
