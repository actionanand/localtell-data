#!/usr/bin/env python3
"""Finish the reviewed Rajasthan v4 point/polygon display-name alignment."""
import argparse
from contextlib import closing
import datetime
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require, integrity, read_db, verify_unchanged
from state_tools import sha256, gzip_matches, gzip_deterministic
from test_locality_lookup import contains, parse_ring, PRIORITY_SQL
from check_india_name_lookup import lookup, RJ_POINTS

SOURCE_SHA = "ee77ee2f2458241e9ccef0e7785d414f9859255d2d3a3d4fb0c013caa7825149"
STAGED_SHA = "23ee1161796f35466179e3b52f0223a1c5173daee71cad001c13874b4b203efc"
GODARON = "गोदारों की ढाणीयां (Godaron Ki Dhaniya / Godron Ki Dhaniya)"
SHEORANO = "श्योराणो की ढाणियां (Sheorano Ki Dhaniya)"
POINTS = [
    (8778, 27.3980224, 74.6710252, "चोलूखन", "चोलूखन (Cholookhan)"),
    (36133, 27.3232322, 73.3728407, "श्योराणो की ढाणियां", SHEORANO),
    (36135, 27.4401258, 73.5069332, "गोदारों की ढाणीयां", GODARON),
    (36386, 27.95218522564129, 73.27985637328796, "तेजारण नगर", "तेजारण नगर (Tejaran Nagar)"),
]
PAIRS = [
    (36133, 36399, 99, "Sheorano Ki Dhaniya", SHEORANO),
    (36135, 36398, 98, "Godron Ki Dhaniya", GODARON),
]

def winner(conn, lat, lon):
    rows = conn.execute(f"""SELECT p.id,g.id,g.geometry
        FROM place_geometry_rtree r JOIN place_geometry g ON g.id=r.id
        JOIN place p ON p.id=g.place_id
        WHERE r.min_lat<=? AND r.max_lat>=? AND r.min_lng<=? AND r.max_lng>=?
        AND p.place_type IN ('neighbourhood','suburb','locality','hamlet','village','town','city')
        ORDER BY {PRIORITY_SQL}, ((r.max_lat-r.min_lat)*(r.max_lng-r.min_lng)),p.id,g.id""",
        (lat,lat,lon,lon))
    return next(((p,g) for p,g,ring in rows if contains(parse_ring(ring),lat,lon)), None)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","name-candidate-dir","output-dir"):
        p.add_argument("--"+arg,required=True,type=Path)
    args=p.parse_args()
    base,stage1,out=(x.resolve() for x in (args.release_dir,args.name_candidate_dir,args.output_dir))
    require(not out.exists(),"Choose a new output directory")
    source=base/"RJ.db.gz"; archive1=stage1/"RJ.db.gz"; db1=stage1/"RJ.db"
    manifest=json.loads((base/"manifest.json").read_text())
    entry=next(x for x in manifest["packs"] if x["id"]=="RJ")
    require(entry["version"]==3 and entry["sha256"]==sha256(source)==SOURCE_SHA,"Wrong source archive")
    require(sha256(archive1)==STAGED_SHA and gzip_matches(db1,archive1),"Wrong first candidate")
    first=json.loads((stage1/"name-correction-report.json").read_text())
    require(first["candidateSha256"]==STAGED_SHA and first["sourceSha256"]==SOURCE_SHA and first["changedRecords"]==4,"Unexpected first candidate report")
    final={i:new for i,lat,lon,old,new in POINTS}
    for _,i,_,old,new in PAIRS: final[i]=new
    staged={i:new for i,lat,lon,old,new in POINTS}
    staged[36135]="गोदारों की ढाणीयां (Godaron Ki Dhaniya)"
    old_names={i:old for i,lat,lon,old,new in POINTS}
    old_names.update({i:old for _,i,_,old,new in PAIRS})
    with tempfile.TemporaryDirectory(prefix=".rj-polygon-stage-",dir=out.parent) as tmp:
        tmp=Path(tmp); result=tmp/"candidate"; result.mkdir()
        original=tmp/"baseline.db"; candidate=result/"RJ.db"
        with gzip.open(source,"rb") as inp, original.open("wb") as dst: shutil.copyfileobj(inp,dst)
        require(original.stat().st_size==entry["uncompressedBytes"],"Source size mismatch")
        shutil.copyfile(db1,candidate)
        pair_checks=[]
        with closing(read_db(original)) as before, closing(read_db(db1)) as prev, closing(sqlite3.connect(candidate)) as after:
            integrity(before); integrity(prev)
            require(before.execute("SELECT count(*) FROM place").fetchone()[0]==36808,"Wrong record count")
            verify_unchanged(before,prev,staged,4)
            for ident,lat,lon,old,new in POINTS:
                row=before.execute("SELECT name,latitude,longitude FROM place WHERE id=?",(ident,)).fetchone()
                require(row==(old,lat,lon),f"Point identity changed: {ident}")
            for point_id,polygon_id,geometry_id,old,new in PAIRS:
                point=before.execute("SELECT place_type,sub_district,district,state,state_code,latitude,longitude FROM place WHERE id=?",(point_id,)).fetchone()
                poly=before.execute("SELECT name,place_type,sub_district,district,state,state_code FROM place WHERE id=?",(polygon_id,)).fetchone()
                require(point[:5]==("village","Nokha Tehsil","Bikaner","Rajasthan","IN-RJ") and poly==(old,*point[:5]),"Polygon identity mismatch")
                lat,lon=point[-2:]
                require(winner(before,lat,lon)==(polygon_id,geometry_id),"Unexpected winning polygon")
                ring=before.execute("SELECT geometry FROM place_geometry WHERE id=? AND place_id=?",(geometry_id,polygon_id)).fetchone()
                require(ring and contains(parse_ring(ring[0]),lat,lon),"Reviewed point not in polygon")
                pair_checks.append({"pointId":point_id,"polygonId":polygon_id,"geometryId":geometry_id,"oldPolygonName":old,"newName":new})
            with after:
                for ident in (36135,36398,36399):
                    require(after.execute("UPDATE place SET name=? WHERE id=? AND name=?",(final[ident],ident,staged.get(ident,old_names[ident]))).rowcount==1,"Name update failed")
            integrity(after); verify_unchanged(before,after,final,4)
            geometry_count=after.execute("SELECT count(*) FROM place_geometry").fetchone()[0]
            poly_points=[(str(i),*before.execute("SELECT latitude,longitude FROM place WHERE id=?",(i,)).fetchone()) for _,i,_,_,_ in PAIRS]
        print("[QA] Verified both polygon winners; six names aligned, no geometry changes",flush=True)
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(candidate),"--expected-pack-id","RJ","--expected-state-code","IN-RJ"],check=True)
        with closing(read_db(original)) as before, closing(read_db(candidate)) as after:
            verify_unchanged(before,after,final,4)
        tests=[(str(i),lat,lon) for i,lat,lon,old,new in POINTS]+RJ_POINTS+poly_points
        replacements={old_names[i]:new for i,new in final.items()}
        for label,lat,lon in tests:
            old,new=lookup(original,lat,lon),lookup(candidate,lat,lon)
            first_line=old.splitlines()[0]
            expected=old
            if first_line.startswith("name: ") and first_line[6:] in replacements:
                expected="name: "+replacements[first_line[6:]]+old[len(first_line):]
            require(new==expected,f"Unexpected lookup {label}: {new}")
            if label.isdigit():
                require(new.startswith("name: "+final[int(label)]+"\n"),f"Corrected label missing at {label}: {new}")
            require(("outside" not in label or "resolution_method: outside_pack" in new) and ("inside" not in label or "resolution_method: outside_pack" not in new),f"State resolution error {label}")
            print(f"PASS {label} ({lat}, {lon})\n{new.strip()}",flush=True)
        archive=result/"RJ.db.gz"; gzip_deterministic(candidate,archive)
        require(gzip_matches(candidate,archive),"Gzip round-trip failed")
        entry.update(version=4,sha256=sha256(archive),compressedBytes=archive.stat().st_size,uncompressedBytes=candidate.stat().st_size)
        manifest["generatedAt"]=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        (result/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
        report={"packId":"RJ","sourceVersion":3,"candidateVersion":4,"sourceSha256":SOURCE_SHA,"sourceManifestSha256":sha256(base/"manifest.json"),"firstCandidateSha256":STAGED_SHA,"candidateSha256":entry["sha256"],"records":36808,"changedRecords":6,"unchangedRecords":36802,"geometryRows":geometry_count,"polygonChecks":pair_checks,"changes":[{"id":i,"old":old_names[i],"new":n} for i,n in final.items()],"coordinateRegressions":len(tests),"schemaAndOtherRowsUnchanged":True,"geometryAndRTreeUnchanged":True,"geographicValidatorPassed":True,"gzipRoundTripPassed":True,"releasePublished":False}
        (result/"name-correction-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        result.rename(out)
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    print("QA candidate only; nothing published.",flush=True)

if __name__=="__main__":
    main()
