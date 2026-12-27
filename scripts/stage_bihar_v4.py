#!/usr/bin/env python3
"""Stage Bihar v4: eight approved names and removal of three malformed foreign admin rows."""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import run, require, read_db, integrity, verify_unchanged
from check_india_name_lookup import lookup
from audit_india_names import COLUMNS
from state_tools import sha256, gzip_deterministic, gzip_matches

SOURCE = "a81db5897d2fd8dbe154ed427e30c6b9e2b68c7db05138a5aa2b5e0b9adda411"
GEO_REPORT_SHA = "dd5522bb6c199f191488bf999f1505c8ac6c860a70f953503151e9d0a2734129"
REMOVED = {1687:112,1688:113,1689:114}
RETAINED = {982,1298,1301,1302,1306}
NAMES = {377,599,603,622,1048,1117,1131,1258}


def table(conn,name):
    return {r[0]:tuple(r) for r in conn.execute("SELECT * FROM "+name)}


def schema(conn):
    return conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name").fetchall()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for option in ("release-dir","review","geographic-report","output-dir"):
        ap.add_argument("--"+option,type=Path,required=True)
    args=ap.parse_args()
    release, out=args.release_dir,args.output_dir
    require(not out.exists(),"Choose a fresh output directory")
    ledger=json.loads(args.review.read_text(encoding="utf-8"))
    require(sha256(args.geographic_report)==GEO_REPORT_SHA,"Geographic report differs from reviewed input")
    geo=json.loads(args.geographic_report.read_text(encoding="utf-8"))
    require(ledger["packId"]==geo["packId"]=="BR" and ledger["sourceSha256"]==geo["sourceSha256"]==SOURCE,"Wrong reference")
    require(ledger["sourceVersion"]==geo["sourceVersion"]==3 and ledger["expectedRecords"]==2224,"Wrong baseline version")
    require(sha256(release/"manifest.json")==geo["sourceManifestSha256"],"Baseline manifest differs from geographic review")
    require({x["original"]["id"] for x in ledger["changes"]}==NAMES,"Unexpected name changes")
    require({x["original"]["id"] for x in ledger["pendingGeographicReview"]}==set(REMOVED),"Unexpected foreign record identities")
    affected={x["record"]["id"]:x for x in geo["affectedRecords"]}
    require(set(affected)==NAMES|set(REMOVED),"Incomplete affected-coordinate review")
    require(all(r["insideSOIBihar"] and r["insideStoredBiharLookup"] and not r["nepalDistrictReferenceMatches"] for r in affected.values()),"Unexpected geographic review results")
    require({x["record"]["id"] for x in geo["referenceDisagreementRecords"]}==RETAINED,"Unexpected retained reference exceptions")
    for pid,gid in REMOVED.items():
        evidence=geo["foreignDistrictGeometryReview"][str(pid)]
        require(evidence["geometryIds"]==[gid] and not evidence["allStoredRingsValid"] and evidence["insideSOIBiharKm2"]>0,"Unexpected foreign geometry review")
    ledger["sourceManifestSha256"]=geo["sourceManifestSha256"]
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".br-stage-",dir=out.parent) as td:
        root=Path(td)
        mapping=root/"bound.json"
        mapping.write_text(json.dumps(ledger,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        names_dir=root/"name-only"
        run(release,mapping,names_dir)
        stage=root/"final"
        shutil.copytree(names_dir,stage)
        db=stage/"BR.db"
        olddb=root/"baseline.db"
        with gzip.open(release/"BR.db.gz","rb") as src,olddb.open("wb") as dst:
            shutil.copyfileobj(src,dst)
        changes={x["original"]["id"]:f'{x["original"]["name"]} ({x["romanized"]})' for x in ledger["changes"]}
        with closing(read_db(olddb)) as source, closing(read_db(names_dir/"BR.db")) as before, closing(sqlite3.connect(db)) as after:
            verify_unchanged(source,before,changes,4)
            places=table(before,"place")
            geoms=table(before,"place_geometry")
            rtree=table(before,"place_geometry_rtree")
            require(len(places)==2224,"Wrong name-only source count")
            require({gid:pid for gid,pid,_ in geoms.values() if pid in REMOVED}=={gid:pid for pid,gid in REMOVED.items()},"Unexpected target geometry ownership")
            for item in ledger["pendingGeographicReview"]:
                row=item["original"]
                require(dict(zip(COLUMNS,before.execute("SELECT "+",".join(COLUMNS)+" FROM place WHERE id=?",(row["id"],)).fetchone()))==row,"Foreign identity changed")
                require(row["place_type"]=="administrative_boundary" and row["admin_level"]=="6","Target is not an admin boundary")
            foreign_names={x["original"]["name"] for x in ledger["pendingGeographicReview"]}
            for p in before.execute("SELECT id,sub_district,district,state FROM place"):
                if p[0] not in REMOVED:
                    require(not foreign_names.intersection(p[1:]),f"Foreign hierarchy name on retained row {p[0]}")
            after.execute("PRAGMA foreign_keys=ON")
            with after:
                after.executemany("DELETE FROM place_geometry_rtree WHERE id=?",[(g,) for g in REMOVED.values()])
                after.executemany("DELETE FROM place_geometry WHERE id=?",[(g,) for g in REMOVED.values()])
                after.executemany("DELETE FROM place WHERE id=?",[(p,) for p in REMOVED])
            integrity(after)
            require(table(after,"place")=={k:v for k,v in places.items() if k not in REMOVED},"Unexpected retained place changes")
            require(table(after,"place_geometry")=={k:v for k,v in geoms.items() if k not in REMOVED.values()},"Unexpected retained geometry changes")
            require(table(after,"place_geometry_rtree")=={k:v for k,v in rtree.items() if k not in REMOVED.values()},"Unexpected retained RTree changes")
            require(table(after,"pack_meta")==table(before,"pack_meta") and schema(after)==schema(before),"Schema or metadata changed")
            require(RETAINED<=set(table(after,"place")),"Reference exception removed")
            require(table(after,"place_geometry")[82]==geoms[82],"Bihar state geometry changed")
            total_geometries=len(geoms)-3
        print("[QA] Removed only three foreign admin rows and their own geometries",flush=True)
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),"--expected-pack-id","BR","--expected-state-code","IN-BR"],check=True)
        points=[]
        for item in ledger["changes"]:
            r=item["original"]
            points.append((str(r["id"]),r["latitude"],r["longitude"],"inside",r["name"],changes[r["id"]]))
        for x in geo["referenceDisagreementRecords"]:
            r=x["record"]
            points.append((r["name"]+" retained",r["latitude"],r["longitude"],"inside",None,None))
        for item in ledger["pendingGeographicReview"]:
            r=item["original"]
            points.append((str(r["id"])+" original representative",r["latitude"],r["longitude"],"inside",None,None))
        points += [("Patna",25.5941,85.1376,"inside",None,None),("Gaya",24.7955,85.0002,"inside",None,None),
                   ("Kathmandu",27.7172,85.3240,"outside",None,None),("Kolkata",22.5726,88.3639,"outside",None,None)]
        direct=0
        for label,lat,lon,scope,old_name,new_name in points:
            before_lookup=lookup(olddb,lat,lon)
            expected=before_lookup
            if old_name and before_lookup.startswith("name: "+old_name+"\n"):
                expected=before_lookup.replace("name: "+old_name+"\n","name: "+new_name+"\n",1)
                direct+=1
            final_lookup=lookup(db,lat,lon)
            require(expected==final_lookup,f"Lookup regression: {label}\n{before_lookup}\n{final_lookup}")
            require(("resolution_method: outside_pack" in final_lookup)==(scope=="outside"),"Unexpected membership: "+label)
            print("PASS",label,final_lookup.splitlines()[0],flush=True)
        # Candidate archive and manifest only; the name-only report must not appear
        # as the final geographic candidate's report.
        (stage/"name-correction-report.json").unlink()
        archive=stage/"BR.db.gz"
        gzip_deterministic(db,archive)
        require(gzip_matches(db,archive),"Gzip verification failed")
        manifest=json.loads((stage/"manifest.json").read_text())
        baseline_manifest=json.loads((release/"manifest.json").read_text())
        entry=next(p for p in manifest["packs"] if p["id"]=="BR")
        require(entry["version"]==4,"Incorrect candidate version")
        entry.update(sha256=sha256(archive),compressedBytes=archive.stat().st_size,uncompressedBytes=db.stat().st_size)
        require([p for p in manifest["packs"] if p["id"]!="BR"]==[p for p in baseline_manifest["packs"] if p["id"]!="BR"],"Other pack entries changed")
        (stage/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
        report={"packId":"BR","sourceVersion":3,"candidateVersion":4,"reviewOnly":True,"releaseReady":False,"sourceSha256":SOURCE,
                "sourceManifestSha256":geo["sourceManifestSha256"],"candidateSha256":entry["sha256"],"geographicReviewSha256":GEO_REPORT_SHA,
                "sourceRecords":2224,"totalPlaces":2221,"nameChanges":8,"unchangedPlaceRows":2213,"geometryRows":total_geometries,
                "removedForeignPlaceIds":sorted(REMOVED),"removedGeometryIds":sorted(REMOVED.values()),"retainedReferenceDiscrepancyIds":sorted(RETAINED),
                "coordinateRegressions":len(points),"correctedNamesReturnedAtRepresentativeCoordinates":direct,"stateBoundaryUnchanged":True,
                "otherRowsGeometryAndSchemaUnchanged":True,"otherManifestEntriesUnchanged":True,"geographicValidatorPassed":True,"gzipRoundTripPassed":True,
                "releasePublished":False,"note":"Three invalid foreign administrative geometries removed without subtracting their area from Bihar. Five documented reference discrepancies retained."}
        (stage/"bihar-correction-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        stage.rename(out)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("[100%] Candidate only; nothing published.")

if __name__=="__main__":
    main()
