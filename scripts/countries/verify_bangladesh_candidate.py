#!/usr/bin/env python3
"""Independent read-only schema-v3 lookup and geometry verification for the BD review candidate."""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

from audit_bangladesh_boundaries import ROOT, read_india, polygons, INDIA_BORDER_PACKS
from country_tools import sha256
from smoke_country import lookup
from stage_bangladesh_candidate import SOURCE_SHA, INDIA_MANIFEST_SHA, IDENTITIES_SHA, DECISIONS_SHA, EXPECTED, POLICY, canonical_sha

COORDINATES_SHA = "7d7fae253f68a4093fb2b49ca0c2d52467c59756433ea22917ad174a07862d16"


def check_candidate(directory, india_manifest, india_assets, tests_path, identities_path, decisions_path):
    from shapely.ops import unary_union
    if sha256(india_manifest)!=INDIA_MANIFEST_SHA:
        raise ValueError("India manifest changed; do not reuse this reviewed candidate")
    india,refs=read_india(india_manifest,india_assets)
    india_union=unary_union(list(india.values()))
    report=json.loads((directory/"review-report.json").read_text(encoding="utf-8"))
    ids=json.loads(identities_path.read_text(encoding="utf-8"))
    decisions=json.loads(decisions_path.read_text(encoding="utf-8"))
    if (report["sourceSha256"]!=SOURCE_SHA or report["indiaManifestSha256"]!=INDIA_MANIFEST_SHA
            or report["boundaryPolicy"]!=POLICY or report["indiaReferences"]!=refs
            or canonical_sha(ids)!=IDENTITIES_SHA or canonical_sha(decisions)!=DECISIONS_SHA
            or report["boundaryIdentitiesSha256"]!=IDENTITIES_SHA or report["nameDecisionsSha256"]!=DECISIONS_SHA):
        raise ValueError("review input digest mismatch")
    if {p.stem for p in directory.glob("*.db")}!=set(EXPECTED):
        raise ValueError("expected exactly eight review DBs")
    extents={}
    names_by_pack={k:[r for r in decisions["decisions"] if r["packId"]==k] for k in EXPECTED}
    for code in EXPECTED:
        path=directory/f"{code}.db"
        if sha256(path)!=report["databases"][code]["sha256"]:
            raise ValueError(f"candidate bytes differ from review report: {code}")
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)] or db.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError(f"candidate integrity failure: {code}")
            meta=dict(db.execute("SELECT key,value FROM pack_meta"))
            expected={"schema_version":"3","pack_id":code,"country_code":"BD","source_sha256":SOURCE_SHA,
                      "review_only":"true","review_boundary_policy":POLICY,
                      "review_name_decisions_sha256":DECISIONS_SHA,"review_boundary_identities_sha256":IDENTITIES_SHA}
            if any(meta.get(k)!=v for k,v in expected.items()):
                raise ValueError(f"candidate metadata mismatch: {code}")
            if db.execute("SELECT count(*) FROM place WHERE place_type<>'administrative_boundary'").fetchone()[0]!=EXPECTED[code]:
                raise ValueError(f"candidate settlement count mismatch: {code}")
            admin_shapes={}
            for place_id,name,level in db.execute("SELECT id,name,admin_level FROM place WHERE place_type='administrative_boundary'"):
                rows=db.execute("SELECT geometry FROM place_geometry WHERE place_id=? ORDER BY id",(place_id,)).fetchall()
                rings=[[tuple(map(float,v.split(","))) for v in row[0].split(";")] for row in rows]
                shape=polygons(rings,f"{code}/{name}")
                if shape.intersection(india_union).area>0:
                    raise ValueError(f"stored geometry overlaps installed India: {code}/{name}")
                admin_shapes[(level,name)]=shape
            extent=admin_shapes.pop(("4",ids["divisions"][code]["name"]))
            expected_districts={("5",v["name"]) for v in ids["districts"].values() if v["division"]==code}
            if set(admin_shapes)!=expected_districts or not unary_union(list(admin_shapes.values())).equals(extent):
                raise ValueError(f"stored district coverage mismatch: {code}")
            for i,(a,poly) in enumerate(admin_shapes.items()):
                if any(poly.intersection(q).area>0 for b,q in list(admin_shapes.items())[i+1:]):
                    raise ValueError(f"stored district overlap: {a}")
            extents[code]=extent
            for place_id,name in db.execute("SELECT DISTINCT p.id,p.name FROM place p JOIN place_geometry g ON g.place_id=p.id WHERE p.place_type<>'administrative_boundary'"):
                rings=[[tuple(map(float,v.split(","))) for v in row[0].split(";")] for row in
                       db.execute("SELECT geometry FROM place_geometry WHERE place_id=? ORDER BY id",(place_id,))]
                shape=polygons(rings,f"{code}/{name}")
                if shape.difference(extent).area>0 or shape.intersection(india_union).area>0:
                    raise ValueError(f"stored settlement area crosses protected footprint: {code}/{name}")
            for entry in names_by_pack[code]:
                lat,lon=entry["point"]
                found=db.execute("""SELECT count(*) FROM place WHERE name=? AND place_type=? AND state_code=?
                AND district=? AND abs(latitude-?)<=1e-7 AND abs(longitude-?)<=1e-7""",
                    (entry["displayName"],entry["placeType"],code,ids["districts"][entry["districtCode"]]["name"],lat,lon)).fetchone()[0]
                if found!=1:
                    raise ValueError(f"stored reviewed name missing/duplicate: {entry['identity']}")
        print(f"PASS {code}: stored polygons, exact districts and reviewed names",flush=True)
    for a,p in extents.items():
        for b,q in extents.items():
            if a<b and p.intersection(q).area>0:
                raise ValueError(f"stored division overlap: {a}/{b}")

    suite=json.loads(tests_path.read_text(encoding="utf-8"))
    if suite["sourceSha256"]!=SOURCE_SHA or canonical_sha(suite)!=COORDINATES_SHA:
        raise ValueError("coordinate fixture source mismatch")
    tests=suite["tests"]
    if len(tests)!=26 or sum(t["kind"]=="india-overlap-witness" for t in tests)!=11:
        raise ValueError("unexpected reference coordinate counts")
    if {t["expectedPackId"] for t in tests if t["expectedPackId"]}!=set(EXPECTED):
        raise ValueError("coordinate suite must cover every Bangladesh division")
    with tempfile.TemporaryDirectory() as temp:
        raw=Path(temp)
        for code in INDIA_BORDER_PACKS:
            with gzip.open(india_assets/f"{code}.db.gz","rb") as src,(raw/f"{code}.db").open("wb") as dest:
                shutil.copyfileobj(src,dest)
        for test in tests:
            # Existing repository's Android-equivalent RTree and raycast
            # command, not only Shapely membership.
            resolved={}
            for code in EXPECTED:
                result=lookup(directory/f"{code}.db",test)
                method=result.get("resolution_method")
                if method in {"polygon","nearest_place_fallback"}:
                    resolved[code]=result
                elif method!="outside_pack":
                    raise ValueError(f"incomplete candidate lookup: {test['label']}/{code}")
            expected=test["expectedPackId"]
            if set(resolved)!=({expected} if expected else set()):
                raise ValueError(f"candidate coordinate mismatch: {test['label']}/{list(resolved)}")
            if expected:
                r=resolved[expected]
                if r["state_code"]!=expected or r["district"]!=test.get("expectedDistrict") or not r.get("name") or r["name"]=="None":
                    raise ValueError(f"candidate lookup hierarchy mismatch: {test['label']}/{r}")
            if test.get("expectedIndiaPackId"):
                code=test["expectedIndiaPackId"]
                india_result=lookup(raw/f"{code}.db",test)
                if india_result.get("resolution_method") not in {"polygon","nearest_place_fallback"}:
                    raise ValueError(f"original India lookup does not resolve: {test['label']}")
            print(f"PASS {test['label']}: {expected or 'outside Bangladesh'}",flush=True)
    print(f"PASS: eight schema-v3 DBs, 308 reviewed names and {len(tests)} reference lookup coordinates; no publication",flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--india-manifest",type=Path,required=True)
    p.add_argument("--india-assets",type=Path,required=True)
    p.add_argument("--tests",type=Path,default=ROOT/"documentation/reviews/bangladesh-candidate-coordinate-tests.json")
    p.add_argument("--identities",type=Path,default=ROOT/"documentation/reviews/bangladesh-boundary-identities.json")
    p.add_argument("--decisions",type=Path,default=ROOT/"documentation/reviews/bangladesh-name-decisions.json")
    args=p.parse_args()
    check_candidate(args.candidate,args.india_manifest,args.india_assets,args.tests,args.identities,args.decisions)

if __name__=="__main__":
    main()
