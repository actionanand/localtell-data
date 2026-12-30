#!/usr/bin/env python3
"""Build an isolated review-only Bangladesh schema-v3 lookup candidate.

This is not a territorial boundary determination. Existing India pack geometry
is immutable; only the prospective Bangladesh lookup footprints are adjusted.
No production config, release manifest, archive, or catalog is written.
"""
import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import tempfile
import unicodedata

from audit_bangladesh_boundaries import ROOT, km2, polygons, read_india
from build_country_geographic_pack import collect_country_features, _write_database
from build_geographic_pack import bbox, format_geometry, interior_point, point_in_feature
from country_names import is_latin
from country_tools import load_country, paths, sha256, verified_source

SOURCE_SHA = "da4296c71a81c0c950bc2cb2081dafc64b007bc37c826a2cef8c8cecb3510a74"
INDIA_MANIFEST_SHA = "935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173"
IDENTITIES_SHA = "193d0d54a3be0ae7b2fda9906a77cecf877b9099a1691ac9f6e8407ba19d35df"
DECISIONS_SHA = "52d152788350935c7bc38a007037c1725b7f6f108a6a9103ab729fffd6162164"
POLICY = "bd-review-india-priority-grid-v1"
GRID = 1e-7
CLEARANCE = 2e-7
EXPECTED = {"BD-A": 194, "BD-B": 2247, "BD-C": 1105, "BD-D": 471,
            "BD-E": 557, "BD-F": 644, "BD-G": 234, "BD-H": 437}
SETTLEMENT_TYPES = {"city", "town", "village", "hamlet", "locality", "suburb", "neighbourhood"}


def canonical_sha(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def key(feature):
    return f"{feature['osm_type']}:{feature['osm_id']}"


def native_bengali(value):
    letters = [c for c in value if c.isalpha()]
    return bool(letters) and all("BENGALI" in unicodedata.name(c, "") for c in letters)


def select_name(feature, decision, division, district):
    """Fail closed on name, coordinates, source-tag, or hierarchy drift."""
    if (key(feature) != decision["identity"] or feature.get("name_source") != "unresolved"
            or feature["name"] != decision["originalName"]
            or feature["place_type"] != decision["placeType"]
            or decision["packId"] != division or decision["districtCode"] != district
            or not feature.get("point")
            or len(decision["point"]) != 2
            or any(abs(a-b) > 1e-7 for a,b in zip(feature["point"], decision["point"]))):
        raise ValueError(f"reviewed name identity drift: {key(feature)}")
    source = feature.get("name_candidates", {}).get(decision["sourceTag"])
    name = decision["displayName"]
    method = decision["method"]
    if not source or source != decision["sourceValue"] or not name or name not in source:
        raise ValueError(f"reviewed name absent from source: {key(feature)}")
    if method == "source-latin-fragment":
        valid = is_latin(name) and ";" not in name
    elif method == "source-number":
        valid = bool(re.fullmatch(r"[0-9]+", name)) and source == name
    elif method == "original-bengali":
        valid = native_bengali(name) and source == name == decision["originalName"]
    elif method == "complete-bengali-fragment":
        valid = native_bengali(name) and source.split(" | ", 1)[0] == name
    else:
        valid = False
    if not valid:
        raise ValueError(f"invalid source naming decision: {key(feature)}")
    return name


def encoded_rings(geometry, identity):
    """Round through actual schema-v3 encoding, then reconstruct raw doubles."""
    from shapely import normalize
    if geometry.is_empty or not geometry.is_valid or geometry.geom_type not in {"Polygon", "MultiPolygon"}:
        raise ValueError(f"invalid candidate footprint: {identity}")
    pieces = list(geometry.geoms) if geometry.geom_type == "MultiPolygon" else [geometry]
    if any(piece.interiors for piece in pieces):
        raise ValueError(f"candidate has an unsupported hole: {identity}")
    rings = []
    for piece in pieces:
        ring = [(lat, lon) for lon, lat in normalize(piece).exterior.coords]
        ring = [tuple(map(float, pair.split(","))) for pair in format_geometry(ring).split(";")]
        rings.append(ring)
    rings.sort()
    return rings, polygons(rings, identity)


def masked_hierarchy(divisions, districts, parents, india, *, clearance=CLEARANCE):
    """Create and verify a candidate only; use one shared district partition."""
    from shapely import difference, set_precision, union_all
    from shapely.ops import unary_union
    india_union = unary_union(list(india.values()))
    # Difference at exact coordinates alone can overlap after seven-decimal
    # serialization. A 2-grid-unit conservative clearance protects the
    # installed lookup extent. It may leave a centimetre-scale gap.
    protected = set_precision(india_union.buffer(clearance, quad_segs=1), GRID)
    modified_districts = {k: difference(v, protected, grid_size=GRID) for k,v in districts.items()}
    modified_divisions = {
        k: union_all([v for c,v in modified_districts.items() if parents[c] == k], grid_size=GRID)
        for k in divisions
    }
    result = {}
    for level, original, modified in (("division", divisions, modified_divisions), ("district", districts, modified_districts)):
        encoded = {}
        for code, shape in modified.items():
            rings, actual = encoded_rings(shape, code)
            if actual.intersection(india_union).area > 0:
                raise ValueError(f"serialized footprint overlaps installed India: {code}")
            encoded[code] = (rings, actual)
            source = original[code]
            # The only allowed departures are the narrow seam and rounding
            # of new intersections. The exact totals are included for review.
            result[code] = {
                "removedKm2": km2(source.difference(actual)),
                "addedKm2": km2(actual.difference(source)),
                "storedRings": len(rings),
            }
        for a, (_, p) in encoded.items():
            for b, (_, q) in encoded.items():
                if a < b and p.intersection(q).area > 0:
                    raise ValueError(f"serialized adjacent footprints overlap: {a}/{b}")
        if level == "division":
            pd = encoded
        else:
            dd = encoded
    for code, (_, extent) in pd.items():
        children = [p for child, (_, p) in dd.items() if parents[child] == code]
        if not children or not unary_union(children).equals(extent):
            raise ValueError(f"serialized district union differs from division: {code}")
    return pd, dd, result


def build_review(features, config, identities, decisions_data, india, refs, output):
    from shapely.geometry import Point
    from shapely.prepared import prep
    from shapely.ops import unary_union
    if (config.get("status") != "draft" or config.get("countryCode") != "BD"
            or config.get("packs") or config.get("requiredPackIds")
            or config.get("sourceSha256") != SOURCE_SHA
            or identities.get("sourceSha256") != SOURCE_SHA
            or canonical_sha(identities) != IDENTITIES_SHA
            or canonical_sha(decisions_data) != DECISIONS_SHA
            or decisions_data.get("sourceSha256") != SOURCE_SHA
            or decisions_data.get("countryCode") != "BD"
            or decisions_data.get("policy") != "source-latin-or-original-bengali-v1"):
        raise ValueError("expected the exact disabled Bangladesh draft and reviewed input set")
    if set(identities["divisions"]) != set(EXPECTED) or set(identities["districts"]) != {f"BD-{i:02}" for i in range(1,65)}:
        raise ValueError("unexpected division or district identities")
    indexed = {key(f): f for f in features}
    if len(indexed) != len(features):
        raise ValueError("duplicate OSM source identity")
    source_admin = {}
    def get_shapes(records, level):
        result = {}
        for code, record in records.items():
            f = indexed[f"relation:{record['osmId']}"]
            if (f["iso"] != code or f["name"] != record["name"] or f["admin_level"] != level
                    or f["place_type"] != "administrative_boundary" or f.get("geometry_issue")):
                raise ValueError(f"administrative source identity drift: {code}")
            source_admin[code] = f
            result[code] = polygons(f["rings"], code)
        return result
    old_p = get_shapes(identities["divisions"], "4")
    old_d = get_shapes(identities["districts"], "5")
    parents = {k:r["division"] for k,r in identities["districts"].items()}
    if any(v not in old_p for v in parents.values()):
        raise ValueError("unknown district parent")
    for code, extent in old_p.items():
        children = [p for k,p in old_d.items() if parents[k] == code]
        if not unary_union(children).equals(extent):
            raise ValueError(f"source districts do not partition division: {code}")
    p, d, adjustments = masked_hierarchy(old_p, old_d, parents, india)
    # Exact pinned-input review gates: reject material changes beyond the
    # measured seam and grid-rounding budget; these are not global tolerances.
    removed = sum(adjustments[k]["removedKm2"] for k in p)
    added = sum(adjustments[k]["addedKm2"] for k in p)
    if removed > 5.2 or added > 0.001:
        raise ValueError("unexpected footprint change; new boundary review required")
    print(f"PASS: serialized district coverage, zero India overlap; removed={removed:.6f} km², added by rounding={added:.6f} km²", flush=True)
    before_p = {k:prep(v) for k,v in old_p.items()}
    before_d = {k:prep(v) for k,v in old_d.items()}
    after_p = {k:prep(shape) for k,(_,shape) in p.items()}
    after_d = {k:prep(shape) for k,(_,shape) in d.items()}
    india_union = unary_union(list(india.values()))
    india_prepared = prep(india_union)
    decisions = {r["identity"]:r for r in decisions_data["decisions"]}
    if len(decisions) != 308 or len(decisions_data["decisions"]) != len(decisions):
        raise ValueError("expected exactly 308 identity-scoped name decisions")
    seen, excluded, point_only, name_counts = set(), [], [], Counter()
    rows_by_division = {k:[] for k in p}
    expected_district = {}
    admin_point_changes = []
    for code, (rings, shape) in (p | d).items():
        f = dict(source_admin[code], rings=rings, bounds=[bbox(r) for r in rings],
                 geometry_review={"policy":POLICY})
        if not point_in_feature(f["point"], f):
            f["point"] = interior_point(max(rings, key=lambda r: polygons([r], code).area))
            admin_point_changes.append(code)
        if not f["point"] or not point_in_feature(f["point"], f):
            raise ValueError(f"no usable candidate admin coordinate: {code}")
        rows_by_division[code if code in p else parents[code]].append(f)
    for f in features:
        if f["place_type"] == "administrative_boundary" or f.get("geometry_issue") or not f.get("point"):
            continue
        identity = key(f)
        if f["place_type"] not in SETTLEMENT_TYPES:
            raise ValueError(f"unsupported settlement: {identity}")
        lat, lon = f["point"]
        point = Point(lon,lat)
        b = [k for k,v in before_p.items() if v.covers(point)]
        a = [k for k,v in after_p.items() if v.covers(point)]
        if b != a or len(b) > 1:
            raise ValueError(f"division point membership changed: {identity}: {b}/{a}")
        if not a:
            excluded.append(identity)
            continue
        division = a[0]
        bd = [k for k,v in before_d.items() if parents[k] == division and v.covers(point)]
        ad = [k for k,v in after_d.items() if parents[k] == division and v.covers(point)]
        if bd != ad or len(ad) != 1 or india_prepared.covers(point):
            raise ValueError(f"district or India point membership conflict: {identity}")
        district = ad[0]
        current = dict(f)
        if identity in decisions:
            current["name"] = select_name(f, decisions[identity], division, district)
            name_counts[decisions[identity]["method"]] += 1
            seen.add(identity)
        else:
            if f.get("name_source") == "unresolved" or not is_latin(f["name"]) or ";" in f["name"]:
                raise ValueError(f"unreviewed name: {identity}")
            name_counts["source-latin"] += 1
        if f.get("rings"):
            rings = [[tuple(map(float,p.split(","))) for p in format_geometry(ring).split(";")]
                     for ring in f["rings"]]
            geom = polygons(rings, identity)
            # Keep the original point and name; do not invent a smaller
            # source settlement polygon if the footprint crosses an extent.
            outside = geom.difference(p[division][1]).area > 0
            cross_india = geom.intersection(india_union).area > 0
            if outside or cross_india:
                point_only.append({"identity":identity,"name":current["name"],"division":division,
                                   "outsideDivision":outside,"indiaOverlap":cross_india})
                current.update(rings=[], bounds=[])
            else:
                current.update(rings=rings, bounds=[bbox(r) for r in rings],
                               geometry_review={"policy":"unchanged-source-encoded"})
        expected_district[identity] = identities["districts"][district]["name"]
        rows_by_division[division].append(current)
    if seen != set(decisions):
        raise ValueError("missing reviewed name decisions")
    counts = {k:sum(f["place_type"]!="administrative_boundary" for f in rows) for k,rows in rows_by_division.items()}
    if counts != EXPECTED or len(excluded) != 112:
        raise ValueError("settlement coverage drift")
    print(f"PASS: 5889 settlement points, 112 outside, all district assignments unchanged, {len(point_only)} point-only geometry exceptions",flush=True)
    # Only a special review directory is generated. The actual config remains
    # draft. Record the identity-bound policies and audit hashes in candidate metadata.
    review_config = dict(config, naming=dict(config["naming"],
                                            reviewCandidatePolicy=decisions_data["policy"],
                                            reviewCandidateDecisionCount=len(decisions),
                                            reviewCandidateDecisionsSha256=DECISIONS_SHA))
    generated = {}
    output.mkdir(parents=True,exist_ok=False)
    for order, code in enumerate(sorted(p),1):
        rows = rows_by_division[code]
        pack = {"id":code,"boundaryCode":code,"name":identities["divisions"][code]["name"],
                "packVersion":1,"displayOrder":order,"districtCodes":[k for k,v in parents.items() if v==code]}
        # Existing writer uses the actual app-compatible polygon containment
        # predicate to generate hierarchy fields.
        target = output / f"{code}.db"
        _write_database(target, pack, review_config, rows, tolerance=0)
        with closing(sqlite3.connect(target)) as db:
            db.executemany("INSERT INTO pack_meta VALUES (?,?)",[
                ("review_only","true"),("review_boundary_policy",POLICY),
                ("review_india_manifest_sha256",INDIA_MANIFEST_SHA),
                ("review_name_policy",decisions_data["policy"]),
                ("review_name_decisions_sha256",DECISIONS_SHA),
                ("review_boundary_identities_sha256",IDENTITIES_SHA)])
            db.commit()
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or db.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError(f"candidate SQLite integrity failure: {code}")
            stored = db.execute("SELECT id,name,place_type,admin_level,district,state,state_code,latitude,longitude FROM place ORDER BY id").fetchall()
            if len(stored) != len(rows):
                raise ValueError(f"candidate record count differs: {code}")
            expected_geometries = []
            for i,(record,f) in enumerate(zip(stored,rows),1):
                pid,name,kind,level,district,state,state_code,lat,lon = record
                if (pid!=i or name!=f["name"] or kind!=f["place_type"] or level!=f.get("admin_level")
                        or state!=pack["name"] or state_code!=code or (lat,lon)!=tuple(f["point"])):
                    raise ValueError(f"stored feature mismatch: {code}/{key(f)}")
                if kind!="administrative_boundary" and district!=expected_district[key(f)]:
                    raise ValueError(f"app-compatible hierarchy differs: {key(f)}")
                expected_geometries.extend((i,format_geometry(r)) for r in f["rings"])
            actual_geometries = db.execute("SELECT place_id,geometry FROM place_geometry ORDER BY id").fetchall()
            if actual_geometries != expected_geometries:
                raise ValueError(f"stored geometry differs from audited encoding: {code}")
            if db.execute("SELECT count(*) FROM place_geometry_rtree").fetchone()[0]!=len(expected_geometries):
                raise ValueError(f"candidate RTree count mismatch: {code}")
            stored_bounds = db.execute("SELECT id,min_lat,max_lat,min_lng,max_lng FROM place_geometry_rtree ORDER BY id").fetchall()
            for i,((_,encoded),(rid,lo_lat,hi_lat,lo_lon,hi_lon)) in enumerate(zip(actual_geometries,stored_bounds),1):
                raw = [tuple(map(float,p.split(","))) for p in encoded.split(";")]
                a,b,c,e=bbox(raw)
                if rid!=i or not (lo_lat<=a<=b<=hi_lat and lo_lon<=c<=e<=hi_lon):
                    raise ValueError(f"candidate RTree bounds mismatch: {code}/{i}")
        generated[code]={"places":len(rows),"districts":len(pack["districtCodes"]),
                         "settlements":counts[code],"geometryRows":len(expected_geometries),
                         "sha256":sha256(target),"bytes":target.stat().st_size}
        print(f"PASS: {code}, {counts[code]} settlement rows, {len(expected_geometries)} geometry rows",flush=True)
    report = {"status":"review-only; not publication ready","sourceSha256":SOURCE_SHA,
              "indiaManifestSha256":INDIA_MANIFEST_SHA,"indiaReferences":refs,
              "boundaryPolicy":POLICY,"gridDegrees":GRID,"clearanceDegrees":CLEARANCE,
              "divisions":8,"districts":64,"settlements":5889,"outsidePoints":len(excluded),
              "zeroPositiveAreaIndiaOverlap":True,"districtUnionExact":True,
              "namePolicy":decisions_data["policy"],"nameDecisionsSha256":DECISIONS_SHA,
              "boundaryIdentitiesSha256":IDENTITIES_SHA,"nameCounts":dict(name_counts),
              "pointOnlyExceptions":point_only,"excludedIdentities":excluded,
              "adminPointChanges":admin_point_changes,"divisionRemovedKm2":removed,
              "divisionAddedKm2":added,"adjustments":adjustments,"databases":generated}
    (output/"review-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=Path,default=ROOT/"config/countries/bangladesh.json")
    parser.add_argument("--identities",type=Path,default=ROOT/"documentation/reviews/bangladesh-boundary-identities.json")
    parser.add_argument("--decisions",type=Path,default=ROOT/"documentation/reviews/bangladesh-name-decisions.json")
    parser.add_argument("--india-manifest",type=Path,required=True)
    parser.add_argument("--india-assets",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    config=load_country(a.config,allow_draft=True)
    root,_,standard_output,release_test=paths(config)
    out=a.output.expanduser().resolve()
    if out.exists() or not out.is_relative_to(root/"inspection") or out.is_relative_to(standard_output) or out.is_relative_to(release_test):
        parser.error("output must be a new directory under the Bangladesh inspection workspace")
    if sha256(a.india_manifest)!=INDIA_MANIFEST_SHA:
        parser.error("India manifest changed; re-audit before staging")
    india,refs=read_india(a.india_manifest,a.india_assets)
    pbf,digest=verified_source(config,progress=True)
    if digest!=SOURCE_SHA:
        parser.error("Bangladesh source changed; re-audit before staging")
    identities=json.loads(a.identities.read_text(encoding="utf-8"))
    decisions=json.loads(a.decisions.read_text(encoding="utf-8"))
    features,_=collect_country_features(pbf,config=config)
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as work:
        stage=Path(work)/"candidate"
        build_review(features,config,identities,decisions,india,refs,stage)
        stage.rename(out)
    print(f"Review-only candidate: {out}; no production release or catalog change",flush=True)


if __name__=="__main__":
    main()
