#!/usr/bin/env python3
"""Fail-closed pre-publication guard for non-India schema-v3 geographic packs."""
import argparse
import gzip
import hashlib
import json
import math
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

from shapely.geometry import Point, Polygon, shape
from shapely.prepared import prep

REFERENCE_SHA256 = "8c78e029ea9d145f25d850cab3f0afd050ee8dc20b443ae9d471a2167fe343b3"
REFERENCE_TAG = "india-territorial-preview-v1"
REFERENCE_ROLE = "conservative-exclusion-not-sovereignty"
MAX_SAMPLES = 100
PACK_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_reference(path):
    require(sha256(path) == REFERENCE_SHA256, "India exclusion reference checksum mismatch")
    with gzip.open(path, "rt", encoding="utf-8") as source:
        feature = json.load(source)
    require(feature["type"] == "Feature" and
            feature["properties"]["role"] == REFERENCE_ROLE, "Unexpected reference role")
    mask = shape(feature["geometry"])
    require(mask.geom_type in ("Polygon", "MultiPolygon") and mask.is_valid and
            not mask.is_empty and mask.area > 0, "Invalid exclusion reference")
    return mask


def coordinates(lat, lon):
    require(isinstance(lat, (float, int)) and isinstance(lon, (float, int))
            and math.isfinite(lat) and math.isfinite(lon)
            and -90 <= lat <= 90 and -180 <= lon <= 180, "Invalid coordinates")
    return float(lon), float(lat)


def decode_ring(value):
    require(isinstance(value, str) and value, "Empty geometry")
    ring = []
    for pair in value.split(";"):
        fields = pair.split(",")
        require(len(fields) == 2, "Malformed coordinate pair")
        ring.append(coordinates(float(fields[0]), float(fields[1])))
    require(len(ring) >= 4 and ring[0] == ring[-1], "Unclosed or short geometry ring")
    # Reject ambiguous dateline serialization rather than guessing its footprint.
    require(all(abs(a[0] - b[0]) <= 180 for a, b in zip(ring, ring[1:])),
            "Antimeridian crossing needs a separately reviewed split")
    polygon = Polygon(ring)
    require(polygon.is_valid and not polygon.is_empty and polygon.area > 0,
            "Invalid stored polygon")
    return polygon


def check_db(db_path, pack_id, country, mask, prepared):
    result = {"packId": pack_id, "pointsChecked": 0, "ringsChecked": 0,
              "regionRings": 0, "pointsWithinOrOnIndia": 0,
              "ringsWithPositiveAreaOverlap": 0, "boundaryOnlyTouches": 0,
              "invalidRecords": 0, "samples": []}

    def record(kind, **fields):
        if len(result["samples"]) < MAX_SAMPLES:
            result["samples"].append({"kind": kind, **fields})

    with sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity check failed")
        require(not db.execute("PRAGMA foreign_key_check").fetchall(), "SQLite foreign key check failed")
        meta = dict(db.execute("SELECT key,value FROM pack_meta"))
        require(meta.get("schema_version") == "3" and meta.get("pack_id") == pack_id and
                meta.get("country_code") == country, "Pack identity or schema mismatch")
        require(db.execute("SELECT COUNT(*) FROM place").fetchone()[0] > 0, "Empty place table")
        for row_id, name, lat, lon, has_geometry in db.execute(
                """SELECT p.id,p.name,p.latitude,p.longitude,
                EXISTS(SELECT 1 FROM place_geometry g WHERE g.place_id=p.id)
                FROM place p"""):
            if lat is None and lon is None and has_geometry:
                continue
            try:
                x, y = coordinates(lat, lon)
                result["pointsChecked"] += 1
                if prepared.covers(Point(x, y)):
                    result["pointsWithinOrOnIndia"] += 1
                    record("point_inside_or_on_exclusion", placeId=row_id, name=name,
                           latitude=y, longitude=x)
            except ValueError as exc:
                result["invalidRecords"] += 1
                record("invalid_point", placeId=row_id, name=name, error=str(exc))
        for gid, pid, value, name, place_type, level in db.execute(
                """SELECT g.id,g.place_id,g.geometry,p.name,p.place_type,p.admin_level
                FROM place_geometry g LEFT JOIN place p ON p.id=g.place_id"""):
            try:
                require(name is not None, "Orphan geometry")
                poly = decode_ring(value)
                result["ringsChecked"] += 1
                if place_type == "administrative_boundary" and str(level) == "4":
                    result["regionRings"] += 1
                if prepared.intersects(poly):
                    intersection = mask.intersection(poly)
                    if intersection.area > 0:
                        result["ringsWithPositiveAreaOverlap"] += 1
                        witness = intersection.representative_point()
                        record("positive_area_overlap", geometryId=gid, placeId=pid,
                               name=name, areaSquareDegrees=intersection.area,
                               witnessLatitude=witness.y, witnessLongitude=witness.x)
                    else:
                        result["boundaryOnlyTouches"] += 1
            except Exception as exc:
                result["invalidRecords"] += 1
                record("invalid_geometry", geometryId=gid, placeId=pid, name=name, error=str(exc))
        require(result["regionRings"] > 0, "No valid level-4 pack boundary rings")
    result["passed"] = not any(result[k] for k in (
        "pointsWithinOrOnIndia", "ringsWithPositiveAreaOverlap", "invalidRecords"))
    return result


def verify_release(manifest_path, assets, reference, report):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    country = manifest["countryCode"]
    require(isinstance(country, str) and re.fullmatch(r"[A-Z]{2}", country)
            and country != "IN", "Guard requires a non-India country manifest")
    require(manifest["schemaVersion"] in (1, 2, 3), "Unsupported manifest schema")
    packs = manifest["packs"]
    require(isinstance(packs, list) and packs, "Empty pack list")
    ids = [entry["id"] for entry in packs]
    require(all(isinstance(pid, str) and PACK_ID.fullmatch(pid) and pid.startswith(country + "-")
                for pid in ids) and len(set(ids)) == len(ids), "Invalid or duplicate country pack IDs")
    expected = {pid + ".db.gz" for pid in ids}
    actual = {p.name for p in assets.glob("*.db.gz")}
    require(expected == actual, f"Archive inventory mismatch: missing={sorted(expected-actual)}, extra={sorted(actual-expected)}")
    mask = load_reference(reference)
    prepared = prep(mask)
    report.update(countryCode=country, manifestSha256=sha256(manifest_path),
                  referenceSha256=REFERENCE_SHA256, referenceTag=REFERENCE_TAG,
                  policy="block positive-area overlap and points inside/on reference; allow boundary-only contact",
                  packs=[])
    with tempfile.TemporaryDirectory(prefix="localtell-india-guard-") as tmp:
        for entry in packs:
            pid = entry["id"]
            try:
                archive = assets / (pid + ".db.gz")
                require(sha256(archive) == entry["sha256"], "Archive checksum mismatch")
                if "compressedBytes" in entry:
                    require(archive.stat().st_size == entry["compressedBytes"], "Compressed size mismatch")
                path = Path(tmp) / (pid + ".db")
                with gzip.open(archive, "rb") as source, path.open("wb") as dest:
                    shutil.copyfileobj(source, dest)
                if "uncompressedBytes" in entry:
                    require(path.stat().st_size == entry["uncompressedBytes"], "Uncompressed size mismatch")
                result = check_db(path, pid, country, mask, prepared)
                result["archiveSha256"] = entry["sha256"]
                path.unlink()
            except Exception as exc:
                result = {"packId": pid, "passed": False, "error": str(exc)}
            report["packs"].append(result)
            if result["passed"]:
                print(f"PASS {pid}: {result['pointsChecked']} points, {result['ringsChecked']} rings", flush=True)
            else:
                print(f"BLOCK {pid}: {json.dumps(result, ensure_ascii=False)}", flush=True)
    report["passed"] = all(p["passed"] for p in report["packs"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = {"passed": False}
    # Never overwrite an earlier audit, including on a failed run.
    if args.report.exists():
        parser.error("Report already exists; use a new report path")
    try:
        verify_release(args.manifest, args.assets, args.reference, report)
    except Exception as exc:
        report["error"] = str(exc)
        print("BLOCK:", exc, file=sys.stderr)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as dest:
        json.dump(report, dest, indent=2, ensure_ascii=False)
        dest.write("\n")
    print("PASS: no India exclusion conflicts" if report["passed"] else
          "BLOCK: do not publish or activate this candidate", flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
