#!/usr/bin/env python3
"""Stage the 14 corroborated AR name changes on the pinned v5 source."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require, read_db, integrity, verify_unchanged
from check_india_name_lookup import lookup
from prepare_ar_census_name_review import OLD, CURRENT, PRIORITY, ARCHIVE, TARGETS, CENSUS, CENSUS_TV, HANDBOOK
from stage_uttarakhand_final_names import rows, winning_id, expected_lookup
from state_tools import sha256, gzip_deterministic, gzip_matches
from test_locality_lookup import contains, parse_ring

CENSUS_REPORT = "b7352ba8c0451ca537ecb2aef82e839387f7900f543e10efe3d1dc31189c7c6a"
OSM_REPORT = "d340a56d1f51795a5aadc2a15fcc1cb50741c4399eb7848f389ab6a9e2c525bc"
LIMEKING = "https://uppersubansiri.nic.in/circles/"
FALLBACK = "Administrative area: Limeking Circle"
NAMES = {i: entry[3] if entry[3] else FALLBACK for i, entry in TARGETS.items()}
OSM_IDS = {
    245: 4476189887, 653: 8910386476, 657: 8910562111, 678: 8912362835,
    698: 8917805847, 701: 8918183280, 705: 8919007722, 709: 8921179486,
    710: 8921179488, 718: 8923715929, 721: 8924617551, 730: 8925204054,
    2216: 963440412, 2233: 964239518,
}
WAYS = {2216: 8.8, 2233: 7.2}
PEERS = {698: 2227, 701: 2229, 710: 2234, 2216: 676}
CONTROLS = [("Itanagar", 27.0844, 93.6053), ("Daporijo", 27.9853, 94.2226),
            ("Guwahati outside", 26.1806, 91.7539), ("Kolkata outside", 22.5726, 88.3639)]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_reports(census_path, osm_path):
    require(sha256(census_path) == CENSUS_REPORT and sha256(osm_path) == OSM_REPORT,
            "Reviewed evidence hash differs")
    a, b = read(census_path), read(osm_path)
    require((a["packId"], a["sourceVersion"], a["sourceSha256"],
             a["sourceManifestSha256"], a["currentManifestSha256"], a["priorityEvidenceSha256"])
            == ("AR", 5, ARCHIVE, OLD, CURRENT, PRIORITY) and
            a["reviewOnly"] and not a["databaseModified"] and not a["releasePublished"] and
            a["reviewedRecords"] == 14 and a["censusCodeRecords"] == 13 and
            a["genericWithoutCodeRecords"] == 1 and a["sources"] == [CENSUS, CENSUS_TV, HANDBOOK],
            "Wrong Census review provenance")
    require(b["packId"] == "AR" and b["reviewOnly"] and not b["databaseModified"] and
            b["source"] == "https://overpass-api.de/api/interpreter" and b["httpMethod"] == "GET"
            and b["counts"] == {"review_exact_name": 14}, "Wrong source-object review")
    c = {x["record"]["id"]: x for x in a["records"]}
    o = {x["record"]["id"]: x for x in b["records"]}
    require(len(c) == len(o) == len(a["records"]) == len(b["records"]) == 14 and
            set(c) == set(o) == set(TARGETS), "Review IDs differ")
    evidence = []
    for i, (old, code, census, name) in TARGETS.items():
        x, v = c[i], o[i]
        r = x["record"]
        require((r["name"], x["censusVillageCode"], x["censusName"], x["proposedDisplayName"])
                == (old, code, census, name) and r["state_code"] == "IN-AR" and
                r["admin_level"] is None and x["geometryCount"] == int(i in WAYS) and
                not x["sameCoordinateRecords"] and
                [z["id"] for z in x["existingDisplayNameRecords"]] == ([PEERS[i]] if i in PEERS else []),
                f"Census/geometry/peer scope differs: {i}")
        require(v["record"] == dict(r, packId="AR") and len(v["exactNameMatches"]) == 1,
                f"OSM source row differs: {i}")
        m = v["exactNameMatches"][0]
        tags = m["tags"]
        require(m["id"] == OSM_IDS[i] and tags["name"] == old and
                tags["place"] == r["place_type"], f"OSM identity differs: {i}")
        if i in WAYS:
            require(m["type"] == "way" and m["distanceMetres"] == WAYS[i],
                    f"OSM way mismatch: {i}")
        else:
            require(m["type"] == "node" and m["distanceMetres"] == 0 and
                    (m["latitude"], m["longitude"]) == (r["latitude"], r["longitude"]),
                    f"OSM node mismatch: {i}")
        if i == 245:
            require(tags == {"name": "place", "place": "locality"} and not v["nearestOtherPlaces"],
                    "Unexpected alternate locality evidence")
        elif i == 705:
            # The name suffix agrees with the official Census code 266829;
            # the OSM note has a different number (277829). Preserve the
            # existing local romanization and record the discrepancy.
            require(tags["note"] == "2011 census code: 277829" and code == "266829",
                    "Previously reviewed conflicting code changed")
        else:
            require(tags["note"].split(":")[-1].strip() == code,
                    f"Source Census code differs: {i}")
        evidence.append({"record": r, "replacementName": NAMES[i],
                         "method": "administrative_fallback" if i == 245 else "census_code_identity",
                         "censusVillageCode": code, "censusName": census,
                         "osmSource": m, "geometryCount": x["geometryCount"],
                         "containingAdministrativePolygons": x["containingAdministrativePolygons"],
                         "retainedSameNameRecords": x["existingDisplayNameRecords"]})
    return c, evidence, b["osmBaseTimestamps"]


def verify_source(conn, reviewed):
    original = rows(conn)
    require(len(original) == 2786 and
            conn.execute("SELECT COUNT(*) FROM place_geometry").fetchone()[0] == 380 and
            conn.execute("SELECT COUNT(*) FROM place_geometry_rtree").fetchone()[0] == 380,
            "Unexpected original counts")
    meta = dict(conn.execute("SELECT key,value FROM pack_meta"))
    require((meta["pack_id"], meta["pack_version"], meta["schema_version"]) == ("AR", "5", "3"),
            "Wrong pack metadata")
    rings = [(i, n, level, parse_ring(g)) for i,n,level,g in conn.execute("""
        SELECT p.id,p.name,p.admin_level,g.geometry FROM place p
        JOIN place_geometry g ON g.place_id=p.id WHERE p.place_type='administrative_boundary'
    """)]
    for i, x in reviewed.items():
        r = original[i]
        require(r == x["record"], f"Source row differs: {i}")
        owned = [parse_ring(g[0]) for g in conn.execute(
            "SELECT geometry FROM place_geometry WHERE place_id=?", (i,))]
        require(len(owned) == x["geometryCount"], f"Source geometry count differs: {i}")
        if i in WAYS:
            # A way's Overpass center is a bounding-box center, not the stored
            # representative point. Check stored geometry ownership and
            # representative containment; don't mistake that offset for a move.
            require(any(contains(g, r["latitude"], r["longitude"]) for g in owned),
                    f"Source representative not inside its polygon: {i}")
        hits = {(j,n,l) for j,n,l,g in rings if contains(g,r["latitude"],r["longitude"])}
        require(hits == {(z["id"],z["name"],z["level"]) for z in x["containingAdministrativePolygons"]},
                f"Source administrative containment differs: {i}")
        if i in PEERS:
            require(original[PEERS[i]] == x["existingDisplayNameRecords"][0], f"Peer changed: {i}")
    return original


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir", "current-manifest", "census-report", "osm-report", "output-dir"):
        p.add_argument("--" + n, type=Path, required=True)
    a = p.parse_args()
    require(not a.output_dir.exists(), "Choose fresh output directory")
    source_manifest = a.release_dir / "manifest.json"
    source = a.release_dir / "AR.db.gz"
    require(sha256(source_manifest) == OLD and sha256(a.current_manifest) == CURRENT and
            sha256(source) == ARCHIVE, "Pinned baseline mismatch")
    manifest = read(a.current_manifest)
    require(len(manifest["packs"]) == 36 and len({x["id"] for x in manifest["packs"]}) == 36,
            "Wrong manifest scope")
    entry = next(x for x in manifest["packs"] if x["id"] == "AR")
    require(entry == next(x for x in read(source_manifest)["packs"] if x["id"] == "AR") and
            entry["version"] == 5 and entry["sha256"] == ARCHIVE and
            entry["compressedBytes"] == source.stat().st_size, "Source archive differs")
    reviewed, evidence, stamps = verify_reports(a.census_report, a.osm_report)
    print("[15%] Exact source IDs, Census code evidence and both report hashes verified", flush=True)
    a.output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ar-census-stage-", dir=a.output_dir.parent) as tmp:
        root = Path(tmp); dest = root / "candidate"; dest.mkdir()
        original = root / "baseline.db"; db = dest / "AR.db"
        with gzip.open(source, "rb") as f, original.open("wb") as g:
            shutil.copyfileobj(f, g)
        require(original.stat().st_size == entry["uncompressedBytes"], "Source DB size differs")
        with closing(read_db(original)) as before:
            integrity(before)
            old = verify_source(before, reviewed)
            shutil.copyfile(original, db)
            expected = {i: dict(r, name=NAMES.get(i,r["name"])) for i,r in old.items()}
            with closing(sqlite3.connect(db)) as after:
                after.execute("PRAGMA foreign_keys=ON"); after.execute("PRAGMA secure_delete=ON")
                with after:
                    for i, value in sorted(NAMES.items()):
                        require(after.execute("UPDATE place SET name=? WHERE id=? AND name=?",
                                              (value,i,old[i]["name"])).rowcount == 1, f"Name update failed: {i}")
                    require(after.execute("UPDATE pack_meta SET value='6' WHERE key='pack_version' AND value='5'").rowcount == 1,
                            "Version update failed")
                integrity(after)
                verify_unchanged(before, after, NAMES, 6)
                require(rows(after) == expected and len(NAMES) == 14, "Unexpected place changes")
                require(not {old[i]["name"] for i in NAMES} & {r["name"] for r in expected.values()},
                        "One of the reviewed old labels remains")
                print("[50%] 14 name changes; all geometries, RTree and other logical data unchanged", flush=True)
                checks = 0
                for r in old.values():
                    y,x = r["latitude"],r["longitude"]
                    if y is None or x is None: continue
                    require(winning_id(before,y,x) == winning_id(after,y,x),
                            f"Representative lookup identity changed: {r['id']}")
                    checks += 1
                # Independent raw lookup on all affected representatives,
                # existing clean-name peers, and four geographical controls.
                tests = [(f"AR:{i}", old[i]["latitude"],old[i]["longitude"])
                         for i in sorted(set(NAMES) | set(PEERS.values()))] + CONTROLS
                regressions = []
                for label,y,x in tests:
                    winner = winning_id(before,y,x)
                    require(winner == winning_id(after,y,x), f"Lookup winner changed: {label}")
                    first, last = lookup(original,y,x).strip(), lookup(db,y,x).strip()
                    require(first == expected_lookup(first,winner,old) and
                            last == expected_lookup(first,winner,expected), f"Lookup display changed unexpectedly: {label}")
                    if label.endswith("outside"):
                        require(winner is None and last == "resolution_method: outside_pack", f"Outside check failed: {label}")
                    regressions.append({"label":label,"latitude":y,"longitude":x,"winnerId":winner,
                                        "before":first,"after":last})
        subprocess.run([sys.executable,str(Path(__file__).with_name("validate_geographic_pack.py")),str(db),
                        "--expected-pack-id","AR","--expected-state-code","IN-AR"],check=True)
        print(f"[90%] {checks} representative identities and {len(regressions)} targeted/control lookup regressions passed", flush=True)
        archive = dest / "AR.db.gz"
        gzip_deterministic(db,archive)
        require(gzip_matches(db,archive), "Gzip round trip failed")
        entry.update(version=6,sha256=sha256(archive),compressedBytes=archive.stat().st_size,
                     uncompressedBytes=db.stat().st_size)
        require([x for x in manifest["packs"] if x["id"] != "AR"] ==
                [x for x in read(a.current_manifest)["packs"] if x["id"] != "AR"], "Other pack entries changed")
        manifest["generatedAt"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
        (dest / "manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
        coord = dest / "coordinate-regressions.json"
        coord.write_text(json.dumps(regressions,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        changes = dest / "changes.json"
        changes.write_text(json.dumps(evidence,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        report = {"packId":"AR","sourceVersion":5,"candidateVersion":6,"sourceSha256":ARCHIVE,
                  "sourceManifestSha256":CURRENT,"originalArchiveManifestSha256":OLD,
                  "censusReportSha256":CENSUS_REPORT,"osmReportSha256":OSM_REPORT,
                  "osmBaseTimestamps":stamps,"references":[CENSUS,CENSUS_TV,HANDBOOK,LIMEKING],
                  "candidateManifestSha256":sha256(dest/"manifest.json"),"candidateSha256":entry["sha256"],
                  "entry":entry,"records":len(old),"changedRecords":14,"unchangedRecords":len(old)-14,
                  "removedRecords":0,"geometryRows":380,"censusCodeChanges":13,"administrativeFallbackIds":[245],
                  "retainedSameNamePeerIds":sorted(PEERS.values()),"remainingReviewedOldLabels":0,
                  "representativeIdentityChecks":checks,"coordinateRegressions":len(regressions),
                  "coordinateReportSha256":sha256(coord),"changesReportSha256":sha256(changes),
                  "geometryAndRTreeUnchanged":True,"schemaAndOtherRowsUnchanged":True,
                  "geographicValidatorPassed":True,"gzipRoundTripPassed":True,"unchangedPackCount":35,
                  "reviewOnly":True,"releasePublished":False,
                  "note":"Name-only changes. Existing topology issues, duplicated settlement representations, "
                         "other hierarchy and boundary issues not addressed. No actual new settlement name for ID 245."}
        (dest / "name-correction-report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        dest.rename(a.output_dir)
        print(json.dumps(report,indent=2,ensure_ascii=False),flush=True)


if __name__ == "__main__":
    main()
