#!/usr/bin/env python3
"""Stage approved native-only settlement-name changes for one published India pack."""
import argparse
from contextlib import closing
import datetime
import gzip
import itertools
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from audit_india_names import COLUMNS, classify
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import SETTLEMENT_TYPES, contains, parse_ring


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_db(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def progress(percent, message):
    print(f"[{percent:3d}%] {message}", flush=True)


def integrity(conn):
    require(conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity check failed")
    require(not conn.execute("PRAGMA foreign_key_check").fetchall(), "Foreign key check failed")


def verify_unchanged(before, after, replacements, version):
    """Compare schema and complete logical table contents, including RTree shadows."""
    schema = "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
    objects = before.execute(schema).fetchall()
    require(objects == after.execute(schema).fetchall(), "Schema changed")
    sentinel = object()
    for kind, table, _, _ in objects:
        if kind != "table":
            continue
        ident = '"' + table.replace('"', '""') + '"'
        columns = [row[1] for row in before.execute(f"PRAGMA table_info({ident})")]
        query = f"SELECT * FROM {ident} ORDER BY " + ",".join(str(i + 1) for i in range(len(columns)))
        # place and metadata have unique first (key) columns; sort the unchanged
        # tables by all columns so multiplicity and every value are compared.
        for old, actual in itertools.zip_longest(before.execute(query), after.execute(query), fillvalue=sentinel):
            require(old is not sentinel and actual is not sentinel, f"Row count changed: {table}")
            expected = list(old)
            if table == "place" and old[columns.index("id")] in replacements:
                expected[columns.index("name")] = replacements[old[columns.index("id")]]
            if table == "pack_meta" and old[columns.index("key")] == "pack_version":
                expected[columns.index("value")] = str(version)
            require(tuple(expected) == actual, f"Unexpected data change in {table}: key {old[0]}")


def run(release_dir, mapping_path, output_dir):
    release_dir, mapping_path, output_dir = (Path(p).resolve() for p in (release_dir, mapping_path, output_dir))
    require(not output_dir.exists(), "Choose a new output directory")
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    pack = mapping["packId"]
    require(re.fullmatch(r"[A-Z]{2}", pack) is not None, "Invalid India pack ID")
    manifest_path = release_dir / "manifest.json"
    require(sha256(manifest_path) == mapping["sourceManifestSha256"], "Source manifest differs from reviewed audit")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    require(manifest.get("schemaVersion") == 2, "Expected India manifest schema 2")
    entries = [entry for entry in manifest["packs"] if entry["id"] == pack]
    require(len(entries) == 1, "Expected one manifest entry")
    entry = entries[0]
    version = mapping["sourceVersion"]
    require(entry["version"] == version and entry["sha256"] == mapping["sourceSha256"], "Source pack version/hash differs from reviewed audit")
    source = release_dir / f"{pack}.db.gz"
    progress(0, f"Verifying published {pack} v{version}")
    require(source.stat().st_size == entry["compressedBytes"] and sha256(source) == entry["sha256"], "Source archive mismatch")
    require(mapping["changes"], "No approved changes")
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".india-name-stage-", dir=output_dir.parent) as tmp:
        root = Path(tmp)
        stage = root / "candidate"
        stage.mkdir()
        original, candidate = root / "baseline.db", stage / f"{pack}.db"
        with gzip.open(source, "rb") as inp, original.open("wb") as out:
            shutil.copyfileobj(inp, out)
        require(original.stat().st_size == entry["uncompressedBytes"], "Uncompressed size mismatch")
        shutil.copyfile(original, candidate)
        progress(15, "Checking source row identities and applying reviewed names")
        replacements, audit = {}, []
        with closing(read_db(original)) as before, closing(sqlite3.connect(candidate)) as after:
            integrity(before)
            meta = dict(before.execute("SELECT key,value FROM pack_meta"))
            require(meta.get("schema_version") == "3" and meta.get("pack_id") == pack and meta.get("pack_version") == str(version), "Source metadata mismatch")
            total = before.execute("SELECT COUNT(*) FROM place").fetchone()[0]
            require(total == mapping["expectedRecords"], "Source record count mismatch")
            with after:
                for i, change in enumerate(mapping["changes"], 1):
                    expected = change["original"]
                    ident = expected["id"]
                    require(type(ident) is int and ident not in replacements, "Duplicate/invalid row ID")
                    row = before.execute("SELECT " + ",".join(COLUMNS) + " FROM place WHERE id=?", (ident,)).fetchone()
                    require(row is not None and dict(zip(COLUMNS, row)) == expected, f"Reviewed row {ident} no longer matches")
                    native, latin = expected["name"], change["romanized"]
                    require(expected["place_type"] in SETTLEMENT_TYPES and expected["admin_level"] is None, f"Administrative name requires separate review: {ident}")
                    require(expected["state_code"] == "IN-" + pack, f"Wrong state code: {ident}")
                    cleanup = change["source"]["method"] == "reviewed-mixed-label-cleanup"
                    alias = change["source"]["method"] == "reviewed-mixed-label-alias"
                    require((classify(native) or {}).get("kind") == ("mixed-script" if cleanup or alias else "native-only"), f"Existing Latin/mixed name protected: {ident}")
                    require(isinstance(latin, str) and latin == latin.strip() and any(c.isalpha() for c in latin) and classify(latin) is None and latin.isprintable(), f"Invalid Latin spelling: {ident}")
                    evidence = change["source"]
                    method = evidence["method"]
                    # Narrow exception for the previously unresolved UP row: independent
                    # municipal locality evidence supports the existing label, not a new point.
                    municipal = method == "municipal-corroborated-romanization"
                    if cleanup:
                        require((pack, version, ident, native, latin) == ("AP", 3, 36422, "Radhakrishna Nagar రాధాకృష్ణ నగర్ Andhra Pradesh Housing Board Colony Srikakulam, Andhra Pradesh 532001 Srikakulam, Andhra Pradesh weather", "Radhakrishna Nagar")
                                and mapping["sourceSha256"] == "3fcf336ebbabab6eda3fea642c190b7624e2282066940616994d623edcb04d64",
                                "Mixed label exception restricted to pinned AP row")
                        require(change.get("replacementName") == "Radhakrishna Nagar రాధాకృష్ణ నగర్, Andhra Pradesh Housing Board Colony, Srikakulam, Andhra Pradesh 532001"
                                and evidence.get("maintainerApproved") is True,
                                "Unexpected mixed-label replacement")
                        require(evidence.get("osmType") == "node" and evidence.get("osmId") == 14056063927
                                and evidence.get("distanceMeters") == 0 and evidence.get("latitude") == expected["latitude"]
                                and evidence.get("longitude") == expected["longitude"]
                                and evidence.get("placeType") == expected["place_type"]
                                and evidence.get("names", {}).get("name") == latin,
                                "Missing exact-coordinate OSM corroboration")
                    elif alias:
                        require((pack, version, ident, native, latin) ==
                                ("TR", 3, 85, "পশ্চিম কালাজরি R.F. পার্ট", "Paschim Kalajari R.F. Part"),
                                "Mixed-label alias exception restricted to reviewed Tripura row")
                        require(change.get("replacementName") == "পশ্চিম কালাজরি R.F. পার্ট (Paschim Kalajari R.F. Part / West Kalajari R.F. Part)"
                                and evidence.get("maintainerApproved") is True
                                and evidence.get("names", {}).get("name") == native
                                and evidence.get("names", {}).get("name:en") == "Paschim Kalajari R.F. part"
                                and evidence.get("translatedAlias") == "West Kalajari R.F. Part",
                                "Unexpected Tripura label or source evidence")
                        require(evidence.get("osmType") == "node" and evidence.get("osmId") == 12138120130
                                and evidence.get("distanceMeters") == 0
                                and evidence.get("latitude") == expected["latitude"] == 23.4137539
                                and evidence.get("longitude") == expected["longitude"] == 91.8057349
                                and evidence.get("placeType") == expected["place_type"] == "village",
                                "Missing exact-coordinate Tripura corroboration")
                    elif municipal:
                        require((pack, version, ident, native, latin) ==
                                ("UP", 4, 820, "बड़ा भरवांरा", "Bada Bharwara")
                                and mapping["sourceSha256"] == "142b56e0a9ca89980d46f28338bb8430bdf32db3c7d0dd823ef82fa94c0cf72f",
                                "Municipal exception is restricted to the pinned UP v4 row")
                        require(evidence.get("osmIdentityRecovered") is False
                                and "osmId" not in evidence and "osmType" not in evidence,
                                "Do not invent an OSM identity")
                        require(evidence.get("municipalLocality") == "Bharwara Gaon"
                                and evidence.get("municipalNearbyDistancesMetres") == [18.5, 19.8]
                                and evidence.get("censusVillageCode") == "143455",
                                "Missing reviewed locality corroboration")
                    else:
                        require(method in ("osm-tag", "user-reviewed-romanization", "source-supported-romanization"), f"Unapproved source method: {ident}")
                        require(evidence["osmType"] in ("node", "way", "relation") and type(evidence["osmId"]) is int, f"Missing source object: {ident}")
                        require(native in evidence["names"].values(), f"Source native name mismatch: {ident}")
                    if method == "osm-tag":
                        require(evidence["names"].get(evidence["nameTag"]) == latin, f"Source tag mismatch: {ident}")
                    elif method in ("source-supported-romanization", "municipal-corroborated-romanization", "reviewed-mixed-label-cleanup"):
                        refs = evidence.get("referenceUrls")
                        require(isinstance(refs, list) and bool(refs) and all(isinstance(url, str) and url.startswith("https://") for url in refs), f"Missing romanization references: {ident}")
                        require(isinstance(evidence.get("notes"), str) and bool(evidence["notes"].strip()), f"Missing romanization review notes: {ident}")
                    geometry_count = 0
                    source_polygon_gate = evidence.get("requireSourcePointInStoredPolygon") is True
                    if not municipal and evidence["osmType"] == "node" and evidence.get("distanceMeters", 0) > 150:
                        require(source_polygon_gate, f"Distant source node requires stored polygon corroboration: {ident}")
                    if not municipal and (evidence["osmType"] != "node" or source_polygon_gate):
                        rings = [parse_ring(r[0]) for r in before.execute("SELECT geometry FROM place_geometry WHERE place_id=?", (ident,))]
                        geometry_count = len(rings)
                        require(geometry_count and any(contains(ring, expected["latitude"], expected["longitude"]) for ring in rings), f"Stored polygon cannot confirm representative point: {ident}")
                        if source_polygon_gate:
                            require(any(contains(ring, expected["latitude"], expected["longitude"])
                                        and contains(ring, evidence["latitude"], evidence["longitude"])
                                        for ring in rings), f"Source node and stored representative point are not in the same stored polygon: {ident}")
                            print(f"[QA] Stored polygon confirms both source and representative points: {ident}", flush=True)
                    new = change["replacementName"] if cleanup or alias else f"{native} ({latin})"
                    require(after.execute("UPDATE place SET name=? WHERE id=? AND name=?", (new, ident, native)).rowcount == 1, f"Unexpected write count: {ident}")
                    replacements[ident] = new
                    audit.append({"id": ident, "old": native, "new": new, "source": evidence, "storedPolygonCount": geometry_count})
                    progress(15 + 35*i//len(mapping["changes"]), f"{i}/{len(mapping['changes'])} row {ident}: {new}")
                require(after.execute("UPDATE pack_meta SET value=? WHERE key='pack_version' AND value=?", (str(version+1), str(version))).rowcount == 1, "Version update failed")
            progress(55, "Comparing all rows, schema, geometry and spatial indexes")
            integrity(after)
            verify_unchanged(before, after, replacements, version+1)
        progress(70, "Running existing geographic validator")
        subprocess.run([sys.executable, str(Path(__file__).with_name("validate_geographic_pack.py")), str(candidate), "--expected-pack-id", pack, "--expected-state-code", "IN-" + pack], check=True)
        # The validator reads data only; check schema and values again before packaging.
        with closing(read_db(original)) as before, closing(read_db(candidate)) as after:
            verify_unchanged(before, after, replacements, version+1)
        progress(85, "Packaging candidate and verifying gzip")
        archive = stage / f"{pack}.db.gz"
        gzip_deterministic(candidate, archive)
        require(gzip_matches(candidate, archive), "Gzip round-trip failed")
        entry.update(version=version+1, sha256=sha256(archive), compressedBytes=archive.stat().st_size, uncompressedBytes=candidate.stat().st_size)
        manifest["generatedAt"] = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        report = {"packId": pack, "sourceVersion": version, "candidateVersion": version+1,
                  "sourceSha256": mapping["sourceSha256"], "candidateSha256": entry["sha256"],
                  "records": total, "changedRecords": len(replacements), "unchangedRecords": total-len(replacements),
                  "schemaAndOtherRowsUnchanged": True, "geometryAndRTreeUnchanged": True,
                  "geographicValidatorPassed": True, "changes": audit, "releasePublished": False}
        (stage / "name-correction-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        stage.rename(output_dir)
    progress(100, f"Candidate ready: {output_dir}; nothing published")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-dir", required=True)
    parser.add_argument("--mapping", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    run(args.release_dir, args.mapping, args.output_dir)
