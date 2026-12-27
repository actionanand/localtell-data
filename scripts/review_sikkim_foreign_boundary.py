#!/usr/bin/env python3
"""Read-only Sikkim district contamination and polygon review."""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
import shutil
import tempfile

from pyproj import Transformer
from shapely.geometry import Point, Polygon, shape
from shapely.ops import transform, unary_union
from review_bihar_foreign_boundaries import feature_list, repaired
from apply_india_name_corrections import require, read_db, integrity
from audit_india_names import COLUMNS
from state_tools import sha256
from test_locality_lookup import contains, parse_ring
from check_india_name_lookup import lookup

TARGETS={38,39,40,55,56,57,58,77,103,109,111,112,115,119,123,125}
FOREIGN="日喀则市 གཞིས་ཀ་རྩེ་གྲོང་ཁྱེར།"
PROJECT=Transformer.from_crs("EPSG:4326","EPSG:32645",always_xy=True).transform

def projected(g):
    return repaired(transform(PROJECT,g))

def area(g):
    return round(g.area/1e6,6)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir","review","soi-states","output"):
        p.add_argument("--"+arg,required=True,type=Path)
    a=p.parse_args()
    require(not a.output.exists(),"Choose a fresh report path")
    ledger=json.loads(a.review.read_text(encoding="utf-8"))
    require(ledger["packId"]=="SK","Wrong review ledger")
    expected={x["record"]["id"]:{k:x["record"][k] for k in COLUMNS} for x in ledger["records"]}
    require(set(expected)==TARGETS and len(ledger["records"])==16,"Unexpected review IDs")
    manifest_path=a.release_dir/"manifest.json"
    entry=next(x for x in json.loads(manifest_path.read_text())["packs"] if x["id"]=="SK")
    archive=a.release_dir/"SK.db.gz"
    require(entry["version"]==3 and entry["sha256"]==sha256(archive) and entry["compressedBytes"]==archive.stat().st_size,"Source pack mismatch")
    refs=[f for f in feature_list(a.soi_states) if any(isinstance(v,str) and v.strip().casefold()=="sikkim" for v in f.get("properties",{}).values())]
    require(len(refs)==1,"Expected exactly one Sikkim reference")
    soi=projected(shape(refs[0]["geometry"]))
    require(not soi.is_empty and soi.covers(Point(*PROJECT(88.6065,27.3314))) and not soi.covers(Point(*PROJECT(88.3953,26.7271))),"Reference control failed")
    with tempfile.TemporaryDirectory(prefix="sk-geo-review-") as temp:
        db=Path(temp)/"SK.db"
        with gzip.open(archive,"rb") as src,db.open("wb") as dst: shutil.copyfileobj(src,dst)
        require(db.stat().st_size==entry["uncompressedBytes"],"Unexpected archive size")
        with closing(read_db(db)) as conn:
            integrity(conn)
            meta=dict(conn.execute("SELECT key,value FROM pack_meta"))
            require(meta["pack_id"]=="SK" and meta["pack_version"]=="3","Unexpected pack metadata")
            rows=[dict(zip(COLUMNS,r)) for r in conn.execute("SELECT "+",".join(COLUMNS)+" FROM place ORDER BY id")]
            by_id={r["id"]:r for r in rows}
            require(all(by_id.get(i)==r for i,r in expected.items()),"Source row identities mismatch")
            geoms=[]
            for gid,pid,gtext in conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
                ring=parse_ring(gtext); raw=Polygon([(lon,lat) for lat,lon in ring])
                geoms.append((gid,pid,ring,raw.is_valid,projected(raw)))
            admins={r["id"]:r for r in rows if r["place_type"]=="administrative_boundary"}
            unions={i:unary_union([g[4] for g in geoms if g[1]==i]) for i in admins}
            state=unary_union([u for i,u in unions.items() if admins[i]["admin_level"]=="4"])
            require(not state.is_empty and all(i in unions and not unions[i].is_empty for i in (119,123,125)),"Missing key boundary")
            summaries=[]
            for i,r in admins.items():
                u=unions[i]
                summaries.append({"record":r,"geometryIds":[g[0] for g in geoms if g[1]==i],"invalidGeometryIds":[g[0] for g in geoms if g[1]==i and not g[3]],"areaKm2":area(u),"insideSOIKm2":area(u.intersection(soi)),"outsideSOIKm2":area(u.difference(soi)),"insideStoredStateKm2":area(u.intersection(state))})
            overlap=[]
            for gid,pid,ring,valid,g in geoms:
                if pid==123: continue
                km=area(g.intersection(unions[123]))
                if km>0: overlap.append({"geometryId":gid,"placeId":pid,"name":by_id[pid]["name"],"adminLevel":by_id[pid]["admin_level"],"overlapKm2":km})
            affected=[]; outside=[]; mismatches=[]; contaminated=[]
            for r in rows:
                i=r["id"]; lat,lon=r["latitude"],r["longitude"]
                if any(r.get(k)==FOREIGN for k in ("name","district","sub_district","state")): contaminated.append(r)
                if lat is None or lon is None: continue
                pt=Point(*PROJECT(lon,lat))
                hits=sorted({g[1] for g in geoms if g[1] in admins and contains(g[2],lat,lon)})
                item={"record":r,"insideSOI":soi.covers(pt),"insideStoredState":any(admins[j]["admin_level"]=="4" for j in hits),"distanceToSOIBoundaryMetres":round(soi.boundary.distance(pt),2),"containingAdministrativePolygons":[{"id":j,"name":admins[j]["name"],"level":admins[j]["admin_level"]} for j in hits]}
                if i in TARGETS:
                    item["baselineLookup"]=lookup(db,lat,lon).strip()
                    affected.append(item)
                if not item["insideSOI"]: outside.append(item)
                if item["insideSOI"]!=item["insideStoredState"]: mismatches.append(item)
            controls=[{"name":n,"latitude":lat,"longitude":lon,"baselineLookup":lookup(db,lat,lon).strip()} for n,lat,lon in [("Gangtok",27.3314,88.6065),("Mangan",27.5096,88.5223),("Chungthang",27.604236,88.6465196),("Siliguri outside",26.7271,88.3953)]]
    report={"packId":"SK","sourceVersion":3,"sourceSha256":entry["sha256"],"sourceManifestSha256":sha256(manifest_path),"referenceSha256":sha256(a.soi_states),"reviewOnly":True,"databaseModified":False,"records":len(rows),"geometryRows":len(geoms),"stateComparison":{"storedAreaKm2":area(state),"soiAreaKm2":area(soi),"storedOutsideSOIKm2":area(state.difference(soi)),"soiOutsideStoredKm2":area(soi.difference(state))},"administrativeGeometryReview":summaries,"foreignPolygonOverlaps":overlap,"affectedRecords":affected,"allContaminatedRecords":contaminated,"outsideSOIRepresentativeRecords":outside,"referenceDisagreements":mismatches,"controls":controls,"note":"SOI reference comparison and stored polygon evidence only; no geographic changes performed. Distances are not legal border determinations."}
    a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"records":len(rows),"geometryRows":len(geoms),"stateComparison":report["stateComparison"],"affectedRecords":[{"id":x["record"]["id"],"name":x["record"]["name"],"insideSOI":x["insideSOI"],"insideStoredState":x["insideStoredState"],"polygons":x["containingAdministrativePolygons"]} for x in affected],"contaminatedIds":[r["id"] for r in contaminated],"outsideSOICount":len(outside),"referenceDisagreementCount":len(mismatches)},ensure_ascii=False,indent=2))
    print("[100%] Read-only diagnostic complete")

if __name__=="__main__":main()
