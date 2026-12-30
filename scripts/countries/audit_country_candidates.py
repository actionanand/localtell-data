#!/usr/bin/env python3
"""Read-only settlement naming and point membership audit of a pinned draft source.

This is preliminary: it does not establish full polygon containment, country
sovereignty, lower-level completeness, or permission to publish.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from build_country_geographic_pack import collect_country_features
from country_tools import load_country, paths, verified_source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    config = load_country(args.config, allow_draft=True)
    if config.get("status") != "draft" or not config.get("sourceSha256"):
        parser.error("a pinned draft config is required")
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union
    from shapely.prepared import prep
    source, digest = verified_source(config, progress=True)
    root, _, _, _ = paths(config)
    features, skipped = collect_country_features(source, config=config)
    prefix = config["countryCode"] + "-"
    level = config["hierarchy"]["packBoundaryAdminLevel"]
    extents, unusable = {}, {}
    for feature in features:
        code = feature.get("iso") or ""
        if feature.get("admin_level") != level or not code.startswith(prefix):
            continue
        if code in extents or code in unusable:
            raise ValueError(f"duplicate candidate code: {code}")
        if not feature.get("rings") or feature.get("geometry_issue"):
            unusable[code] = feature.get("geometry_issue") or "no rings"
            continue
        polygon = unary_union([Polygon([(lon, lat) for lat, lon in ring]) for ring in feature["rings"]])
        if not polygon.is_valid:
            unusable[code] = "invalid polygon"
            continue
        extents[code] = (polygon.bounds, prep(polygon))
    counts = {code: Counter() for code in extents}
    unresolved, ambiguous, outside = [], [], Counter()
    for feature in features:
        if feature["place_type"] == "administrative_boundary" or not feature.get("point") or feature.get("geometry_issue"):
            continue
        lat, lon = feature["point"]
        point = Point(lon, lat)
        matches = [code for code, (b, polygon) in extents.items()
                   if b[0] <= lon <= b[2] and b[1] <= lat <= b[3] and polygon.covers(point)]
        record = {"identity": f"{feature['osm_type']}:{feature['osm_id']}",
                  "name": feature["name"], "point": [lat, lon], "sourceNames": feature.get("name_candidates")}
        if len(matches) != 1:
            outside[len(matches)] += 1
            if matches:
                ambiguous.append(dict(record, packs=matches))
            continue
        code = matches[0]
        counts[code]["settlement"] += 1
        counts[code][feature.get("name_source", "unknown")] += 1
        if feature.get("name_source") == "unresolved":
            unresolved.append(dict(record, pack=code))
    report = {
        "countryCode": config["countryCode"], "sourceSha256": digest,
        "candidateCounts": counts, "outsideOrAmbiguous": outside,
        "unresolved": unresolved, "ambiguous": ambiguous, "unusable": unusable,
        "topLevelUsable": len(extents), "topLevelCandidates": len(extents) + len(unusable),
        "skippedRelations": skipped,
        "note": "Point-membership review only; no publication or territorial validation."
    }
    target = root / "inspection" / "candidate-name-audit.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)
    print(f"{target}: {len(extents)} usable candidate extents, {len(unresolved)} unresolved names, {len(ambiguous)} ambiguous points; no publication")


if __name__ == "__main__":
    main()
