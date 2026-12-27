#!/usr/bin/env python3
"""Stage a separate Sikkim v4 QA candidate; remove only the reviewed foreign admin record."""
import argparse
from contextlib import closing
import datetime
import gzip
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unicodedata

from apply_india_name_corrections import require, integrity, read_db
from audit_india_names import COLUMNS
from check_india_name_lookup import lookup
from state_tools import sha256, gzip_deterministic, gzip_matches

SOURCE = "2abde7448a5fe07dbb1f7315c178e0696a254703167e5eaa1c45408835fe6db7"
MANIFEST = "9f49fb1cc1afecee7ba5aed172db3e2dc2966f084d4983457afb81a7169aac58"
SOI = "4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
FOREIGN = "日喀则市 གཞིས་ཀ་རྩེ་གྲོང་ཁྱེར།"
FOREIGN_ID, FOREIGN_GEOMETRY = 123, 7
SETTLEMENT_IDS = {38,39,40,55,56,57,58,77,103,109,111,112,115}
CORRECT_IDS = SETTLEMENT_IDS | {119,125}
TARGETS = CORRECT_IDS | {FOREIGN_ID}
DISTRICTS = {"Mangan","Gangtok","Namchi","Gyalshing","Soreng","Pakyong"}
FIELD_NAMES = ("name", "sub_district", "district", "state")
SHADOWS = {"place_geometry_rtree_node", "place_geometry_rtree_parent", "place_geometry_rtree_rowid"}
SCHEMA = "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"


def table(conn, name):
    quoted = '"' + name.replace('"', '""') + '"'
    n = len(conn.execute(f"PRAGMA table_info({quoted})").fetchall())
    return conn.execute(f"SELECT * FROM {quoted} ORDER BY " + ",".join(str(i+1) for i in range(n))).fetchall()


def row_dicts(conn):
    return {r[0]:dict(zip(COLUMNS,r)) for r in conn.execute("SELECT "+",".join(COLUMNS)+" FROM place ORDER BY id")}


def suspect(label):
    """Flag Chinese-script or known foreign administrative aliases for manual review.
    Never infer foreign geography merely from a local language or Latin spelling.
    """
    if not isinstance(label,str):
        return False
    latin = "".join(c for c in unicodedata.normalize("NFKD",label.casefold()) if not unicodedata.combining(c))
    return (FOREIGN in label or "གཞིས་ཀ་རྩེ" in label
            or any("CJK" in unicodedata.name(c,"") for c in label)
            or re.search(r"\b(?:shigatse|shigaze|xigaze|xigatse|rikaze|rikhaze|china|chinese|tibet|xizang)\b",latin) is not None)


def verify_report(prior):
    require((prior["packId"],prior["sourceVersion"],prior["sourceSha256"],prior["sourceManifestSha256"],
             prior["referenceSha256"],prior["records"],prior["geometryRows"]) ==
            ("SK",3,SOURCE,MANIFEST,SOI,135,19),"Wrong pinned boundary report")
    require(prior["reviewOnly"] is True and prior["databaseModified"] is False,"Not a read-only review")
    require(not prior["outsideSOIRepresentativeRecords"] and not prior["referenceDisagreements"],"Unresolved representative boundary disagreement")
    affected = {a["record"]["id"]:a for a in prior["affectedRecords"]}
    require(set(affected)==TARGETS and len(prior["affectedRecords"])==16,"Unexpected affected IDs")
    require({r["id"] for r in prior["allContaminatedRecords"]}==TARGETS and len(prior["allContaminatedRecords"])==16,"Unexpected contaminated IDs")
    require(all(affected[i]["record"]==r for r in prior["allContaminatedRecords"] for i in [r["id"]]),"Contamination records differ")
    for i,a in affected.items():
        require(a["insideSOI"] is True and a["insideStoredState"] is True,"Unexpected reference state membership")
        require(a["containingAdministrativePolygons"]==[
            {"id":119,"name":"Mangan","level":"5"},
            {"id":122,"name":"Sikkim","level":"4"},
            {"id":123,"name":FOREIGN,"level":"5"},
            {"id":125,"name":"Chungthang","level":"6"}],f"Wrong Indian polygon evidence: {i}")
        r=a["record"]
        require(r["district"]==FOREIGN and r["sub_district"]=="Chungthang" and r["state"]=="Sikkim" and r["state_code"]=="IN-SK","Unexpected hierarchy evidence")
    admins={x["record"]["id"]:x for x in prior["administrativeGeometryReview"]}
    for i,gid,level,name in [(119,3,"5","Mangan"),(122,6,"4","Sikkim"),(123,7,"5",FOREIGN),(125,9,"6","Chungthang")]:
        a=admins[i]
        require(a["geometryIds"]==[gid] and a["record"]["name"]==name and a["record"]["admin_level"]==level,"Unexpected geometry identity")
        require(a["invalidGeometryIds"]==([7] if i==123 else []),"Unexpected ring validity")
    foreign=admins[123]
    require(foreign["insideSOIKm2"]==3398.774372 and foreign["insideStoredStateKm2"]==3410.50712,"Unexpected reviewed foreign footprint")
    return affected


def check_candidate(before, after, affected):
    integrity(after)
    rows=row_dicts(before)
    require(len(rows)==135 and all(rows[i]==a["record"] for i,a in affected.items()),"Original full row mismatch")
    expected={i:r.copy() for i,r in rows.items() if i!=FOREIGN_ID}
    for i in CORRECT_IDS:
        expected[i]["district"]="Mangan"
    require(row_dicts(after)==expected,"Unapproved place-column change")
    # Check the entire logical place table too (not just projected review fields).
    columns=[r[1] for r in before.execute("PRAGMA table_info(place)")]
    ix=columns.index("id"); dx=columns.index("district")
    full=[]
    for old in table(before,"place"):
        if old[ix]==FOREIGN_ID:
            continue
        v=list(old)
        if old[ix] in CORRECT_IDS:
            v[dx]="Mangan"
        full.append(tuple(v))
    require(table(after,"place")==full,"Unapproved full-row change")
    old_geoms=table(before,"place_geometry")
    require(len(old_geoms)==19 and [(g[0],g[1]) for g in old_geoms if g[1]==FOREIGN_ID]==[(7,123)],"Wrong geometry ownership")
    require(table(after,"place_geometry")==[g for g in old_geoms if g[0]!=FOREIGN_GEOMETRY],"Unexpected geometry change")
    old_rtree=table(before,"place_geometry_rtree")
    require(len(old_rtree)==19 and table(after,"place_geometry_rtree")==[r for r in old_rtree if r[0]!=FOREIGN_GEOMETRY],"Unexpected RTree change")
    meta=dict(before.execute("SELECT key,value FROM pack_meta"))
    require(meta.get("pack_id")=="SK" and meta.get("pack_version")=="3" and meta.get("schema_version")=="3","Wrong pack metadata")
    meta["pack_version"]="4"
    require(dict(after.execute("SELECT key,value FROM pack_meta"))==meta,"Unexpected metadata change")
    objects=before.execute(SCHEMA).fetchall()
    require(after.execute(SCHEMA).fetchall()==objects,"Schema changed")
    for kind,name,_,_ in objects:
        if kind=="table" and name not in {"place","place_geometry","place_geometry_rtree","pack_meta"}|SHADOWS:
            require(table(after,name)==table(before,name),f"Unapproved table change: {name}")
    require({r["name"] for r in expected.values() if r["place_type"]=="administrative_boundary" and r["admin_level"]=="5"}==DISTRICTS,"Unexpected district boundary inventory")
    inventory={k:sorted({r[k] for r in expected.values() if r[k] is not None}) for k in FIELD_NAMES}
    require(set(inventory["district"])<=DISTRICTS,"Unrecognized district label; inspect before staging: "+str(inventory["district"]))
    require(inventory["state"]==["Sikkim"],"Unexpected state label")
    suspects=[(i,k,r[k]) for i,r in expected.items() for k in FIELD_NAMES if suspect(r[k])]
    require(not suspects,"Additional possible foreign labels require manual review: "+repr(suspects))
    return inventory


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","review","boundary-report","soi-states","output-dir"):
        p.add_argument("--"+arg,required=True,type=Path)
    a=p.parse_args()
    out=a.output_dir.resolve()
    require(not out.exists(),"Choose a fresh output directory")
    manifest_path=a.release_dir/"manifest.json"
    require(sha256(manifest_path)==MANIFEST,"Wrong audited source manifest")
    manifest=json.loads(manifest_path.read_text())
    entry=next(x for x in manifest["packs"] if x["id"]=="SK")
    src=a.release_dir/"SK.db.gz"
    require(entry["version"]==3 and entry["sha256"]==sha256(src)==SOURCE and entry["compressedBytes"]==src.stat().st_size,"Wrong baseline archive")
    require(sha256(a.soi_states)==SOI,"Wrong SOI reference")
    prior=json.loads(a.boundary_report.read_text(encoding="utf-8"))
    affected=verify_report(prior)
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".sk-final-stage-",dir=out.parent) as tmp:
        root=Path(tmp)
        dest=root/"candidate"; dest.mkdir()
        original=root/"baseline.db"; candidate=dest/"SK.db"
        reproduced=root/"boundary.json"
        subprocess.run([sys.executable,str(Path(__file__).with_name("review_sikkim_foreign_boundary.py")),
            "--release-dir",str(a.release_dir),"--review",str(a.review),"--soi-states",str(a.soi_states),
            "--output",str(reproduced)],check=True,stdout=subprocess.DEVNULL)
        require(json.loads(reproduced.read_text(encoding="utf-8"))==prior,"Boundary report could not be independently reproduced")
        print("[20%] Pinned source and boundary evidence independently reproduced",flush=True)
        with gzip.open(src,"rb") as f,original.open("wb") as g:
            shutil.copyfileobj(f,g)
        require(original.stat().st_size==entry["uncompressedBytes"],"Wrong baseline DB size")
        shutil.copyfile(original,candidate)
        with closing(read_db(original)) as before, closing(sqlite3.connect(candidate)) as after:
            integrity(before)
            original_rows=row_dicts(before)
            require(len(original_rows)==135 and all(original_rows[i]==a0["record"] for i,a0 in affected.items()),"Source row identity mismatch")
            require({r["id"] for r in original_rows.values() if any(FOREIGN in (r[k] or "") for k in FIELD_NAMES)}==TARGETS,"Unexpected contamination scope")
            require([(r[0],r[1]) for r in table(before,"place_geometry") if r[1]==FOREIGN_ID]==[(7,123)],"Unexpected foreign geometry owner")
            after.execute("PRAGMA foreign_keys=ON")
            after.execute("PRAGMA secure_delete=ON")
            with after:
                for i in sorted(CORRECT_IDS):
                    require(after.execute("UPDATE place SET district='Mangan' WHERE id=? AND district=?",(i,FOREIGN)).rowcount==1,"District update failed")
                require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(FOREIGN_GEOMETRY,)).rowcount==1,"Foreign RTree removal failed")
                require(after.execute("DELETE FROM place_geometry WHERE id=? AND place_id=?",(FOREIGN_GEOMETRY,FOREIGN_ID)).rowcount==1,"Foreign geometry removal failed")
                require(after.execute("DELETE FROM place WHERE id=? AND name=? AND admin_level='5'",(FOREIGN_ID,FOREIGN)).rowcount==1,"Foreign admin removal failed")
                require(after.execute("UPDATE pack_meta SET value='4' WHERE key='pack_version' AND value='3'").rowcount==1,"Pack version update failed")
            # Remove free pages/old cell contents from this candidate, not the audit evidence.
            after.execute("VACUUM")
            inventory=check_candidate(before,after,affected)
        raw=candidate.read_bytes()
        for encoding in ("utf-8","utf-16le","utf-16be"):
            require(FOREIGN.encode(encoding) not in raw,"Original foreign label remains in candidate database bytes")
        print("[50%] Updated 15 district fields; removed one foreign administrative record and its index/geometry only",flush=True)
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(candidate),
                        "--expected-pack-id","SK","--expected-state-code","IN-SK"],check=True)
        with closing(read_db(original)) as before, closing(read_db(candidate)) as after:
            inventory=check_candidate(before,after,affected)
        # Exercise EVERY original representative location (including the removed
        # foreign polygon's artificial centroid) and the four reviewed controls.
        tests=[(str(i),r["latitude"],r["longitude"]) for i,r in original_rows.items() if r["latitude"] is not None and r["longitude"] is not None]
        require(len(tests)==135,"Unexpected representative coordinate count")
        tests += [(x["name"],x["latitude"],x["longitude"]) for x in prior["controls"]]
        require(len(tests)==139,"Unexpected regression count")
        results=[]
        for label,lat,lon in tests:
            old,new=lookup(original,lat,lon).strip(),lookup(candidate,lat,lon).strip()
            expected=old.replace("district: "+FOREIGN,"district: Mangan")
            require(new==expected and not suspect(new),f"Unexpected lookup {label}: {new}")
            require((new=="resolution_method: outside_pack") == (label=="Siliguri outside"),f"Unexpected state lookup {label}")
            if label.isdigit() and int(label) in SETTLEMENT_IDS:
                require(new.startswith("name: "+original_rows[int(label)]["name"]+"\n") and "\ndistrict: Mangan\n" in new,f"Settlement lookup failed: {label}")
            results.append({"label":label,"latitude":lat,"longitude":lon,"before":old,"after":new})
            if label in {str(i) for i in TARGETS} or not label.isdigit():
                print(f"PASS {label} ({lat}, {lon})\n{new}",flush=True)
        print("[90%] All 139 coordinate lookups passed; packaging candidate",flush=True)
        archive=dest/"SK.db.gz"
        gzip_deterministic(candidate,archive)
        require(gzip_matches(candidate,archive),"Gzip round-trip failed")
        entry.update(version=4,sha256=sha256(archive),compressedBytes=archive.stat().st_size,uncompressedBytes=candidate.stat().st_size)
        manifest["generatedAt"]=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        source_manifest=json.loads(manifest_path.read_text())
        require([x for x in manifest["packs"] if x["id"]!="SK"]==[x for x in source_manifest["packs"] if x["id"]!="SK"],"Other manifest entries changed")
        (dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
        report={"packId":"SK","sourceVersion":3,"candidateVersion":4,"sourceSha256":SOURCE,"sourceManifestSha256":MANIFEST,
                "referenceSha256":SOI,"candidateSha256":entry["sha256"],"sourceRecords":135,"records":134,"changedRecords":15,
                "unchangedRecords":119,"removedRecords":1,"sourceGeometryRows":19,"geometryRows":18,"coordinateRegressions":len(tests),
                "districtCorrectionIds":sorted(CORRECT_IDS),"removedForeignPlaceId":123,"removedForeignGeometryId":7,
                "retainedCoordinatesAndGeometriesUnchanged":True,"stateBoundaryUnchanged":True,"schemaAndOtherRowsUnchanged":True,
                "remainingSuspectLabels":0,"retainedNameInventory":inventory,"geographicValidatorPassed":True,"gzipRoundTripPassed":True,
                "releasePublished":False,"reviewOnly":True,"releaseReady":False}
        (dest/"name-correction-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (dest/"coordinate-regressions.json").write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        dest.rename(out)
    print(json.dumps({k:v for k,v in report.items() if k!="retainedNameInventory"},ensure_ascii=False,indent=2),flush=True)

if __name__=="__main__":
    main()
