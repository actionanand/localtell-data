#!/usr/bin/env python3
"""Build a non-release AR enrichment experiment from pinned public datasets.

PMGSY habitation coordinates + LGD village names, screened against existing
pack points/polygons and Overture. No existing place, geometry or index is
changed. Experimental additions are not individually field-verified.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from difflib import SequenceMatcher
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys

from scipy.spatial import cKDTree
import pyarrow.parquet as pq

from apply_arunachal_review import boundaries, rows
from apply_india_name_corrections import require, read_db, integrity
from audit_india_names import classify, sha256, COLUMNS
from review_arunachal_pmgsy import read_habitations, SOURCE, BLOB
from test_locality_lookup import contains, parse_ring, distance_meters, SETTLEMENT_TYPES, PRIORITY_SQL

V4_SHA = "6bea0648fa7666dc4fbeb0af8a1d6daaa11b6562b01d3d85638419d025861cac"
V4_LOGICAL_SHA = "b54f22654c02ecbcc9ce382ab5edb4841861ad4df876de74687e02142bdc7d92"
LGD_SHA = "ca1bdce689c60c251a34f59e7a52c53098552d16ce57239a47e8a63a05dd018c"
OVERTURE_SHA = "49e195d859648056025654fab336ff98c5fc6c36d186b9db9c320d033d6bee3a"
RADIUS = 150
EARTH = 6371000
SOURCE_LGD = "https://ramseraph.github.io/opendata/lgd/"
SOURCE_OVERTURE = "https://docs.overturemaps.org/schema/reference/divisions/division/"

def norm(value):
    return "".join(c for c in value.casefold() if c.isalnum())

def admin(value):
    return norm(re.sub(r"\b(district|circle|hq|adc|eac|sdo|subdivision|sub-district)\b", "", value, flags=re.I))

def latin(value):
    return isinstance(value,str) and value.isascii() and bool(value.strip()) and any(c.isalpha() for c in value) and not classify(value)

def xyz(lat, lon):
    a,b=math.radians(lat),math.radians(lon)
    return math.cos(a)*math.cos(b),math.cos(a)*math.sin(b),math.sin(a)

def chord(metres):
    return 2*math.sin(metres/(2*EARTH))

def near(tree, lat, lon, radius):
    return tree.query_ball_point(xyz(lat,lon), chord(radius))

def lookup(conn, lat, lon):
    """Same polygon priority and nearest-place tie-break as test_locality_lookup."""
    bs=boundaries(conn,lat,lon)
    if not any(level=="4" and name=="Arunachal Pradesh" for _,name,level in bs):
        return None, "outside_pack"
    for i,g in conn.execute(f"""SELECT p.id,g.geometry FROM place_geometry_rtree r
        JOIN place_geometry g ON g.id=r.id JOIN place p ON p.id=g.place_id
        WHERE r.min_lat<=? AND r.max_lat>=? AND r.min_lng<=? AND r.max_lng>=?
        AND p.place_type IN ({','.join('?' for _ in SETTLEMENT_TYPES)})
        ORDER BY {PRIORITY_SQL}, ((r.max_lat-r.min_lat)*(r.max_lng-r.min_lng)),p.id,g.id""",
        (lat,lat,lon,lon,*SETTLEMENT_TYPES)):
        if contains(parse_ring(g),lat,lon):return i,"polygon"
    hit=conn.execute(f"""SELECT id FROM place WHERE latitude IS NOT NULL AND longitude IS NOT NULL
        AND place_type IN ({','.join('?' for _ in SETTLEMENT_TYPES)})
        ORDER BY haversine(?,?,latitude,longitude),id LIMIT 1""",(*SETTLEMENT_TYPES,lat,lon)).fetchone()
    return (hit[0],"nearest_place_fallback") if hit else (None,"not_found")

def screen(conn, pm, roster, over):
    original=rows(conn)
    existing=[r for r in original.values() if r["place_type"] in SETTLEMENT_TYPES and r["latitude"] is not None]
    oldtree=cKDTree([xyz(r["latitude"],r["longitude"]) for r in existing])
    existing_names={norm(r["name"].removeprefix("Approximate nearby: ")) for r in existing}
    named=defaultdict(list)
    for r in roster:
        if r["village_status"]=="Inhabitant" and r["village_category"]=="Rural":
            named[norm(r["village_name"])].append(r)
    groups=Counter(norm(r["HAB_NAME"]) for r in pm)
    pmtree=cKDTree([xyz(p["latitude"],p["longitude"]) for p in pm])
    otree=cKDTree([xyz(p["latitude"],p["longitude"]) for p in over])
    onames=defaultdict(list)
    for o in over:onames[norm(o["name"])].append(o)
    counts=Counter()
    additions=[]
    for p in pm:
        n=p["HAB_NAME"]; key=norm(n); a,b=p["latitude"],p["longitude"]
        def reject(reason):counts[reason]+=1
        if not latin(n) or key in existing_names:reject("existing_or_invalid_name");continue
        if groups[key]!=1:reject("multiple_pmgsy_name");continue
        if len(named[key])!=1:reject("non_unique_or_missing_lgd_name");continue
        l=named[key][0]; name=l["village_name"]
        if not latin(name) or not p["TOT_POPULA"].isdigit() or int(p["TOT_POPULA"])<=0:
            reject("population_or_invalid_lgd_name");continue
        if near(oldtree,a,b,RADIUS):reject("existing_point_within_150m");continue
        bs=boundaries(conn,a,b)
        districts=[(i,n) for i,n,k in bs if k=="5"]
        circles=[(i,n) for i,n,k in bs if k=="6"]
        if len(districts)!=1 or len(circles)!=1 or not any(k=="4" and n=="Arunachal Pradesh" for i,n,k in bs):
            reject("ambiguous_or_missing_boundary");continue
        district,circle=districts[0],circles[0]
        if admin(district[1])!=admin(l["district_name"]) or admin(circle[1])!=admin(l["subdistrict_name"]):
            reject("lgd_admin_mismatch");continue
        if lookup(conn,a,b)[1]=="polygon":reject("existing_settlement_polygon");continue
        if any(norm(pm[i]["HAB_NAME"])!=key for i in near(pmtree,a,b,RADIUS)):
            reject("other_pmgsy_name_within_150m");continue
        if any(norm(over[i]["name"])!=key for i in near(otree,a,b,RADIUS)):
            reject("other_overture_name_within_150m");continue
        if onames[key] and not any(distance_meters(a,b,o["latitude"],o["longitude"])<=RADIUS for o in onames[key]):
            reject("same_name_overture_coordinate_conflict");continue
        if any(SequenceMatcher(None,key,norm(existing[i]["name"].removeprefix("Approximate nearby: "))).ratio()>=.85
               for i in near(oldtree,a,b,3000)):
            reject("similar_existing_name_within_3km");continue
        _,idx=oldtree.query(xyz(a,b)); nearest=existing[int(idx)]
        additions.append({"name":name,"latitude":a,"longitude":b,"district":district[1],"sub_district":circle[1],
                          "districtBoundaryId":district[0],"circleBoundaryId":circle[0],
                          "lgdVillageCode":l["village_code"],"lgdName":name,"lgdDistrict":l["district_name"],
                          "lgdSubdistrict":l["subdistrict_name"],"pmgsyHabitationId":p["HAB_ID"],
                          "pmgsyName":n,"pmgsyReportedPopulation":int(p["TOT_POPULA"]),
                          "nearestPreviousId":nearest["id"],"nearestPreviousDistanceMetres":round(distance_meters(a,b,nearest["latitude"],nearest["longitude"]),2),
                          "coordinateSource":"PMGSY 2022","reviewStatus":"experimental_not_field_verified"})
    additions.sort(key=lambda x:(int(x["lgdVillageCode"]),x["pmgsyHabitationId"]))
    require(len(additions)+sum(counts.values())==len(pm),"Candidate accounting mismatch")
    require(len({x["lgdVillageCode"] for x in additions})==len(additions),"Duplicate LGD code")
    return additions,dict(counts)

def load_overture(path):
    result=[]
    for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
        p=f["properties"]; n=p.get("names") or {}
        if p["country"]!="IN" or p["subtype"] not in ("locality","neighborhood","macrohood","microhood","borough"):continue
        english=dict(n.get("common") or []).get("en")
        name=english if latin(english) else n.get("primary")
        if not name or f["geometry"]["type"]!="Point":continue
        lon,lat=f["geometry"]["coordinates"]
        result.append({"name":name,"latitude":lat,"longitude":lon})
    return result

def compare(before, after, additions):
    expected=rows(before); actual=rows(after)
    require(all(actual.get(i)==r for i,r in expected.items()),"Existing place changed")
    require(len(actual)==len(expected)+len(additions),"Unexpected new row count")
    require(set(actual)-set(expected)=={a["id"] for a in additions},"Unexpected new IDs")
    for table in ("place_geometry","place_geometry_rtree","pack_meta"):
        require(before.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()==after.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall(),f"Changed {table}")
    require(before.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name").fetchall()==after.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name").fetchall(),"Changed schema")
    for c in (before,after):c.create_function("haversine",4,distance_meters)
    checked=0
    for r in expected.values():
        if r["place_type"] in SETTLEMENT_TYPES and r["latitude"] is not None:
            a,b=r["latitude"],r["longitude"]
            require(lookup(before,a,b)==lookup(after,a,b),f"Old coordinate changed: {r['id']}")
            checked+=1
    for r in additions:
        require(lookup(after,r["latitude"],r["longitude"])==(r["id"],"nearest_place_fallback"),f"New coordinate did not resolve: {r['id']}")
    return checked

def logical_digest(conn):
    """Hash schema and all logical rows, not SQLite physical pages or RTree shadow layout."""
    schema=conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name").fetchall()
    data={"schema":schema,"tables":{}}
    for table in ("pack_meta","place","place_geometry","place_geometry_rtree"):
        data["tables"][table]=conn.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,
        separators=(",",":"),allow_nan=False).encode("utf-8")).hexdigest()

def verify_v4(conn):
    integrity(conn)
    require(conn.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone()==("ok",),"Baseline RTree check failed")
    digest=logical_digest(conn)
    require(digest==V4_LOGICAL_SHA,f"Pinned baseline logical checksum mismatch: {digest}")
    return digest

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for arg in ("v4-archive","pmgsy-zip","lgd-parquet","overture","output-dir"):ap.add_argument("--"+arg,type=Path,required=True)
    a=ap.parse_args()
    for path,expected in ((a.lgd_parquet,LGD_SHA),(a.overture,OVERTURE_SHA)):
        require(sha256(path)==expected,f"Pinned input checksum mismatch: {path.name}")
    require(not a.output_dir.exists(),"Use a new output directory")
    a.output_dir.mkdir(parents=True)
    # The experimental DB retains version 4 and is NOT an uploadable release asset.
    baseline=a.output_dir/"baseline.db"
    with gzip.open(a.v4_archive,"rb") as inp,baseline.open("wb") as out:shutil.copyfileobj(inp,out)
    archive_sha=sha256(a.v4_archive)
    with closing(read_db(baseline)) as checked_baseline:
        logical_sha=verify_v4(checked_baseline)
    print(f"[5%] Verified pinned v4 logical contents ({logical_sha})",flush=True)
    candidate=a.output_dir/"AR-experimental.db"
    shutil.copyfile(baseline,candidate)
    pm=read_habitations(a.pmgsy_zip)
    roster=pq.read_table(a.lgd_parquet,filters=[("state_code","=","12")]).to_pylist()
    over=load_overture(a.overture)
    print(f"[10%] Screening {len(pm)} habitation points",flush=True)
    with closing(read_db(baseline)) as before,closing(sqlite3.connect(candidate)) as after:
        before.create_function("haversine",4,distance_meters)
        require(dict(before.execute("SELECT key,value FROM pack_meta")).get("pack_id")=="AR","Wrong pack")
        additions,counts=screen(before,pm,roster,over)
        start=max(rows(before))+1
        with after:
            for i,r in enumerate(additions,start):
                r["id"]=i
                after.execute("INSERT INTO place ("+",".join(COLUMNS)+") VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (i,r["name"],"village",None,r["sub_district"],r["district"],"Arunachal Pradesh","IN-AR",r["latitude"],r["longitude"]))
        print(f"[50%] Testing {len(additions)} experimental additions and every old settlement coordinate",flush=True)
        integrity(after)
        require(after.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone()==("ok",),"RTree check failed")
        checked=compare(before,after,additions)
        total=len(rows(after))
    subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(candidate),"--expected-pack-id","AR","--expected-state-code","IN-AR"],check=True)
    report={"packId":"AR","experimental":True,"releaseReady":False,"sourceV4Sha256":archive_sha,"referenceV4ArchiveSha256":V4_SHA,"sourceV4LogicalSha256":logical_sha,
            "sourceMetadata":{"pmgsy":{"reference":SOURCE,"gitBlob":BLOB,"sha256":sha256(a.pmgsy_zip),
                "attribution":"Ministry of Rural Development, PMGSY Rural Connectivity Datasets (2022), Government Open Data License - India"},
                "lgd":{"reference":SOURCE_LGD,"sha256":LGD_SHA},"overture":{"reference":SOURCE_OVERTURE,"sha256":OVERTURE_SHA,"usage":"conflict screening only"}},
            "habitationsChecked":len(pm),"excludedCounts":counts,"newSettlementCount":len(additions),
            "oldSettlementCoordinateChecks":checked,"newSettlementCoordinateChecks":len(additions),"totalPlaces":total,
            "existingRowsAndGeometryUnchanged":True,"databaseSha256":sha256(candidate),"additions":additions,
            "warning":"Experimental point coverage. PMGSY coordinates and roster entries are not individual field verification; nearby lookup is not exact location identity."}
    (a.output_dir/"enrichment-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print(f"[100%] Experimental pack: {len(additions)} additional points; {checked} old coordinates unchanged. No release assets generated.",flush=True)

if __name__=="__main__":main()
