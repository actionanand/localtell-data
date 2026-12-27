#!/usr/bin/env python3
"""Stage SK v4 with two reviewed generic locality labels replaced by district fallbacks."""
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
from state_tools import sha256, gzip_deterministic, gzip_matches
from check_india_name_lookup import lookup
from test_locality_lookup import contains, parse_ring
from stage_sikkim_final_names import (
    SOURCE, MANIFEST, SOI, FIELD_NAMES, FOREIGN, check_candidate, row_dicts,
    verify_report, suspect
)

FIRST = "98bdba61b078ae212f3cd57a2a5292e2cfb3dcbf04861f020fa5c9ecccc2b500"
FALLBACK = "Administrative area: Gyalshing district"
TARGETS = {
    17: ("CAMP", 27.42462, 88.09525, 342098449),
    18: ("CAMP 2", 27.37656, 88.10211, 342098454),
}
REPLACEMENTS = {i:FALLBACK for i in TARGETS}


def verify_osm(data):
    """Refuse any alternate source spelling that needs further review."""
    nodes = {x["id"]:x for x in data["elements"] if x.get("type")=="node"}
    require(len(data["elements"])==2 and set(nodes)=={r[3] for r in TARGETS.values()},"Expected two exact source nodes")
    for ident,(name,lat,lon,node) in TARGETS.items():
        x=nodes[node]; tags=x.get("tags",{})
        require((x["lat"],x["lon"],tags.get("name"),tags.get("place"))==(lat,lon,name,"locality"),f"OSM node identity changed: {ident}")
        generic={"camp","camp 2","camp2"}
        for key,value in tags.items():
            if key=="name" or key.startswith("name:") or key.split(":")[0] in {
                "alt_name","loc_name","official_name","short_name","int_name","old_name","nat_name","reg_name"
            }:
                require(value.strip().casefold() in generic,f"Alternate source label requires review for {ident}: {key}={value}")
    return nodes


def verify_targets(conn):
    rows=row_dicts(conn)
    evidence=[]
    for ident,(name,lat,lon,node) in TARGETS.items():
        r=rows[ident]
        require(r=={"id":ident,"name":name,"place_type":"locality","admin_level":None,
                   "sub_district":"Gyalshing","district":"Gyalshing","state":"Sikkim",
                   "state_code":"IN-SK","latitude":lat,"longitude":lon},
                f"Reviewed source row mismatch {ident}")
        require(conn.execute("SELECT count(*) FROM place_geometry WHERE place_id=?",(ident,)).fetchone()[0]==0,"Unexpected locality geometry")
        hits={i:(n,l) for i,n,l,g in conn.execute("""
            SELECT p.id,p.name,p.admin_level,g.geometry FROM place p JOIN place_geometry g ON g.place_id=p.id
            WHERE p.place_type='administrative_boundary'
        """) if contains(parse_ring(g),lat,lon)}
        require({i:v for i,v in hits.items() if v[1]=="4"}=={122:("Sikkim","4")},"State containment failed")
        require({i:v for i,v in hits.items() if v[1]=="5"}=={121:("Gyalshing","5")},"District containment failed")
        evidence.append({"record":r,"osmNode":node,"displayFallback":FALLBACK,
                         "containingAdministrativePolygons":[{"id":i,"name":v[0],"level":v[1]} for i,v in sorted(hits.items())]})
    return evidence


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","candidate-dir","boundary-report","osm-nodes","output-dir"):
        p.add_argument("--"+arg,required=True,type=Path)
    a=p.parse_args()
    out=a.output_dir.resolve()
    require(not out.exists(),"Choose a fresh output directory")
    base=a.release_dir; first=a.candidate_dir
    require(sha256(base/"manifest.json")==MANIFEST and sha256(base/"SK.db.gz")==SOURCE,"Pinned baseline mismatch")
    source_manifest=json.loads((base/"manifest.json").read_text())
    first_manifest=json.loads((first/"manifest.json").read_text())
    source_entry=next(x for x in source_manifest["packs"] if x["id"]=="SK")
    entry=next(x for x in first_manifest["packs"] if x["id"]=="SK")
    require(source_entry["version"]==3 and source_entry["sha256"]==SOURCE,"Wrong original version")
    require(entry["version"]==4 and entry["sha256"]==sha256(first/"SK.db.gz")==FIRST and gzip_matches(first/"SK.db",first/"SK.db.gz"),"Pinned first candidate mismatch")
    require([x for x in first_manifest["packs"] if x["id"]!="SK"]==[x for x in source_manifest["packs"] if x["id"]!="SK"],"Other pack entries changed")
    prior=json.loads((first/"name-correction-report.json").read_text())
    require(prior["candidateSha256"]==FIRST and prior["records"]==134 and prior["changedRecords"]==15 and prior["removedRecords"]==1 and prior["coordinateRegressions"]==139 and prior["remainingSuspectLabels"]==0,"Unexpected first candidate report")
    review=json.loads(a.boundary_report.read_text(encoding="utf-8"))
    affected=verify_report(review)
    osm=json.loads(a.osm_nodes.read_text(encoding="utf-8"))
    nodes=verify_osm(osm)
    print("[15%] Pinned source, staged candidate and exact OSM node identities verified",flush=True)
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".sk-camp-final-",dir=out.parent) as tmp:
        root=Path(tmp); dest=root/"candidate"; dest.mkdir()
        original=root/"original.db"; candidate=dest/"SK.db"
        with gzip.open(base/"SK.db.gz","rb") as f,original.open("wb") as g:
            shutil.copyfileobj(f,g)
        shutil.copyfile(first/"SK.db",candidate)
        with closing(read_db(original)) as baseline, closing(read_db(first/"SK.db")) as before, closing(sqlite3.connect(candidate)) as after:
            integrity(baseline); integrity(before)
            check_candidate(baseline,before,affected)
            evidence=verify_targets(before)
            after.execute("PRAGMA foreign_keys=ON")
            after.execute("PRAGMA secure_delete=ON")
            with after:
                for ident,(name,_,_,_) in TARGETS.items():
                    require(after.execute("UPDATE place SET name=? WHERE id=? AND name=?",(FALLBACK,ident,name)).rowcount==1,"Name update failed")
            integrity(after)
            verify_unchanged(before,after,REPLACEMENTS,4)
            original_rows=row_dicts(baseline)
            retained=row_dicts(after)
            inventory={k:sorted({r[k] for r in retained.values() if r[k] is not None}) for k in FIELD_NAMES}
            require(not set(inventory["name"])&{"CAMP","CAMP 2"},"Generic labels remain")
            require(not any(suspect(r[k]) for r in retained.values() for k in FIELD_NAMES),"Suspect label remains")
        print("[50%] Two district-level fallbacks applied; all other logical data unchanged",flush=True)
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(candidate),"--expected-pack-id","SK","--expected-state-code","IN-SK"],check=True)
        tests=[(str(i),r["latitude"],r["longitude"]) for i,r in original_rows.items()]
        tests += [(x["name"],x["latitude"],x["longitude"]) for x in review["controls"]]
        require(len(tests)==139,"Unexpected coordinate regression count")
        results=[]
        for label,lat,lon in tests:
            old=lookup(original,lat,lon).strip()
            interim=lookup(first/"SK.db",lat,lon).strip()
            new=lookup(candidate,lat,lon).strip()
            intermediate_expected=old.replace("district: "+FOREIGN,"district: Mangan")
            require(interim==intermediate_expected,"First candidate regression mismatch: "+label)
            lines=interim.splitlines()
            expected=interim
            if lines[0] in {"name: CAMP","name: CAMP 2"}:
                expected="name: "+FALLBACK+interim[len(lines[0]):]
            require(new==expected and not suspect(new),"Unexpected final lookup: "+label)
            if label in {"17","18"}:
                require(new.startswith("name: "+FALLBACK+"\n") and "\ndistrict: Gyalshing\n" in new and new.endswith("distance_metres: 0"),"Fallback lookup did not win")
                print(f"PASS {label}\n{new}",flush=True)
            results.append({"label":label,"latitude":lat,"longitude":lon,"before":old,"after":new})
        print("[90%] All 139 coordinate lookups passed",flush=True)
        archive=dest/"SK.db.gz"
        gzip_deterministic(candidate,archive)
        require(gzip_matches(candidate,archive),"Gzip round trip failed")
        entry.update(sha256=sha256(archive),compressedBytes=archive.stat().st_size,uncompressedBytes=candidate.stat().st_size)
        first_manifest["generatedAt"]=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        (dest/"manifest.json").write_text(json.dumps(first_manifest,indent=2)+"\n")
        report={**prior,"firstCandidateSha256":FIRST,"candidateSha256":entry["sha256"],
                "changedRecords":17,"unchangedRecords":117,"districtChanges":15,"genericNameChanges":2,
                "administrativeFallbackIds":sorted(TARGETS),"remainingGenericLabels":0,"retainedNameInventory":inventory,
                "fallbackEvidence":evidence,"osmSourceSha256":sha256(a.osm_nodes),
                "osmBaseTimestamp":osm.get("osm3s",{}).get("timestamp_osm_base"),
                "sourceNodes":[nodes[i] for i in sorted(nodes)],"coordinateRegressions":139}
        (dest/"name-correction-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (dest/"coordinate-regressions.json").write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        dest.rename(out)
    print(json.dumps({k:v for k,v in report.items() if k!="retainedNameInventory"},ensure_ascii=False,indent=2),flush=True)


if __name__=="__main__":
    main()
