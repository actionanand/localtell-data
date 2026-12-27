#!/usr/bin/env python3
"""Stage reviewed JK v4 district labels and generic-name fallbacks; never publish."""
import argparse
from collections import Counter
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

from apply_india_name_corrections import require, read_db, integrity
from check_india_name_lookup import lookup
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import SETTLEMENT_TYPES
from stage_uttarakhand_final_names import table, rows, winning_id, expected_lookup, SCHEMA, SHADOWS

MANIFEST="b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346"
SOURCE="f1c1e26f61cf381cc57aef60449e466884db8d2fb49f37a072f419d55006f296"
BOUNDARY="2292ea8f31c0dc479ee76ea5880977844b6f67f48e744829597297b25b583728"
OSM="b6ec5ec47695833297e39158cfc620075906f8b023944beaa3ca4af9ff598ee8"
SOI="4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
PRIORITY="ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46"
FOREIGN="مظفرآباد ڈویژن"
FOREIGN_ID,FOREIGN_GEOMETRY=4825,312
DISTRICT_PARENT={"Handwara tehsil":"Kupwara","Kupwara":"Kupwara","Karnah":"Kupwara","Gurez":"Bandipore"}
# Exact stored labels confirmed by the district administrations; preserve spelling.
FALLBACK_GROUPS={
    ("Udhampur district","Ramnagar"):31,
    ("Shopian","Shopian"):3,
    ("Budgam","Khag tehsil"):1,
    ("Doda","Doda"):1,
    ("Kathua district","Bani"):1,
    ("Anantnag","Kokernag Tehsil"):1,
    ("Srinagar",None):1,
}
FIELD_NAMES=("name","district","sub_district","state")


def plans(boundary_path,osm_path):
    require(sha256(boundary_path)==BOUNDARY and sha256(osm_path)==OSM,"Wrong verified evidence")
    b=json.loads(boundary_path.read_text(encoding="utf-8"))
    require(b["reviewOnly"] and not b["databaseModified"] and b["sourceManifestSha256"]==MANIFEST
            and b["priorityEvidenceSha256"]==PRIORITY and b["referenceSha256"]==SOI,"Boundary provenance mismatch")
    p=next(x for x in b["packs"] if x["packId"]=="JK")
    require((p["sourceVersion"],p["sourceSha256"],p["records"],p["geometryRows"],p["foreignAssignmentCount"])
            ==(3,SOURCE,4826,313,129),"Wrong boundary review")
    require(not p["referenceDisagreements"] and not p["outsideSOIRepresentativeRecords"]
            and p["representativeCounts"]=={"representativePoints":4826,"insideSOI":4826,"insideStoredState":4826},
            "Unresolved representative boundary discrepancy")
    reviewed={x["record"]["id"]:x for x in p["reviewedRecords"]}
    require(len(reviewed)==len(p["reviewedRecords"])==168 and
            all(x["insideSOI"] and x["insideStoredState"] for x in reviewed.values()),"Unexpected reviewed rows")
    contaminated=set(p["contaminatedIds"])
    require(len(contaminated)==129 and FOREIGN_ID in contaminated and contaminated<=set(reviewed),"Wrong contaminated IDs")
    objects=p["suspectAdministrativeObjects"]
    require(len(objects)==1 and objects[0]["record"]==reviewed[FOREIGN_ID]["record"]
            and objects[0]["record"]["name"]==FOREIGN and objects[0]["geometryIds"]==[FOREIGN_GEOMETRY]
            and objects[0]["invalidGeometryIds"]==[FOREIGN_GEOMETRY],"Wrong foreign object")
    districts={}
    for i,x in reviewed.items():
        r=x["record"]; hits=x["containingAdministrativePolygons"]
        require(r["state"]=="Jammu and Kashmir" and r["state_code"]=="IN-JK"
                and [h["name"] for h in hits if h["level"]=="4"]==["Jammu and Kashmir"],f"Wrong state evidence: {i}")
        if i not in contaminated or i==FOREIGN_ID: continue
        require(r["district"]==FOREIGN and FOREIGN_ID in {h["id"] for h in hits},"Foreign label evidence differs")
        district=DISTRICT_PARENT.get(r["sub_district"])
        require(district and [h["name"] for h in hits if h["level"]=="5" and h["id"]!=FOREIGN_ID]==[district]
                and [h["name"] for h in hits if h["level"]=="6"]==[r["sub_district"]],f"Indian hierarchy mismatch: {i}")
        districts[i]=district
    require(Counter(districts.values())=={"Kupwara":127,"Bandipore":1}
            and set(districts)==contaminated-{FOREIGN_ID},"District mapping mismatch")
    require({i for i in districts if reviewed[i]["record"]["place_type"]=="administrative_boundary"}
            =={4712,4738,4810,4811,4812},"Unexpected administrative correction IDs")
    require(set(objects[0]["containedSettlementIds"])==
            {i for i in districts if reviewed[i]["record"]["place_type"] in SETTLEMENT_TYPES},
            "Foreign settlement coverage mismatch")
    o=json.loads(osm_path.read_text(encoding="utf-8"))
    require(o["packId"]=="JK" and o["reviewOnly"] and not o["databaseModified"]
            and o["counts"]=={"review_exact_name":39},"Wrong OSM evidence")
    names={}; nodes={}; groups=Counter()
    for x in o["records"]:
        r=dict(x["record"]); i=r["id"]
        require(r.pop("packId")=="JK" and i in reviewed and reviewed[i]["record"]==r
                and i not in contaminated and i not in names,"OSM source row mismatch")
        require(r["name"]=="Hamlet" and r["place_type"]=="hamlet","Unexpected generic record")
        exact=[m for m in x["exactNameMatches"] if m["type"]=="node" and m["distanceMetres"]==0.0
               and m["latitude"]==r["latitude"] and m["longitude"]==r["longitude"]]
        require(len(exact)==1 and exact[0]["tags"]=={"name":"Hamlet","place":"hamlet"},
                f"No unique exact generic source node: {i}")
        hits=reviewed[i]["containingAdministrativePolygons"]
        require([h["name"] for h in hits if h["level"]=="5"]==[r["district"]]
                and [h["name"] for h in hits if h["level"]=="6"]==([r["sub_district"]] if r["sub_district"] else []),
                f"Fallback containment mismatch: {i}")
        names[i]="Administrative area: "+(r["sub_district"] or r["district"]+" district")
        nodes[i]=exact[0]["id"]
        groups[(r["district"],r["sub_district"])]+=1
    require(groups==FALLBACK_GROUPS and len(names)==len(set(nodes.values()))==39
            and len(o["records"])==39 and set(reviewed)==contaminated|set(names),"Fallback inventory mismatch")
    return reviewed,districts,names,nodes


def verify(before,after,reviewed,districts,names):
    integrity(after)
    orig=rows(before)
    require(len(orig)==4826 and all(orig[i]==x["record"] for i,x in reviewed.items()),"Baseline row identity mismatch")
    require({i for i,r in orig.items() if any(FOREIGN in (r[k] or "") for k in FIELD_NAMES)}
            ==set(districts)|{FOREIGN_ID},"Unexpected foreign label scope")
    require({i for i,r in orig.items() if (r["name"] or "").strip().casefold()=="hamlet"}==set(names),
            "Unexpected generic name inventory")
    expected={i:r.copy() for i,r in orig.items() if i!=FOREIGN_ID}
    for i,d in districts.items(): expected[i]["district"]=d
    for i,n in names.items(): expected[i]["name"]=n
    require(rows(after)==expected,"Unexpected logical place changes")
    columns=[r[1] for r in before.execute("PRAGMA table_info(place)")]
    ix=columns.index("id"); full=[]
    for old in table(before,"place"):
        i=old[ix]
        if i==FOREIGN_ID: continue
        v=list(old)
        if i in districts: v[columns.index("district")]=districts[i]
        if i in names: v[columns.index("name")]=names[i]
        full.append(tuple(v))
    require(table(after,"place")==full,"Unexpected complete place changes")
    geoms=table(before,"place_geometry")
    require(len(geoms)==313 and [(g[0],g[1]) for g in geoms if g[1]==FOREIGN_ID]==[(FOREIGN_GEOMETRY,FOREIGN_ID)],
            "Unexpected foreign geometry ownership")
    require(table(after,"place_geometry")==[g for g in geoms if g[0]!=FOREIGN_GEOMETRY],"Unapproved geometry change")
    rtree=table(before,"place_geometry_rtree")
    require(len(rtree)==313 and table(after,"place_geometry_rtree")==[r for r in rtree if r[0]!=FOREIGN_GEOMETRY],
            "Unapproved RTree change")
    meta=dict(before.execute("SELECT key,value FROM pack_meta"))
    require((meta["pack_id"],meta["pack_version"],meta["schema_version"])==("JK","3","3"),"Wrong source metadata")
    meta["pack_version"]="4"
    require(dict(after.execute("SELECT key,value FROM pack_meta"))==meta,"Unexpected metadata change")
    schema=before.execute(SCHEMA).fetchall()
    require(after.execute(SCHEMA).fetchall()==schema,"Schema changed")
    for kind,n,_,_ in schema:
        if kind=="table" and n not in {"place","place_geometry","place_geometry_rtree","pack_meta"}|SHADOWS:
            require(table(after,n)==table(before,n),f"Unexpected table change {n}")
    require(not any(FOREIGN in (r[k] or "") for r in expected.values() for k in FIELD_NAMES),
            "Residual reviewed foreign administrative label")
    require(not any((r["name"] or "").strip().casefold()=="hamlet" for r in expected.values()),"Residual generic names")
    return orig,expected


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","boundary-report","osm-report","output-dir"):
        parser.add_argument("--"+arg,type=Path,required=True)
    a=parser.parse_args()
    require(not a.output_dir.exists(),"Choose a fresh output directory")
    reviewed,districts,names,nodes=plans(a.boundary_report,a.osm_report)
    manifest_path=a.release_dir/"manifest.json"
    require(sha256(manifest_path)==MANIFEST,"Source manifest mismatch")
    manifest=json.loads(manifest_path.read_text())
    entry=next(x for x in manifest["packs"] if x["id"]=="JK")
    arc=a.release_dir/"JK.db.gz"
    require(entry["version"]==3 and entry["sha256"]==SOURCE==sha256(arc)
            and entry["compressedBytes"]==arc.stat().st_size,"Source archive mismatch")
    a.output_dir.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".jk-stage-",dir=a.output_dir.parent) as tmp:
        root=Path(tmp); dest=root/"candidate"; dest.mkdir()
        original=root/"baseline.db"; db=dest/"JK.db"
        with gzip.open(arc,"rb") as f,original.open("wb") as g: shutil.copyfileobj(f,g)
        require(original.stat().st_size==entry["uncompressedBytes"],"Baseline database size differs")
        shutil.copyfile(original,db)
        with closing(read_db(original)) as before,closing(sqlite3.connect(db)) as after:
            integrity(before)
            original_rows=rows(before)
            require(all(original_rows.get(i)==x["record"] for i,x in reviewed.items()),"Source row identity mismatch")
            after.execute("PRAGMA foreign_keys=ON"); after.execute("PRAGMA secure_delete=ON")
            with after:
                for i,d in sorted(districts.items()):
                    require(after.execute("UPDATE place SET district=? WHERE id=? AND district=?",(d,i,FOREIGN)).rowcount==1,
                            f"District correction failed {i}")
                for i,n in sorted(names.items()):
                    require(after.execute("UPDATE place SET name=? WHERE id=? AND name='Hamlet'",(n,i)).rowcount==1,
                            f"Generic name correction failed {i}")
                require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?",(FOREIGN_GEOMETRY,)).rowcount==1,"RTree removal failed")
                require(after.execute("DELETE FROM place_geometry WHERE id=? AND place_id=?",(FOREIGN_GEOMETRY,FOREIGN_ID)).rowcount==1,"Geometry removal failed")
                require(after.execute("DELETE FROM place WHERE id=? AND name=?",(FOREIGN_ID,FOREIGN)).rowcount==1,"Foreign object removal failed")
                require(after.execute("UPDATE pack_meta SET value='4' WHERE key='pack_version' AND value='3'").rowcount==1,"Version update failed")
            after.execute("VACUUM")
            old,expected=verify(before,after,reviewed,districts,names)
        raw=db.read_bytes()
        for enc in ("utf-8","utf-16le","utf-16be"):
            require(FOREIGN.encode(enc) not in raw,"Original foreign administrative label remains in DB bytes")
        print("[50%] 128 district fields, 39 fallback names, one foreign administrative object; all other logical rows unchanged",flush=True)
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                        "--expected-pack-id","JK","--expected-state-code","IN-JK"],check=True)
        points=[(str(i),old[i]["latitude"],old[i]["longitude"]) for i in sorted(reviewed)]
        points += [("Srinagar",34.0837,74.7973),("Jammu",32.7266,74.8570),("Kupwara",34.5262,74.2546),
                   ("Amritsar outside",31.634,74.8723),("Leh outside",34.1526,77.5771)]
        results=[]
        with closing(read_db(original)) as before,closing(read_db(db)) as after:
            old,expected=verify(before,after,reviewed,districts,names)
            for label,y,x in points:
                old_id=winning_id(before,y,x); new_id=winning_id(after,y,x)
                require(old_id==new_id,f"Lookup winner changed {label}")
                baseline=lookup(original,y,x).strip(); candidate=lookup(db,y,x).strip()
                require(baseline==expected_lookup(baseline,old_id,old) and
                        candidate==expected_lookup(baseline,new_id,expected),f"Lookup regression {label}: {candidate}")
                require((candidate=="resolution_method: outside_pack")==label.endswith("outside"),f"State gate regression {label}")
                require(FOREIGN not in candidate and not candidate.startswith("name: Hamlet\n"),"Residual reviewed lookup label")
                results.append({"label":label,"latitude":y,"longitude":x,"winnerId":new_id,"before":baseline,"after":candidate})
                if len(results)%40==0: print(f"  {len(results)}/{len(points)} coordinate checks",flush=True)
        print(f"[90%] All {len(results)} targeted/control coordinate regressions passed",flush=True)
        archive=dest/"JK.db.gz"
        gzip_deterministic(db,archive); require(gzip_matches(db,archive),"Gzip round-trip failed")
        entry.update(version=4,sha256=sha256(archive),compressedBytes=archive.stat().st_size,uncompressedBytes=db.stat().st_size)
        manifest["generatedAt"]=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        require([x for x in manifest["packs"] if x["id"]!="JK"]==
                [x for x in json.loads(manifest_path.read_text())["packs"] if x["id"]!="JK"],"Other pack manifests changed")
        (dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
        report={"packId":"JK","sourceVersion":3,"candidateVersion":4,"sourceSha256":SOURCE,"sourceManifestSha256":MANIFEST,
                "boundaryReportSha256":BOUNDARY,"osmReportSha256":OSM,"referenceSha256":SOI,
                "candidateSha256":entry["sha256"],"sourceRecords":4826,"records":len(expected),
                "changedRecords":len(districts)+len(names),"unchangedRecords":len(expected)-len(districts)-len(names),"removedRecords":1,
                "sourceGeometryRows":313,"geometryRows":312,"districtChanges":len(districts),"nameChanges":len(names),
                "coordinateRegressions":len(results),"removedAdministrativeObjects":{FOREIGN_ID:FOREIGN_GEOMETRY},
                "districtCorrections":districts,"displayChanges":[{"original":old[i],"newName":n,"sourceObjectType":"node",
                    "sourceObjectId":nodes[i],"method":"administrative_fallback"} for i,n in sorted(names.items())],
                "stateBoundaryUnchanged":True,"retainedCoordinatesAndGeometriesUnchanged":True,
                "schemaAndOtherRowsUnchanged":True,"remainingSuspectLabels":0,"remainingGenericLabels":0,
                "geographicValidatorPassed":True,"gzipRoundTripPassed":True,"releasePublished":False,
                "reviewOnly":True,"releaseReady":False}
        (dest/"name-correction-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (dest/"coordinate-regressions.json").write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        dest.rename(a.output_dir)
        print(json.dumps({k:v for k,v in report.items() if k not in {"districtCorrections","displayChanges"}},indent=2),flush=True)


if __name__=="__main__":
    main()
