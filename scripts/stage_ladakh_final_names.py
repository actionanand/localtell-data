#!/usr/bin/env python3
"""Stage LA v4 using source-backed OSM names and four reviewed district fallbacks."""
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

from apply_india_name_corrections import run, require, integrity, read_db, verify_unchanged
from audit_india_names import COLUMNS
from state_tools import sha256, gzip_matches, gzip_deterministic
from check_india_name_lookup import lookup

SOURCE = "0751bf89bd97e103bc58c1e4e78b460697e27fcfed1e36068ce0d2d5a36757c9"
SOI = "4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
NAMES = {251: "تیاقشی (Tyakshi)", 1233: "محلہ اسمتھی (Smithi)"}
PENDING = {696: "琼琼", 1228: "穷琼", 1229: "索巴惹布徒涉场", 1230: "波尔噶巴隆"}
FALLBACK = "Administrative area: Leh district"
DISTANCES = {251:83943.91, 1233:97181.38, 696:15302.14, 1228:17697.43, 1229:11718.55, 1230:18790.17}
CONTROLS = [("Leh inside",34.1526,77.5771),("Kargil inside",34.5539,76.1349),
            ("Shimla outside",31.1048,77.1734),("Dehradun outside",30.3165,78.0322)]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","mapping","boundary-report","soi-states","output-dir"):
        p.add_argument("--"+arg,required=True,type=Path)
    a=p.parse_args()
    out=a.output_dir.resolve()
    require(not out.exists(),"Choose a fresh output directory")
    m=json.loads(a.mapping.read_text())
    require((m["packId"],m["sourceVersion"],m["expectedRecords"],m["sourceSha256"])==("LA",3,1291,SOURCE),"Unexpected source mapping")
    manifest_path=a.release_dir/"manifest.json"
    require(sha256(manifest_path)==m["sourceManifestSha256"],"Source manifest mismatch")
    manifest=json.loads(manifest_path.read_text())
    entry=next(x for x in manifest["packs"] if x["id"]=="LA")
    archive=a.release_dir/"LA.db.gz"
    require(entry["version"]==3 and entry["sha256"]==sha256(archive)==SOURCE,"Source archive mismatch")
    require(sha256(a.soi_states)==SOI,"SOI reference checksum mismatch")
    stage1={x["original"]["id"]:f"{x['original']['name']} ({x['romanized']})" for x in m["changes"]}
    require(stage1==NAMES and len(m["changes"])==2,"Unexpected OSM English names")
    require({x["original"]["id"]:x["original"]["name"] for x in m["pendingGeographicReview"]}==PENDING and len(m["pendingGeographicReview"])==4,"Unexpected fallback IDs")
    final={**stage1,**{i:FALLBACK for i in PENDING}}
    all_rows=[x["original"] for x in m["changes"]+m["pendingGeographicReview"]]
    prior=json.loads(a.boundary_report.read_text())
    require(prior["packId"]=="LA" and prior["sourceSha256"]==SOURCE and prior["referenceSha256"]==SOI and prior["reviewOnly"] is True,"Boundary report mismatch")
    with tempfile.TemporaryDirectory(prefix=".la-final-stage-",dir=out.parent) as tmp:
        root=Path(tmp); dest=root/"candidate"; dest.mkdir()
        original=root/"baseline.db"; candidate=dest/"LA.db"
        reproduced=root/"boundary.json"
        subprocess.run([sys.executable,str(Path(__file__).with_name("review_ladakh_boundaries.py")),
            "--release-dir",str(a.release_dir),"--mapping",str(a.mapping),"--soi-states",str(a.soi_states),"--output",str(reproduced)],check=True,stdout=subprocess.DEVNULL)
        require(json.loads(reproduced.read_text())==prior,"Boundary report could not be independently reproduced")
        records={r["id"]:r for r in prior["records"]}
        require(set(records)==set(final) and len(prior["records"])==6,"Unexpected boundary review records")
        for row in all_rows:
            ident=row["id"]; b=records[ident]
            district="Leh district" if ident in PENDING else "Nubra"
            district_id=1286 if ident in PENDING else 1288
            require((b["latitude"],b["longitude"],b["name"])==(row["latitude"],row["longitude"],row["name"])
                and b["insideStoredLA"] is True and b["insideSOI"]=={"Ladakh":True},"Reference state mismatch")
            require(b["distanceToSOIBoundaryMetres"]["Ladakh"]==DISTANCES[ident],"Unexpected reviewed distance")
            require(row["district"]==b["storedDistrict"]==district and row["sub_district"] is None and b["storedSubDistrict"] is None,"Unexpected administrative metadata")
            require(b["containingAdministrativePolygons"]==[{"id":1282,"name":"Ladakh","level":"4"},{"id":district_id,"name":district,"level":"5"}],"Administrative polygon evidence mismatch")
        # Use existing guarded name-only staging for the two OSM names.
        first=root/"first"
        previous=run(a.release_dir,a.mapping,first)
        previous_sha=sha256(first/"LA.db.gz")
        require(previous["sourceSha256"]==SOURCE and previous["candidateSha256"]==previous_sha and previous["changedRecords"]==2 and gzip_matches(first/"LA.db",first/"LA.db.gz"),"First candidate mismatch")
        with gzip.open(archive,"rb") as f,original.open("wb") as g: shutil.copyfileobj(f,g)
        shutil.copyfile(first/"LA.db",candidate)
        with closing(read_db(original)) as before, closing(read_db(first/"LA.db")) as prev, closing(sqlite3.connect(candidate)) as after:
            integrity(before); integrity(prev)
            require(before.execute("SELECT count(*) FROM place").fetchone()[0]==1291,"Unexpected count")
            verify_unchanged(before,prev,stage1,4)
            for row in all_rows:
                actual=before.execute("SELECT "+",".join(COLUMNS)+" FROM place WHERE id=?",(row["id"],)).fetchone()
                require(actual is not None and dict(zip(COLUMNS,actual))==row,"Original row identity mismatch")
            with after:
                for ident,old in PENDING.items():
                    require(after.execute("UPDATE place SET name=? WHERE id=? AND name=?",(FALLBACK,ident,old)).rowcount==1,"Name update failed")
            integrity(after); verify_unchanged(before,after,final,4)
            geometry_count=after.execute("SELECT count(*) FROM place_geometry").fetchone()[0]
        print("[QA] Four district fallbacks verified against original administrative polygons",flush=True)
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(candidate),"--expected-pack-id","LA","--expected-state-code","IN-LA"],check=True)
        with closing(read_db(original)) as before, closing(read_db(candidate)) as after:
            verify_unchanged(before,after,final,4)
        names={r["name"]:final[r["id"]] for r in all_rows}
        tests=[(str(r["id"]),r["latitude"],r["longitude"]) for r in all_rows]+CONTROLS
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
        final_archive=dest/"LA.db.gz"
        gzip_deterministic(candidate,final_archive)
        require(gzip_matches(candidate,final_archive),"Gzip round-trip failed")
        entry.update(version=4,sha256=sha256(final_archive),compressedBytes=final_archive.stat().st_size,uncompressedBytes=candidate.stat().st_size)
        manifest["generatedAt"]=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        (dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
        report={"packId":"LA","sourceVersion":3,"candidateVersion":4,"sourceSha256":SOURCE,"sourceManifestSha256":sha256(manifest_path),
                "firstCandidateSha256":previous_sha,"candidateSha256":entry["sha256"],"records":1291,"changedRecords":6,"unchangedRecords":1285,
                "geometryRows":geometry_count,"coordinateRegressions":len(tests),"changes":[{"id":r["id"],"old":r["name"],"new":final[r["id"]]} for r in all_rows],
                "boundaryChecks":prior["records"],"administrativeFallbackIds":sorted(PENDING),"unverifiedExactLocalityIds":sorted(PENDING),
                "schemaAndOtherRowsUnchanged":True,"geometryAndRTreeUnchanged":True,"geographicValidatorPassed":True,"gzipRoundTripPassed":True,"releasePublished":False}
        (dest/"name-correction-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        dest.rename(out)
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)

if __name__=="__main__":main()
