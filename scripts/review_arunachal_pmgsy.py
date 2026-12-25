#!/usr/bin/env python3
"""Read-only candidate matching against the open PMGSY 2022 habitation points."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import zipfile

from audit_india_names import COLUMNS, classify
from apply_india_name_corrections import read_db, require
from test_locality_lookup import SETTLEMENT_TYPES
from contextlib import closing

SOURCE = "https://github.com/datameet/pmgsy-geosadak/blob/master/data/Habitation/ArunachalPradesh.zip"
BLOB = "a7639d86e0c647894d6ee1694817fce264c6635b"


def read_habitations(path):
    data = path.read_bytes()
    require(hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == BLOB,
            "Unexpected PMGSY archive; re-review source version")
    with zipfile.ZipFile(path) as archive:
        db, shp = archive.read("Habitation.dbf"), archive.read("Habitation.shp")
        require(b"GCS_WGS_1984" in archive.read("Habitation.prj"), "Unexpected coordinate system")
    count, header, size = struct.unpack_from("<IHH", db, 4)
    fields = [(db[i:i+11].split(b"\0")[0].decode(), db[i+16])
              for i in range(32, header-1, 32)]
    require(sum(n for _, n in fields) == size-1 and
            struct.unpack_from("<i", shp, 32)[0] == 1, "Unexpected DBF/SHP format")
    points, offset = [], 100
    for i in range(count):
        number, length = struct.unpack_from(">ii", shp, offset)
        kind, lon, lat = struct.unpack_from("<idd", shp, offset+8)
        require(number == i+1 and length == 10 and kind == 1, "Unexpected point record")
        offset += 8+length*2
        raw = db[header+i*size:header+(i+1)*size]
        if raw[:1] == b"*":
            continue
        require(raw[:1] == b" " and -90 <= lat <= 90 and -180 <= lon <= 180, "Invalid record")
        attrs, pos = {}, 1
        for name, width in fields:
            attrs[name] = raw[pos:pos+width].strip().decode("latin1")
            pos += width
        points.append(dict(attrs, latitude=lat, longitude=lon))
    require(offset == len(shp), "SHP and DBF record count mismatch")
    return points


def metres(a, b, c, d):
    h = (math.sin(math.radians(c-a)/2)**2 +
         math.cos(math.radians(a))*math.cos(math.radians(c))*math.sin(math.radians(d-b)/2)**2)
    return round(12742000*math.asin(min(1, math.sqrt(h))))


def candidates(row, points, radius):
    hits = []
    for p in points:
        distance = metres(row["latitude"], row["longitude"], p["latitude"], p["longitude"])
        if distance <= radius:
            hits.append(dict(p, distanceMetres=distance))
    return sorted(hits, key=lambda p: p["distanceMetres"])


def run(database, archive, output):
    require(not output.exists(), "Choose a new output path")
    print("[0%] Verifying PMGSY source", flush=True)
    points = read_habitations(archive)
    with closing(read_db(database)) as conn:
        require(dict(conn.execute("SELECT key,value FROM pack_meta")).get("pack_id") == "AR",
                "Expected AR review database")
        rows = [dict(zip(COLUMNS, row)) for row in conn.execute(
            "SELECT " + ",".join(COLUMNS) + " FROM place")]
    settlements = [r for r in rows if r["place_type"] in SETTLEMENT_TYPES and
                   r["latitude"] is not None and r["longitude"] is not None]
    pending = [r for r in settlements if classify(r["name"])]
    english = [r for r in settlements if not classify(r["name"])]
    report = []
    print(f"[10%] Matching {len(pending)} unresolved places against {len(points)} reference points", flush=True)
    for i, row in enumerate(pending, 1):
        matched = candidates(row, points, 2000)
        nearby = candidates(row, english, 2000)
        # Flag existing English settlement records near each PMGSY feature,
        # including those outside the original point's search circle.
        for match in matched:
            exact = [r for r in english if r["name"].casefold() == match["HAB_NAME"].casefold()]
            match["existingEnglishSameName"] = candidates(match, exact, 3000)
        report.append({"record": row, "pmgsyCandidates": matched, "nearbyExistingEnglish": nearby})
        if i % 20 == 0 or i == len(pending):
            print(f"[{10+int(85*i/len(pending))}%] Checked {i}/{len(pending)}", flush=True)
    summary = {str(distance): sum(bool(r["pmgsyCandidates"]) and
                r["pmgsyCandidates"][0]["distanceMetres"] <= distance for r in report)
               for distance in (25,50,100,200,300,500,1000,2000)}
    result = {"source": SOURCE, "sourceGitBlob": BLOB,
              "attribution": "Ministry of Rural Development, 2022. PMGSY Rural Connectivity Datasets, Government Open Data License - India.",
              "referencePoints": len(points), "pendingRecords": len(pending),
              "withinMetres": summary, "reviewOnly": True, "records": report}
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("[100%] Candidate report only. No database changes.", flush=True)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--pmgsy-zip", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run(args.database, args.pmgsy_zip, args.output)
