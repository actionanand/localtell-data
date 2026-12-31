#!/usr/bin/env python3
"""Read-only Bangladesh polygon and locality audit against installed India geometry.

Uses checksummed published India assets, not merely an external border outline.
Never modifies a map, config or catalog; reports unresolved overlap and membership.
"""
import argparse
from collections import Counter
from contextlib import closing
import gzip
import json
import math
from pathlib import Path
import shutil
import sqlite3
import tempfile

from build_country_geographic_pack import collect_country_features
from country_tools import load_country, sha256, verified_source

INDIA_BORDER_PACKS = ("AS", "ML", "MZ", "TR", "WB")
ROOT = Path(__file__).resolve().parents[2]


def polygons(rings, identity):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from shapely.validation import explain_validity
    parts = [Polygon([(lon, lat) for lat, lon in ring]) for ring in rings]
    if not parts:
        raise ValueError(f"missing polygon: {identity}")
    for part in parts:
        if part.is_empty or not part.is_valid or part.area <= 0:
            raise ValueError(f"invalid ring {identity}: {explain_validity(part)}")
    result = unary_union(parts)
    if result.is_empty or not result.is_valid:
        raise ValueError(f"invalid combined polygon: {identity}")
    return result


def km2(geometry):
    """Approximate area for triage, not certified geodesic or territorial area."""
    if geometry.is_empty or geometry.area == 0:
        return 0.0
    return geometry.area * 111.195**2 * math.cos(math.radians(geometry.centroid.y))


def read_india(manifest_path, assets, *, pack_codes=INDIA_BORDER_PACKS):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = {entry["id"]: entry for entry in manifest["packs"]}
    if len(entries) != len(manifest["packs"]):
        raise ValueError("duplicate India manifest IDs")
    extents, references = {}, {}
    with tempfile.TemporaryDirectory() as temp:
        for code in pack_codes:
            entry = entries[code]
            archived = assets / (code + ".db.gz")
            if archived.stat().st_size != entry["compressedBytes"] or sha256(archived) != entry["sha256"]:
                raise ValueError(f"India archive does not match manifest: {code}")
            raw = Path(temp) / (code + ".db")
            with gzip.open(archived, "rb") as src, raw.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            if raw.stat().st_size != entry["uncompressedBytes"]:
                raise ValueError(f"India database size mismatch: {code}")
            with closing(sqlite3.connect(raw.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError(f"India database integrity failure: {code}")
                rows = db.execute("""
                    SELECT p.id, g.geometry FROM place p
                    JOIN place_geometry g ON p.id = g.place_id
                    WHERE p.place_type = 'administrative_boundary' AND p.admin_level = '4'
                    ORDER BY g.id
                """).fetchall()
                if len({row[0] for row in rows}) != 1:
                    raise ValueError(f"expected one India level-4 identity: {code}")
                rings = [[tuple(map(float, point.split(","))) for point in row[1].split(";")]
                         for row in rows]
            extents[code] = polygons(rings, code)
            references[code] = {"sha256": entry["sha256"], "version": entry["version"]}
    return extents, references


def audit(features, identities, india):
    from shapely.geometry import Point
    from shapely.ops import unary_union
    from shapely.prepared import prep

    indexed = {(f["osm_type"], f["osm_id"]): f for f in features}
    if len(indexed) != len(features):
        raise ValueError("duplicate collected OSM identities")

    def extent(code, record, level):
        f = indexed[("relation", record["osmId"])]
        if (f["iso"] != code or f["name"] != record["name"] or f["admin_level"] != level
                or f["place_type"] != "administrative_boundary" or f.get("geometry_issue")):
            raise ValueError(f"reviewed source identity drift: {code}")
        return polygons(f["rings"], code)

    divisions = identities["divisions"]
    districts = identities["districts"]
    if set(divisions) != {f"BD-{letter}" for letter in "ABCDEFGH"} or set(districts) != {f"BD-{i:02}" for i in range(1, 65)}:
        raise ValueError("expected all eight division and 64 district codes")
    if any(d["division"] not in divisions for d in districts.values()):
        raise ValueError("unknown district parent")
    p = {code: extent(code, record, "4") for code, record in divisions.items()}
    d = {code: extent(code, record, "5") for code, record in districts.items()}
    print("PASS: eight division and 64 district polygon identities", flush=True)

    def intersections(extents):
        result = []
        for a, polygon in extents.items():
            for b, other in extents.items():
                if a < b and polygon.intersects(other):
                    area = km2(polygon.intersection(other))
                    if area > 0:
                        result.append({"first": a, "second": b, "areaKm2": area})
        return result

    division_overlap = intersections(p)
    district_overlap = intersections(d)
    outside_parent, gaps, india_overlap = [], [], []
    for code, extent_polygon in p.items():
        children = {k: d[k] for k, row in districts.items() if row["division"] == code}
        for child, poly in children.items():
            area = km2(poly.difference(extent_polygon))
            if area > 0:
                outside_parent.append({"district": child, "division": code, "areaKm2": area})
        gaps.append({"division": code, "districtCount": len(children),
                     "uncoveredKm2": km2(extent_polygon.difference(unary_union(list(children.values())))),
                     "divisionKm2": km2(extent_polygon)})
        for state, polygon in india.items():
            if extent_polygon.intersects(polygon):
                overlap = extent_polygon.intersection(polygon)
                if overlap.area > 0:
                    india_overlap.append({"division": code, "indiaPack": state, "areaKm2": km2(overlap),
                                          "boundsLonLat": list(overlap.bounds)})

    prepared_divisions = {k: prep(v) for k, v in p.items()}
    prepared_districts = {k: prep(v) for k, v in d.items()}
    prepared_india = {k: prep(v) for k, v in india.items()}
    counts = {code: Counter() for code in p}
    overlap_points, outside_points, ambiguous_points = [], [], []
    unresolved, district_issues = [], []
    invalid_settlement_geometry, settlement_india_overlap, settlement_outside_division = [], [], []
    for f in features:
        if f["place_type"] == "administrative_boundary" or f.get("geometry_issue") or not f.get("point"):
            continue
        lat, lon = f["point"]
        point = Point(lon, lat)
        matches = [k for k, v in prepared_divisions.items() if v.covers(point)]
        row = {"identity": f"{f['osm_type']}:{f['osm_id']}", "name": f["name"],
               "point": [lat, lon], "placeType": f["place_type"], "divisions": matches,
               "sourceNames": f.get("name_candidates", {})}
        india_matches = [k for k, v in prepared_india.items() if v.covers(point)]
        if len(matches) != 1:
            (outside_points if not matches else ambiguous_points).append(dict(row, indiaPacks=india_matches))
            continue
        code = matches[0]
        counts[code]["settlements"] += 1
        counts[code][f.get("name_source", "unknown")] += 1
        child_matches = [k for k, v in prepared_districts.items()
                         if districts[k]["division"] == code and v.covers(point)]
        if len(child_matches) != 1:
            district_issues.append(dict(row, districts=child_matches))
        if india_matches:
            overlap_points.append(dict(row, indiaPacks=india_matches))
        if f.get("rings"):
            try:
                poly = polygons(f["rings"], row["identity"])
            except ValueError as error:
                invalid_settlement_geometry.append(dict(row, reason=str(error)))
            else:
                area = km2(poly.difference(p[code]))
                if area > 0:
                    settlement_outside_division.append(dict(row, areaKm2=area))
                for state, polygon in india.items():
                    if poly.intersects(polygon):
                        area = km2(poly.intersection(polygon))
                        if area > 0:
                            settlement_india_overlap.append(dict(row, indiaPack=state, areaKm2=area))
        if f.get("name_source") == "unresolved":
            unresolved.append(dict(row, districts=child_matches))
    return {
        "divisionOverlap": division_overlap, "districtOverlap": district_overlap,
        "districtOutsideParent": outside_parent, "districtGaps": gaps,
        "indiaOverlap": india_overlap, "indiaOverlapPoints": overlap_points,
        "outsideDivisionPoints": outside_points, "ambiguousDivisionPoints": ambiguous_points,
        "districtMembershipIssues": district_issues, "unresolvedNames": unresolved,
        "invalidSettlementGeometry": invalid_settlement_geometry,
        "settlementGeometryOutsideDivision": settlement_outside_division,
        "settlementGeometryIndiaOverlap": settlement_india_overlap,
        "countsByDivision": counts,
        "note": "Diagnostic polygon intersections and point membership only. No clipping, territory decision, publication, or claim of official names."
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=ROOT / "config/countries/bangladesh.json", type=Path)
    parser.add_argument("--identities", default=ROOT / "documentation/reviews/bangladesh-boundary-identities.json", type=Path)
    parser.add_argument("--india-manifest", required=True, type=Path)
    parser.add_argument("--india-assets", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    config = load_country(args.config, allow_draft=True)
    identities = json.loads(args.identities.read_text(encoding="utf-8"))
    if config["countryCode"] != "BD" or config["status"] != "draft" or config["sourceSha256"] != identities["sourceSha256"]:
        parser.error("expected matching SHA-256-pinned Bangladesh draft and identity review")
    source, digest = verified_source(config, progress=True)
    india, references = read_india(args.india_manifest, args.india_assets)
    print("PASS: checksummed published India border packs", flush=True)
    features, skipped = collect_country_features(source, config=config)
    report = audit(features, identities, india)
    report.update(sourceSha256=digest, indiaManifestSha256=sha256(args.india_manifest),
                  indiaReferences=references, skippedRelations=skipped,
                  areaMethod="Approximate km²: square degrees scaled by cosine of centroid latitude")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_suffix(".tmp")
    temp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(args.output)
    print(f"Audit written: {args.output}; no publication", flush=True)


if __name__ == "__main__":
    main()
