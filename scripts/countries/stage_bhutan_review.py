#!/usr/bin/env python3
"""Reproduce Bhutan's disabled schema-v3 review candidate; never publish."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile

from audit_bangladesh_boundaries import ROOT, km2, polygons, read_india
from build_country_geographic_pack import CountryCollector, CountryRelationIndex, strict_outer_rings, _write_database
from build_geographic_pack import bbox, format_geometry, interior_point, point_in_feature
from country_names import is_latin
from country_tools import load_country, sha256
from stage_bangladesh_candidate import canonical_sha, encoded_rings, GRID, CLEARANCE, key
from smoke_country import lookup

SOURCE_SHA = "4f61d437c5e2f94275c3d2aa573f34b1909ba2803e1927a2a54c922086df4d8d"
INDIA_SHA = "935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173"
INPUT_SHA = "ab1bcbd5c89d975c5a4039dbeccf583fbb63634559d100a6036c459017b61421"
INDIA_PACKS = ("AR", "AS", "SK", "WB")


def require(valid, message):
    if not valid:
        raise ValueError(message)


def members(relation):
    return [[m.type, m.ref, m.role] for m in relation.members]


def repair_way(ways, seen, evidence, already_present=False):
    """Only restore an exact source way whose endpoint identities match."""
    way = evidence["way"]
    expected = {n["id"]: (n["lat"], n["lon"], n["version"]) for n in evidence["nodes"]}
    require(not already_present and way["id"] not in ways and seen == expected, "Chukha repair source drift")
    require(len(way["refs"]) == 2 and set(way["refs"]) == set(expected), "unexpected repair node sequence")
    ways[way["id"]] = [expected[ref][:2] for ref in way["refs"]]


def collect(pbf, config, inputs):
    repair = inputs["chukhaRepair"]
    national = inputs["nationalRelation"]
    way_id = repair["way"]["id"]
    node_ids = {n["id"] for n in repair["nodes"]}

    class Index(CountryRelationIndex):
        def relation(self, relation):
            super().relation(relation)
            if relation.id == national["id"]:
                require(relation.version == national["version"]
                        and relation.tags.get("boundary") == "administrative"
                        and relation.tags.get("admin_level") == "2"
                        and relation.tags.get("ISO3166-1") == "BT", "national source identity drift")
                refs = [m.ref for m in relation.members if m.type == "w" and m.role in ("", "outer")]
                require(len(refs) == national["outerWayCount"] and not any(m.role == "inner" for m in relation.members),
                        "national membership drift")
                self.way_refs.update(refs)

    class Collector(CountryCollector):
        def __init__(self):
            super().__init__(config)
            self.endpoints = {}
            self.repaired = self.present = self.chukha = False
            self.national_rings = None

        def node(self, node):
            if node.id in node_ids:
                self.endpoints[node.id] = (node.location.lat, node.location.lon, node.version)
            super().node(node)

        def way(self, way):
            if way.id == way_id:
                self.present = True
            super().way(way)

        def relation(self, relation):
            if not self.repaired:
                repair_way(self.ways, self.endpoints, repair, self.present)
                self.repaired = True
            if relation.id == repair["relation"]["id"]:
                require(relation.version == repair["relation"]["version"] and
                        members(relation) == repair["relation"]["members"], "Chukha relation drift")
                self.chukha = True
            if relation.id == national["id"]:
                refs = [m.ref for m in relation.members if m.type == "w" and m.role in ("", "outer")]
                self.national_rings = strict_outer_rings(refs, self.ways)
            super().relation(relation)

    index = Index(config)
    index.apply_file(str(pbf))
    collector = Collector()
    collector.needed_way_refs = index.way_refs
    collector.apply_file(str(pbf), locations=True)
    require(collector.chukha and collector.repaired and collector.national_rings, "missing reviewed relations")
    return collector.places + collector.way_features + collector.relation_features, polygons(collector.national_rings, "BT source national")


def mask_extents(shapes, india):
    from shapely import difference, set_precision
    from shapely.ops import unary_union
    india_union = unary_union(list(india.values()))
    protected = set_precision(india_union.buffer(CLEARANCE, quad_segs=1), GRID)
    result, changes = {}, {}
    for code, shape in sorted(shapes.items()):
        rings, actual = encoded_rings(difference(shape, protected, grid_size=GRID), code)
        require(actual.intersection(india_union).area == 0, f"stored India overlap: {code}")
        result[code] = (rings, actual)
        changes[code] = {"removedKm2": km2(shape.difference(actual)), "addedKm2": km2(actual.difference(shape))}
    for a, (_, p) in result.items():
        for b, (_, q) in result.items():
            if a < b:
                require(p.intersection(q).area == 0, f"stored district overlap: {a}/{b}")
    require(sum(x["removedKm2"] for x in changes.values()) < 0.76 and
            sum(x["addedKm2"] for x in changes.values()) < 0.001, "footprint adjustment exceeds reviewed budget")
    return result, changes


def reviewed_name(feature, decision, code):
    require(key(feature) == decision["identity"] and feature["name"] == decision["name"] and
            feature["name_candidates"] == decision["sourceNames"] and feature["name_source"] == "unresolved" and
            feature["place_type"] == decision["placeType"] and decision["packIds"] == [code] and
            all(abs(a-b) <= 1e-7 for a,b in zip(feature["point"], decision["point"])), "name identity drift")
    require(is_latin(decision["romanization"]) and
            decision["displayName"] == decision["romanization"] + " (" + feature["name"] + ")",
            "invalid provisional bilingual label")
    return decision["displayName"]


def write_checked(target, pack, config, rows):
    _write_database(target, pack, config, rows, tolerance=0)
    with closing(sqlite3.connect(target)) as db:
        db.executemany("INSERT INTO pack_meta VALUES (?,?)", [
            ("review_only", "true"), ("review_inputs_sha256", INPUT_SHA),
            ("review_india_manifest_sha256", INDIA_SHA)])
        db.commit()
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)] and
                not db.execute("PRAGMA foreign_key_check").fetchall(), "SQLite integrity")
        stored = db.execute("SELECT id,name,place_type,admin_level,state,state_code,latitude,longitude FROM place ORDER BY id").fetchall()
        expected = [(i,f["name"],f["place_type"],f.get("admin_level"),pack["name"],pack["id"],*f["point"])
                    for i,f in enumerate(rows,1)]
        require(stored == expected, f"stored row mismatch: {pack['id']}")
        geometry = [(i,format_geometry(r)) for i,f in enumerate(rows,1) for r in f["rings"]]
        require(db.execute("SELECT place_id,geometry FROM place_geometry ORDER BY id").fetchall() == geometry,
                "stored geometry mismatch")
        bounds = db.execute("SELECT id,min_lat,max_lat,min_lng,max_lng FROM place_geometry_rtree ORDER BY id").fetchall()
        require(len(bounds) == len(geometry), "RTree count mismatch")
        for i,((_,encoded),(rid,lo_lat,hi_lat,lo_lon,hi_lon)) in enumerate(zip(geometry,bounds),1):
            a,b,c,d = bbox([tuple(map(float,p.split(","))) for p in encoded.split(";")])
            require(rid == i and lo_lat <= a <= b <= hi_lat and lo_lon <= c <= d <= hi_lon, "RTree bounds")
        logical = []
        for table, order in (("pack_meta","key"),("place","id"),("place_geometry","id")):
            records = db.execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall()
            if table == "place":
                records = [[*r[:-2], format(r[-2], ".7f"), format(r[-1], ".7f")] for r in records]
            logical.append(records)
    return {"settlements":len(rows)-1, "geometryRows":len(geometry), "logicalSha256":canonical_sha(logical)}


def stage(features, national, config, inputs, india, refs, out):
    from shapely.geometry import Point
    from shapely.ops import unary_union
    from shapely.prepared import prep
    from collections import Counter
    indexed = {key(f):f for f in features}
    require(len(indexed) == len(features), "duplicate feature identity")
    districts = inputs["districts"]
    admins = {code:indexed[f"relation:{record['osmId']}"] for code,record in districts.items()}
    require(len(admins) == 20, "expected 20 districts")
    for code,f in admins.items():
        require(f["iso"] == code and f["name"] == districts[code]["name"] and
                f["admin_level"] == "4" and not f.get("geometry_issue"), f"district identity drift: {code}")
    shapes = {k:polygons(f["rings"],k) for k,f in admins.items()}
    for a,p in shapes.items():
        for b,q in shapes.items():
            if a < b:
                require(p.intersection(q).area == 0, f"source district overlap: {a}/{b}")
    union = unary_union(list(shapes.values()))
    gap = national.difference(union)
    require(union.difference(national).area == 0 and gap.geom_type == "Polygon" and
            189.49 < km2(gap) < 189.51, "national/district gap changed")
    india_union = unary_union(list(india.values()))
    require(gap.intersection(india_union).area == 0, "national gap overlaps India")
    before = {k:prep(v) for k,v in shapes.items()}
    masks, changes = mask_extents(shapes, india)
    after = {k:prep(v) for k,(_,v) in masks.items()}
    raw_overlaps = []
    tests = []
    for k,p in shapes.items():
        for state,q in india.items():
            overlap = p.intersection(q)
            if overlap.area > 0:
                witness = overlap.representative_point()
                raw_overlaps.append({"district":k,"indiaPack":state,"areaKm2":km2(overlap)})
                tests.append({"label":f"former overlap {k}/{state}", "lat":witness.y,"lon":witness.x,"expectedPackId":None})
    require(len(raw_overlaps) == 11, "India overlap pairs changed")
    witness = gap.representative_point()
    tests.append({"label":"unassigned national/district gap","lat":witness.y,"lon":witness.x,"expectedPackId":None})
    rows = {}
    for code,(rings,actual) in masks.items():
        f = dict(admins[code],rings=rings,bounds=[bbox(r) for r in rings],geometry_review={"review":True})
        if not point_in_feature(f["point"],f):
            f["point"] = interior_point(rings[0])
        require(point_in_feature(f["point"],f), f"no admin point: {code}")
        rows[code] = [f]
        pt=actual.representative_point()
        tests.append({"label":code,"lat":pt.y,"lon":pt.x,"expectedPackId":code})
    decisions = {r["identity"]:r for r in inputs["nameDecisions"]}
    seen, outside, invalid, point_only, counts = set(), [], [], [], Counter()
    for f in features:
        if f["place_type"] == "administrative_boundary":
            continue
        identity = key(f)
        if f.get("geometry_issue") or not f.get("point"):
            invalid.append({"identity":identity,"name":f["name"],"reason":f.get("geometry_issue")})
            continue
        lat,lon=f["point"]
        point=Point(lon,lat)
        b=[k for k,v in before.items() if v.covers(point)]
        a=[k for k,v in after.items() if v.covers(point)]
        require(a == b and len(a) <= 1, f"district assignment drift: {identity}")
        if not a:
            outside.append({"identity":identity,"name":f["name"],"point":[lat,lon],
                            "sourceNames":f.get("name_candidates",{}),"insideIndia":india_union.covers(point),
                            "insideNationalGap":gap.covers(point)})
            continue
        code=a[0]
        require(not india_union.covers(point), f"India point conflict: {identity}")
        current=dict(f)
        if identity in decisions:
            current["name"]=reviewed_name(f,decisions[identity],code)
            seen.add(identity)
        else:
            require(f["name_source"]!="unresolved" and is_latin(f["name"]) and ";" not in f["name"], f"unreviewed name: {identity}")
        if f["rings"]:
            try:
                rings=[[tuple(map(float,p.split(","))) for p in format_geometry(r).split(";")] for r in f["rings"]]
                geom=polygons(rings,identity)
                require(geom.difference(masks[code][1]).area == 0 and geom.intersection(india_union).area == 0,
                        "polygon crosses lookup extent")
            except ValueError as exc:
                current.update(rings=[],bounds=[])
                point_only.append({"identity":identity,"name":f["name"],"reason":str(exc)})
            else:
                current.update(rings=rings,bounds=[bbox(r) for r in rings],geometry_review={"review":True})
        counts[code]+=1
        rows[code].append(current)
    require(dict(counts) == inputs["settlementCounts"] and seen == set(decisions)
            and len(outside) == 177 and len(invalid) == 1 and
            sum(r["insideIndia"] for r in outside) == 11 and sum(r["insideNationalGap"] for r in outside) == 2,
            "point coverage changed")
    generated={}
    for i,code in enumerate(sorted(rows),1):
        pack={"id":code,"boundaryCode":code,"name":admins[code]["name"],"packVersion":1,"displayOrder":i,"districtCodes":[]}
        generated[code]=write_checked(out/f"{code}.db",pack,config,rows[code])
        print(f"PASS {code}: {counts[code]} settlements, {generated[code]['geometryRows']} geometry rows",flush=True)
    for test in tests:
        actual=[]
        for code in sorted(rows):
            result=lookup(out/f"{code}.db",test)
            method=result.get("resolution_method")
            require(method in {"outside_pack","nearest_place_fallback","polygon"},f"lookup failure: {test['label']}/{code}")
            if method != "outside_pack":
                require(result.get("state_code")==code, f"lookup state mismatch: {code}")
                actual.append(code)
        require(actual==([test["expectedPackId"]] if test["expectedPackId"] else []),f"lookup conflict: {test['label']}: {actual}")
        print(f"PASS lookup {test['label']}: {actual or 'outside all Bhutan packs'}",flush=True)
    return {"status":"review-only; publication blocked","sourceSha256":SOURCE_SHA,"inputsSha256":INPUT_SHA,
            "indiaManifestSha256":INDIA_SHA,"indiaReferences":refs,"districtCount":20,"settlements":sum(counts.values()),
            "sourceDistrictAreaKm2Approx":km2(union),"sourceNationalAreaKm2Approx":km2(national),
            "unassignedNationalAreaKm2Approx":km2(gap),"unassignedBoundsLonLat":list(gap.bounds),
            "rawIndiaOverlaps":raw_overlaps,"changes":changes,"zeroStoredIndiaOverlap":True,"zeroStoredDistrictOverlap":True,
            "outsidePoints":outside,"invalidSettlements":invalid,"pointOnlyExceptions":point_only,
            "provisionalNames":inputs["nameDecisions"],"lookups":tests,"databases":generated}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",required=True,type=Path)
    p.add_argument("--india-manifest",required=True,type=Path)
    p.add_argument("--india-assets",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--inspection-root",type=Path,default=Path.home()/"localtell-osm-work/countries/bhutan/inspection")
    a=p.parse_args()
    out=a.output.resolve()
    require(out.is_relative_to(a.inspection_root.resolve()) and out!=a.inspection_root.resolve() and not out.exists(),
            "output must be new and inside the Bhutan inspection workspace")
    require(sha256(a.source)==SOURCE_SHA and sha256(a.india_manifest)==INDIA_SHA,"source or India manifest changed")
    inputs=json.loads((ROOT/"documentation/reviews/bhutan-reviewed-inputs.json").read_text(encoding="utf-8"))
    require(canonical_sha(inputs)==INPUT_SHA,"reviewed inputs changed")
    config=load_country(ROOT/"config/countries/bhutan.json",allow_draft=True)
    require(config["status"]=="draft" and not config["packs"] and not config["requiredPackIds"],"Bhutan must stay disabled")
    config=dict(config,sourceSha256=SOURCE_SHA)
    features,national=collect(a.source,config,inputs)
    india,refs=read_india(a.india_manifest,a.india_assets,pack_codes=INDIA_PACKS)
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as work:
        candidate=Path(work)/"candidate"
        candidate.mkdir()
        report=stage(features,national,config,inputs,india,refs,candidate)
        (candidate/"review-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        candidate.rename(out)
    print(f"PASS: 20 review-only schema-v3 databases; no production release or catalog change: {out}")


if __name__=="__main__":
    main()
