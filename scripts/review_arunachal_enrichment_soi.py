#!/usr/bin/env python3
"""Read-only comparison of experimental PMGSY settlements with SOI village polygons."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import zipfile

SOI_SHA = "1eaa54b0b4e2ec9813d569d1ef50de98dd89ed9a38d4f25a63b03b1dd32a02db"
SOI_REFERENCE = "https://nwdp.nwic.gov.in/dataset/village-boundary/resource/e47e23ab-7f6a-432a-8218-aa7e778e170c"
LOGICAL_SHA = "b54f22654c02ecbcc9ce382ab5edb4841861ad4df876de74687e02142bdc7d92"
EXPECTED_COUNT = 1589
FIELDS = ("id", "name", "latitude", "longitude", "district", "sub_district",
          "lgdVillageCode", "pmgsyHabitationId", "nearestPreviousId",
          "nearestPreviousDistanceMetres", "reviewStatus")


def norm(name):
    return "".join(c for c in str(name).casefold() if c.isalnum())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(row):
    return tuple(float(row[k]) if k in ("latitude", "longitude", "nearestPreviousDistanceMetres")
                 else str(row[k]) for k in FIELDS)


def verify_register(report, register):
    with register.open(encoding="utf-8", newline="") as f:
        saved = list(csv.DictReader(f))
    rows = report["additions"]
    require(report["packId"] == "AR" and report["experimental"] is True
            and report["releaseReady"] is False
            and report["sourceV4LogicalSha256"] == LOGICAL_SHA
            and report["newSettlementCount"] == len(rows) == len(saved) == EXPECTED_COUNT
            and report["oldSettlementCoordinateChecks"] == 2338
            and report["existingRowsAndGeometryUnchanged"] is True,
            "Unexpected enrichment report")
    require(len({str(r["id"]) for r in rows}) == len(rows), "Duplicate report IDs")
    require(sorted(map(canonical, rows)) == sorted(map(canonical, saved)),
            "Rebuilt candidate records differ from the committed reference register")
    return rows


def is_named(p):
    code = str(p.get("vlcode", "")).strip()
    name = str(p.get("village", "")).strip()
    return (code.isdigit() and int(code) not in (0, 999999) and bool(name)
            and norm(name) not in ("datapartiallyavailable", "datanotavailable", "unknown", "unnamed", "na"))


def classify(row, containing, same_code, distances):
    code, name = str(row["lgdVillageCode"]), norm(row["name"])
    named_hits = [p for p in containing if is_named(p)]
    matching_hits = [p for p in named_hits if str(p["vlcode"]).strip() == code]
    other_hits = [p for p in named_hits if str(p["vlcode"]).strip() != code]
    if matching_hits and other_hits:
        return "overlapping_named_polygons"
    if matching_hits:
        return ("matching_code_and_name_contains" if all(norm(p["village"]) == name for p in matching_hits)
                else "matching_code_name_difference_contains")
    if other_hits:
        return "different_named_polygon_contains"
    if same_code:
        return "matching_code_nearby_150m" if min(distances) <= 150 else "matching_code_farther_than_150m"
    return "code_missing_placeholder_contains" if containing else "code_missing_no_polygon"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for arg in ("enrichment-report", "candidate-register", "soi-zip", "output"):
        ap.add_argument("--" + arg, type=Path, required=True)
    a = ap.parse_args()
    require(not a.output.exists(), "Choose a new report output path")
    report = json.loads(a.enrichment_report.read_text(encoding="utf-8"))
    rows = verify_register(report, a.candidate_register)
    print(f"[10%] Verified all {len(rows)} additions against committed register", flush=True)
    require(hashlib.sha256(a.soi_zip.read_bytes()).hexdigest() == SOI_SHA,
            "Unexpected Survey of India archive checksum")
    from pyproj import Transformer
    from shapely.geometry import Point, shape
    from shapely.strtree import STRtree

    with zipfile.ZipFile(a.soi_zip) as z:
        data = json.loads(z.read("vb_soi_ar.GeoJSON"))
    require(data.get("crs", {}).get("properties", {}).get("name") == "urn:ogc:def:crs:EPSG::7755",
            "Unexpected SOI coordinate reference system")
    require(len(data["features"]) == 5803, "Unexpected SOI feature count")
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:7755", always_xy=True)
    polys, props, by_code = [], [], defaultdict(list)
    skipped = 0
    for f in data["features"]:
        p = f["properties"]
        require(str(p.get("stcode", "")).strip() == "12" and p.get("country") == "India",
                "Unexpected SOI state/country")
        if not f.get("geometry"):
            skipped += 1
            continue
        g = shape(f["geometry"])
        if g.is_empty or not g.is_valid or g.geom_type not in ("Polygon", "MultiPolygon"):
            skipped += 1
            continue
        i = len(polys)
        polys.append(g)
        props.append({k: p.get(k) for k in ("id", "village", "vlcode", "district", "subdistric")})
        if is_named(p):
            by_code[str(p["vlcode"]).strip()].append(i)
    require(bool(polys), "No usable SOI polygons")
    tree = STRtree(polys)
    print(f"[25%] Indexed {len(polys)} usable SOI village polygons; skipped {skipped}", flush=True)
    result, counts = [], Counter()
    for i, row in enumerate(rows, 1):
        point = Point(*transformer.transform(row["longitude"], row["latitude"]))
        hits = sorted(int(j) for j in tree.query(point, predicate="intersects"))
        same = by_code.get(str(row["lgdVillageCode"]), [])
        distances = [polys[j].distance(point) for j in same]
        status = classify(row, [props[j] for j in hits], same, distances)
        counts[status] += 1
        result.append({"id": row["id"], "name": row["name"], "latitude": row["latitude"],
                       "longitude": row["longitude"], "lgdVillageCode": row["lgdVillageCode"],
                       "district": row["district"], "subdistrict": row["sub_district"],
                       "status": status, "containingPolygons": [props[j] for j in hits],
                       "matchingCodePolygons": [{**props[j], "distanceMetres": round(d, 2)}
                                                for j, d in zip(same, distances)]})
        if i % 200 == 0 or i == len(rows):
            print(f"[{25+int(70*i/len(rows))}%] Reviewed {i}/{len(rows)}", flush=True)
    require(sum(counts.values()) == len(rows), "SOI result accounting mismatch")
    output = {"reviewOnly": True, "registerMatches": True, "source": SOI_REFERENCE,
              "sourceSha256": SOI_SHA, "sourceFeatures": len(data["features"]),
              "usablePolygons": len(polys), "skippedPolygons": skipped, "recordsChecked": len(rows),
              "summary": dict(sorted(counts.items())),
              "warning": "Village-polygon overlap corroborates administrative association, not precise habitation identity. No database or release changed.",
              "records": result}
    a.output.write_text(json.dumps(output, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("[100%] SOI review completed; no database changed.", flush=True)
    print(json.dumps(output["summary"], indent=2))


if __name__ == "__main__":
    main()
