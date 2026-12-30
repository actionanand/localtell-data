#!/usr/bin/env python3
"""Stage/verify both language sidecars for BR, JH, OD, WB; never publish."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from functools import lru_cache
from pathlib import Path
import sqlite3
import tempfile

from stage_tamil_pilot import (
    FIELDS, SCHEMA, gzip_file, meta_for, open_base, read_json, require, sha256,
    validate_sidecar, verify_archive, write_json,
)
from validate_runtime_catalog import validate_localized_names_manifest
from east_india_transliteration import render, validate
import stage_central_india_languages as central
import sanskrit_name_policy as policy
from stage_india_tamil_revision import EVIDENCE as TAMIL_EVIDENCE

BASE_SHA = "935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173"
RELEASE_TAG = "localized-names-in-v6"
PACKS = {
    "BR": (5, 2220, 8872),
    "JH": (5, 6878, 27512),
    "OD": (6, 13797, 55188),
    "WB": (6, 5264, 20935),
}
PRIOR_PACKS = central.PRIOR_PACKS | set(central.PACKS)
LANGUAGES = ("ta", "sa")


def inputs(base_dir, prior_catalog):
    base_path = base_dir / "manifest.json"
    require(sha256(base_path) == BASE_SHA, "Geographic base manifest changed")
    manifest = read_json(base_path)
    bases = {e["id"]: e for e in manifest["packs"]}
    prior = read_json(prior_catalog)
    require(validate_localized_names_manifest(prior, "IN", manifest) == 32 and
            {(e["packId"], e["language"]) for e in prior["packs"]} ==
            {(c, l) for c in PRIOR_PACKS for l in LANGUAGES}, "Unexpected prior offers")
    require(all(bases[c]["version"] == info[0] for c, info in PACKS.items()),
            "Base version changed")
    return manifest, bases, prior


def source_rows(conn, code):
    rows = {}
    for r in conn.execute("SELECT id,name,sub_district,district,state,state_code,place_type,admin_level,latitude,longitude FROM place ORDER BY id"):
        require(r["state_code"] == "IN-" + code, "Unexpected state identity")
        require(isinstance(r["name"], str) and bool(r["name"].strip()), "Missing primary name")
        rows[r["id"]] = dict(r)
    require(len(rows) == PACKS[code][1], "Place count changed")
    require(len(required_rows(rows)) == PACKS[code][2], "Nonblank field count changed")
    return rows


def required_rows(rows):
    return {(i, f) for i, row in rows.items() for f in FIELDS
            if isinstance(row[f], str) and row[f].strip()}


def coverage(rows, localized, lang):
    keys = {(i, f) for i, f, _, _ in localized}
    require(len(keys) == len(localized) and keys == required_rows(rows),
            "Missing, duplicate, or extra localized field")
    require({i for i, f, _, _ in localized if f == "name"} == set(rows),
            "A primary locality label is missing")
    require(all(validate(n, lang) == n and kind in
                ({"reviewed_transliteration", "generated_transliteration", "verified_name"} if lang == "sa"
                 else {"reviewed_transliteration", "generated_transliteration"}) for _, _, n, kind in localized),
            "Invalid name script or unsupported provenance")


def complete(code, rows, lang):
    cached = lru_cache(maxsize=None)(lambda value: render(value, code, lang))
    localized, reasons = [], {}
    for i, f in sorted(required_rows(rows)):
        if lang == "sa":
            name, kind, reason = render(rows[i][f], code, lang, field=f, row=rows[i])
        else:
            name, kind, reason = cached(rows[i][f])
        localized.append((i, f, name, kind))
        reasons[(i, f)] = reason
    coverage(rows, localized, lang)
    return localized, reasons


def require_audited_tamil(code, rows, expected):
    evidence = read_json(TAMIL_EVIDENCE)
    require(evidence["countryCode"] == "IN" and evidence["baseManifestSha256"] == BASE_SHA,
            "Tamil correction evidence does not match Eastern base")
    actual = {(i, f): (name, kind) for i, f, name, kind in expected}
    for item in evidence["easternExpectedCorrections"]:
        if item["pack"] != code:
            continue
        i, f = item["placeId"], item["field"]
        require(rows[i][f] == item["canonical"] and
                actual[i, f] == (item["after"], item["beforeProvenance"]),
                f"{code}/{i}/{f}: audited Tamil correction differs")


def filename(entry):
    return f"{entry['packId']}-{entry['language']}-base-v{entry['basePackVersion']}-names-v{entry['version']}.db.gz"


def offer(base, lang):
    entry = {"packId": base["id"], "language": lang, "version": 1,
             "basePackVersion": base["version"], "basePackSha256": base["sha256"]}
    entry["downloadUrl"] = ("https://github.com/actionanand/localtell-data/releases/download/"
                            + RELEASE_TAG + "/" + filename(entry))
    return entry


def review_file(path, rows, expected, reasons):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(("place_id", "field", "canonical", "localized", "source_kind", "reason"))
        for i, f, name, kind in expected:
            writer.writerow((i, f, rows[i][f], name, kind, reasons[(i, f)]))


def inventory(entry, rows, expected, reasons, path):
    return {"packId": entry["packId"], "language": entry["language"],
            "baseVersion": entry["basePackVersion"], "namesVersion": entry["version"],
            "places": len(rows), "localizedPlaces": len({i for i, f, _, _ in expected if f == "name"}),
            "requiredFields": len(required_rows(rows)), "localizedFields": len(expected),
            "provenance": dict(Counter(k for _, _, _, k in expected)),
            "reasonCounts": dict(Counter(reasons.values())), "archiveSha256": entry["sha256"],
            "reviewSha256": sha256(path)}


def report(candidate, inventories, prior_catalog):
    return {"baseManifestSha256": BASE_SHA, "priorNamesManifestSha256": sha256(prior_catalog),
            "candidateNamesManifestSha256": sha256(candidate / "IN.json"),
            "transliterationRulesSha256": sha256(Path(__file__).with_name("east_india_transliteration.py")),
            "tamilCorrectionEvidenceSha256": sha256(TAMIL_EVIDENCE),
            "tamilQualifierRulesSha256": sha256(Path(__file__).with_name("tamil_name_policy.py")),
            "centralPhoneticRulesSha256": sha256(Path(__file__).with_name("central_india_transliteration.py")),
            "sanskritPolicySha256": sha256(Path(policy.__file__)),
            "sanskritEvidenceSha256": sha256(policy.EVIDENCE),
            "sanskritTransliterationSha256": sha256(Path(__file__).with_name("sanskrit_transliteration.py")),
            "sharedPhoneticRulesSha256": sha256(Path(__file__).with_name("west_india_transliteration.py")),
            "releaseTag": RELEASE_TAG, "packs": inventories,
            "totalPlacesPerLanguage": sum(v[1] for v in PACKS.values()),
            "totalFieldsPerLanguage": sum(v[2] for v in PACKS.values()),
            "totalLocalizedFields": sum(p["localizedFields"] for p in inventories),
            "missingPlaces": 0, "missingFields": 0, "existingOffersUnchanged": True,
            "baseDatabasesModified": False, "published": False, "reviewOnly": True,
            "note": "Generated and reviewed script transliterations; no independently certified official translations."}


def stage(base_dir, prior_catalog, output):
    prior_digest = sha256(prior_catalog)
    manifest, bases, prior = inputs(base_dir, prior_catalog)
    require(not output.exists(), "Choose a fresh output directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        candidate = Path(tmp) / "candidate"
        candidate.mkdir()
        entries, inventories = [], []
        for code in PACKS:
            with open_base(base_dir, bases[code]) as conn:
                rows = source_rows(conn, code)
                for lang in LANGUAGES:
                    expected, reasons = complete(code, rows, lang)
                    if lang == "ta":
                        require_audited_tamil(code, rows, expected)
                    entry = offer(bases[code], lang)
                    db = Path(tmp) / f"{code}-{lang}.db"
                    with closing(sqlite3.connect(db)) as dest:
                        dest.executescript(SCHEMA)
                        dest.executemany("INSERT INTO pack_meta VALUES (?,?)", sorted(meta_for(entry).items()))
                        dest.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)", expected)
                        dest.commit()
                        dest.execute("VACUUM")
                    validate_sidecar(db, entry, expected, rows, name_validator=lambda n: validate(n, lang))
                    archive = candidate / filename(entry)
                    gzip_file(db, archive)
                    entry.update(sha256=sha256(archive), compressedBytes=archive.stat().st_size,
                                 uncompressedBytes=db.stat().st_size)
                    path = candidate / f"{code}-{lang}-review.tsv"
                    review_file(path, rows, expected, reasons)
                    inventories.append(inventory(entry, rows, expected, reasons, path))
                    entries.append(entry)
                    print(f"STAGED {code}/{lang}: {len(rows)} places, {len(expected)} fields", flush=True)
        combined = {**prior, "packs": prior["packs"] + entries}
        require(validate_localized_names_manifest(combined, "IN", manifest) == 40, "Invalid candidate manifest")
        require(sha256(prior_catalog) == prior_digest, "Parent catalog changed during staging")
        write_json(candidate / "IN.json", combined)
        write_json(candidate / "review.json", report(candidate, inventories, prior_catalog))
        candidate.rename(output)
    print(f"PASS: 8 language archives staged; no publication: {output}", flush=True)


def verify(base_dir, prior_catalog, candidate):
    prior_digest = sha256(prior_catalog)
    manifest, bases, prior = inputs(base_dir, prior_catalog)
    combined = read_json(candidate / "IN.json")
    require(validate_localized_names_manifest(combined, "IN", manifest) == 40, "Invalid candidate manifest")
    require({**combined, "packs": combined["packs"][:32]} == prior, "Existing offers were changed")
    entries = {(e["packId"], e["language"]): e for e in combined["packs"][32:]}
    require(set(entries) == {(c, l) for c in PACKS for l in LANGUAGES}, "Unexpected new offer identity")
    inventories = []
    with tempfile.TemporaryDirectory() as tmp:
        for code in PACKS:
            with open_base(base_dir, bases[code]) as conn:
                rows = source_rows(conn, code)
                for lang in LANGUAGES:
                    entry = entries[code, lang]
                    require(all(entry.get(k) == v for k, v in offer(bases[code], lang).items()),
                            "Incorrect release or base binding")
                    db = Path(tmp) / f"{code}-{lang}.db"
                    verify_archive(candidate / filename(entry), entry["sha256"], entry["compressedBytes"],
                                   entry["uncompressedBytes"], db)
                    expected, reasons = complete(code, rows, lang)
                    if lang == "ta":
                        require_audited_tamil(code, rows, expected)
                    validate_sidecar(db, entry, expected, rows, name_validator=lambda n: validate(n, lang))
                    with closing(sqlite3.connect(db)) as names:
                        actual = names.execute("SELECT place_id,field,name,source_kind FROM localized_place_name").fetchall()
                    coverage(rows, actual, lang)
                    path = Path(tmp) / f"{code}-{lang}-review.tsv"
                    review_file(path, rows, expected, reasons)
                    require(sha256(path) == sha256(candidate / path.name), "Field review changed")
                    inventories.append(inventory(entry, rows, actual, reasons, path))
                    print(f"PASS {code}/{lang}: {len(rows)} places, {len(actual)} fields; exact archive/base identity", flush=True)
    result = report(candidate, inventories, prior_catalog)
    require(sha256(prior_catalog) == prior_digest, "Parent catalog changed during verification")
    require(read_json(candidate / "review.json") == result, "Review report differs from verification")
    print(f"PASS: {result['totalPlacesPerLanguage']} places and {result['totalFieldsPerLanguage']} fields per language; "
          "zero missing; all 32 prior offers unchanged; no publication", flush=True)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-dir", type=Path, required=True)
    p.add_argument("--prior-catalog", type=Path, required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output-dir", type=Path)
    mode.add_argument("--verify-dir", type=Path)
    a = p.parse_args()
    if a.output_dir:
        stage(a.base_dir, a.prior_catalog, a.output_dir)
    else:
        verify(a.base_dir, a.prior_catalog, a.verify_dir)


if __name__ == "__main__":
    main()
