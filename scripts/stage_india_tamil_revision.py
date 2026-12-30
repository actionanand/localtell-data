#!/usr/bin/env python3
"""Stage or verify the India-only Tamil correction delta; no publication."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from pathlib import Path
import sqlite3
import tempfile

from stage_tamil_pilot import (
    FIELDS, SCHEMA, gzip_file, meta_for, open_base, read_json, readonly, require,
    sha256, validate_sidecar, verify_archive, write_json,
)
from validate_runtime_catalog import validate_localized_names_manifest
from tamil_name_policy import valid_name

EVIDENCE = Path(__file__).resolve().parents[1] / "config/india-tamil-corrections.json"
RELEASE_TAG = "localized-names-in-v8"


def filename(entry):
    return entry["downloadUrl"].rsplit("/", 1)[-1]


def corrections_for(evidence):
    result = {}
    for item in evidence["publishedCorrections"]:
        key = (item["pack"], item["placeId"], item["field"])
        require(key not in result and item["pack"] in evidence["publishedOffers"]
                and item["field"] in FIELDS and valid_name(item["after"]) == item["after"]
                and item["before"] != item["after"], f"Invalid correction: {key}")
        result[key] = item
    return result


def revise(code, rows, before, corrections):
    expected = {(i, f) for i, row in rows.items() for f in FIELDS
                if isinstance(row[f], str) and row[f].strip()}
    keys = {(i, f) for i, f, _, _ in before}
    require(keys == expected and len(before) == len(keys), f"{code}: prior coverage differs")
    after, changes, used = [], [], set()
    for i, field, value, kind in before:
        key = code, i, field
        item = corrections.get(key)
        if item is not None:
            require((rows[i][field], value, kind) ==
                    (item["canonical"], item["before"], item["beforeProvenance"]),
                    f"{key}: source or prior value drift")
            value = item["after"]
            # A newly edited source-backed spelling is not independently
            # verified. Do not promote generated proper-name roots.
            new_kind = "reviewed_transliteration" if kind == "verified_name" else kind
            changes.append((i, field, item["canonical"], item["before"], value,
                            kind, new_kind, item["category"], item["reason"]))
            kind = new_kind
            used.add(key)
        require(valid_name(value) == value, f"{key}: invalid Tamil spelling")
        after.append((i, field, value, kind))
    require(used == {key for key in corrections if key[0] == code},
            f"{code}: unmatched correction evidence")
    return after, changes


def write_changes(path, changes):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(("place_id", "field", "canonical", "before", "after", "prior_provenance",
                         "proposed_provenance", "category", "reason"))
        writer.writerows(changes)


def run(inputs, parent, directory, verify=False):
    base_path = inputs / "manifest.json"
    evidence = read_json(EVIDENCE)
    require(evidence["schemaVersion"] == 1 and evidence["countryCode"] == "IN",
            "Unexpected Tamil correction evidence")
    base_digest, parent_digest, evidence_digest = map(sha256, (base_path, parent, EVIDENCE))
    require(base_digest == evidence["baseManifestSha256"], "Base manifest drift")
    base, prior = read_json(base_path), read_json(parent)
    require(validate_localized_names_manifest(prior, "IN", base) == 32, "Expected 32 prior offers")
    bases = {e["id"]: e for e in base["packs"]}
    tamil = {e["packId"]: e for e in prior["packs"] if e["language"] == "ta"}
    require(tamil == evidence["publishedOffers"], "Tamil parent differs from audited offers")
    require({e["packId"] for e in prior["packs"] if e["language"] == "sa"} == set(tamil),
            "Sanskrit parent inventory differs")
    corrections = corrections_for(evidence)
    if verify:
        candidate_catalog = read_json(directory / "IN.json")
        entries = {e["packId"]: e for e in candidate_catalog["packs"] if e["language"] == "ta"}
    else:
        require(not directory.exists(), "Choose a fresh output directory")
        entries = {}
    summary = []
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as folder:
        work = Path(folder)
        candidate = directory if verify else work / "candidate"
        if not verify:
            candidate.mkdir()
        for code, old in tamil.items():
            with tempfile.TemporaryDirectory(dir=work) as temp:
                tmp = Path(temp)
                with open_base(inputs, bases[code]) as conn:
                    rows = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM place ORDER BY id")}
                require(all(row["state_code"] == "IN-" + code for row in rows.values()),
                        f"{code}: base identity differs")
                prior_db = tmp / "prior.db"
                verify_archive(inputs / filename(old), old["sha256"], old["compressedBytes"],
                               old["uncompressedBytes"], prior_db)
                with closing(readonly(prior_db)) as conn:
                    before = [tuple(r) for r in conn.execute(
                        "SELECT place_id,field,name,source_kind FROM localized_place_name ORDER BY place_id,field")]
                validate_sidecar(prior_db, old, before, rows, name_validator=lambda n: valid_name(n, legacy=True))
                after, changes = revise(code, rows, before, corrections)
                entry = old
                review_path = tmp / f"{code}-ta-corrections.tsv" if verify else candidate / f"{code}-ta-corrections.tsv"
                write_changes(review_path, changes)
                if verify:
                    require(sha256(review_path) == sha256(candidate / review_path.name),
                            f"{code}: correction report differs")
                if changes:
                    entry = {**old, "version": old["version"] + 1}
                    name = f"{code}-ta-base-v{entry['basePackVersion']}-names-v{entry['version']}.db.gz"
                    entry["downloadUrl"] = f"https://github.com/actionanand/localtell-data/releases/download/{RELEASE_TAG}/{name}"
                    archive = candidate / name
                    if verify:
                        actual = entries[code]
                        entry.update({k: actual[k] for k in ("compressedBytes", "uncompressedBytes", "sha256")})
                    else:
                        db = tmp / "candidate.db"
                        with closing(sqlite3.connect(db)) as conn:
                            conn.executescript(SCHEMA)
                            conn.executemany("INSERT INTO pack_meta VALUES (?,?)", sorted(meta_for(entry).items()))
                            conn.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)", after)
                            conn.commit()
                            conn.execute("VACUUM")
                        gzip_file(db, archive)
                        entry.update(sha256=sha256(archive), compressedBytes=archive.stat().st_size,
                                     uncompressedBytes=db.stat().st_size)
                    db = tmp / "validated.db"
                    verify_archive(archive, entry["sha256"], entry["compressedBytes"], entry["uncompressedBytes"], db)
                    validate_sidecar(db, entry, after, rows, name_validator=valid_name)
                if verify:
                    require(entry == entries[code], f"{code}: candidate offer differs")
                entries[code] = entry
                summary.append({"packId": code, "previousNamesVersion": old["version"],
                                "candidateNamesVersion": entry["version"], "fieldsReviewed": len(before),
                                "changedFields": len(changes), "changesByCategory": dict(Counter(x[-2] for x in changes)),
                                "previousNamesSha256": old["sha256"], "candidateNamesSha256": entry["sha256"],
                                "fieldReportSha256": sha256(review_path)})
                print(f"{code}: {len(before):,} fields; {len(changes)} changes", flush=True)
        combined = {**prior, "packs": [entries[e["packId"]] if e["language"] == "ta" else e for e in prior["packs"]]}
        require(validate_localized_names_manifest(combined, "IN", base) == 32, "Invalid Tamil candidate catalog")
        if verify:
            require(combined == candidate_catalog, "Candidate changed Sanskrit or other metadata")
        else:
            write_json(candidate / "IN.json", combined)
        required = {filename(entries[c]) for c in tamil if entries[c] != tamil[c]}
        require({p.name for p in candidate.glob("*.db.gz")} == required, "Unexpected candidate archives")
        require((sha256(base_path), sha256(parent), sha256(EVIDENCE)) == (base_digest, parent_digest, evidence_digest),
                "Inputs changed during Tamil review")
        report = {"language": "ta", "baseManifestSha256": base_digest, "priorCatalogSha256": parent_digest,
                  "candidateCatalogSha256": sha256(candidate / "IN.json"), "candidateReleaseTag": RELEASE_TAG,
                  "correctionEvidenceSha256": evidence_digest, "reviewOnly": True, "published": False,
                  "packs": summary, "fieldsReviewed": sum(p["fieldsReviewed"] for p in summary),
                  "changedFields": sum(p["changedFields"] for p in summary),
                  "unchangedSanskritOffers": len(tamil)}
        require(report["changedFields"] == len(corrections), "Not all audited corrections were applied")
        if verify:
            require(read_json(candidate / "review.json") == report, "Review differs")
        else:
            write_json(candidate / "review.json", report)
            candidate.rename(directory)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--parent-catalog", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--stage", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args()
    run(args.inputs, args.parent_catalog, args.stage or args.verify, verify=bool(args.verify))


if __name__ == "__main__":
    main()
