#!/usr/bin/env python3
"""Package the pinned, verified AR enrichment review as v5 for local QA.

The current live AR version must be the original v3. Only the candidate's
pack_version changes from 4 to 5; all other data and other manifest entries
are preserved. Not a release approval and never uploads anything.
"""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import integrity, read_db, require, verify_unchanged
from apply_arunachal_review import rows
from audit_india_names import FIELDS, classify, sha256
from enrich_arunachal_habitations import logical_digest
from state_tools import gzip_deterministic, gzip_matches

V3_SHA = "e2d5c185cf142b2459633d3692a91cf8a7f861b65ba04f4059816ba3fc42fab1"
REVIEW_LOGICAL_SHA = "4857ee67400f3e9ef1b6aad544143105af6726efa858e53b1b0fe8697d0deada"
MAPPING_SHA = "4b50695c2a9bc7810191d09d50d8c288288f55679f0b4931b4abdec20bdf2468"
SOURCE_LOGICAL_SHA = "c28b382b47f540a5ca5fbbe05b7c765cee50317e4aa7a9bbce520fbfcc8e2e17"
LABELS = {"named": 2581, "administrative_area": 173, "approximate": 32}
EXPECTED_REPORT = {
    "reviewOnly": True,
    "releaseReady": False,
    "sourceLogicalSha256": SOURCE_LOGICAL_SHA,
    "mappingSha256": MAPPING_SHA,
    "candidateLogicalSha256": REVIEW_LOGICAL_SHA,
    "totalPlaces": 2786,
    "labelCounts": LABELS,
    "nameChanges": 176,
    "existingNamedRowsUnchanged": True,
    "allCoordinatesDistrictsGeometrySchemaUnchanged": True,
    "coordinateChecks": 2563,
    "targetCoordinateChecks": 176,
    "targetOwnRowReturned": 176,
    "exactIdentityResolved": 0,
    "originalUnresolvedIdentityCount": 205,
}


def label_counts(conn):
    def category(name):
        if name.startswith("Administrative area: "):
            return "administrative_area"
        if name.startswith("Approximate nearby: "):
            return "approximate"
        if name == "Locality name unavailable":
            return "placeholder"
        return "named"

    items = rows(conn)
    require(all(not classify(r[f]) for r in items.values() for f in FIELDS),
            "Non-Latin-script text found")
    require(all(r["name"].strip() for r in items.values()), "Empty name")
    require(all(not r["name"].startswith("Administrative area: ") or
                r["name"] == "Administrative area: " + (r["sub_district"] or "")
                for r in items.values()), "Incorrect administrative fallback")
    return dict(Counter(category(r["name"]) for r in items.values()))


def verify_review(candidate, report):
    require(all(report.get(k) == v for k, v in EXPECTED_REPORT.items()),
            "Review report does not match the pinned checkpoint")
    require(sha256(candidate) == report["candidateSha256"],
            "Candidate file does not match its local review report")
    with closing(read_db(candidate)) as conn:
        integrity(conn)
        require(conn.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone() == ("ok",),
                "Review RTree check failed")
        require(logical_digest(conn) == REVIEW_LOGICAL_SHA, "Review logical checksum mismatch")
        meta = dict(conn.execute("SELECT key,value FROM pack_meta"))
        require(meta.get("schema_version") == "3" and meta.get("pack_id") == "AR" and
                meta.get("pack_version") == "4", "Wrong review pack metadata")
        require(label_counts(conn) == LABELS, "Unexpected display categories")
        require(conn.execute("SELECT COUNT(*) FROM place_geometry").fetchone()[0] == 380,
                "Unexpected geometry count")


def run(release_dir, candidate, candidate_report, output_dir):
    release_dir, candidate, candidate_report, output_dir = map(
        lambda p: Path(p).resolve(), (release_dir, candidate, candidate_report, output_dir)
    )
    require(not output_dir.exists(), "Choose a fresh output directory")
    manifest_path, archive_path = release_dir / "manifest.json", release_dir / "AR.db.gz"
    manifest_sha = sha256(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    require(manifest.get("schemaVersion") == 2, "Wrong manifest schema")
    entries = [p for p in manifest["packs"] if p["id"] == "AR"]
    require(len(entries) == 1, "Expected exactly one AR entry")
    entry = entries[0]
    require(entry["version"] == 3 and entry["sha256"] == V3_SHA,
            "Live AR entry is not the pinned v3 baseline. Stop and inspect.")
    require(entry["compressedBytes"] == archive_path.stat().st_size and
            sha256(archive_path) == V3_SHA, "Published AR archive mismatch")
    report = json.loads(candidate_report.read_text(encoding="utf-8"))
    verify_review(candidate, report)
    print("[25%] Original v3 baseline and independently reproduced review verified", flush=True)
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ar-v5-qa-", dir=output_dir.parent) as tmp:
        stage = Path(tmp) / "package"
        stage.mkdir()
        packed_db = stage / "AR.db"
        shutil.copyfile(candidate, packed_db)
        with closing(read_db(candidate)) as before, closing(sqlite3.connect(packed_db)) as after:
            with after:
                require(after.execute("UPDATE pack_meta SET value='5' WHERE key='pack_version' AND value='4'").rowcount == 1,
                        "Version metadata update failed")
            integrity(after)
            require(after.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone() == ("ok",),
                    "Package RTree check failed")
            verify_unchanged(before, after, {}, 5)
            require(label_counts(after) == LABELS, "Display categories changed")
            result_logical = logical_digest(after)
        subprocess.run([sys.executable, str(Path(__file__).with_name("validate_geographic_pack.py")),
                        str(packed_db), "--expected-pack-id", "AR",
                        "--expected-state-code", "IN-AR"], check=True)
        print("[65%] Only pack version changed; all rows, geometry and indexes verified", flush=True)
        archive = stage / "AR.db.gz"
        gzip_deterministic(packed_db, archive)
        require(gzip_matches(packed_db, archive), "Gzip round-trip failed")
        entry.update(version=5, sha256=sha256(archive), compressedBytes=archive.stat().st_size,
                     uncompressedBytes=packed_db.stat().st_size)
        manifest["generatedAt"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        original = json.loads(manifest_path.read_text(encoding="utf-8"))
        require(sha256(manifest_path) == manifest_sha and sha256(archive_path) == V3_SHA,
                "Baseline changed during packaging")
        require([p for p in original["packs"] if p["id"] != "AR"] ==
                [p for p in manifest["packs"] if p["id"] != "AR"],
                "Another pack entry changed")
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        result = {
            "packId": "AR", "sourceVersion": 3, "candidateVersion": 5,
            "qaOnly": True, "releaseReady": False, "releasePublished": False,
            "sourceSha256": V3_SHA, "sourceManifestSha256": manifest_sha,
            "reviewLogicalSha256": REVIEW_LOGICAL_SHA,
            "candidateLogicalSha256": result_logical,
            "candidateDbSha256": sha256(packed_db), "candidateArchiveSha256": entry["sha256"],
            "totalPlaces": 2786, "geometryRows": 380, "labelCounts": LABELS,
            "unavailableNamePlaceholders": 0, "originalUnresolvedIdentityCount": 205,
            "coordinateChecksInPinnedReview": 2563, "targetOwnRowReturned": 176,
            "onlyPackVersionChangedFromReview": True, "otherManifestEntriesUnchanged": True,
            "geographicValidatorPassed": True, "gzipRoundTripPassed": True,
            "remainingReleaseGates": ["source provenance and redistribution-rights review",
                                      "on-device update and display verification",
                                      "maintainer approval and fresh live baseline recheck"],
        }
        (stage / "package-report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        stage.rename(output_dir)
    print("[100%] AR v5 QA package created; nothing published", flush=True)
    print(json.dumps(result, indent=2), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("release-dir", "candidate", "candidate-report", "output-dir"):
        parser.add_argument("--" + flag, required=True, type=Path)
    a = parser.parse_args()
    run(a.release_dir, a.candidate, a.candidate_report, a.output_dir)


if __name__ == "__main__":
    main()
