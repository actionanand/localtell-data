#!/usr/bin/env python3
"""Read-only UDISE+ school-coordinate corroboration for AR enrichment.

School GPS points are not village centroids. Never use this report to
automatically change a settlement name/coordinate or approve a release.
"""
import argparse
import csv
import gzip
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def norm(value):
    return re.sub(r"[^a-z0-9]", "", value.lower())


def district(value):
    return norm(re.sub(r"\s+district$", "", value.strip(), flags=re.I))


def distance(lat1, lon1, lat2, lon2):
    a, b = map(math.radians, (lat1, lat2))
    y = math.radians(lon2 - lon1)
    h = math.sin((b-a)/2)**2 + math.cos(a)*math.cos(b)*math.sin(y/2)**2
    return 2 * 6371008.8 * math.asin(math.sqrt(min(1.0, h)))


def load_schools(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    index = defaultdict(list)
    counts = Counter()
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"udise_code", "state_code", "state", "district", "status",
                    "location", "lgdvillageId", "lgdvillName", "latitude", "longitude"}
        if not required <= set(reader.fieldnames or []):
            raise ValueError("Unexpected school CSV schema; required: " + str(sorted(required)))
        seen = set()
        for row in reader:
            if row["state_code"].strip().zfill(2) != "12" or norm(row["state"]) != "arunachalpradesh":
                continue
            counts["arunachal_rows"] += 1
            if norm(row["status"]) != "operational" or norm(row["location"]) != "rural":
                counts["not_operational_rural"] += 1
                continue
            code = row["lgdvillageId"].strip()
            name = row["lgdvillName"].strip()
            if not re.fullmatch(r"[0-9]{6}", code) or not name:
                counts["missing_village_identity"] += 1
                continue
            try:
                lat, lon = float(row["latitude"]), float(row["longitude"])
                if not (26.0 <= lat <= 30.0 and 91.0 <= lon <= 98.0):
                    raise ValueError
            except ValueError:
                counts["invalid_or_outside_bbox"] += 1
                continue
            school = row["udise_code"].strip()
            if not re.fullmatch(r"12\d{9}", school) or school in seen:
                counts["duplicate_or_invalid_school"] += 1
                continue
            seen.add(school)
            index[code].append({"schoolCode": school, "villageName": name,
                                "district": row["district"].strip(),
                                "latitude": lat, "longitude": lon})
            counts["usable_school_points"] += 1
    if not index:
        raise ValueError("No usable Arunachal school records; check dataset and schema")
    return index, counts


def review(row, index):
    code = row["lgdVillageCode"]
    lat, lon = float(row["latitude"]), float(row["longitude"])
    nearby = []
    for school in index.get(code, []):
        d = distance(lat, lon, school["latitude"], school["longitude"])
        nearby.append({"schoolCode": school["schoolCode"],
                       "villageName": school["villageName"],
                       "district": school["district"],
                       "distanceMetres": round(d, 2),
                       "within150m": d <= 150,
                       "nameMatches": norm(school["villageName"]) == norm(row["name"]),
                       "districtMatches": district(school["district"]) == district(row["district"])})
    nearby.sort(key=lambda r: r["distanceMetres"])
    strict = [p for p in nearby if p["within150m"] and p["nameMatches"] and p["districtMatches"]]
    if strict:
        status = "same_code_name_district_school_within_150m"
    elif any(p["within150m"] for p in nearby):
        status = "same_code_school_within_150m_metadata_review"
    elif nearby:
        status = "same_code_school_farther_than_150m"
    else:
        status = "no_same_code_school"
    return {"id": int(row["id"]), "name":row["name"], "lgdVillageCode":code,
            "latitude":lat,"longitude":lon,"district":row["district"],
            "subdistrict":row["sub_district"], "status":status, "schools":nearby}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate-register", type=Path, required=True)
    p.add_argument("--schools", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        p.error("Output already exists; use a fresh report path")
    with args.candidate_register.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 1589 or len({r["id"] for r in rows}) != 1589:
        p.error("Expected the complete 1,589-row experimental register")
    print("[10%] Reading school data; gzip is streamed without decompression to disk", flush=True)
    index, counts = load_schools(args.schools)
    print("[70%] Comparing exact LGD codes, names, districts and distances", flush=True)
    records = [review(row, index) for row in rows]
    report = {"reviewOnly": True, "releaseReady": False,
              "source": "UDISE+ Know Your School public coordinate mirror",
              "sourceReference": "https://github.com/DavidChristopherNelson/india-school-coordinates",
              "sourceSha256": digest(args.schools),
              "registerSha256": digest(args.candidate_register),
              "sourceCounts": dict(counts), "recordsChecked":len(records),
              "summary": dict(Counter(r["status"] for r in records)),
              "warning": "School positions support locality proximity, not village centroid identity. Source independence and redistribution terms are not established. No database changes.",
              "records": records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"sourceCounts":report["sourceCounts"],"summary":report["summary"]}, indent=2))
    print("[100%] Review report only; no databases modified or release assets generated.")


if __name__ == "__main__":
    main()
