#!/usr/bin/env python3
"""Stage a schema-v3 AR v4 candidate, retaining unverified settlement geometry."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_arunachal_review import run as build_review, rows
from apply_india_name_corrections import integrity, progress, read_db, require, verify_unchanged
from audit_india_names import COLUMNS, FIELDS, classify
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import SETTLEMENT_TYPES, parse_ring, contains

PLACEHOLDER = "Locality name unavailable"
VERSION = 4


def reconcile(before, ledger, review):
    current = rows(before)
    missing = {i: r for i, r in current.items() if any(classify(r[f]) for f in FIELDS)}
    require(ledger["packId"] == "AR" and ledger["sourceVersion"] == 3 and
            ledger["sourceSha256"] == review["sourceSha256"] and ledger["reviewOnly"] is True,
            "Wrong review ledger baseline")
    items = ledger["records"]
    by_id = {r["id"]: r for r in items}
    require(len(by_id) == len(items), "Duplicate ledger ID")
    pending = {i for i, r in by_id.items() if r["reviewCategory"] in ("pending_bhuvan", "deferred_unresolved")}
    approximate = {i for i, r in by_id.items() if r["reviewCategory"] == "approximate_exact_identity_pending"}
    require(pending == set(missing) and approximate == {r["id"] for r in review["approximateNames"]} and
            pending | approximate == set(by_id), "Ledger does not exactly match review")
    for i in pending:
        row = current[i]
        require(all(row[k] == by_id[i][k] for k in COLUMNS) and
                row["place_type"] in SETTLEMENT_TYPES and row["admin_level"] is None and
                classify(row["name"]) and not any(classify(row[f]) for f in FIELDS if f != "name"),
                f"Unsafe placeholder or identity mismatch: {i}")
    for i in approximate:
        require(current[i]["name"] == by_id[i]["currentDisplayName"] and
                current[i]["name"].startswith("Approximate nearby: ") and
                all(current[i][k] == by_id[i][k] for k in COLUMNS if k != "name"),
                f"Approximate identity mismatch: {i}")
    return {i: PLACEHOLDER for i in pending}


def apply_placeholders(before, after, ledger, review):
    replacements = reconcile(before, ledger, review)
    with after:
        for i, name in replacements.items():
            require(after.execute("UPDATE place SET name=? WHERE id=?", (name, i)).rowcount == 1,
                    f"Placeholder write failed: {i}")
        require(after.execute("UPDATE pack_meta SET value='4' WHERE key='pack_version' AND value='3'").rowcount == 1,
                "Pack version update failed")
    integrity(after)
    verify_unchanged(before, after, replacements, VERSION)
    require(all(not classify(r[f]) for r in rows(after).values() for f in FIELDS),
            "English-script audit failed")
    return replacements


def lookup(db, lat, lon):
    result = subprocess.check_output([sys.executable, str(Path(__file__).with_name("test_locality_lookup.py")),
                                      str(db), "--lat", str(lat), "--lon", str(lon)], text=True)
    return dict(line.split(": ", 1) for line in result.splitlines() if ": " in line)


def coordinate_regressions(preview, candidate, ledger, mapping):
    points = {(r["latitude"], r["longitude"]) for r in ledger["records"]}
    points.update((c["original"]["latitude"], c["original"]["longitude"]) for c in mapping["nameChanges"])
    points.update((c["original"]["latitude"], c["original"]["longitude"]) for c in mapping["districtChanges"])
    # Independent known out-of-state city coordinates.
    outside = {(26.1445, 91.7362), (27.4728, 94.9120), (25.9091, 93.7266)}
    points.update(outside)
    # Fixed in-state samples plus points straddling the actual stored state extent.
    inside = {(27.0844, 93.6053), (27.586, 91.8594), (28.147, 95.325)}
    points.update(inside)
    with closing(read_db(preview)) as conn:
        rings = [parse_ring(r[0]) for r in conn.execute("""SELECT g.geometry FROM place_geometry g
              JOIN place p ON p.id=g.place_id WHERE p.place_type='administrative_boundary' AND p.admin_level='4'""")]
    for ring in rings:
        step = max(1, len(ring)//12)
        for lat, lon in ring[::step]:
            points.update((lat+dlat,lon+dlon) for dlat,dlon in ((0.001,0),(-0.001,0),(0,0.001),(0,-0.001)))
    stats = {"points": len(points), "placeholderResults": 0, "polygonResults": 0, "nearestResults": 0, "outsideResults": 0}
    for i, (lat, lon) in enumerate(sorted(points), 1):
        old, new = lookup(preview, lat, lon), lookup(candidate, lat, lon)
        expected = dict(old)
        if classify(expected.get("name")):
            expected["name"] = PLACEHOLDER
        require(new == expected, f"Unexpected lookup change at {(lat,lon)}: {old} -> {new}")
        method = new.get("resolution_method")
        require(method in ("outside_pack", "polygon", "nearest_place_fallback"), f"Unresolved lookup at {(lat,lon)}")
        require((method != "outside_pack") == any(contains(ring,lat,lon) for ring in rings), "Extent lookup mismatch")
        require((lat,lon) not in outside or method == "outside_pack", "Outside state incorrectly accepted")
        require((lat,lon) not in inside or method != "outside_pack", "Known inside state rejected")
        require(all(not classify(new.get(f)) for f in FIELDS), "Non-Latin name leaked in lookup")
        stats["placeholderResults"] += new.get("name") == PLACEHOLDER
        stats[{"polygon":"polygonResults","nearest_place_fallback":"nearestResults","outside_pack":"outsideResults"}[method]] += 1
        if i % 50 == 0 or i == len(points):
            progress(50 + 40*i//len(points), f"Coordinate regressions {i}/{len(points)}")
    return stats


def run(release_dir, mapping_path, ledger_path, output_dir):
    release_dir, mapping_path, ledger_path, output_dir = map(lambda p: Path(p).resolve(),
                                                           (release_dir,mapping_path,ledger_path,output_dir))
    require(not output_dir.exists(), "Choose a fresh output directory")
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ar-v4-stage-", dir=output_dir.parent) as tmp:
        root = Path(tmp)
        review_dir = root / "review"
        review = build_review(release_dir, mapping_path, review_dir)
        stage = root / "candidate"
        stage.mkdir()
        preview, candidate = review_dir/"AR-review.db", stage/"AR.db"
        shutil.copyfile(preview, candidate)
        progress(45, "Apply only the approved unknown-name placeholder; no settlement rows removed")
        with closing(read_db(preview)) as before, closing(sqlite3.connect(candidate)) as after:
            replacements = apply_placeholders(before, after, ledger, review)
            geometry = after.execute("SELECT COUNT(*) FROM place_geometry").fetchone()[0]
        subprocess.run([sys.executable, str(Path(__file__).with_name("validate_geographic_pack.py")),
                        str(candidate), "--expected-pack-id", "AR", "--expected-state-code", "IN-AR"], check=True)
        stats = coordinate_regressions(preview, candidate, ledger, mapping)
        with closing(read_db(preview)) as before, closing(read_db(candidate)) as after:
            verify_unchanged(before, after, replacements, VERSION)
        progress(92, "Packaging candidate, preserving all other manifest entries")
        archive = stage/"AR.db.gz"
        gzip_deterministic(candidate, archive)
        require(gzip_matches(candidate, archive), "Gzip round-trip failed")
        manifest = json.loads((release_dir/"manifest.json").read_text(encoding="utf-8"))
        entry = next(p for p in manifest["packs"] if p["id"] == "AR")
        entry.update(version=VERSION, sha256=sha256(archive), compressedBytes=archive.stat().st_size,
                     uncompressedBytes=candidate.stat().st_size)
        manifest["generatedAt"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        (stage/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")
        report = {"packId":"AR", "sourceVersion":3, "candidateVersion":VERSION,
                  "sourceSha256":review["sourceSha256"],"sourceManifestSha256":sha256(release_dir/"manifest.json"),
                  "candidateSha256":entry["sha256"], "records":review["records"], "geometryRows":geometry,
                  "nameChanges":review["nameChanges"],"exactNameChanges":review["exactNameChanges"],
                  "approximateNameChanges":review["approximateNameChanges"],"districtChanges":review["districtChanges"],
                  "previouslyReviewedBoundaryRemoval":review["removedBoundaryId"],
                  "placeholderCount":len(replacements),"placeholderIds":sorted(replacements),
                  "placeholderLabel":PLACEHOLDER, "additionalRowsOrGeometryRemoved":0,
                  "existingEnglishNamesUnchanged":True,"englishScriptAuditPassed":True,"geographicValidatorPassed":True,
                  "lookupRegressions":stats,"releasePublished":False}
        (stage/"name-correction-report.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
        stage.rename(output_dir)
    progress(100, "Candidate ready; no release uploaded")
    print(json.dumps({k:v for k,v in report.items() if k != "placeholderIds"},indent=2))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("release-dir","mapping","ledger","output-dir"):
        parser.add_argument("--"+flag,required=True,type=Path)
    args=parser.parse_args()
    run(args.release_dir,args.mapping,args.ledger,args.output_dir)
