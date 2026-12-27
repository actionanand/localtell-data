#!/usr/bin/env python3
"""Stage reviewed AN v4 naming/hierarchy changes without publishing."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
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
import unicodedata

from apply_india_name_corrections import require, integrity, read_db
from audit_india_names import COLUMNS
from check_india_name_lookup import lookup
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import contains, parse_ring

SOURCE = "e6e7bdcf79b8037ff172f5a57ac12f5ce48d5260b927e5d0d516f7fd1cfd38a6"
MANIFEST = "f9a48e0b042d0cc871b56b1212facfc8e724e5fe995ad36e8fbedeecf7369f7b"
QUALITY = "83a1b938afb586dffdc614ac409d8df247c23a88224caa25d4d3589582b3ab23"
OSM = "d91b366fb2aff74c038675020171be1437057a2c974456490169ae8aec4012db"
LEGACY = "Port Blair Tehsil"
TEHSIL = "Sri Vijaya Puram Tehsil"
MISSING = {28, 29, 50}
LEGACY_IDS = {1, 4, 13, 15, 17, 18, 19, 21, 22, 26, 62, 63, 69, 70, 71, 82, 85}
FALLBACK = "Administrative area: South Andaman district"
NAMES = {17: "Sri Vijaya Puram", 50: "Krishna Nagar", 70: FALLBACK, 82: TEHSIL}
CHANGES = {i: {"sub_district": TEHSIL} for i in LEGACY_IDS | MISSING}
for i, name in NAMES.items():
    CHANGES[i]["name"] = name
OSM_IDS = {2, 5, 6, 7, 15, 17, 18, 19, 22, 23, 24, 25, 28, 29, 45, 48,
           49, 50, 54, 55, 58, 62, 63, 67, 68, 69, 70, 71}
FIELDS = ("name", "sub_district", "district", "state")
DISPLAY = ("name", "place_type", "sub_district", "district", "state", "state_code")
CONTROLS = [("Chennai outside", 13.0827, 80.2707),
            ("Colombo outside", 6.9271, 79.8612),
            ("Yangon outside", 16.8409, 96.1735),
            ("open sea outside", 15.0, 90.0)]


def rows(conn):
    return {r[0]: dict(zip(COLUMNS, r)) for r in conn.execute(
        "SELECT " + ",".join(COLUMNS) + " FROM place ORDER BY id")}


def verify_reviews(quality, osm):
    require((quality["packId"], quality["sourceVersion"], quality["sourceSha256"],
             quality["sourceManifestSha256"], quality["records"], quality["geometryRows"],
             quality["flaggedRecords"]) == ("AN", 3, SOURCE, MANIFEST, 85, 754, 20),
            "Unexpected quality report")
    require(quality["reviewOnly"] is True and quality["databaseModified"] is False
            and not quality["geometryFindings"] and not quality["orphanRtreeIds"],
            "Quality report is not clean/read-only")
    records = {x["record"]["id"]: x for x in quality["allRecords"]}
    require(set(records) == set(range(1, 86)) and len(quality["allRecords"]) == 85,
            "Unexpected complete record inventory")
    require({x["record"]["id"] for x in quality["findings"]} == set(CHANGES),
            "Unexpected flagged IDs")
    require(osm["packId"] == "AN" and osm["reviewOnly"] is True
            and osm["databaseModified"] is False and osm["httpMethod"] == "GET"
            and osm["counts"] == {"review_exact_name": 28}, "Unexpected OSM review")
    matches = {x["record"]["id"]: x for x in osm["records"]}
    require(set(matches) == OSM_IDS and len(osm["records"]) == 28, "Wrong OSM review IDs")
    for i, item in matches.items():
        require(item["record"] == {"packId": "AN", **records[i]["record"]},
                f"OSM and quality review record mismatch: {i}")
        m = item["exactNameMatches"]
        require(len(m) == 1 and m[0]["tags"]["name"] == records[i]["record"]["name"]
                and m[0]["tags"]["place"] == records[i]["record"]["place_type"],
                f"OSM identity mismatch: {i}")
        require((m[0]["type"] == "node" and m[0]["distanceMetres"] == 0
                 and (m[0]["latitude"], m[0]["longitude"]) ==
                 (records[i]["record"]["latitude"], records[i]["record"]["longitude"]))
                or (i in {70, 71} and m[0]["type"] == "way" and m[0]["distanceMetres"] <= 7),
                f"OSM location mismatch: {i}")
    require(matches[17]["exactNameMatches"][0]["tags"]["official_name"] == NAMES[17],
            "Capital official-name evidence changed")
    require(matches[70]["exactNameMatches"][0]["tags"] ==
            {"name": "Naval coastal battery", "place": "locality"},
            "Generic facility source tags changed")
    return records, matches


def verify_baseline(conn, report):
    source = rows(conn)
    require(source == {i: x["record"] for i, x in report.items()}, "Full source row inventory mismatch")
    require({i for i, r in source.items() if r["sub_district"] == LEGACY} == LEGACY_IDS,
            "Unexpected legacy tehsil rows")
    require({i for i, r in source.items() if r["place_type"] != "administrative_boundary"
             and r["sub_district"] is None} == MISSING, "Unexpected missing settlement tehsils")
    for i, name in {17: "Port Blair", 50: "Krishna nagar village", 70: "Naval coastal battery",
                    82: LEGACY}.items():
        require(source[i]["name"] == name, f"Unexpected old name at {i}")
    require(conn.execute("SELECT count(*) FROM place_geometry").fetchone()[0] == 754
            and conn.execute("SELECT count(*) FROM place_geometry_rtree").fetchone()[0] == 754,
            "Unexpected geometry count")
    rings = [(i, level, parse_ring(g)) for i, level, g in conn.execute("""
        SELECT p.id,p.admin_level,g.geometry FROM place p
        JOIN place_geometry g ON g.place_id=p.id WHERE p.place_type='administrative_boundary'
    """)]
    for i in MISSING | {70}:
        r = source[i]
        hits = {(j, l) for j, l, ring in rings if contains(ring, r["latitude"], r["longitude"])}
        require(hits == ({(72, "4"), (74, "5")} | ({(82, "6")} if i == 70 else set())),
                f"Unexpected administrative containment: {i}")
    for i in (70, 71):
        geometry_ids = [r[0] for r in conn.execute(
            "SELECT id FROM place_geometry WHERE place_id=? ORDER BY id", (i,))]
        require(geometry_ids == report[i]["geometryIds"], "Unexpected retained way geometry")
    return source


def compare(before, after):
    schema = "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
    objects = before.execute(schema).fetchall()
    require(objects == after.execute(schema).fetchall(), "Schema changed")
    sentinel = object()
    for kind, name, _, _ in objects:
        if kind != "table":
            continue
        ident = '"' + name.replace('"', '""') + '"'
        columns = [r[1] for r in before.execute(f"PRAGMA table_info({ident})")]
        query = f"SELECT * FROM {ident} ORDER BY " + ",".join(str(i+1) for i in range(len(columns)))
        for old, actual in itertools.zip_longest(before.execute(query), after.execute(query),
                                                 fillvalue=sentinel):
            require(old is not sentinel and actual is not sentinel, f"Row count changed: {name}")
            expected = list(old)
            if name == "place":
                for field, value in CHANGES.get(old[columns.index("id")], {}).items():
                    expected[columns.index(field)] = value
            if name == "pack_meta" and old[columns.index("key")] == "pack_version":
                expected[columns.index("value")] = "4"
            require(tuple(expected) == actual, f"Unexpected logical change in {name}")


def suspect(value):
    return isinstance(value, str) and (
        any("CJK" in unicodedata.name(c, "") for c in value)
        or re.search(r"\b(?:port\s*blair|havelock|neil island|ross island|china|chinese|xizang)\b",
                     value, re.I) is not None
        or value == "Naval coastal battery")


def expected_lookup(old, source):
    lines = old.splitlines()
    if not lines or not lines[0].startswith("name: "):
        return old
    matches = [r for r in source.values() if lines[:6] ==
               [f"{field}: {r[field]}" for field in DISPLAY]]
    require(matches, "Lookup did not match baseline inventory")
    expected = {
        "\n".join([f"{field}: {CHANGES.get(r['id'], {}).get(field, r[field])}"
                   for field in DISPLAY] + lines[6:])
        for r in matches
    }
    require(len(expected) == 1, "Ambiguous expected lookup result")
    return expected.pop()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir", "quality-report", "osm-report", "output-dir"):
        p.add_argument("--"+arg, required=True, type=Path)
    a = p.parse_args()
    base, out = a.release_dir.resolve(), a.output_dir.resolve()
    require(not out.exists(), "Choose a fresh output directory")
    require(sha256(base/"manifest.json") == MANIFEST and sha256(base/"AN.db.gz") == SOURCE,
            "Pinned release baseline mismatch")
    require(sha256(a.quality_report) == QUALITY and sha256(a.osm_report) == OSM,
            "Pinned reviewed report mismatch")
    quality = json.loads(a.quality_report.read_text(encoding="utf-8"))
    osm = json.loads(a.osm_report.read_text(encoding="utf-8"))
    reviewed, matches = verify_reviews(quality, osm)
    manifest = json.loads((base/"manifest.json").read_text(encoding="utf-8"))
    entries = [x for x in manifest["packs"] if x["id"] == "AN"]
    require(len(entries) == 1 and manifest["schemaVersion"] == 2, "Unexpected manifest")
    entry = entries[0]
    require(entry["version"] == 3 and entry["sha256"] == SOURCE
            and entry["compressedBytes"] == (base/"AN.db.gz").stat().st_size,
            "Manifest does not match release archive")
    print("[15%] Pinned baseline and both reviewed evidence reports verified", flush=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".an-stage-", dir=out.parent) as tmp:
        root = Path(tmp)
        dest = root/"candidate"
        dest.mkdir()
        original, candidate = root/"baseline.db", dest/"AN.db"
        with gzip.open(base/"AN.db.gz", "rb") as f, original.open("wb") as g:
            shutil.copyfileobj(f, g)
        require(original.stat().st_size == entry["uncompressedBytes"], "Uncompressed size mismatch")
        shutil.copyfile(original, candidate)
        with closing(read_db(original)) as before, closing(sqlite3.connect(candidate)) as after:
            integrity(before)
            source = verify_baseline(before, reviewed)
            meta = dict(before.execute("SELECT key,value FROM pack_meta"))
            require((meta["pack_id"], meta["pack_version"], meta["schema_version"]) == ("AN", "3", "3"),
                    "Source metadata mismatch")
            after.execute("PRAGMA foreign_keys=ON")
            after.execute("PRAGMA secure_delete=ON")
            with after:
                for i, fields in CHANGES.items():
                    for field, value in fields.items():
                        require(after.execute(f"UPDATE place SET {field}=? WHERE id=?", (value,i)).rowcount == 1,
                                f"Update failed: {i}/{field}")
                require(after.execute("UPDATE pack_meta SET value='4' WHERE key='pack_version' AND value='3'").rowcount == 1,
                        "Version update failed")
            integrity(after)
            compare(before, after)
            retained = rows(after)
            expected = {i: {**r, **CHANGES.get(i, {})} for i,r in source.items()}
            require(retained == expected and len(retained) == 85, "Unexpected place change")
            require(not any(suspect(r[k]) for r in retained.values() for k in FIELDS), "Suspect display label remains")
            require(all(r["sub_district"] for r in retained.values() if r["place_type"] != "administrative_boundary"),
                    "Missing settlement tehsil remains")
        print("[50%] 20 corrected records; all geometry, RTree and other data unchanged", flush=True)
        subprocess.run([sys.executable, str(Path(__file__).with_name("validate_geographic_pack.py")),
                        str(candidate), "--expected-pack-id", "AN", "--expected-state-code", "IN-AN"], check=True)
        with closing(read_db(original)) as before, closing(read_db(candidate)) as after:
            compare(before, after)
        tests = [(str(i), r["latitude"], r["longitude"]) for i,r in source.items()] + CONTROLS
        regressions = []
        for label, lat, lon in tests:
            old = lookup(original,lat,lon).strip()
            new = lookup(candidate,lat,lon).strip()
            require(new == expected_lookup(old, source), f"Unexpected lookup: {label}\n{old}\n{new}")
            if "outside" in label:
                require(new == "resolution_method: outside_pack", f"Outside control failed: {label}")
            if label in {"17","28","29","50","70"}:
                i=int(label)
                require(new.startswith(f"name: {retained[i]['name']}\n") and
                        f"\nsub_district: {TEHSIL}\n" in new,
                        f"Corrected locality did not resolve: {label}")
            regressions.append({"label":label,"before":old,"after":new})
        print(f"[90%] All {len(regressions)} coordinate regressions passed", flush=True)
        archive = dest/"AN.db.gz"
        gzip_deterministic(candidate, archive)
        require(gzip_matches(candidate,archive), "Gzip round-trip failed")
        entry.update(version=4,sha256=sha256(archive),compressedBytes=archive.stat().st_size,
                     uncompressedBytes=candidate.stat().st_size)
        manifest["generatedAt"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        (dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
        report = {"packId":"AN","sourceVersion":3,"candidateVersion":4,"sourceSha256":SOURCE,
                  "sourceManifestSha256":MANIFEST,"qualityReportSha256":QUALITY,"osmReportSha256":OSM,
                  "osmBaseTimestamps":osm["osmBaseTimestamps"],"osmMatches":28,"candidateSha256":entry["sha256"],
                  "records":85,"changedRecords":len(CHANGES),"unchangedRecords":85-len(CHANGES),"removedRecords":0,
                  "geometryRows":754,"coordinateRegressions":len(regressions),"nameChanges":len(NAMES),
                  "legacyTehsilChanges":len(LEGACY_IDS),"missingTehsilAssignments":len(MISSING),
                  "remainingSuspectLabels":0,"remainingMissingSettlementTehsils":0,
                  "subdistrictGeometryCoverageGapIds":sorted(MISSING),"administrativeFallbackIds":[70],
                  "schemaAndOtherRowsUnchanged":True,"geometryAndRTreeUnchanged":True,
                  "geographicValidatorPassed":True,"gzipRoundTripPassed":True,"releasePublished":False,
                  "reviewOnly":True,"releaseReady":False,
                  "changes":[{"id":i,"before":{k:source[i][k] for k in fields},"after":fields}
                             for i,fields in sorted(CHANGES.items())],
                  "retainedNameInventory":{k:sorted({r[k] for r in retained.values() if r[k] is not None})
                                           for k in FIELDS}}
        (dest/"name-correction-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (dest/"coordinate-regressions.json").write_text(json.dumps(regressions,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        dest.rename(out)
    print(json.dumps({k:v for k,v in report.items() if k not in {"retainedNameInventory","changes"}},indent=2),flush=True)


if __name__ == "__main__":
    main()
