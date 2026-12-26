#!/usr/bin/env python3
"""Apply explicitly reviewed AR v3 changes to a non-release SQLite preview."""
import argparse
from collections import Counter
from contextlib import closing
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from audit_india_names import COLUMNS, FIELDS, classify, sha256
from apply_india_name_corrections import require, progress, read_db, integrity
from test_locality_lookup import contains, parse_ring, SETTLEMENT_TYPES
from review_arunachal_pmgsy import BLOB, SOURCE, metres

LGD_REFERENCE = "https://ramseraph.github.io/opendata/lgd/"
LGD_SHA256 = "ca1bdce689c60c251a34f59e7a52c53098552d16ce57239a47e8a63a05dd018c"
SOI_REFERENCE = "https://nwdp.nwic.gov.in/dataset/village-boundary/resource/e47e23ab-7f6a-432a-8218-aa7e778e170c"
APPROXIMATE_PREFIX = "Approximate nearby: "


def normalized_admin(value):
    return "".join(c for c in value.lower() if c.isalnum())


FOREIGN = "林芝市 ཉིང་ཁྲི་གྲོང་ཁྱེར།"


def rows(conn):
    return {r[0]: dict(zip(COLUMNS, r)) for r in
            conn.execute("SELECT " + ",".join(COLUMNS) + " FROM place")}


def boundaries(conn, lat, lon):
    query = """SELECT p.id,p.name,p.admin_level,g.geometry
        FROM place_geometry_rtree r JOIN place_geometry g ON r.id=g.id
        JOIN place p ON p.id=g.place_id
        WHERE p.place_type='administrative_boundary'
        AND r.min_lat<=? AND r.max_lat>=? AND r.min_lng<=? AND r.max_lng>=?"""
    return {(i, n, level) for i, n, level, geom in
            conn.execute(query, (lat, lat, lon, lon))
            if contains(parse_ring(geom), lat, lon)}


def verify(before, after, expected, removed):
    integrity(after)
    require(after.execute("SELECT rtreecheck('place_geometry_rtree')").fetchone() == ("ok",),
            "RTree integrity failed")
    schema = "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name"
    objects = before.execute(schema).fetchall()
    require(objects == after.execute(schema).fetchall(), "Schema changed")
    require(rows(after) == expected, "Unexpected place changes")
    for kind, table, _, _ in objects:
        if kind != "table" or table == "place" or table.startswith("place_geometry_rtree_"):
            continue  # RTree shadow layout can change when deleting entries.
        ident = '"' + table.replace('"', '""') + '"'
        old = before.execute(f"SELECT * FROM {ident}").fetchall()
        new = after.execute(f"SELECT * FROM {ident}").fetchall()
        if table in ("place_geometry", "place_geometry_rtree"):
            old = [row for row in old if row[0] not in removed]
        require(Counter(old) == Counter(new), f"Unexpected change in {table}")


def apply(before, after, mapping):
    original = rows(before)
    require(len(original) == mapping["expectedRecords"], "Unexpected source row count")
    require(dict(before.execute("SELECT key,value FROM pack_meta")).get("pack_id") == "AR",
            "Wrong pack")
    expected = {i: dict(r) for i, r in original.items()}
    boundary = mapping["removeBoundary"]
    bid = boundary["id"]
    require(bid == 2356 and original.get(bid) == boundary and
            boundary["name"] == boundary["district"] == FOREIGN and
            boundary["admin_level"] == "5" and boundary["place_type"] == "administrative_boundary",
            "Conflicting boundary identity mismatch")
    district_changes = mapping["districtChanges"]
    name_changes = mapping["nameChanges"]
    district_ids = [c["original"]["id"] for c in district_changes]
    require(len(set(district_ids)) == len(district_ids) and bid not in district_ids and
            set(district_ids) | {bid} == {i for i, r in original.items() if r["district"] == FOREIGN},
            "District review does not cover exactly the conflicting rows")
    for i, change in enumerate(district_changes, 1):
        row = change["original"]
        rid = row["id"]
        require(original.get(rid) == row, f"District row mismatch: {rid}")
        target = change["district"]
        require(target in ("Dibang Valley", "Upper Siang", "Upper Subansiri") and
                target in mapping["districtReferences"], f"Unapproved district: {target}")
        hits = boundaries(before, row["latitude"], row["longitude"])
        require({x for x in hits if x[2] == "5"} == {
            (bid, FOREIGN, "5"), (change["districtId"], target, "5")},
            f"Ambiguous district polygon: {rid}")
        require((change["circleId"], row["sub_district"], "6") in hits and
                any(x[1:] == ("Arunachal Pradesh", "4") for x in hits),
                f"Circle/state polygon mismatch: {rid}")
        expected[rid]["district"] = target
        if i % 20 == 0 or i == len(district_changes):
            progress(15 + int(40*i/len(district_changes)), f"District polygons verified {i}/{len(district_changes)}")
    seen = set()
    approximate = []
    for change in name_changes:
        row = change["original"]
        rid = row["id"]
        name, source = change["name"], change["source"]
        require(rid not in seen and original.get(rid) == row, f"Name row mismatch: {rid}")
        seen.add(rid)
        kind = (classify(row["name"]) or {}).get("kind")
        require(row["place_type"] in SETTLEMENT_TYPES and kind in ("native-only", "mixed-script"),
                f"Protected existing name: {rid}")
        require(name.strip() == name and name and name.isascii() and any(c.isalpha() for c in name)
                and (source.get("officialReference") or source.get("reference", "")).startswith("https://"),
                f"Unverified English replacement: {rid}")
        if source.get("method") == "retain-verified-latin-suffix":
            # Only strip a reviewed non-Latin prefix, preserving the entire
            # original English portion verbatim. Never rewrite a mixed name.
            prefix, separator, suffix = row["name"].rpartition(" ")
            require(kind == "mixed-script" and separator and suffix == name and
                    (classify(prefix) or {}).get("kind") == "native-only" and
                    source.get("confirmedName") == name,
                    f"Protected mixed-script name: {rid}")
        elif source.get("method") in ("reviewed-approximate-nearby", "reviewed-approximate-admin-conflict",
                                     "reviewed-approximate-panchayat-context",
                                     "reviewed-approximate-bhuvan-address"):
            # This is a display label for a nearby registered settlement, not
            # an assertion that the original feature has that exact name.
            nearby = source["nearbyName"]
            lgd = source["lgd"]
            pm = source["pmgsyCorroboration"]
            district_matches = normalized_admin(lgd["district"]) == normalized_admin(expected[rid]["district"])
            circle_matches = normalized_admin(lgd["subdistrict"]) == normalized_admin(row["sub_district"])
            conflict = None
            label = APPROXIMATE_PREFIX + nearby
            bhuvan = source["method"] == "reviewed-approximate-bhuvan-address"
            corroboration = source["additionalEvidence"]
            names_match = nearby == lgd["villageName"] == pm["HAB_NAME"]
            if bhuvan:
                # These are explicitly reviewed source spelling variants, not
                # a fuzzy matcher that could accept a different village.
                variants = {
                    1458: ("Awali (132 Km)", "Awali (132 Km)", "Awali", "Awali"),
                    1533: ("Mukuthing", "Mukuthing", "Mukhuthing", "Mukuthing"),
                    1779: ("Gotopu I", "Gotopu -I", "Gotupu-I", "Gotopu 1"),
                    1780: ("Balapu II", "Balapu -Ii", "Balapu II", "Balapu 2"),
                    1860: ("Jime", "Jime", "Zime", "Jime"),
                    1863: ("Tabi Ripo", "Tabi Ripo", "Tabiripo", "Tabi Ripo"),
                    1897: ("Dupu (Including Cheying Camp)", "Dupu(Including Cheying Camp)",
                           "Dupu", "Dupu Including Cheying Camp"),
                    1964: ("Youron", "Youron", "Yuron", "Yuron"),
                }
                observed = (nearby, lgd["villageName"], pm["HAB_NAME"], corroboration["addressName"])
                names_match = len(set(observed)) == 1 or variants.get(rid) == observed
            if source["method"] == "reviewed-approximate-admin-conflict":
                conflict = {"originalDistrict": expected[rid]["district"],
                            "originalSubdistrict": row["sub_district"],
                            "lgdDistrict": lgd["district"],
                            "lgdSubdistrict": lgd["subdistrict"]}
                require(not (district_matches and circle_matches) and
                        source.get("administrativeConflict") == conflict and
                        source.get("userApprovedApproximateConflict") is True,
                        f"Invalid explicit administrative conflict: {rid}")
                if not district_matches:
                    label += f" ({lgd['district']})"
            elif source["method"] == "reviewed-approximate-panchayat-context":
                # A school label establishes context only. Allow the explicitly
                # approved Aguli record, without inventing a second village point.
                require(rid == 1969 and nearby == "Aguli" and
                        district_matches and normalized_admin(row["sub_district"]) ==
                        normalized_admin(lgd["subdistrict"] + " Circle") and
                        source.get("userApprovedApproximateContext") is True,
                        f"Invalid explicit panchayat context: {rid}")
            elif bhuvan:
                # A reverse address is not a measured village coordinate.
                # Require same district and retain all administrative variants
                # (including explicitly approved different circles).
                administrative = {
                    "originalDistrict": expected[rid]["district"],
                    "originalSubdistrict": row["sub_district"],
                    "lgdDistrict": lgd["district"],
                    "lgdSubdistrict": lgd["subdistrict"],
                    "bhuvanDistrict": corroboration["district"],
                    "bhuvanSubdistrict": corroboration["subdistrict"],
                }
                require(source.get("userApprovedApproximateAddress") is True and
                        district_matches and normalized_admin(corroboration["district"]) ==
                        normalized_admin(expected[rid]["district"]) and
                        source.get("administrativeReview") == administrative and
                        (circle_matches or source.get("userApprovedCircleDifference") is True),
                        f"Invalid explicit Bhuvan address review: {rid}")
                if not circle_matches:
                    conflict = administrative
            else:
                require(district_matches and circle_matches,
                        f"Unverified approximate nearby evidence: {rid}")
            require(kind == "native-only" and name == label and
                    names_match and
                    lgd["reference"] == LGD_REFERENCE and lgd["sha256"] == LGD_SHA256 and
                    lgd["stateCode"] == "12" and lgd["villageCode"].isdigit() and
                    pm["reference"] == SOURCE and pm["datasetGitBlob"] == BLOB and
                    pm["HAB_ID"].isdigit() and
                    metres(row["latitude"], row["longitude"], pm["lat"], pm["lon"]) ==
                    pm["distance_metres"] <= 150 and
                    source["identityNote"].strip() and source["exactIdentityVerified"] is False,
                    f"Unverified approximate nearby evidence: {rid}")
            if bhuvan:
                screenshot_hash = corroboration["screenshotSha256"]
                require(corroboration["kind"] == "bhuvan-reverse-address" and
                        corroboration["reference"] ==
                        "https://bhuvan-app1.nrsc.gov.in/bhuvan2d/bhuvan/bhuvan2d.php" and
                        (corroboration["queryLat"], corroboration["queryLon"]) ==
                        (row["latitude"], row["longitude"]) and
                        corroboration["screenshot"] == f"{rid}-bhuvan-review.png" and
                        len(screenshot_hash) == 64 and
                        all(c in "0123456789abcdef" for c in screenshot_hash) and
                        corroboration["villageLocationVerified"] is False,
                        f"Invalid contextual Bhuvan evidence: {rid}")
            elif source["method"] == "reviewed-approximate-panchayat-context":
                require(corroboration["kind"] == "panchayat-and-bhuvan-school-context" and
                        corroboration["reference"] == "https://dibangvalley.nic.in/mipi-anini-alinye-panchayat/" and
                        corroboration["schoolReference"] == "https://dibangvalley.nic.in/public-utility-category/schools/" and
                        corroboration["mapReference"] == "https://bhuvan-app1.nrsc.gov.in/bhuvan2d/bhuvan/bhuvan2d.php" and
                        corroboration["panchayat"] == "Matoli" and
                        corroboration["schoolLabel"] == "Government 4 School Matoli" and
                        corroboration["villageName"] == nearby and
                        lgd["villageCode"] == "265950" and pm["HAB_ID"] == "15852" and
                        pm["distance_metres"] <= 25 and
                        corroboration["villageLocationVerified"] is False,
                        f"Invalid contextual nearby evidence: {rid}")
            elif corroboration["kind"] == "bharatmaps-marker":
                require(corroboration["reference"] == "https://bharatmaps.gov.in/BharatMapsMVC/Home/Map" and
                        corroboration["name"] == nearby and
                        metres(row["latitude"], row["longitude"],
                               corroboration["lat"], corroboration["lon"]) ==
                        corroboration["distance_metres"] <= 150,
                        f"Invalid Bharatmaps nearby evidence: {rid}")
            else:
                require(corroboration["kind"] == "soi-polygon" and
                        corroboration["reference"] == SOI_REFERENCE and
                        corroboration["name"] == nearby and
                        corroboration["villageCode"] == lgd["villageCode"] and
                        0 <= corroboration["distance_metres"] <= 150,
                        f"Invalid SOI nearby evidence: {rid}")
            accepted_names = {normalized_admin(x) for x in (nearby, lgd["villageName"], pm["HAB_NAME"])}
            if bhuvan:
                accepted_names.add(normalized_admin(corroboration["addressName"]))
            require(not any(r["id"] != rid and
                            (normalized_admin(r["name"]) in accepted_names if bhuvan
                             else r["name"].casefold() == nearby.casefold()) and
                            r["place_type"] in SETTLEMENT_TYPES and
                            metres(row["latitude"], row["longitude"], r["latitude"], r["longitude"]) <= 3000
                            for r in original.values()
                            if r["name"] and r["latitude"] is not None and r["longitude"] is not None),
                    f"Nearby existing English name: {rid}")
            approximate.append({"id": rid, "label": name, "nearbyName": nearby,
                                "exactIdentityVerified": False})
            if conflict is not None:
                approximate[-1]["administrativeConflict"] = conflict
            if source["method"] == "reviewed-approximate-panchayat-context" or bhuvan:
                approximate[-1]["contextOnly"] = True
            if bhuvan:
                approximate[-1]["administrativeReview"] = source["administrativeReview"]
        elif source.get("method") == "reviewed-indian-name":
            # The external evidence is manually reviewed, never inferred merely
            # from the nearest reference point. Recheck row and evidence identity.
            pm = source["pmgsyCorroboration"]
            require(kind == "native-only" and source["confirmedName"] == name and
                    row["name"] in source["tags"].values() and
                    (source["lat"], source["lon"]) == (row["latitude"], row["longitude"]) and
                    source["osmType"] == "node" and isinstance(source["osmId"], int) and
                    pm["reference"] == SOURCE and pm["datasetGitBlob"] == BLOB and
                    pm["HAB_ID"].isdigit() and pm["HAB_NAME"].isascii() and
                    bool(source["identityNote"].strip()) and
                    metres(row["latitude"], row["longitude"], pm["lat"], pm["lon"]) ==
                    pm["distance_metres"] <= 1000,
                    f"Unverified Indian name evidence: {rid}")
            if "crosswalk" in source:
                cross = source["crosswalk"]
                require(cross["reference"].startswith("https://") and
                        cross["originalName"] == row["name"] and
                        cross["confirmedName"] == name == pm["HAB_NAME"] and
                        metres(row["latitude"], row["longitude"], cross["lat"], cross["lon"]) <= 500 and
                        pm["distance_metres"] <= 100,
                        f"Invalid explicit name crosswalk: {rid}")
            else:
                require(source["osmAliasTag"] in ("name", "name:en", "name:hi") and
                        source["tags"].get(source["osmAliasTag"]) == source["osmAlias"] and
                        source["osmAlias"].isascii() and bool(source["osmAlias"].strip()),
                        f"Missing exact OSM Latin alias: {rid}")
            require(not any(r["id"] != rid and r["name"].casefold() == name.casefold() and
                            r["place_type"] in SETTLEMENT_TYPES and
                            metres(row["latitude"], row["longitude"], r["latitude"], r["longitude"]) <= 3000
                            for r in original.values()
                            if r["name"] and r["latitude"] is not None and r["longitude"] is not None),
                    f"Nearby existing English name: {rid}")
        elif source.get("method") == "reviewed-osm-history-name":
            # History identifies the same object; independent regional references
            # corroborate the name. This does not certify a Census spelling.
            require(kind == "native-only" and source["confirmedName"] == name and
                    source["tags"].get("name:en") == name and
                    row["name"] in source["tags"].values() and
                    (source["lat"], source["lon"]) == (row["latitude"], row["longitude"]) and
                    source["osmType"] == "node" and isinstance(source["osmId"], int) and
                    source["historyReference"] ==
                    f"https://api.openstreetmap.org/api/0.6/node/{source['osmId']}/history" and
                    source["additionalReference"].startswith("https://") and
                    source["reference"] != source["additionalReference"] and
                    bool(source["identityNote"].strip()),
                    f"Unverified OSM history evidence: {rid}")
            versions = source["historicalVersions"]
            require(len({v["version"] for v in versions}) >= 2 and
                    all(v["osmType"] == "node" and v["osmId"] == source["osmId"] and
                        v["source"] == source["historyReference"] and
                        v["names"].get("name") == name and
                        metres(row["latitude"], row["longitude"],
                               float(v["latitude"]), float(v["longitude"])) <= 25
                        for v in versions),
                    f"Historical name or coordinates mismatch: {rid}")
            require(not any(r["id"] != rid and r["name"].casefold() == name.casefold() and
                            r["place_type"] in SETTLEMENT_TYPES and
                            metres(row["latitude"], row["longitude"], r["latitude"], r["longitude"]) <= 3000
                            for r in original.values()
                            if r["name"] and r["latitude"] is not None and r["longitude"] is not None),
                    f"Nearby existing English name: {rid}")
        elif source.get("method") == "reviewed-gazetteer-name":
            gaz = source["gazetteer"]
            require(kind == "native-only" and source["confirmedName"] == name and
                    row["name"] in source["tags"].values() and
                    (source["lat"], source["lon"]) == (row["latitude"], row["longitude"]) and
                    source["osmType"] == "node" and isinstance(source["osmId"], int) and
                    gaz["countryCode"] == "IN" and gaz["admin1Code"] == "30" and
                    gaz["featureCode"] == "PPL" and gaz["geonameId"].isdigit() and
                    source["reference"] == f"https://www.geonames.org/{gaz['geonameId']}/" and
                    bool(source["identityNote"].strip()) and
                    metres(row["latitude"], row["longitude"], gaz["lat"], gaz["lon"]) ==
                    gaz["distance_metres"] <= 2000,
                    f"Unverified gazetteer evidence: {rid}")
            if source["identityKind"] == "exact-osm-alias":
                require(source["tags"].get("name:en") == name,
                        f"Missing exact OSM alias: {rid}")
            else:
                require(source["identityKind"] == "reviewed-historical-name" and
                        gaz["asciiName"] == name and gaz["distance_metres"] <= 100 and
                        source["officialReference"].startswith("https://") and
                        source["additionalReference"].startswith("https://"),
                        f"Unverified historical name: {rid}")
            require(not any(r["id"] != rid and r["name"].casefold() == name.casefold() and
                            r["place_type"] in SETTLEMENT_TYPES and
                            metres(row["latitude"], row["longitude"], r["latitude"], r["longitude"]) <= 3000
                            for r in original.values()
                            if r["name"] and r["latitude"] is not None and r["longitude"] is not None),
                    f"Nearby existing English name: {rid}")
        else:
            require(kind == "native-only" and
                    source["tags"].get("name:en") == name and
                    row["name"] in source["tags"].values() and
                    (source["lat"], source["lon"]) == (row["latitude"], row["longitude"]),
                    f"Unverified English replacement: {rid}")
        expected[rid]["name"] = name
    removed = {r[0] for r in before.execute("SELECT id FROM place_geometry WHERE place_id=?", (bid,))}
    require(bool(removed), "Conflicting boundary has no geometry")
    del expected[bid]
    progress(60, f"Applying {len(district_changes)} districts and {len(name_changes)} English names")
    with after:
        after.execute("PRAGMA foreign_keys=ON")
        for rid in district_ids:
            after.execute("UPDATE place SET district=? WHERE id=?", (expected[rid]["district"], rid))
        for rid in seen:
            after.execute("UPDATE place SET name=? WHERE id=?", (expected[rid]["name"], rid))
        after.executemany("DELETE FROM place_geometry_rtree WHERE id=?", [(i,) for i in removed])
        after.execute("DELETE FROM place_geometry WHERE place_id=?", (bid,))
        after.execute("DELETE FROM place WHERE id=?", (bid,))
    verify(before, after, expected, removed)
    pending = []
    for row in expected.values():
        findings = {f: classify(row[f]) for f in FIELDS if classify(row[f])}
        if findings:
            pending.append({**row, "findings": findings})
    return {"packId": "AR", "sourceVersion": 3, "reviewOnly": True,
            "releasePublished": False, "sourceRecords": len(original),
            "records": len(expected), "districtChanges": len(district_ids),
            "districtCounts": dict(Counter(c["district"] for c in district_changes)),
            "nameChanges": len(seen), "exactNameChanges": len(seen) - len(approximate),
            "approximateNameChanges": len(approximate), "approximateNames": approximate,
            "identityReviewPendingRecords": len(pending) + len(approximate), "removedBoundaryId": bid,
            "removedGeometryCount": len(removed), "existingEnglishNamesUnchanged": True,
            "otherRowsAndGeometryUnchanged": True, "pendingRecords": len(pending),
            "pendingFields": dict(Counter(f for p in pending for f in p["findings"])),
            "releaseReady": False}, pending


def run(release_dir, mapping_path, output_dir):
    release_dir, mapping_path, output_dir = map(lambda p: Path(p).resolve(),
                                               (release_dir, mapping_path, output_dir))
    require(not output_dir.exists(), "Choose a new output directory")
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    require(mapping["packId"] == "AR" and mapping["sourceVersion"] == 3 and mapping["reviewOnly"],
            "Expected AR v3 review mapping")
    progress(0, "Checking original published AR v3 archive")
    manifest = json.loads((release_dir / "manifest.json").read_text())
    entries = [p for p in manifest["packs"] if p["id"] == "AR"]
    require(manifest.get("schemaVersion") == 2 and len(entries) == 1, "Invalid India manifest")
    entry = entries[0]
    archive = release_dir / "AR.db.gz"
    require(entry["version"] == 3 and entry["sha256"] == mapping["sourceSha256"] ==
            sha256(archive) and archive.stat().st_size == entry["compressedBytes"], "Source archive mismatch")
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output_dir.parent, prefix=".ar-review-") as temp:
        root = Path(temp)
        baseline = root / "baseline.db"
        with gzip.open(archive, "rb") as src, baseline.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        require(baseline.stat().st_size == entry["uncompressedBytes"], "Source size mismatch")
        stage = root / "review"
        stage.mkdir()
        db = stage / "AR-review.db"
        shutil.copyfile(baseline, db)
        with closing(read_db(baseline)) as before, closing(sqlite3.connect(db)) as after:
            integrity(before)
            meta = dict(before.execute("SELECT key,value FROM pack_meta"))
            require(meta.get("schema_version") == "3" and meta.get("pack_version") == "3",
                    "Source metadata mismatch")
            report, pending = apply(before, after, mapping)
        progress(85, "Running geographic validator")
        subprocess.run([sys.executable, str(Path(__file__).with_name("validate_geographic_pack.py")),
                        str(db), "--expected-pack-id", "AR", "--expected-state-code", "IN-AR"], check=True)
        report["geographicValidatorPassed"] = True
        report["sourceSha256"] = mapping["sourceSha256"]
        (stage / "review-report.json").write_text(json.dumps(report, indent=2) + "\n")
        (stage / "unresolved-names.json").write_text(json.dumps(pending, ensure_ascii=False, indent=2) + "\n")
        stage.rename(output_dir)
    progress(100, f"Review only: {report['pendingRecords']} unresolved records. No release assets generated.")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-dir", required=True)
    parser.add_argument("--mapping", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    run(args.release_dir, args.mapping, args.output_dir)
