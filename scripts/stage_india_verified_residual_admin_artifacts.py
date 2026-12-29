#!/usr/bin/env python3
"""Stage exactly five verified false level-6 area objects; no state/settlement changes."""
import argparse
from contextlib import ExitStack, closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require, read_db
from check_india_name_lookup import lookup
from review_india_admin_source_ways import read, write
from review_india_residual_removal_safety import (MANIFEST, REPORT, Pack, verify_items,
    other_review, category)
from stage_india_admin_open_ways import apply_deletions, geometry_inventory
from stage_uttarakhand_final_names import winning_id, table
from state_tools import sha256, gzip_deterministic, gzip_matches

SAFETY = "a66f1f730e96b6de017f4fd29ec9e295fe269e638200393440b4a1be5a639bd0"
REMOVE = {"KL": {9361:(214,1338782420)},
          "MH": {33932:(159,552902324),33933:(160,557753708),
                 34016:(243,980672957),34155:(382,1534912041)}}
ASSIGNED = {"KL": {}, "MH": {34155:[464,1511,1512,33166]}}
INVALID = {"KL":12,"MH":5}
# Explicit controls for this batch; Mumbai was used in the earlier MH checks.
CONTROLS = {"KL": (8.5241, 76.9366), "MH": (19.0760, 72.8777)}


def approved(report, safety, code):
    p=next(t for t in report["packs"] if t["packId"]==code)
    items={t["placeId"]:t for t in p["candidateOwners"] if t["placeId"] in REMOVE[code]}
    reviewed={t["record"]["id"]:t for t in safety["otherOpenWayReviews"] if t["packId"]==code}
    require(set(items)==set(REMOVE[code]) and set(items)<=reviewed.keys(),"Missing reviewed owners")
    for i,(gid,wid) in REMOVE[code].items():
        t=items[i]; e=t["sourceEvidence"]; v=reviewed[i]
        require(category(t)=="lower_admin_no_same_name_relation" and
                t["record"]["place_type"]=="administrative_boundary" and t["record"]["admin_level"]=="6" and
                len(t["geometryEvidence"])==1 and t["geometryEvidence"][0]["geometryId"]==gid and
                t["geometryEvidence"][0]["screenedInvalid"] and not t["geometryEvidence"][0]["polygonValid"] and
                e["uniqueExactOpenSourceGeometryIds"]==[gid] and not e["exactNameRelations"],
                "Not a confirmed standalone lower-level artifact")
        matches=e["ringMatches"][str(gid)]
        require(len(matches)==1 and matches[0]["osmId"]==wid and matches[0]["openGeometry"] is True and
                matches[0]["completeGeometry"] and matches[0]["tags"]["boundary"]=="administrative" and
                matches[0]["tags"]["admin_level"]=="6","Source identity differs")
        require(v["record"]==t["record"] and not v["containedSettlements"] and not v["possibleHierarchyCoverageLoss"] and
                [z["id"] for z in v["assignedSettlements"]]==ASSIGNED[code].get(i,[]) and not v["relationCandidates"],
                "Settlement coverage or relation evidence differs")
    return p,items,reviewed


def stage(code, entry, report, safety, source_dir, release_dir, scratch, dest):
    p_report,items,reviewed=approved(report,safety,code)
    remove=REMOVE[code]; removed_gids={g for g,w in remove.values()}
    with ExitStack() as stack:
        p=Pack(stack,scratch,release_dir,entry)
        verify_items(p,p_report,list(items.values()),source_dir)
        for i,t in items.items():
            v=other_review(p,t)
            require(dict(v,packId=code)==reviewed[i],"Impact evidence changed")
        before=p.conn
        _,invalid_before=geometry_inventory(before,p.rows)
        require(len(invalid_before)==INVALID[code] and removed_gids<=invalid_before,"Unexpected invalid ring baseline")
        baseline=scratch/f"{code}.db"
        db=dest/f"{code}.db"; shutil.copyfile(baseline,db)
        checks=[]
        with closing(sqlite3.connect(db)) as after:
            new=apply_deletions(before,after,remove,entry["version"])
            require(new=={i:r for i,r in p.rows.items() if i not in remove},"Retained rows differ")
            _,invalid_after=geometry_inventory(after,new)
            require(invalid_after==invalid_before-removed_gids,"Unexpected topology change")
            # Exact logical-table comparisons in apply_deletions prove that every
            # settlement and level-4 gate, including RTree and nearest-point
            # inputs, is unchanged. Recheck representative lookups separately.
            sample_ids=sorted(set(remove)|{i for ids in ASSIGNED[code].values() for i in ids})
            points=[(str(i),p.rows[i]["latitude"],p.rows[i]["longitude"]) for i in sample_ids]
            points += [("interior",*CONTROLS[code]),("outside",0.0,0.0)]
            for label,y,x in points:
                require(y is not None and x is not None,"Missing coordinate")
                a=lookup(baseline,y,x).strip(); b=lookup(db,y,x).strip()
                old,newwinner=winning_id(before,y,x),winning_id(after,y,x)
                require(a==b and old==newwinner,f"Unintended lookup change {code}:{label}")
                if label=="outside": require(a=="resolution_method: outside_pack","Outside control failed")
                if label=="interior": require(old is not None,"Interior control failed")
                checks.append({"label":label,"latitude":y,"longitude":x,"winnerId":old,"before":a,"after":b})
            n_records=after.execute("SELECT count(*) FROM place").fetchone()[0]
            n_geoms=after.execute("SELECT count(*) FROM place_geometry").fetchone()[0]
    subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                    "--expected-pack-id",code,"--expected-state-code","IN-"+code],check=True)
    archive=dest/f"{code}.db.gz"; gzip_deterministic(db,archive)
    require(gzip_matches(db,archive),"Round-trip mismatch")
    updated=dict(entry,version=entry["version"]+1,sha256=sha256(archive),
                 compressedBytes=archive.stat().st_size,uncompressedBytes=db.stat().st_size)
    proof=dest/code; proof.mkdir()
    write(proof/"changes.json",[dict(items[i],impact=reviewed[i]) for i in sorted(items)])
    write(proof/"coordinate-regressions.json",checks)
    result={"entry":updated,"originalEntry":entry,"removedAdministrativePlaceIds":sorted(remove),
            "removedGeometryIds":sorted(removed_gids),"records":n_records,"geometryRows":n_geoms,
            "invalidRingsBefore":len(invalid_before),"invalidRingsAfter":len(invalid_after),
            "retainedAssignedSettlementIds":sorted({i for ids in ASSIGNED[code].values() for i in ids}),
            "allSettlementRowsAndGeometriesUnchanged":True,"stateGateUnchanged":True,
            "otherLogicalRowsAndRTreeUnchanged":True,"coordinateRegressions":len(checks),
            "changesSha256":sha256(proof/"changes.json"),"coordinateReportSha256":sha256(proof/"coordinate-regressions.json"),
            "geographicValidatorPassed":True,"gzipRoundTripPassed":True}
    write(proof/"qa.json",result)
    print(f"PASS {code}: {len(remove)} false level-6 objects; {len(invalid_after)} invalid rings remain; {len(checks)} lookup checks",flush=True)
    return updated,result


def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir","source-review-dir","safety-report","output-dir"): a.add_argument("--"+n,type=Path,required=True)
    args=a.parse_args()
    require(not args.output_dir.exists(),"Choose a fresh output directory")
    require(set(CONTROLS)==set(REMOVE),"Missing batch control coordinate")
    manifest=args.release_dir/"manifest.json"; rp=args.source_review_dir/"india-residual-geometry-review.json"
    require(sha256(manifest)==MANIFEST and sha256(rp)==REPORT and sha256(args.safety_report)==SAFETY,"Wrong pinned inputs")
    report=read(rp); safety=read(args.safety_report)
    require(safety["manifestSha256"]==MANIFEST and safety["reviewSha256"]==REPORT and
            safety["reviewOnly"] and not safety["databaseModified"] and not safety["releasePublished"] and
            safety["authorizedRemovalCount"]==0,"Safety report differs")
    original=read(manifest); changed=read(manifest)
    entries={e["id"]:e for e in original["packs"]}
    require(len(entries)==len(original["packs"])==36,"Manifest catalog differs")
    args.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".residual-admin-stage-",dir=args.output_dir.parent) as tmp:
        root=Path(tmp); dest=root/"candidate"; dest.mkdir(); scratch=root/"before"; scratch.mkdir()
        qa={}; updates={}
        for code in sorted(REMOVE):
            updates[code],qa[code]=stage(code,entries[code],report,safety,args.source_review_dir,args.release_dir,scratch,dest)
        changed["packs"]=[updates.get(e["id"],e) for e in original["packs"]]
        require({x["id"] for x,y in zip(changed["packs"],original["packs"]) if x!=y}==set(REMOVE),"Wrong manifest change")
        write(dest/"manifest.json",changed)
        result={"sourceManifestSha256":MANIFEST,"sourceReviewSha256":REPORT,"safetyReviewSha256":SAFETY,
                "candidateManifestSha256":sha256(dest/"manifest.json"),"changedPackIds":sorted(updates),
                "unchangedPackCount":34,"removedFalseAdministrativeObjects":5,"invalidPolygonsEliminated":5,
                "packs":qa,"reviewOnly":True,"releasePublished":False,
                "note":"No state-gate or settlement modifications. R/N settlement labels preserved. All other residual findings deferred."}
        write(dest/"publication-review.json",result)
        require(sha256(manifest)==MANIFEST,"Baseline manifest changed")
        dest.rename(args.output_dir)
    print(json.dumps(result,indent=2),flush=True)

if __name__=="__main__": main()
