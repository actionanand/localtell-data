#!/usr/bin/env python3
"""Complete HP v4 with reviewed OSM name and verified administrative fallback."""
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
from audit_india_names import COLUMNS
from state_tools import sha256, gzip_matches, gzip_deterministic
from test_locality_lookup import parse_ring, contains
from check_india_name_lookup import lookup, HP_POINTS

SOURCE = "45778d02b5e8ddd6ef25150f4ebcc8bbb122e0bebd8502de7a792027fe33fa0b"
SOI = "4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
PENDING = {14329: ("度母谷", "Dhumku"), 14344: ("巴戈克", "Administrative area: Spiti")}

def hits(conn, lat, lon):
    sql="""SELECT p.id,p.name,p.admin_level,g.geometry
        FROM place_geometry_rtree r JOIN place_geometry g ON r.id=g.id
        JOIN place p ON p.id=g.place_id
        WHERE p.place_type='administrative_boundary'
        AND r.min_lat<=? AND r.max_lat>=? AND r.min_lng<=? AND r.max_lng>=?"""
    return {(i,n,k) for i,n,k,ring in conn.execute(sql,(lat,lat,lon,lon))
            if contains(parse_ring(ring),lat,lon)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","mapping","name-candidate-dir","boundary-report","soi-states","output-dir"):
        p.add_argument("--"+arg,required=True,type=Path)
    a=p.parse_args()
    out=a.output_dir.resolve()
    require(not out.exists(),"Choose a fresh output directory")
    m=json.loads(a.mapping.read_text())
    require(m["packId"]=="HP" and m["sourceVersion"]==3 and m["expectedRecords"]==14598 and m["sourceSha256"]==SOURCE,"Unexpected source mapping")
    manifest_path=a.release_dir/"manifest.json"
    require(sha256(manifest_path)==m["sourceManifestSha256"],"Source manifest mismatch")
    manifest=json.loads(manifest_path.read_text())
    entry=next(x for x in manifest["packs"] if x["id"]=="HP")
    archive=a.release_dir/"HP.db.gz"
    require(entry["version"]==3 and entry["sha256"]==sha256(archive)==SOURCE,"Source archive mismatch")
    first=a.name_candidate_dir
    previous=json.loads((first/"name-correction-report.json").read_text())
    previous_sha=sha256(first/"HP.db.gz")
    require(previous["sourceSha256"]==SOURCE and previous["candidateSha256"]==previous_sha and previous["changedRecords"]==4 and gzip_matches(first/"HP.db",first/"HP.db.gz"),"First candidate mismatch")
    require(sha256(a.soi_states)==SOI,"SOI reference checksum mismatch")
    require({x["original"]["id"] for x in m["changes"]}=={609,655,1549,10393},"Unexpected first-stage IDs")
    require({x["original"]["id"] for x in m["pendingGeographicReview"]}==set(PENDING),"Unexpected pending IDs")
    stage1={x["original"]["id"]:f"{x['original']['name']} ({x['romanized']})" for x in m["changes"]}
    final={**stage1,**{i:n for i,(_,n) in PENDING.items()}}
    all_rows=[x["original"] for x in m["changes"]+m["pendingGeographicReview"]]
    prior=json.loads(a.boundary_report.read_text())
    require(prior["sourceSha256"]==SOURCE and prior["referenceSha256"]==SOI and prior["reviewOnly"] is True,"Boundary report mismatch")
    with tempfile.TemporaryDirectory(prefix=".hp-final-stage-",dir=out.parent) as tmp:
        root=Path(tmp); dest=root/"candidate"; dest.mkdir()
        original=root/"baseline.db"; candidate=dest/"HP.db"
        # Reproduce the reference comparison from the pinned SOI input.
        reproduced=root/"boundary.json"
        subprocess.run([sys.executable,str(Path(__file__).with_name("review_himachal_boundaries.py")),
            "--release-dir",str(a.release_dir),"--mapping",str(a.mapping),"--soi-states",str(a.soi_states),"--output",str(reproduced)],check=True,stdout=subprocess.DEVNULL)
        require(json.loads(reproduced.read_text())==prior,"Boundary report could not be independently reproduced")
        records={r["id"]:r for r in prior["records"]}
        require(set(records)==set(final),"Unexpected boundary review records")
        for row in all_rows:
            b=records[row["id"]]
            require((b["latitude"],b["longitude"],b["name"])==(row["latitude"],row["longitude"],row["name"])
                and b["insideStoredHP"] is True and b["insideSOI"]=={"Himachal Pradesh":True,"Uttarakhand":False},"Reference state mismatch")
        require(records[14329]["distanceToSOIBoundaryMetres"]["Himachal Pradesh"]==48.95
            and records[14344]["distanceToSOIBoundaryMetres"]["Himachal Pradesh"]==2603.61,"Unexpected reviewed distances")
        with gzip.open(archive,"rb") as f,original.open("wb") as g: shutil.copyfileobj(f,g)
        shutil.copyfile(first/"HP.db",candidate)
        with closing(read_db(original)) as before, closing(read_db(first/"HP.db")) as prev, closing(sqlite3.connect(candidate)) as after:
            integrity(before); integrity(prev)
            require(before.execute("SELECT count(*) FROM place").fetchone()[0]==14598,"Unexpected count")
            verify_unchanged(before,prev,stage1,4)
            for row in all_rows:
                actual=before.execute("SELECT "+",".join(COLUMNS)+" FROM place WHERE id=?",(row["id"],)).fetchone()
                require(actual is not None and dict(zip(COLUMNS,actual))==row,"Original row identity mismatch")
            spiti=next(r for r in all_rows if r["id"]==14344)
            require(spiti["sub_district"]=="Spiti" and spiti["district"]=="Lahaul and Spiti","Unexpected Spiti metadata")
            admin=hits(before,spiti["latitude"],spiti["longitude"])
            for level,name in (("4","Himachal Pradesh"),("5","Lahaul and Spiti"),("6","Spiti")):
                matched={(i,n) for i,n,k in admin if str(k)==level}
                require(len(matched)==1 and next(iter(matched))[1]==name,f"Administrative fallback not verified: {level} {name}; actual {sorted(matched)}")
            dhumku=next(x for x in m["pendingGeographicReview"] if x["original"]["id"]==14329)
            src=dhumku["source"]
            require(src["type"]=="node" and src["id"]==13173471336 and src["distanceMetres"]==0 and src["tags"]["name:en"]=="Dhumku","Dhumku source mismatch")
            with after:
                for ident,(old,new) in PENDING.items():
                    require(after.execute("UPDATE place SET name=? WHERE id=? AND name=?",(new,ident,old)).rowcount==1,"Name update failed")
            integrity(after); verify_unchanged(before,after,final,4)
            geometry_count=after.execute("SELECT count(*) FROM place_geometry").fetchone()[0]
        print("[QA] Both state assignments retained; Spiti fallback verified against administrative polygons",flush=True)
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(candidate),"--expected-pack-id","HP","--expected-state-code","IN-HP"],check=True)
        with closing(read_db(original)) as before, closing(read_db(candidate)) as after:
            verify_unchanged(before,after,final,4)
        names={r["name"]:final[r["id"]] for r in all_rows}
        tests=[(str(r["id"]),r["latitude"],r["longitude"]) for r in all_rows]+HP_POINTS[2:]
        for label,lat,lon in tests:
            old,new=lookup(original,lat,lon),lookup(candidate,lat,lon)
            line=old.splitlines()[0]
            expected=old
            if line.startswith("name: ") and line[6:] in names:
                expected="name: "+names[line[6:]]+old[len(line):]
            require(new==expected,f"Unexpected lookup {label}: {new}")
            if label.isdigit(): require(new.startswith("name: "+final[int(label)]+"\n"),f"Expected label not returned: {label}")
            require(("outside" not in label or "resolution_method: outside_pack" in new) and ("inside" not in label or "resolution_method: outside_pack" not in new),f"State lookup failed {label}")
            print(f"PASS {label} ({lat}, {lon})\n{new.strip()}",flush=True)
        final_archive=dest/"HP.db.gz"
        gzip_deterministic(candidate,final_archive)
        require(gzip_matches(candidate,final_archive),"Gzip round-trip failed")
        entry.update(version=4,sha256=sha256(final_archive),compressedBytes=final_archive.stat().st_size,uncompressedBytes=candidate.stat().st_size)
        manifest["generatedAt"]=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        (dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
        report={"packId":"HP","sourceVersion":3,"candidateVersion":4,"sourceSha256":SOURCE,"sourceManifestSha256":sha256(manifest_path),"firstCandidateSha256":previous_sha,"candidateSha256":entry["sha256"],"records":14598,"changedRecords":6,"unchangedRecords":14592,"geometryRows":geometry_count,"coordinateRegressions":len(tests),"changes":[{"id":r["id"],"old":r["name"],"new":final[r["id"]]} for r in all_rows],"boundaryChecks":prior["records"],"spitiAdministrativeBoundaries":[{"id":i,"name":n,"level":k} for i,n,k in sorted(admin)],"administrativeFallbackIds":[14344],"nearBoundaryNameReviewIds":[14329],"unverifiedExactLocalityIds":[14344],"schemaAndOtherRowsUnchanged":True,"geometryAndRTreeUnchanged":True,"geographicValidatorPassed":True,"gzipRoundTripPassed":True,"releasePublished":False}
        (dest/"name-correction-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        dest.rename(out)
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)

if __name__=="__main__":main()
