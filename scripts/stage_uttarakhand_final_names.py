#!/usr/bin/env python3
"""Stage a pinned UK v4 candidate, preserving the canonical state and settlement geometry."""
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
import unicodedata

from apply_india_name_corrections import require, read_db, integrity
from audit_india_names import COLUMNS
from check_india_name_lookup import lookup
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import contains, parse_ring, distance_meters, SETTLEMENT_TYPES, PRIORITY_SQL

MANIFEST = "b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346"
SOURCE = "1400fa7fa3e56b9f47a8b645102b55e2eba2d25e31721367ccc10475f8b7c983"
BOUNDARY = "2292ea8f31c0dc479ee76ea5880977844b6f67f48e744829597297b25b583728"
OSM = "b07315dfedfde05f6c34f53c3ea00fdddc2539ae1807cecd9311b474affc0669"
SOI = "4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
PRIORITY = "ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46"
FOREIGN = "阿里地区 མངའ་རིས་ས་ཁུལ་"
NEPAL = "डडेलधुरा"
REMOVE = {14424:121,14425:122}
DISTRICTS = {
    "Pithoragarh district":{1194,2103,2487,2489,2536,2543,2544,2545,13749,13761,14241,14253,14319},
    "Chamoli":{2127,2128,2505,2506,13762,14250,14251},
    "Uttarkashi":{2047,2123,13748,14248,14252,14314},
}
DISTRICT_IDS={i:name for name,ids in DISTRICTS.items() for i in ids}
# OSM identity, proposed display value and an explicit evidence classification.
# Existing name:en is source-supported, not necessarily an official name.
NAMES = {
    13748:("node",9025672708,"Tinktia Changdum","osm_name_en"),
    13749:("node",9143602784,"Administrative area: Munsiari tehsil","administrative_fallback"),
    13761:("node",9416805230,"Topidunga","osm_name_en"),
    13762:("node",9470376886,"Chota Hoti","osm_name_en"),
    13765:("node",9830507064,"Administrative area: Puraula","administrative_fallback"),
    13818:("node",9870024600,"Administrative area: Tharali","administrative_fallback"),
    14248:("node",13159636833,"Administrative area: Bhatwari","administrative_fallback"),
    14249:("node",13159642510,"Administrative area: Bhatwari","administrative_fallback"),
    14250:("node",13173449446,"Administrative area: Joshimath Tehsil","administrative_fallback"),
    14251:("node",13173449447,"Barahoti","osm_name_en"),
    14252:("node",13173460763,"Pulam Sumda","osm_name_en"),
    14253:("node",13173463728,"Lapthal","osm_name_en"),
    14314:("way",229592080,"Pulam Sumda","osm_name_en"),
}
CHANGED=set(DISTRICT_IDS)|set(NAMES)
TARGETS=CHANGED|set(REMOVE)
FIELD_NAMES=("name","district","sub_district","state")
DISPLAY=("name","place_type","sub_district","district","state","state_code")
SCHEMA="SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
SHADOWS={"place_geometry_rtree_node","place_geometry_rtree_parent","place_geometry_rtree_rowid"}


def table(conn,name):
    quoted='"'+name.replace('"','""')+'"'
    n=len(conn.execute(f"PRAGMA table_info({quoted})").fetchall())
    return conn.execute(f"SELECT * FROM {quoted} ORDER BY "+",".join(str(i+1) for i in range(n))).fetchall()


def rows(conn):
    return {r[0]:dict(zip(COLUMNS,r)) for r in conn.execute("SELECT "+",".join(COLUMNS)+" FROM place ORDER BY id")}


def suspect(value):
    return isinstance(value,str) and (FOREIGN in value or NEPAL in value or
        any("CJK" in unicodedata.name(c,"") for c in value))


def plans(boundary_path,osm_path):
    require(sha256(boundary_path)==BOUNDARY and sha256(osm_path)==OSM,"Wrong reviewed evidence hashes")
    b=json.loads(boundary_path.read_text(encoding="utf-8"))
    require(b["reviewOnly"] and not b["databaseModified"] and b["sourceManifestSha256"]==MANIFEST
            and b["priorityEvidenceSha256"]==PRIORITY and b["referenceSha256"]==SOI,"Boundary provenance mismatch")
    p=next(x for x in b["packs"] if x["packId"]=="UK")
    require((p["sourceVersion"],p["sourceSha256"],p["records"],p["geometryRows"],p["foreignAssignmentCount"])
            ==(3,SOURCE,14510,211,27),"Boundary pack mismatch")
    reviewed={x["record"]["id"]:x for x in p["reviewedRecords"]}
    require(set(reviewed)==TARGETS and len(p["reviewedRecords"])==31,"Boundary review target mismatch")
    require(set(p["contaminatedIds"])==set(DISTRICT_IDS)|{14424},"Unexpected foreign assignment IDs")
    require({x["record"]["id"] for x in p["referenceDisagreements"]}==
            {x["record"]["id"] for x in p["outsideSOIRepresentativeRecords"]}=={766,1034},
            "Unexpected unrelated boundary discrepancy")
    require(all(x["insideSOI"] and x["insideStoredState"] for x in reviewed.values()),
            "Target not inside both references")
    objects={x["record"]["id"]:x for x in p["suspectAdministrativeObjects"]}
    require(set(objects)==set(REMOVE),"Wrong suspect administrative objects")
    for i,gid in REMOVE.items():
        require(objects[i]["record"]==reviewed[i]["record"] and objects[i]["geometryIds"]==[gid]
                and objects[i]["invalidGeometryIds"]==[gid],"Unexpected foreign geometry")
    require(set(objects[14424]["containedSettlementIds"])==set(DISTRICT_IDS)
            and not objects[14425]["containedSettlementIds"],"Unexpected foreign settlement coverage")
    require(reviewed[14424]["record"]["name"]==FOREIGN and reviewed[14425]["record"]["name"]==NEPAL,
            "Wrong foreign labels")
    for i in CHANGED:
        r=reviewed[i]["record"]; hits=reviewed[i]["containingAdministrativePolygons"]
        target_district=DISTRICT_IDS.get(i,r["district"])
        require(r["place_type"] in SETTLEMENT_TYPES and r["state"]=="Uttarakhand" and r["state_code"]=="IN-UK",
                f"Unexpected settlement identity {i}")
        require([h["name"] for h in hits if h["level"]=="4"]==["Uttarakhand"]
                and [h["name"] for h in hits if h["level"]=="5" and h["id"] not in REMOVE]==[target_district]
                and [h["name"] for h in hits if h["level"]=="6" and h["id"] not in REMOVE]==[r["sub_district"]],
                f"Indian administrative containment mismatch {i}")
        if i in DISTRICT_IDS:
            require(r["district"]==FOREIGN,f"Wrong original district: {i}")
    o=json.loads(osm_path.read_text(encoding="utf-8"))
    require(o["packId"]=="UK" and o["reviewOnly"] and not o["databaseModified"]
            and o["counts"]=={"review_exact_name":13},"OSM evidence mismatch")
    osm={x["record"]["id"]:x for x in o["records"]}
    require(set(osm)==set(NAMES) and len(o["records"])==13,"Wrong OSM target identities")
    for i,(kind,oid,new,how) in NAMES.items():
        r=dict(osm[i]["record"]); require(r.pop("packId")=="UK" and r==reviewed[i]["record"],f"OSM source row mismatch {i}")
        hits=[x for x in osm[i]["exactNameMatches"] if (x["type"],x["id"])==(kind,oid)]
        require(len(hits)==1,f"Missing OSM source object {i}")
        h=hits[0]; tags=h["tags"]
        require(tags["name"]==r["name"] and tags["place"]==r["place_type"]
                and h["distanceMetres"]==(11.8 if kind=="way" else 0.0),f"OSM identity mismatch {i}")
        require(tags.get("name:en")==new if how=="osm_name_en" else
                (not tags.get("name:en") and new=="Administrative area: "+r["sub_district"]),
                f"Unexpected name evidence {i}")
    return reviewed,p,osm


def verify(before,after,reviewed):
    integrity(after)
    orig=rows(before)
    require(len(orig)==14510 and all(orig[i]==a["record"] for i,a in reviewed.items()),"Baseline row identities mismatch")
    require({i for i,r in orig.items() if any(r[k]==FOREIGN for k in FIELD_NAMES)}
            ==set(DISTRICT_IDS)|{14424},"Unexpected foreign district scope")
    require({i for i,r in orig.items() if any(suspect(r[k]) for k in FIELD_NAMES)}==set(REMOVE)|set(DISTRICT_IDS)|{14249},
            "Unexpected suspect row inventory")
    expected={i:r.copy() for i,r in orig.items() if i not in REMOVE}
    for i,d in DISTRICT_IDS.items(): expected[i]["district"]=d
    for i,(_,_,n,_) in NAMES.items(): expected[i]["name"]=n
    require(rows(after)==expected,"Unexpected place changes")
    columns=[r[1] for r in before.execute("PRAGMA table_info(place)")]
    ix=columns.index("id"); full=[]
    for old in table(before,"place"):
        i=old[ix]
        if i in REMOVE: continue
        v=list(old)
        if i in DISTRICT_IDS: v[columns.index("district")]=DISTRICT_IDS[i]
        if i in NAMES: v[columns.index("name")]=NAMES[i][2]
        full.append(tuple(v))
    require(table(after,"place")==full,"Unexpected full logical place changes")
    old_geoms=table(before,"place_geometry")
    require(len(old_geoms)==211 and {(g[1],g[0]) for g in old_geoms if g[1] in REMOVE}==set(REMOVE.items()),
            "Reviewed geometry ownership mismatch")
    require(table(after,"place_geometry")==[g for g in old_geoms if g[0] not in REMOVE.values()],
            "Unapproved geometry change")
    old_rtree=table(before,"place_geometry_rtree")
    require(len(old_rtree)==211 and table(after,"place_geometry_rtree")==[g for g in old_rtree if g[0] not in REMOVE.values()],
            "Unapproved RTree change")
    meta=dict(before.execute("SELECT key,value FROM pack_meta"))
    require((meta["pack_id"],meta["pack_version"],meta["schema_version"])==("UK","3","3"),"Unexpected metadata")
    meta["pack_version"]="4"
    require(dict(after.execute("SELECT key,value FROM pack_meta"))==meta,"Unexpected metadata change")
    schema=before.execute(SCHEMA).fetchall()
    require(after.execute(SCHEMA).fetchall()==schema,"Schema changed")
    for kind,n,_,_ in schema:
        if kind=="table" and n not in {"place","place_geometry","place_geometry_rtree","pack_meta"}|SHADOWS:
            require(table(after,n)==table(before,n),f"Unexpected table change: {n}")
    require(not [(i,k) for i,r in expected.items() for k in FIELD_NAMES if suspect(r[k])],"Residual foreign label")
    require(not [i for i,r in expected.items() if (r["name"] or "").strip().casefold()=="hamlet"],"Residual generic name")
    return orig,expected


def winning_id(conn,y,x):
    bounds=(y,y,x,x)
    # Close the state cursor even when any() stops at the first matching ring.
    # SQLite cannot replace a registered SQL function while a statement is active.
    with closing(conn.execute("""SELECT g.geometry FROM place_geometry_rtree r
        JOIN place_geometry g ON g.id=r.id JOIN place p ON p.id=g.place_id
        WHERE r.min_lat<=? AND r.max_lat>=? AND r.min_lng<=? AND r.max_lng>=?
        AND p.place_type='administrative_boundary' AND p.admin_level='4' ORDER BY r.id""",bounds)) as state:
        if not any(contains(parse_ring(g[0]),y,x) for g in state): return None
    with closing(conn.execute(f"""SELECT p.id,g.geometry FROM place_geometry_rtree r
        JOIN place_geometry g ON g.id=r.id JOIN place p ON p.id=g.place_id
        WHERE r.min_lat<=? AND r.max_lat>=? AND r.min_lng<=? AND r.max_lng>=?
        AND p.place_type IN ('neighbourhood','suburb','locality','hamlet','village','town','city')
        ORDER BY {PRIORITY_SQL}, ((r.max_lat-r.min_lat)*(r.max_lng-r.min_lng)), p.id, g.id""",bounds)) as candidates:
        for i,g in candidates:
            if contains(parse_ring(g),y,x): return i
    conn.create_function("haversine",4,distance_meters)
    marks=",".join("?" for _ in SETTLEMENT_TYPES)
    with closing(conn.execute(f"""SELECT id FROM place WHERE latitude IS NOT NULL AND longitude IS NOT NULL
        AND place_type IN ({marks}) ORDER BY haversine(?, ?, latitude, longitude),id LIMIT 1""",(*SETTLEMENT_TYPES,y,x))) as nearest:
        r=nearest.fetchone()
    return r[0] if r else None


def expected_lookup(old,winner,expected):
    if winner is None: return old
    tail=[l for l in old.splitlines() if l.startswith(("resolution_method: ","distance_metres: "))]
    return "\n".join([f"{k}: {expected[winner][k]}" for k in DISPLAY]+tail)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","boundary-report","osm-report","output-dir"):
        parser.add_argument("--"+arg,type=Path,required=True)
    a=parser.parse_args()
    require(not a.output_dir.exists(),"Choose a fresh output directory")
    reviewed,prior,osm=plans(a.boundary_report,a.osm_report)
    manifest_path=a.release_dir/"manifest.json"
    require(sha256(manifest_path)==MANIFEST,"Source manifest mismatch")
    manifest=json.loads(manifest_path.read_text())
    entry=next(x for x in manifest["packs"] if x["id"]=="UK")
    arc=a.release_dir/"UK.db.gz"
    require(entry["version"]==3 and entry["sha256"]==SOURCE==sha256(arc)
            and entry["compressedBytes"]==arc.stat().st_size,"Source archive mismatch")
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".uk-stage-",dir=a.output_dir.parent) as tmp:
        root=Path(tmp); dest=root/"candidate"; dest.mkdir()
        original=root/"baseline.db"; db=dest/"UK.db"
        with gzip.open(arc,"rb") as f,original.open("wb") as g: shutil.copyfileobj(f,g)
        require(original.stat().st_size==entry["uncompressedBytes"],"Original database size mismatch")
        shutil.copyfile(original,db)
        with closing(read_db(original)) as before,closing(sqlite3.connect(db)) as after:
            integrity(before)
            original_rows=rows(before)
            require(all(original_rows[i]==x["record"] for i,x in reviewed.items()),"Evidence row identity mismatch")
            after.execute("PRAGMA foreign_keys=ON"); after.execute("PRAGMA secure_delete=ON")
            with after:
                for i,d in sorted(DISTRICT_IDS.items()):
                    require(after.execute("UPDATE place SET district=? WHERE id=? AND district=?",(d,i,FOREIGN)).rowcount==1,
                            f"District correction failed {i}")
                for i,(_,_,n,_) in sorted(NAMES.items()):
                    require(after.execute("UPDATE place SET name=? WHERE id=? AND name=?",(n,i,reviewed[i]["record"]["name"])).rowcount==1,
                            f"Name correction failed {i}")
                for i,gid in sorted(REMOVE.items()):
                    require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(gid,)).rowcount==1,"RTree removal failed")
                    require(after.execute("DELETE FROM place_geometry WHERE id=? AND place_id=?",(gid,i)).rowcount==1,"Geometry removal failed")
                    require(after.execute("DELETE FROM place WHERE id=? AND name=?",(i,reviewed[i]["record"]["name"])).rowcount==1,"Place removal failed")
                require(after.execute("UPDATE pack_meta SET value='4' WHERE key='pack_version' AND value='3'").rowcount==1,"Version update failed")
            after.execute("VACUUM")
            old,expected=verify(before,after,reviewed)
        raw=db.read_bytes()
        for s in (FOREIGN,NEPAL):
            for enc in ("utf-8","utf-16le","utf-16be"):
                require(s.encode(enc) not in raw,"Original foreign administrative label remains in database bytes")
        # Short character sequences can collide with unrelated binary SQLite data.
        # All text fields are independently verified above; secure_delete+VACUUM
        # also remove free pages, without demanding arbitrary byte substrings.
        print("[50%] 26 district fields, 13 display names, two suspect administrative objects; all other logical rows unchanged",flush=True)
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                        "--expected-pack-id","UK","--expected-state-code","IN-UK"],check=True)
        points=[(str(i),old[i]["latitude"],old[i]["longitude"]) for i in sorted(TARGETS|{766,1034})]
        points += [("Dehradun",30.3165,78.0322),("Nainital",29.3803,79.4636),
                   ("Haridwar",29.9457,78.1642),("Shimla outside",31.1048,77.1734),
                   ("Delhi outside",28.6139,77.2090)]
        results=[]
        with closing(read_db(original)) as before,closing(read_db(db)) as after:
            old,expected=verify(before,after,reviewed)
            for label,y,x in points:
                old_id=winning_id(before,y,x); new_id=winning_id(after,y,x)
                require(old_id==new_id,f"Lookup winner changed {label}")
                baseline=lookup(original,y,x).strip(); candidate=lookup(db,y,x).strip()
                require(baseline==expected_lookup(baseline,old_id,old) and
                        candidate==expected_lookup(baseline,new_id,expected),f"Lookup regression {label}: {candidate}")
                require((candidate=="resolution_method: outside_pack")==label.endswith("outside"),
                        f"State containment regression {label}")
                require(not suspect(candidate),"Residual foreign label in lookup")
                results.append({"label":label,"latitude":y,"longitude":x,"winnerId":new_id,"before":baseline,"after":candidate})
        print(f"[90%] All {len(results)} targeted/control coordinate regressions passed",flush=True)
        archive=dest/"UK.db.gz"
        gzip_deterministic(db,archive); require(gzip_matches(db,archive),"Gzip round-trip failed")
        entry.update(version=4,sha256=sha256(archive),compressedBytes=archive.stat().st_size,uncompressedBytes=db.stat().st_size)
        manifest["generatedAt"]=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        require([x for x in manifest["packs"] if x["id"]!="UK"]==
                [x for x in json.loads(manifest_path.read_text())["packs"] if x["id"]!="UK"],"Other pack manifests changed")
        (dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
        report={"packId":"UK","sourceVersion":3,"candidateVersion":4,"sourceSha256":SOURCE,
                "sourceManifestSha256":MANIFEST,"boundaryReportSha256":BOUNDARY,"osmReportSha256":OSM,"referenceSha256":SOI,
                "candidateSha256":entry["sha256"],"sourceRecords":14510,"records":len(expected),
                "changedRecords":len(CHANGED),"unchangedRecords":len(expected)-len(CHANGED),"removedRecords":len(REMOVE),
                "sourceGeometryRows":211,"geometryRows":209,"districtChanges":len(DISTRICT_IDS),"nameChanges":len(NAMES),
                "coordinateRegressions":len(results),"removedAdministrativeObjects":REMOVE,
                "districtCorrections":DISTRICT_IDS,"displayChanges":[{"original":old[i],"newName":n,"sourceObjectType":t,
                    "sourceObjectId":oid,"method":how} for i,(t,oid,n,how) in sorted(NAMES.items())],
                "preservedBoundaryDiscrepancyIds":[766,1034],"stateBoundaryUnchanged":True,
                "retainedCoordinatesAndGeometriesUnchanged":True,"schemaAndOtherRowsUnchanged":True,
                "remainingSuspectLabels":0,"remainingGenericLabels":0,"geographicValidatorPassed":True,
                "gzipRoundTripPassed":True,"releasePublished":False,"reviewOnly":True,"releaseReady":False}
        (dest/"name-correction-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (dest/"coordinate-regressions.json").write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        dest.rename(a.output_dir)
        print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)


if __name__=="__main__":
    main()
