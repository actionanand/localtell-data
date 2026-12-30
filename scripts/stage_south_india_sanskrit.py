#!/usr/bin/env python3
"""Stage and independently verify complete Sanskrit names-only sidecars."""
import argparse
import csv
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path

from stage_tamil_pilot import (
    FIELDS, SCHEMA, gzip_file, meta_for, open_base, read_json, require,
    rows_and_rings, sha256, validate_sidecar, verify_archive, write_json,
)
from sanskrit_transliteration import decide, valid_name
import sanskrit_name_policy as policy
from validate_runtime_catalog import validate_localized_names_manifest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "documentation/reviews/IN-sa-south-source-evidence.json"
EVIDENCE_SHA = "362c1fd31832ce22f593220fd7699c3794956a6f5b44e0a026b17b13ec4e62b7"
LIVE_MANIFEST_SHA = "935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173"
LIVE_TAMIL_SHA = "955ca744120960a586e98522767e260442df8c4be6e102e7deac61e08905c10c"
SNAPSHOT_MANIFEST_SHA = "13447088268a85ee7270bb21a598cbdae40e1b1937326885e4a21c17c67b9a5d"
SNAPSHOT_TAMIL_SHA = "eaa62ae0a12359e115e469cda0e939bae71b0b8562656a68c2a926c777c069ca"
RELEASE_TAG = "localized-names-in-v2"
PACKS = {
    "TN": (8, 22655, 90331), "PY": (5, 111, 444),
    "KL": (7, 9439, 37756), "KA": (7, 25629, 102516),
    "AP": (7, 37302, 149208), "TS": (4, 15902, 63608),
    "LD": (4, 23, 90),
}


def inputs(base_dir, tamil_catalog, snapshot=False):
    manifest_path = base_dir / "manifest.json"
    expected = SNAPSHOT_MANIFEST_SHA if snapshot else LIVE_MANIFEST_SHA
    require(sha256(manifest_path) == expected,
            "Base manifest changed: re-review exact identities before staging")
    require(sha256(tamil_catalog) == (SNAPSHOT_TAMIL_SHA if snapshot else LIVE_TAMIL_SHA),
            "Tamil catalog changed: never replace unreviewed language offers")
    manifest, tamil = read_json(manifest_path), read_json(tamil_catalog)
    bases = {e["id"]: e for e in manifest["packs"]}
    require(len(bases) == len(manifest["packs"]) == 36, "Expected 36 India base packs")
    require(validate_localized_names_manifest(tamil, "IN", manifest) == len(PACKS)
            and {(e["packId"], e["language"]) for e in tamil["packs"]} ==
            {(code, "ta") for code in PACKS}, "Unexpected existing language offers")
    require(all(bases[c]["version"] == v for c, (v, _, _) in PACKS.items()),
            "Unexpected base version")
    require(sha256(EVIDENCE) == EVIDENCE_SHA, "Sanskrit source evidence changed")
    evidence = read_json(EVIDENCE)["nodes"]
    keys = {(e["packId"], e["placeId"]) for e in evidence}
    require(len(keys) == len(evidence) == 4 and all(c in PACKS for c, _ in keys),
            "Unexpected source evidence inventory")
    return manifest, bases, tamil, evidence


def exact_source_names(code, rows, rings, evidence):
    verified = {}
    for e in evidence:
        if e["packId"] != code:
            continue
        i = e["placeId"]
        r = rows.get(i)
        require(r == e["base"] and r is not None and not rings.get(i),
                f"{code}/{i}: pinned source owner changed")
        require(e["osmType"] == "node" and e["sourceName"] == r["name"] and
                e["sourcePlace"] == r["place_type"] and
                e["sourceCoordinate"] == [r["latitude"], r["longitude"]] and
                valid_name(e["sourceSanskrit"]), f"{code}/{i}: source evidence invalid")
        require(i not in verified, "Duplicate verified name owner")
        verified[i] = (e["sourceSanskrit"], f"OSM node {e['osmId']}; name:sa")
    return verified


def complete(code, rows, rings, evidence):
    """Return one valid name for each nonblank field and a review reason per field."""
    verified = exact_source_names(code, rows, rings, evidence)
    localized, reasons = [], {}
    required = set()
    for i, row in rows.items():
        require(isinstance(row["name"], str) and bool(row["name"].strip()),
                f"{code}/{i}: base primary name missing")
        for f in FIELDS:
            raw = row[f]
            if raw is None or not raw.strip():
                continue
            required.add((i, f))
            decision = decide(raw, code, field=f, row=row)
            name = decision.name
            reason = decision.classification + ". " + decision.reason
            if decision.source not in ("", "Canonical base field"):
                reason += " " + decision.source
            kind = policy.SOURCE_KIND[decision.classification]
            if f == "name" and i in verified:
                reason += " Compared legacy evidence: " + verified[i][1]
            require(valid_name(name) == name, f"{code}/{i}/{f}: invalid Sanskrit name")
            localized.append((i, f, name, kind))
            reasons[(i, f)] = reason
    localized.sort()
    assert_coverage(rows, localized)
    require(set(reasons) == required, "Review provenance is incomplete")
    return localized, reasons


def assert_coverage(rows, localized):
    required = {(i, f) for i, row in rows.items() for f in FIELDS
                if row[f] is not None and row[f].strip()}
    actual = {(i, f) for i, f, _, _ in localized}
    require(len(actual) == len(localized) and actual == required,
            "Missing, extra or duplicate localized field")
    require({i for i, f, _, _ in localized if f == "name"} == set(rows),
            "Not every place has a localized primary name")
    require(all(valid_name(n) == n and kind in
                {"verified_name", "reviewed_transliteration", "generated_transliteration"}
                for _, _, n, kind in localized), "Invalid localized script/provenance")


def filename(entry):
    return f"{entry['packId']}-sa-base-v{entry['basePackVersion']}-names-v{entry['version']}.db.gz"


def sidecar_entry(base):
    entry = {"packId": base["id"], "language": "sa", "version": 1,
             "basePackVersion": base["version"], "basePackSha256": base["sha256"]}
    entry["downloadUrl"] = ("https://github.com/actionanand/localtell-data/releases/download/"
                            + RELEASE_TAG + "/" + filename(entry))
    return entry


def write_review(path, rows, localized, reasons):
    with path.open("w", encoding="utf-8", newline="") as stream:
        w = csv.writer(stream, delimiter="\t", lineterminator="\n")
        w.writerow(["place_id", "field", "canonical", "sanskrit", "source_kind",
                    "reason", "base_name", "sub_district", "district", "state"])
        for i, f, name, kind in localized:
            row = rows[i]
            w.writerow([i, f, row[f], name, kind, reasons[(i, f)],
                        *(row[k] for k in FIELDS)])


def inventory(code, rows, localized, entry, review_sha):
    v, count, fields = PACKS[code]
    require((entry["basePackVersion"], len(rows), len(localized)) == (v, count, fields),
            f"{code}: reviewed base inventory changed")
    return {"packId": code, "baseVersion": v, "namesVersion": 1,
            "placeCount": count, "localizedPlaceCount": len({r[0] for r in localized}),
            "requiredFieldCount": fields, "localizedFieldCount": len(localized),
            "missingPlaceCount": 0, "missingFieldCount": 0,
            "provenance": dict(Counter(k for _, _, _, k in localized)),
            "archiveSha256": entry["sha256"], "reviewSha256": review_sha}


def report(base_dir, tamil_path, candidate, packs, snapshot):
    return {"sanskritEvidenceSha256": sha256(policy.EVIDENCE),
            "sanskritPolicySha256": sha256(Path(policy.__file__)),
            "sanskritTransliterationSha256": sha256(Path(__file__).with_name("sanskrit_transliteration.py")),
            "baseManifestSha256": sha256(base_dir / "manifest.json"),
            "priorTamilCatalogSha256": sha256(tamil_path),
            "sourceEvidenceSha256": EVIDENCE_SHA,
            "candidateCatalogSha256": sha256(candidate / "IN.json"),
            "packs": packs,
            "totalPlaces": sum(p["placeCount"] for p in packs),
            "totalLocalizedFields": sum(p["localizedFieldCount"] for p in packs),
            "missingPlaces": 0, "missingFields": 0,
            "verifiedPrimaryNames": sum(p["provenance"].get("verified_name", 0) for p in packs),
            "allTamilOffersUnchanged": True, "baseDatabasesModified": False,
            "snapshotReview": snapshot, "published": False,
            "note": "All source place IDs and nonblank fields localized; generated spellings are not official names."}


def build(base_dir, tamil_path, output, snapshot=False):
    manifest, bases, tamil, evidence = inputs(base_dir, tamil_path, snapshot)
    require(not output.exists(), "Choose a fresh output directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        candidate = Path(tmp) / "candidate"
        candidate.mkdir()
        entries, packs = [], []
        for code in PACKS:
            base = bases[code]
            with open_base(base_dir, base) as conn:
                rows, rings = rows_and_rings(conn)
                expected, reasons = complete(code, rows, rings, evidence)
                entry = sidecar_entry(base)
                db = Path(tmp) / f"{code}.db"
                with closing(sqlite3.connect(db)) as out:
                    out.executescript(SCHEMA)
                    out.executemany("INSERT INTO pack_meta VALUES (?,?)", meta_for(entry).items())
                    out.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)", expected)
                    out.commit()
                    out.execute("VACUUM")
                validate_sidecar(db, entry, expected, rows, name_validator=valid_name)
                archive = candidate / filename(entry)
                gzip_file(db, archive)
                entry.update(sha256=sha256(archive), compressedBytes=archive.stat().st_size,
                             uncompressedBytes=db.stat().st_size)
                review_path = candidate / f"{code}-sa-review.tsv"
                write_review(review_path, rows, expected, reasons)
                packs.append(inventory(code, rows, expected, entry, sha256(review_path)))
                entries.append(entry)
                print(f"STAGED {code}: {len(rows)} places, {len(expected)} fields", flush=True)
        combined = {**tamil, "packs": tamil["packs"] + entries}
        require(validate_localized_names_manifest(combined, "IN", manifest) == 14,
                "Invalid combined language manifest")
        write_json(candidate / "IN.json", combined)
        write_json(candidate / "review.json", report(base_dir, tamil_path, candidate, packs, snapshot))
        candidate.rename(output)
    print(f"PASS: seven Sanskrit sidecars staged; no publication: {output}", flush=True)


def verify(base_dir, tamil_path, candidate, snapshot=False):
    manifest, bases, tamil, evidence = inputs(base_dir, tamil_path, snapshot)
    combined = read_json(candidate / "IN.json")
    require(validate_localized_names_manifest(combined, "IN", manifest) == 14,
            "Invalid combined language manifest")
    require({**combined, "packs": combined["packs"][:7]} == tamil,
            "Existing Tamil metadata changed")
    entries = {e["packId"]: e for e in combined["packs"][7:]}
    require(set(entries) == set(PACKS) and len(combined["packs"][7:]) == len(PACKS),
            "Sanskrit offers incomplete")
    packs = []
    with tempfile.TemporaryDirectory() as tmp:
        for code in PACKS:
            entry = entries[code]
            require(all(entry.get(k) == v for k, v in sidecar_entry(bases[code]).items()),
                    f"{code}: sidecar release or base binding changed")
            db = Path(tmp) / f"{code}.db"
            verify_archive(candidate / filename(entry), entry["sha256"], entry["compressedBytes"],
                           entry["uncompressedBytes"], db)
            with open_base(base_dir, bases[code]) as conn:
                rows, rings = rows_and_rings(conn)
                expected, reasons = complete(code, rows, rings, evidence)
                validate_sidecar(db, entry, expected, rows, name_validator=valid_name)
                # Check the actual sidecar's coverage independently of the expected rows.
                with closing(sqlite3.connect(db)) as sidecar:
                    actual = sidecar.execute("SELECT place_id,field,name,source_kind FROM localized_place_name").fetchall()
                assert_coverage(rows, actual)
                review_path = Path(tmp) / f"{code}-review.tsv"
                write_review(review_path, rows, expected, reasons)
                require(sha256(review_path) == sha256(candidate / f"{code}-sa-review.tsv"),
                        f"{code}: field-level review changed")
                packs.append(inventory(code, rows, actual, entry, sha256(review_path)))
                print(f"PASS {code}: {len(rows)} / {len(rows)} places; "
                      f"{len(actual)} / {len(expected)} fields; exact archive and base identity", flush=True)
    result = report(base_dir, tamil_path, candidate, packs, snapshot)
    require(read_json(candidate / "review.json") == result, "Review report differs from revalidation")
    print(f"PASS: {result['totalPlaces']} places; {result['totalLocalizedFields']} fields; "
          "zero missing; Tamil offers unchanged; no publication", flush=True)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-dir", required=True, type=Path)
    p.add_argument("--tamil-catalog", required=True, type=Path)
    out = p.add_mutually_exclusive_group(required=True)
    out.add_argument("--output-dir", type=Path)
    out.add_argument("--verify-dir", type=Path)
    p.add_argument("--snapshot-review", action="store_true",
                   help="Local reconstructed snapshot only; never publish its assets")
    a = p.parse_args()
    if a.output_dir:
        build(a.base_dir, a.tamil_catalog, a.output_dir, a.snapshot_review)
    else:
        verify(a.base_dir, a.tamil_catalog, a.verify_dir, a.snapshot_review)


if __name__ == "__main__":
    main()
