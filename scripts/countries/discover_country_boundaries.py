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
from country_progress import ByteProgress, reporter


def summarize(features, config, progress=None):
    levels = config["hierarchy"]
    packs = [f for f in features if f.get("admin_level") == levels["packBoundaryAdminLevel"] and f.get("rings")]
    ids = Counter((f.get("admin_level"), f.get("iso")) for f in features if f.get("iso"))
    records = []
    meter=ByteProgress("Reviewing boundaries",len(features),unit="boundaries") if progress else None
    for index,f in enumerate(features,1):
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
        if meter: meter.update(index)
    records.sort(key=lambda r: (int(r["adminLevel"]), r["osmType"] or "", r["osmId"] or 0))
    return {"countsByAdminLevel": dict(sorted(Counter(r["adminLevel"] for r in records).items())),
            "boundaries": records}


def compact_report(report, config):
    """Keep named administrative objects, not thousands of member line segments."""
    prefix = config["countryCode"] + "-"
    levels = config["hierarchy"]
    records = report["boundaries"]
    def relevant(r):
        return (r.get("osmType") == "relation" or r.get("outerRingCount",0) > 0 or
                (r.get("configuredCode") or "").startswith(prefix))
    pack_candidates = [r for r in records if r["adminLevel"] == levels["packBoundaryAdminLevel"] and relevant(r)]
    district_candidates = [r for r in records if r["adminLevel"] == levels["districtAdminLevel"] and relevant(r)]
    provinces = [r for r in pack_candidates if (r.get("configuredCode") or "").startswith(prefix)]
    # Keep all named district relations, including invalid and unmapped candidates.
    # No automated declaration of country membership or coverage.
    districts = [r for r in district_candidates if r.get("name") or r.get("configuredCode") or r.get("parentCandidates")]
    return {"countryCode":report["countryCode"],"sourceSha256":report["sourceSha256"],
            "sourceBytes":report.get("sourceBytes"),"inspectedAt":report.get("inspectedAt"),
            "expectedPackCount":config.get("expectedPackCount"),"expectedDistrictCount":config.get("expectedDistrictCount"),
            "countryCodePackCandidates":provinces,"otherPackCandidates":[r for r in pack_candidates if r not in provinces],
            "districtCandidates":districts,"note":"Candidate membership and representative-point parent assignments require manual review."}


def write_report(target, value):
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--summary-only", action="store_true", help="reuse existing discovery report; no OSM scan")
    args = parser.parse_args()
    config = load_country(args.config, allow_draft=True)
    root, _, _, _ = paths(config)
    report_dir = root / "inspection"
    report_dir.mkdir(parents=True, exist_ok=True)
    target = report_dir / "discovery.json"
    progress = reporter(config)
    if args.summary_only:
        print(f"Reusing existing report: {target}", flush=True)
        report = json.loads(target.read_text(encoding="utf-8"))
        if report["countryCode"] != config["countryCode"]:
            raise ValueError("discovery report belongs to another country")
    else:
        pbf, digest = verified_source(config, progress=True)
        print(f"Inspecting verified source: {pbf}", flush=True)
        features, skipped = collect_country_features(pbf, progress=progress, config=config, discovery=True)
        with progress.phase("Reviewing administrative boundaries"):
            report = summarize(features, config, progress)
        report.update(countryCode=config["countryCode"], sourceUrl=config["source"]["url"],
                      sourceSha256=digest, sourceBytes=pbf.stat().st_size,
                      inspectedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), unusableRelations=skipped)
        with progress.phase("Writing discovery report"):
            write_report(target, report)
    summary = compact_report(report, config)
    compact_path = report_dir / "discovery-summary.json"
    write_report(compact_path, summary)
    print("Country-coded pack candidates:")
    for record in summary["countryCodePackCandidates"]:
        print(f"  {record['osmType']}:{record['osmId']} | {record['configuredCode']} | {record['name']} | {record['geometryIssue'] or 'outer rings assembled'}")
    print(f"District candidates for review: {len(summary['districtCandidates'])}")
    print(f"Source SHA256: {report['sourceSha256']}\nFull report: {target}\nCompact report: {compact_path}")
    print("Review the compact report before finalizing the configuration.")


if __name__ == "__main__":
    main()
