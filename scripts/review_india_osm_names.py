#!/usr/bin/env python3
"""Collect read-only OSM name evidence for a single India's pack audit.

All results are candidates, never automatic edits. Distances refer to nodes or
Overpass bounding-box centres; a polygon centre is not its representative point.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import subprocess
import unicodedata

ENDPOINT = "https://overpass-api.de/api/interpreter"
RADIUS = 500


def normal(value):
    return " ".join(unicodedata.normalize("NFC", value or "").split()).casefold()


def distance(lat, lon, y, x):
    a, b = math.radians(lat), math.radians(y)
    h = math.sin((b - a) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(math.radians(x - lon) / 2) ** 2
    return 6371008.8 * 2 * math.asin(math.sqrt(min(1, max(0, h))))


def fetch(rows, http_get=False):
    queries = [
        f'nwr(around:{RADIUS},{float(row["latitude"]):.8f},{float(row["longitude"]):.8f})["place"];'
        for row in rows
    ]
    query = "[out:json][timeout:60];(" + "".join(queries) + ");out center;"
    method = ["--get"] if http_get else []
    result = subprocess.run(
        ["curl", *method, "--fail", "--silent", "--show-error", "--max-time", "120",
         "--retry", "2", "--retry-delay", "2",
         "-A", "LocalTell-Geographic-Name-Review/1.0", "-H", "Accept: application/json",
         "--data-urlencode", "data=" + query, ENDPOINT],
        check=True, capture_output=True, text=True,
    )
    response = json.loads(result.stdout)
    if response.get("remark"):
        raise RuntimeError("Overpass did not return a complete result: " + response["remark"])
    return response["elements"], response.get("osm3s", {}).get("timestamp_osm_base")


def review_row(row, elements):
    old = normal(row["name"])
    exact, nearby = [], []
    for obj in elements:
        tags = obj.get("tags", {})
        center = obj.get("center", obj)
        if "lat" not in center or "lon" not in center:
            continue
        d = distance(row["latitude"], row["longitude"], center["lat"], center["lon"])
        names = {
            key: value for key, value in tags.items()
            if key == "name" or key.startswith("name:") or
               key in ("official_name", "alt_name", "loc_name", "short_name")
        }
        keys = [key for key, value in names.items() if old and normal(value) == old]
        # Keep exact names even if a way/relation's bounding-box centre is
        # outside the search radius, but flag it for manual geometry review.
        if not keys and d > RADIUS:
            continue
        item = {
            "type": obj["type"], "id": obj["id"],
            "latitude": center["lat"], "longitude": center["lon"],
            "distanceMetres": round(d, 1), "matchingNameKeys": keys,
            "tags": tags,
        }
        if keys:
            exact.append(item)
        else:
            nearby.append(item)
    exact.sort(key=lambda item: item["distanceMetres"])
    nearby.sort(key=lambda item: item["distanceMetres"])
    return {
        "record": row,
        "exactNameMatches": exact,
        "nearestOtherPlaces": nearby[:6],
        "status": "review_exact_name" if exact else "review_no_exact_name",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--http-get", action="store_true",
                        help="Use a read-only Overpass GET query instead of POST")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"Choose a fresh report: {args.output}")
    rows = [
        json.loads(line) for line in args.audit.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    pack_ids = {row["packId"] for row in rows}
    if len(pack_ids) != 1:
        raise ValueError("Expected a non-empty audit for one pack")
    print(f"[0%] Checking {len(rows)} affected records for {next(iter(pack_ids))}", flush=True)
    results, snapshots = [], []
    for start in range(0, len(rows), 12):
        batch = rows[start:start + 12]
        elements, stamp = fetch(batch, http_get=args.http_get)
        snapshots.append(stamp)
        for row in batch:
            item = review_row(row, elements)
            results.append(item)
            print(f'[{100 * len(results) / len(rows):5.1f}%] {row["name"]}: '
                  f'{len(item["exactNameMatches"])} exact-name candidates', flush=True)
    report = {
        "packId": next(iter(pack_ids)),
        "source": ENDPOINT, "httpMethod": "GET" if args.http_get else "POST",
        "retrievedUtc": datetime.now(timezone.utc).isoformat(),
        "osmBaseTimestamps": snapshots, "radiusMetres": RADIUS,
        "reviewOnly": True, "databaseModified": False,
        "counts": dict(Counter(item["status"] for item in results)),
        "records": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[100%] Report: {args.output}; no database changes", flush=True)


if __name__ == "__main__":
    main()
