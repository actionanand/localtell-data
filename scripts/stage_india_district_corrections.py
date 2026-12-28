#!/usr/bin/env python3
"""Stage the confirmed AS/CG/GJ/OD v5 district corrections as ONE local bundle."""
import argparse
from contextlib import closing
import copy
import datetime
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from apply_india_name_corrections import require, read_db, integrity
from check_india_name_lookup import lookup
from stage_uttarakhand_final_names import table, rows, winning_id, expected_lookup, SCHEMA, SHADOWS
from state_tools import sha256, gzip_deterministic, gzip_matches

OLD_MANIFEST = "b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346"
CURRENT_MANIFEST = "946fde1df293655d96596ad60965f9bbad8726fde2699b583e8ef982920bd910"
BOUNDARY = "fc391bfaf07210a06032b7521d3f74b9235a8c938cd00182b6c8a455fc9c5b9b"
PRIORITY = "ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46"
SOI = "4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b"
# Each removal is one exact level-5 object and its single invalid ring.
SPECS = {
    "AS": ("Assam", "d0e6f641a0c12a57de37ad7f1544b4873d43cba11a5919c7573d757f5dddd0f3",
           2070, 259, 1846, 28, "peterpanenkoek", "Nagaon", 1868, 113),
    "CG": ("Chhattisgarh", "f2edd5888384d106cdd6e1eb77c77fd249a63f8a05aa48bceed1b14ef61d6941",
           5210, 219, 5041, 43, "Kalahandi", "Gariaband", 5044, 0),
    "GJ": ("Gujarat", "1c7712238efcb28bd081c06a8df1e4ee2268e3270d177ab1447d780782eafd9c",
           4063, 739, 3773, 350, "Jhabua", "Dahod", 3760, 0),
    "OD": ("Odisha", "e4cc14a156d23d5abbb2c70cb2d1ab57766e0a1338641dcefb3ab4cfb064d177",
           13798, 647, 13318, 117, "Srikakulam", "Gajapati", 13316, 51),
}
CONTROLS = {
    "AS": [("Guwahati inside", 26.1805978, 91.753943), ("Dhaka outside", 23.8103, 90.4125)],
    "CG": [("Raipur inside", 21.2514, 81.6296), ("Bhubaneswar outside", 20.2961, 85.8245)],
    "GJ": [("Ahmedabad inside", 23.0225, 72.5714), ("Mumbai outside", 19.0760, 72.8777)],
    "OD": [("Bhubaneswar inside", 20.2961, 85.8245), ("Visakhapatnam outside", 17.6868, 83.2185)],
}
AS_CIRCLE_IDS = {12, 761, 1467, 1472, 1473, 1474, 1500, 1501, 1502, 1503, 1504, 1505, 1524, 2019}
AS_NAMES = {12: "Sribhumi", 1870: "Sribhumi", 2019: "Sribhumi Sadar"}
FIELDS = ("name", "district", "sub_district", "state")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def make_plans(report_path):
    require(sha256(report_path) == BOUNDARY, "Wrong verified cross-state report")
    report = read(report_path)
    require(report["reviewOnly"] and not report["databaseModified"] and
            (report["sourceManifestSha256"], report["reviewedCurrentManifestSha256"],
             report["priorityEvidenceSha256"], report["referenceSha256"]) ==
            (OLD_MANIFEST, CURRENT_MANIFEST, PRIORITY, SOI), "Evidence provenance differs")
    plans = {}
    for pack, (state, digest, count, gc, pid, gid, bad, parent, parent_id, changed) in SPECS.items():
        p = next(x for x in report["packs"] if x["packId"] == pack)
        require((p["sourceVersion"], p["sourceSha256"], p["records"], p["geometryRows"]) ==
                (4, digest, count, gc), f"{pack}: wrong evidence snapshot")
        require(not p["otherStoredLevel4Objects"] and not p["unparsedOtherAdministrativeGeometries"],
                f"{pack}: unexpected state or geometry evidence")
        targets = {t["record"]["id"]: t for t in p["targets"]}
        require(set(targets) == ({pid, 1870} if pack == "AS" else {pid}), f"{pack}: wrong targets")
        t = targets[pid]
        require(t["record"]["name"] == bad and t["record"]["place_type"] == "administrative_boundary" and
                t["record"]["admin_level"] == "5", f"{pack}: wrong object")
        require([(g["geometryId"], g["polygonValid"]) for g in t["geometryEvidence"]] == [(gid, False)],
                f"{pack}: wrong removed ring")
        reviewed = {}
        for target in targets.values():
            for x in target["reviewedRecords"]:
                r = x["record"]; i = r["id"]
                require(x["insideHomeSOI"] and x["insideStoredCanonicalState"] and
                        x["matchingSOIReferences"] == [state] and r["state"] == state and
                        r["state_code"] == "IN-" + pack, f"{pack}: unresolved state identity {i}")
                require(i not in reviewed or reviewed[i] == x, f"{pack}: duplicate evidence {i}")
                reviewed[i] = x
        # The retained correct district must already cover the removed object's
        # representative point and every other affected record in these three cases.
        for x in t["reviewedRecords"]:
            hits = x["containingAdministrativePolygons"]
            require([(h["id"], h["name"]) for h in hits if h["level"] == "5" and h["id"] != pid]
                    == [(parent_id, parent)], f"{pack}: ambiguous replacement district")
        edits = {}
        if pack == "AS":
            a = targets[1870]
            require((a["districtAssignmentCount"], a["containedSettlementCount"], len(a["reviewedRecords"])) ==
                    (113, 107, 114) and t["districtAssignmentCount"] == t["containedSettlementCount"] == 0,
                    "AS: unexpected assignment scope")
            for x in a["reviewedRecords"]:
                r = x["record"]; i = r["id"]
                if r["district"] != "Karimganj": continue
                hits = x["containingAdministrativePolygons"]
                require([(h["id"], h["name"]) for h in hits if h["level"] == "5"] ==
                        [(1870, "Karimganj")] and [h["name"] for h in hits if h["level"] == "6"] ==
                        [r["sub_district"]], f"AS: district/circle mismatch {i}")
                edits[i] = {"district": "Sribhumi"}
            require({i for i, x in reviewed.items() if x["record"]["sub_district"] == "Karimganj"} ==
                    AS_CIRCLE_IDS, "AS: circle scope differs")
            for i in AS_CIRCLE_IDS:
                require(i in edits and [(h["id"], h["name"]) for h in
                        reviewed[i]["containingAdministrativePolygons"] if h["level"] == "6"] ==
                        [(2019, "Karimganj")], f"AS: wrong circle identity {i}")
                edits[i]["sub_district"] = "Sribhumi Sadar"
            for i, name in AS_NAMES.items():
                require(i in edits and reviewed[i]["record"]["name"] == "Karimganj", f"AS: wrong name {i}")
                edits[i]["name"] = name
            require(reviewed[12]["record"]["place_type"] == "town" and
                    reviewed[1870]["record"]["admin_level"] == "5" and
                    reviewed[2019]["record"]["admin_level"] == "6", "AS: renamed identity differs")
            # Distinct homonym in Cachar, not the renamed town.
            r = reviewed[1342]["record"]
            require(r["name"] == "Karimganj" and r["district"] == "Cachar" and r["place_type"] == "hamlet"
                    and 1342 not in edits, "AS: homonym identity differs")
        elif pack == "OD":
            require((t["districtAssignmentCount"], t["containedSettlementCount"]) == (52, 48),
                    "OD: assignment scope differs")
            for i, x in reviewed.items():
                if i == pid: continue
                r = x["record"]
                require(r["district"] == bad and x["assignedDistrict"] and
                        r["sub_district"] in {"Paralakhemundi", "Garabandha", "Gurandi", "Kashinagar"} and
                        [h["name"] for h in x["containingAdministrativePolygons"] if h["level"] == "6"] ==
                        [r["sub_district"]], f"OD: unexpected hierarchy {i}")
                edits[i] = {"district": parent}
            require({i for i in edits if reviewed[i]["record"]["place_type"] == "administrative_boundary"} ==
                    {13755, 13756, 13757}, "OD: administrative scope differs")
        else:
            require(len(reviewed) == 1 and t["containedSettlementCount"] == 0 and
                    t["districtAssignmentCount"] == (1 if pack == "GJ" else 0),
                    f"{pack}: unexpected affected records")
        require(len(edits) == changed and pid not in edits, f"{pack}: correction count differs")
        plans[pack] = (reviewed, edits)
    return plans


def verify_source(conn, pack, reviewed, edits):
    state, _, count, gc, pid, gid, bad, _, _, _ = SPECS[pack]
    integrity(conn)
    orig = rows(conn)
    require(len(orig) == count and all(orig.get(i) == x["record"] for i, x in reviewed.items()),
            f"{pack}: source row identities differ")
    meta = dict(conn.execute("SELECT key,value FROM pack_meta"))
    require((meta["pack_id"], meta["pack_version"], meta["schema_version"]) ==
            (pack, "4", "3"), f"{pack}: metadata differs")
    geoms = table(conn, "place_geometry")
    require(len(geoms) == gc and [(g[1], g[0]) for g in geoms if g[1] == pid] == [(pid, gid)],
            f"{pack}: removed geometry ownership differs")
    require(len(table(conn, "place_geometry_rtree")) == gc, f"{pack}: source RTree differs")
    if pack == "AS":
        require({i for i, r in orig.items() if r["district"] == "Karimganj"} == set(edits) and
                {i for i, r in orig.items() if r["sub_district"] == "Karimganj"} == AS_CIRCLE_IDS and
                {i for i, r in orig.items() if r["name"] == "Karimganj"} == set(AS_NAMES) | {1342},
                "AS: renamed field inventory differs")
        require(not any(bad in (r[f] or "") for i, r in orig.items() if i != pid for f in FIELDS),
                "AS: additional improper label")
    else:
        require({i for i, r in orig.items() if r["district"] == bad} ==
                (set(edits) | {pid} if pack in {"GJ", "OD"} else set()), f"{pack}: district scope differs")
    return orig


def verify_candidate(before, after, pack, orig, edits):
    _, _, _, _, pid, gid, _, _, _, _ = SPECS[pack]
    integrity(after)
    expected = {i: dict(r, **edits.get(i, {})) for i, r in orig.items() if i != pid}
    require(rows(after) == expected, f"{pack}: unexpected logical place changes")
    cols = [c[1] for c in before.execute("PRAGMA table_info(place)")]
    full = []
    for old in table(before, "place"):
        i = old[cols.index("id")]
        if i == pid: continue
        v = list(old)
        for k, value in edits.get(i, {}).items(): v[cols.index(k)] = value
        full.append(tuple(v))
    require(table(after, "place") == full, f"{pack}: full logical place comparison failed")
    for name in ("place_geometry", "place_geometry_rtree"):
        require(table(after, name) == [r for r in table(before, name) if r[0] != gid],
                f"{pack}: unexpected {name} change")
    meta = dict(before.execute("SELECT key,value FROM pack_meta")); meta["pack_version"] = "5"
    require(dict(after.execute("SELECT key,value FROM pack_meta")) == meta, f"{pack}: metadata changed")
    schema = before.execute(SCHEMA).fetchall()
    require(after.execute(SCHEMA).fetchall() == schema, f"{pack}: schema changed")
    for kind, name, _, _ in schema:
        if kind == "table" and name not in {"place", "place_geometry", "place_geometry_rtree", "pack_meta"} | SHADOWS:
            require(table(after, name) == table(before, name), f"{pack}: unexpected table change {name}")
    return expected


def stage(base, dest, pack, entry, plan):
    state, digest, count, gc, pid, gid, bad, _, _, changed = SPECS[pack]
    reviewed, edits = plan
    archive = base / f"{pack}.db.gz"
    require(entry["version"] == 4 and entry["sha256"] == digest == sha256(archive) and
            entry["compressedBytes"] == archive.stat().st_size, f"{pack}: source archive mismatch")
    original = dest.parent / f"{pack}-original.db"
    db = dest / f"{pack}.db"
    with gzip.open(archive, "rb") as src, original.open("wb") as dst: shutil.copyfileobj(src, dst)
    require(original.stat().st_size == entry["uncompressedBytes"], f"{pack}: source size differs")
    shutil.copyfile(original, db)
    with closing(read_db(original)) as before, closing(sqlite3.connect(db)) as after:
        orig = verify_source(before, pack, reviewed, edits)
        after.execute("PRAGMA foreign_keys=ON")
        after.execute("PRAGMA secure_delete=ON")
        with after:
            for i, values in sorted(edits.items()):
                for field, value in values.items():
                    require(field in {"name", "district", "sub_district"}, "Unapproved field")
                    require(after.execute(f"UPDATE place SET {field}=? WHERE id=? AND {field}=?",
                                          (value, i, orig[i][field])).rowcount == 1, f"{pack}: update failed {i}")
            require(after.execute("DELETE FROM place_geometry_rtree WHERE id=?", (gid,)).rowcount == 1,
                    f"{pack}: RTree deletion failed")
            require(after.execute("DELETE FROM place_geometry WHERE id=? AND place_id=?", (gid, pid)).rowcount == 1,
                    f"{pack}: geometry deletion failed")
            require(after.execute("DELETE FROM place WHERE id=? AND name=?", (pid, bad)).rowcount == 1,
                    f"{pack}: object deletion failed")
            require(after.execute("UPDATE pack_meta SET value='5' WHERE key='pack_version' AND value='4'").rowcount == 1,
                    f"{pack}: version update failed")
        after.execute("VACUUM")
        expected = verify_candidate(before, after, pack, orig, edits)
    subprocess.run([sys.executable, str(Path(__file__).with_name("validate_geographic_pack.py")), str(db),
                    "--expected-pack-id", pack, "--expected-state-code", "IN-" + pack], check=True)
    points = [(str(i), x["record"]["latitude"], x["record"]["longitude"]) for i, x in sorted(reviewed.items())]
    points += CONTROLS[pack]
    results = []
    with closing(read_db(original)) as before, closing(read_db(db)) as after:
        for label, y, x in points:
            old_id = winning_id(before, y, x); new_id = winning_id(after, y, x)
            require(old_id == new_id, f"{pack}: lookup winner changed at {label}")
            baseline = lookup(original, y, x).strip(); candidate = lookup(db, y, x).strip()
            require(baseline == expected_lookup(baseline, old_id, orig) and
                    candidate == expected_lookup(baseline, new_id, expected),
                    f"{pack}: coordinate regression failed {label}")
            require((candidate == "resolution_method: outside_pack") == label.endswith("outside"),
                    f"{pack}: state gate regression {label}")
            results.append({"label": label, "latitude": y, "longitude": x,
                            "winnerId": new_id, "before": baseline, "after": candidate})
    arc = dest / f"{pack}.db.gz"
    gzip_deterministic(db, arc)
    require(gzip_matches(db, arc), f"{pack}: gzip round trip failed")
    new_entry = dict(entry, version=5, sha256=sha256(arc),
                     compressedBytes=arc.stat().st_size, uncompressedBytes=db.stat().st_size)
    coord = dest / f"{pack}-coordinate-regressions.json"
    coord.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    qa = {"packId": pack, "sourceVersion": 4, "candidateVersion": 5, "sourceSha256": digest,
          "sourceRecords": count, "records": len(expected), "changedRecords": changed,
          "unchangedRecords": len(expected) - changed, "removedRecords": 1, "sourceGeometryRows": gc,
          "geometryRows": gc - 1, "districtChanges": sum("district" in v for v in edits.values()),
          "subDistrictChanges": sum("sub_district" in v for v in edits.values()),
          "nameChanges": sum("name" in v for v in edits.values()),
          "removedAdministrativeObjects": {pid: gid}, "coordinateRegressions": len(results),
          "coordinateReportSha256": sha256(coord), "entry": new_entry,
          "stateBoundaryUnchanged": True, "retainedCoordinatesAndGeometriesUnchanged": True,
          "schemaAndOtherRowsUnchanged": True, "geographicValidatorPassed": True,
          "gzipRoundTripPassed": True}
    changes = {"originalRemoved": orig[pid], "changes": [
        {"original": orig[i], "updatedFields": v} for i, v in sorted(edits.items())]}
    (dest / f"{pack}-changes.json").write_text(json.dumps(changes, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8")
    print(f"PASS {pack}: {changed} changed, 1 administrative object removed, {len(results)} coordinates", flush=True)
    return new_entry, qa


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("release-dir", "current-manifest", "boundary-report", "output-dir"):
        p.add_argument("--" + arg, type=Path, required=True)
    a = p.parse_args()
    require(not a.output_dir.exists(), "Choose a fresh output directory")
    baseline_path = a.release_dir / "manifest.json"
    require(sha256(baseline_path) == OLD_MANIFEST and sha256(a.current_manifest) == CURRENT_MANIFEST,
            "Wrong baseline manifests")
    before = read(baseline_path); current = read(a.current_manifest)
    old_entries = {e["id"]: e for e in before["packs"]}
    entries = {e["id"]: e for e in current["packs"]}
    require(len(old_entries) == len(entries) == 36 and old_entries.keys() == entries.keys() and
            {k for k in entries if entries[k] != old_entries[k]} == {"UK", "JK"},
            "Unexpected manifest delta")
    plans = make_plans(a.boundary_report)
    merged = copy.deepcopy(current)
    a.output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".district-stage-", dir=a.output_dir.parent) as tmp:
        dest = Path(tmp) / "bundle"; dest.mkdir()
        reports = {}
        for pack, plan in plans.items():
            new_entry, qa = stage(a.release_dir, dest, pack, entries[pack], plan)
            next(e for e in merged["packs"] if e["id"] == pack).update(new_entry)
            reports[pack] = qa
        require({n["id"] for n, o in zip(merged["packs"], current["packs"]) if n != o} == set(SPECS),
                "Unexpected candidate manifest delta")
        merged["generatedAt"] = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        (dest / "manifest.json").write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
        report = {"sourceManifestSha256": CURRENT_MANIFEST, "olderArchiveManifestSha256": OLD_MANIFEST,
                  "boundaryReportSha256": BOUNDARY, "referenceSha256": SOI,
                  "candidateManifestSha256": sha256(dest / "manifest.json"),
                  "changedPackIds": list(SPECS), "unchangedPackCount": 32, "packs": reports,
                  "prepublicationChecksPassed": True, "reviewOnly": True, "releasePublished": False,
                  "note": "Local bundle only. MH/RJ/TN cross-state issues intentionally not modified."}
        (dest / "publication-review.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                     encoding="utf-8")
        dest.rename(a.output_dir)
        print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
