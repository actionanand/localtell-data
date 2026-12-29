#!/usr/bin/env python3
"""Export current targeted screening evidence without rescanning or modifying packs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_jsonl(path):
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def collect(root, manifest):
    summary_path = root / "india-screening-summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    manifest_sha = sha256(manifest)
    require(summary["sourceManifestSha256"] == manifest_sha, "Scan does not match manifest")
    require(summary["complete"] and summary["topologyChecked"] and not summary["errors"],
            "Incomplete scan or missing topology check")
    entries = {p["id"]: p for p in json.loads(manifest.read_text(encoding="utf-8"))["packs"]}
    require(len(entries) == summary["packCount"] == summary["screenedPackCount"] == 36,
            "Expected all 36 Indian packs")
    require(set(entries) == {p["packId"] for p in summary["packs"]},
            "Pack inventory mismatch")
    rows, outside, coincident = [], [], []
    counts, reasons = Counter(), Counter()
    inputs = {}
    for p in summary["packs"]:
        code = p["packId"]
        require(entries[code]["sha256"] == p["sourceSha256"] and
                entries[code]["version"] == p["sourceVersion"], f"{code}: stale pack")
        folder = root / code
        candidate_path = folder / "review-candidates.jsonl"
        coverage_path = folder / "coverage-candidates.jsonl"
        duplicate_path = folder / "duplicate-candidates.jsonl"
        data = list(read_jsonl(candidate_path))
        require(len(data) == p["priorityRecordCount"], f"{code}: priority count differs")
        require(len({r["record"]["id"] for r in data}) == len(data), f"{code}: duplicate IDs")
        require(all(r["packId"] == code for r in data), f"{code}: candidate pack differs")
        pc = Counter(k for r in data for k in r["flags"] if k != "coverageReview")
        require(all(pc[k] == p["categoryCounts"].get(k, 0) for k in
                    ("nameReview", "hierarchyReview", "structureReview")),
                f"{code}: category counts differ")
        rows.extend(data)
        counts.update(pc)
        reasons.update(k + ":" + v for r in data for k, vs in r["flags"].items() for v in vs
                       if k != "coverageReview")
        missing = [r for r in read_jsonl(coverage_path)
                   if "outside_stored_state_polygon" in r["flags"].get("coverageReview", [])]
        missing += [r for r in data if "outside_stored_state_polygon" in
                    r["flags"].get("coverageReview", [])]
        require(len(missing) == p["reasonCounts"].get("coverageReview:outside_stored_state_polygon", 0),
                f"{code}: outside-state count differs")
        outside.extend(missing)
        groups = [g for g in read_jsonl(duplicate_path)
                  if g["kind"] == "coincident_settlement_coordinates"]
        require(len(groups) == p["coincidentCoordinateGroups"], f"{code}: coincident count differs")
        coincident.extend(dict(g, packId=code) for g in groups)
        inputs[code] = {path.name: sha256(path) for path in
                        (candidate_path, coverage_path, duplicate_path)}
    return {
        "sourceManifestSha256": manifest_sha,
        "screeningSummarySha256": sha256(summary_path),
        "rows": rows, "coverageOutsideState": outside, "coincidentGroups": coincident,
        "priorityRowCount": len(rows), "categoryCounts": dict(counts),
        "reasonCounts": dict(reasons), "inputFileSha256": inputs, "reviewOnly": True,
        "databaseModified": False,
        "note": "Candidates only; do not remove or rename without evidence. Coverage-only gaps "
                "other than outside-state exceptions are excluded from this focused export."
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--screening-dir", required=True, type=Path)
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    result = collect(args.screening_dir, args.manifest)
    # Exclusive creation prevents accidental replacement of an existing report.
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({k: result[k] for k in ("sourceManifestSha256", "screeningSummarySha256",
                                            "priorityRowCount", "categoryCounts", "reasonCounts")},
                     indent=2))
    print("Outside-state coverage exceptions:", len(result["coverageOutsideState"]))
    print("Coincident coordinate groups:", len(result["coincidentGroups"]))
    print("Read-only evidence:", args.output)


if __name__ == "__main__":
    main()
