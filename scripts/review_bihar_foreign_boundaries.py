#!/usr/bin/env python3
"""Read-only Bihar review against independent Indian and Nepal reference layers.

Reference geometry is diagnostic only; never edits or silently replaces pack boundaries.
"""
import argparse
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

from shapely import make_valid
from shapely.geometry import Point, Polygon, shape
from shapely.ops import transform, unary_union
from pyproj import Transformer

from audit_india_names import COLUMNS
from state_tools import sha256
from test_locality_lookup import parse_ring, contains

EXPECTED_SHA = "a81db5897d2fd8dbe154ed427e30c6b9e2b68c7db05138a5aa2b5e0b9adda411"
TARGETS = {1687: "chitwan", 1688: "sarlahi", 1689: "sunsari"}
PROPOSED = {377,599,603,622,1048,1117,1131,1258}
PROJECT = Transformer.from_crs("EPSG:4326", "EPSG:32645", always_xy=True).transform


def require(condition, message):
    if not condition:
        raise ValueError(message)


def polygons(g):
    if g.geom_type == "Polygon":
        return [] if g.is_empty else [g]
    if g.geom_type in ("MultiPolygon", "GeometryCollection"):
        return [p for child in g.geoms for p in polygons(child)]
    return []


def repaired(g):
    return unary_union(polygons(make_valid(g) if not g.is_valid else g))


def feature_list(path):
    with path.open(encoding="utf-8-sig") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            f.seek(0)
            return [json.loads(line) for line in f if line.strip()]
    if isinstance(data,list):
        return data
    if data.get("type") == "FeatureCollection":
        return data["features"]
    return [data]


def key(name):
    name = str(name).strip().casefold()
    return "chitwan" if name == "chitawan" else name


def projected(g):
    return repaired(transform(PROJECT, g))


def area(g):
    return round(g.area/1e6, 6)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for path in ("release-dir","review","soi-states","nepal-districts","output"):
        ap.add_argument("--"+path,type=Path,required=True)
    a = ap.parse_args()
    require(not a.output.exists(),"Choose a fresh report path")
    ledger=json.loads(a.review.read_text(encoding="utf-8"))
    require(ledger["packId"]=="BR" and ledger["sourceSha256"]==EXPECTED_SHA,"Wrong review")
    manifest=json.loads((a.release_dir/"manifest.json").read_text())
    entry=next(p for p in manifest["packs"] if p["id"]=="BR")
    archive=a.release_dir/"BR.db.gz"
    require(entry["version"]==3 and entry["sha256"]==EXPECTED_SHA==sha256(archive),"Wrong source archive")
    print("[10%] Loading reference layers",flush=True)
    india_features=feature_list(a.soi_states)
    bihar=[f for f in india_features if any(key(v)=="bihar" for v in f.get("properties",{}).values() if isinstance(v,str))]
    require(len(bihar)==1,"Expected exactly one Bihar SOI state feature")
    raw_soi=shape(bihar[0]["geometry"])
    soi=projected(raw_soi)
    require(not soi.is_empty and soi.area>1e9,"Bihar reference geometry missing or too small")
    require(soi.covers(Point(*PROJECT(85.1376,25.5941))) and not soi.covers(Point(*PROJECT(85.3240,27.7172))),"Bihar reference failed Patna/Kathmandu control")
    nepal={}
    nep_invalid=[]
    for f in feature_list(a.nepal_districts):
        props=f.get("properties",{})
        n=key(props.get("DISTRICT") or props.get("district") or "")
        require(n and n not in nepal,"Missing or duplicate Nepal district")
        raw=shape(f["geometry"])
        if not raw.is_valid: nep_invalid.append(n)
        nepal[n]=projected(raw)
    require(set(TARGETS.values())<=set(nepal),"Three Nepal district reference features required")
    require(all(not g.is_empty for g in nepal.values()),"Empty reference polygon")
    nepal_union=unary_union(list(nepal.values()))
    print("[25%] Reading pinned Bihar pack",flush=True)
    with tempfile.TemporaryDirectory(prefix=".br-geo-review-",dir=a.output.parent) as temp:
        db=Path(temp)/"BR.db"
        with gzip.open(archive,"rb") as src,db.open("wb") as dst:
            shutil.copyfileobj(src,dst)
        conn=sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True)
        conn.row_factory=sqlite3.Row
        meta=dict(conn.execute("SELECT key,value FROM pack_meta"))
        require(meta.get("pack_id")=="BR" and meta.get("pack_version")=="3","Wrong pack metadata")
        rows=[dict(r) for r in conn.execute("SELECT * FROM place ORDER BY id")]
        require(len(rows)==2224,"Unexpected place count")
        by_id={r["id"]:r for r in rows}
        for item in ledger["changes"]+ledger["pendingGeographicReview"]:
            orig=item["original"]
            require({k:by_id[orig["id"]][k] for k in COLUMNS}==orig,"Source row identity changed")
        geoms=[]
        for gid,pid,gtext in conn.execute("SELECT id,place_id,geometry FROM place_geometry ORDER BY id"):
            ring=parse_ring(gtext)
            raw=Polygon([(lon,lat) for lat,lon in ring])
            p=projected(raw)
            geoms.append((gid,pid,ring,raw.is_valid,p))
        states=[g for g in geoms if by_id[g[1]]["admin_level"]=="4" and by_id[g[1]]["place_type"]=="administrative_boundary"]
        stored=unary_union([g[4] for g in states])
        require(not stored.is_empty,"Missing stored state geometry")
        print("[50%] Checking stored geographic overlaps",flush=True)
        target_geoms={}
        for pid,n in TARGETS.items():
            owned=[g for g in geoms if g[1]==pid]
            require(owned,"Foreign district has no stored polygon")
            union=unary_union([g[4] for g in owned])
            require(not union.is_empty,"Empty stored foreign district geometry")
            overlaps=[]
            for gid,owner,_,valid,p in geoms:
                if owner==pid or not p.intersects(union): continue
                ai=p.intersection(union).area
                if ai>1:
                    overlaps.append({"geometryId":gid,"placeId":owner,"name":by_id[owner]["name"],"adminLevel":by_id[owner]["admin_level"],"valid":valid,"overlapKm2":round(ai/1e6,6)})
            target_geoms[pid]={"geometryIds":[g[0] for g in owned],"allStoredRingsValid":all(g[3] for g in owned),"areaKm2":area(union),
                "insideStoredBiharKm2":area(union.intersection(stored)),"insideSOIBiharKm2":area(union.intersection(soi)),
                "insideNamedNepalDistrictKm2":area(union.intersection(nepal[n])),"insideNepalReferenceKm2":area(union.intersection(nepal_union)),
                "overlappingStoredGeometries":overlaps}
        print("[70%] Checking every original representative coordinate",flush=True)
        affected=[]
        outside=[]
        disagreements=[]
        for r in rows:
            lat,lon=r["latitude"],r["longitude"]
            if lat is None or lon is None: continue
            p=Point(*PROJECT(lon,lat))
            in_soi=soi.covers(p)
            in_nepal=[n for n,g in nepal.items() if g.covers(p)]
            in_stored=stored.covers(p)
            distance=round(soi.boundary.distance(p),2)
            item={"record":r,"insideSOIBihar":in_soi,"insideStoredBiharDiagnostic":in_stored,"distanceToSOIBiharBoundaryMetres":distance,"nepalDistrictReferenceMatches":in_nepal}
            if r["id"] in TARGETS or r["id"] in PROPOSED:
                item["insideStoredBiharLookup"]=any(contains(g[2],lat,lon) for g in states)
                affected.append(item)
            if not in_soi: outside.append(item)
            if in_soi and in_nepal or in_stored!=in_soi: disagreements.append(item)
        conn.close()
    report={"packId":"BR","sourceVersion":3,"sourceSha256":EXPECTED_SHA,"sourceManifestSha256":sha256(a.release_dir/"manifest.json"),"reviewOnly":True,"databaseModified":False,
        "referenceSources":{"soi":{"url":"https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/states","sha256":sha256(a.soi_states),"properties":bihar[0]["properties"],"originalGeometryValid":raw_soi.is_valid},
        "nepal":{"url":"https://geoapps.icimod.org/arcgis/rest/services/Nepal/NepalAdmin/MapServer/2","sha256":sha256(a.nepal_districts),"districts":sorted(nepal),"invalidOriginalDistricts":nep_invalid}},
        "stateComparison":{"storedAreaKm2":area(stored),"soiAreaKm2":area(soi),"storedOutsideSOIKm2":area(stored.difference(soi)),"soiOutsideStoredKm2":area(soi.difference(stored)),"storedOverlapNepalReferenceKm2":area(stored.intersection(nepal_union)),"stateGeometryIds":[g[0] for g in states],"invalidStoredStateGeometryIds":[g[0] for g in states if not g[3]]},
        "foreignDistrictGeometryReview":target_geoms,"affectedRecords":affected,"allOutsideSOIRepresentativeRecords":outside,"referenceDisagreementRecords":disagreements,
        "note":"Reference comparisons use EPSG:32645 metres and diagnostic validity repairs; reference differences are not automatically legal border errors. No records or polygons changed."}
    a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"stateComparison":report["stateComparison"],"affectedRecords":[{"id":x["record"]["id"],"name":x["record"]["name"],"insideSOIBihar":x["insideSOIBihar"],"insideStoredBiharLookup":x["insideStoredBiharLookup"],"distanceMetres":x["distanceToSOIBiharBoundaryMetres"],"nepalDistricts":x["nepalDistrictReferenceMatches"]} for x in affected],"outsideSOIRepresentativeCount":len(outside),"referenceDisagreementCount":len(disagreements)},ensure_ascii=False,indent=2))
    print("[100%] Diagnostic report only; no database changes.")

if __name__=="__main__":
    main()
