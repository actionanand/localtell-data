#!/usr/bin/env python3
"""Inspect a verified OSM extract without needing finalized pack identities."""
import argparse
import datetime
import json
from collections import Counter
from pathlib import Path

from country_tools import load_country, paths, verified_source
from build_country_geographic_pack import collect_country_features
from build_geographic_pack import interior_point, point_in_feature


def summarize(features, config):
    levels = config["hierarchy"]
    packs = [f for f in features if f.get("admin_level") == levels["packBoundaryAdminLevel"] and f.get("rings")]
    ids = Counter((f.get("admin_level"), f.get("iso")) for f in features if f.get("iso"))
    records = []
    for f in features:
        tags = f.get("tags", {})
        points = [interior_point(ring) for ring in f.get("rings", [])]
        parents = []
        if f.get("admin_level") == levels["districtAdminLevel"] and points and all(points):
            parents = [{"osmType": parent.get("osm_type"), "osmId": parent.get("osm_id"), "name": parent.get("name"), "code": parent.get("iso")}
                       for parent in packs if all(point_in_feature(point, parent) for point in points)]
        records.append({
            "osmType": f.get("osm_type"), "osmId": f.get("osm_id"), "adminLevel": f.get("admin_level"),
            "name": f.get("name"), "identifiers": {key: val for key, val in tags.items() if key.startswith(("ISO", "ref", "wikidata"))},
            "names": {key: val for key, val in tags.items() if key == "name" or key.startswith(("name:", "official_name", "alt_name"))},
            "configuredCode": f.get("iso"), "duplicateCodeAtLevel": bool(f.get("iso") and ids[(f.get("admin_level"), f.get("iso"))] > 1),
            "outerRingCount": len(points), "geometryIssue": f.get("geometry_issue") or ("no area geometry" if not points or not all(points) else None),
            "representativePoint": f.get("point"), "parentCandidates": parents,
        })
    records.sort(key=lambda r: (int(r["adminLevel"]), r["osmType"] or "", r["osmId"] or 0))
    return {"countsByAdminLevel": dict(sorted(Counter(r["adminLevel"] for r in records).items())),
            "boundaries": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    config = load_country(args.config, allow_draft=True)
    pbf, digest = verified_source(config)
    root, _, _, _ = paths(config)
    report_dir = root / "inspection"
    report_dir.mkdir(parents=True, exist_ok=True)
    print(f"Inspecting verified source: {pbf}", flush=True)
    features, skipped = collect_country_features(pbf, config=config, discovery=True)
    report = summarize(features, config)
    report.update(countryCode=config["countryCode"], sourceUrl=config["source"]["url"],
                  sourceSha256=digest, sourceBytes=pbf.stat().st_size,
                  inspectedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), unusableRelations=skipped)
    target = report_dir / "discovery.json"
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)
    print("Administrative feature counts (including foreign/obsolete candidates):")
    for level, count in report["countsByAdminLevel"].items():
        print(f"  admin_level={level}: {count}")
    print("Candidate pack boundaries:")
    for record in report["boundaries"]:
        if record["adminLevel"] == config["hierarchy"]["packBoundaryAdminLevel"]:
            print(f"  {record['osmType']}:{record['osmId']} | {record['configuredCode']} | {record['name']} | {record['geometryIssue'] or 'outer rings assembled'}")
    print(f"Source SHA256: {digest}\nDiscovery report: {target}")
    print("Review identities, parent candidates, borders and geometry; discovery does not finalize a country.")


if __name__ == "__main__":
    main()
