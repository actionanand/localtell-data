#!/usr/bin/env python3
"""Audit and stage only the Sanskrit offers discovered in a live India catalog snapshot."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from functools import lru_cache
import gzip
import io
from pathlib import Path
import re
import sqlite3
import tempfile

import sanskrit_name_policy as policy
from sanskrit_transliteration import decide, valid_name
from stage_tamil_pilot import (
    FIELDS, SCHEMA, gzip_file, meta_for, open_base, read_json, readonly, require,
    sha256, validate_sidecar, verify_archive, write_json,
)
from validate_runtime_catalog import validate_localized_names_manifest

ROOT = Path(__file__).resolve().parents[1]
REVIEWS = ROOT / "documentation/reviews"
LEGACY = REVIEWS / "IN-sa-south-source-evidence.json"
NATIVE_CAPTURES = (
    (REVIEWS / "IN-ta-pilot-evidence.json.gz", {"TN", "PY"}),
    (REVIEWS / "IN-ta-south-evidence.json.gz", {"TN", "PY"}),
)
CONSONANT = re.compile(r"[क-हळ]")
ENDING = re.compile(r"[क-हळ]म्(?:\b|(?=\W|$))|ः")
REPORT_COLUMNS = ("place_id", "field", "original_name", "previous_sanskrit", "proposed_sanskrit",
                  "previous_provenance", "audit_classification", "proposed_provenance",
                  "corrections", "manual_review_flags", "reason", "source_spelling", "supporting_sources")


def catalog_inputs(path):
    base_path, prior_path = path / "manifest.json", path / "IN.json"
    base, prior = read_json(base_path), read_json(prior_path)
    validate_localized_names_manifest(prior, "IN", base)
    bases = {entry["id"]: entry for entry in base["packs"]}
    offers = [entry for entry in prior["packs"] if entry["language"] == "sa"]
    require(offers, "No Sanskrit offers in the supplied catalog snapshot")
    require(len(bases) == len(base["packs"]), "Duplicate geographic offers")
    return base_path, prior_path, base, prior, bases, offers


def load_evidence():
    legacy = {(e["packId"], e["placeId"]): e for e in read_json(LEGACY)["nodes"]}
    native = {}
    for capture, allowed_packs in NATIVE_CAPTURES:
        for code, items in read_json(capture)["packs"].items():
            if code not in allowed_packs:
                continue
            for item in items["names"]:
                method = item["method"]
                if method == "base_bilingual":
                    continue
                if not item.get("sourceTamil") or item["sourceTamil"] != item["tamil"]:
                    continue
                link = f"https://www.openstreetmap.org/{item['osmType']}/{item['osmId']}"
                identity = tuple(sorted(item["base"].items()))
                key = code, item["placeId"], identity
                records = native.setdefault(key, {})
                records.setdefault(item["sourceTamil"], f"{link} | documentation/reviews/{capture.name}")
    return native, legacy


def input_rows(inputs, entry, base, tmp):
    code = entry["packId"]
    with open_base(inputs, base) as con:
        cols = "id, name, sub_district, district, state, state_code, place_type, admin_level, latitude, longitude"
        rows = {r["id"]: dict(r) for r in con.execute(f"SELECT {cols} FROM place")}
    require(all(row["state_code"] == "IN-" + code and isinstance(row["name"], str)
                and row["name"].strip() for row in rows.values()), f"{code}: invalid base identity")
    path = tmp / "prior.db"
    arc = inputs / entry["downloadUrl"].rsplit("/", 1)[-1]
    verify_archive(arc, entry["sha256"], entry["compressedBytes"], entry["uncompressedBytes"], path)
    with closing(readonly(path)) as con:
        previous = [tuple(r) for r in con.execute(
            "SELECT place_id, field, name, source_kind FROM localized_place_name ORDER BY place_id, field"
        )]
    validate_sidecar(path, entry, previous, rows, name_validator=valid_name)
    required = {(i, f) for i, row in rows.items() for f in FIELDS
                if isinstance(row[f], str) and row[f].strip()}
    require(len(previous) == len(required) and {(i, f) for i, f, _, _ in previous} == required,
            f"{code}: published sidecar differs from exact base ID/field coverage")
    return rows, previous


def viramas(value):
    internal = sum(c == "्" and CONSONANT.match(value, i + 1) is not None
                   for i, c in enumerate(value))
    return internal, value.count("्") - internal


def correction_types(previous, current, previous_kind, new_kind, reason):
    tags = []
    if previous != current:
        old_internal, old_terminal = viramas(previous)
        internal, terminal = viramas(current)
        if old_internal != internal:
            tags.append("internal_virama")
        if old_terminal != terminal:
            tags.append("terminal_virama")
        if len(ENDING.findall(previous)) > len(ENDING.findall(current)) and (
            "grammatical ending" in reason or "unsupported Sanskrit ending" in reason
            or "lacks independent attestation" in reason
            or re.sub(r"म्$|ः$", "", previous) == current.rstrip("्")
        ):
            tags.append("grammatical_ending")
        if "duplicate" in reason or "repeated alias" in reason:
            tags.append("duplicate_alias")
        if "administrative role" in reason:
            tags.append("administrative_term")
        if not tags:
            tags.append("spelling")
    if previous_kind != new_kind:
        tags.append("provenance")
    return tags


def manual_review_flags(raw, name, reason):
    flags = ["pronunciation"]
    if ("qualifier" in reason or
            re.search(r"\([^()]+\)| / ", name) and not re.fullmatch(r"\d+(?:/\d+)*", raw)):
        flags.append("possible_alias_or_qualifier")
    if re.search(r"(?:पुरम्|नगरम्|गढः|गडः|गिरिः|भूमिः|श्वरः)(?: |$)", name):
        flags.append("possible_grammatical_ending")
    return flags


def review_pack(entry, rows, previous, native, legacy, report_path):
    code = entry["packId"]
    results, classes, changes, previous_classes = [], Counter(), Counter(), Counter()
    field_counts, changed_fields = Counter(), Counter()
    manual_flags = Counter()
    manual_labels = set()

    @lru_cache(maxsize=8192)
    def render_field(raw, field, owner, old, source):
        return decide(raw, code, field=field, row=dict(owner),
                      previous=old, native_evidence=source)

    with report_path.open("wb") as report, gzip.GzipFile(
        filename="", fileobj=report, mode="wb", mtime=0, compresslevel=6
    ) as compressed, io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(REPORT_COLUMNS)
        for i, field, old, old_kind in previous:
            row = rows[i]
            raw = row[field]
            external = None
            if field == "name" and code in {"TN", "PY"}:
                identity = tuple(sorted((k, v) for k, v in row.items() if k != "id"))
                options = native.get((code, i, identity), {})
                if len(options) == 1:
                    external = next(iter(options.items()))
            owner_fields = (("id", "latitude", "longitude", "place_type", "admin_level", "sub_district")
                            if field == "name" else ())
            owner = tuple((key, row[key]) for key in ("state", "district", *owner_fields))
            decision = render_field(raw, field, owner, old, external)
            reason, source = decision.reason, decision.source
            if decision.classification == policy.MANUAL and decision.name == old:
                # Unsettled legacy classifications remain visible in the audit.
                # Avoid a sidecar-wide provenance rewrite for unchanged unconfirmed rows.
                new_kind = old_kind
            else:
                new_kind = policy.SOURCE_KIND[decision.classification]
            if old_kind == "verified_name":
                node = legacy.get((code, i)) if field == "name" else None
                if node and row == node["base"] and old == node["sourceSanskrit"]:
                    source = f"{source} | https://www.openstreetmap.org/node/{node['osmId']}" if source else (
                        f"https://www.openstreetmap.org/node/{node['osmId']}")
                reason += " Prior verified_name was screened against exact-entity Sanskrit attestation."
                new_kind = policy.SOURCE_KIND[decision.classification]
            require(valid_name(decision.name) == decision.name, f"{code}/{i}/{field}: invalid candidate")
            tags = correction_types(old, decision.name, old_kind, new_kind, reason)
            field_counts[field] += 1
            if tags:
                changed_fields[field] += 1
                changes.update(tags)
            classes[decision.classification] += 1
            flags = []
            if decision.classification == policy.MANUAL:
                manual_labels.add((field, raw))
                flags = manual_review_flags(raw, decision.name, reason)
                manual_flags.update(flags)
            previous_classes[old_kind] += 1
            results.append((i, field, decision.name, new_kind))
            writer.writerow((i, field, raw, old, decision.name, old_kind, decision.classification,
                             new_kind, ";".join(tags), ";".join(flags), reason, decision.spelling, source))
    stats = {
        "packId": code, "baseVersion": entry["basePackVersion"], "baseSha256": entry["basePackSha256"],
        "previousNamesVersion": entry["version"], "previousNamesSha256": entry["sha256"],
        "places": len(rows), "fieldsReviewed": len(previous), "fieldCoverage": dict(field_counts),
        "displayChanges": sum(1 for before, after in zip(previous, results) if before[2] != after[2]),
        "classification": {category: classes[category] for category in policy.SOURCE_KIND},
        "distinctManualFieldLabels": len(manual_labels),
        "manualReviewFlags": dict(manual_flags),
        "previousProvenance": dict(previous_classes), "changedFields": sum(changed_fields.values()),
        "changesByField": dict(changed_fields), "corrections": dict(changes),
        "fieldReport": report_path.name, "fieldReportSha256": sha256(report_path),
    }
    return results, stats


def proposed_offer(entry, tag):
    new = {**entry, "version": entry["version"] + 1}
    filename = (f"{new['packId']}-sa-base-v{new['basePackVersion']}"
                f"-names-v{new['version']}.db.gz")
    new["downloadUrl"] = f"https://github.com/actionanand/localtell-data/releases/download/{tag}/{filename}"
    return new, filename


def build_archive(candidate, entry, tmp, expected, rows, filename):
    db = tmp / "candidate.db"
    with closing(sqlite3.connect(db)) as con:
        con.executescript(SCHEMA)
        con.executemany("INSERT INTO pack_meta VALUES (?,?)", sorted(meta_for(entry).items()))
        con.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)", expected)
        con.commit()
        con.execute("VACUUM")
    archive = candidate / filename
    gzip_file(db, archive)
    entry.update(sha256=sha256(archive), compressedBytes=archive.stat().st_size,
                 uncompressedBytes=db.stat().st_size)


def run(inputs, directory, tag, verify=False):
    base_path, prior_path, base, prior, bases, offers = catalog_inputs(inputs)
    base_digest, prior_digest = sha256(base_path), sha256(prior_path)
    decision_inputs = (
        policy.EVIDENCE, LEGACY, *(p for p, _ in NATIVE_CAPTURES),
        Path(__file__), Path(policy.__file__), ROOT / "scripts/sanskrit_transliteration.py",
    )
    decision_hashes = {p.name: sha256(p) for p in decision_inputs}
    native, legacy = load_evidence()
    if verify:
        candidate_catalog = read_json(directory / "IN.json")
        entries = {(e["packId"], e["language"]): e for e in candidate_catalog["packs"]}
    else:
        entries = {}
    summary = []
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as folder:
        work = Path(folder)
        candidate = directory if verify else work / "candidate"
        if not verify:
            require(not directory.exists(), "Output already exists. Choose a fresh directory.")
            candidate.mkdir()
        for entry in offers:
            code = entry["packId"]
            with tempfile.TemporaryDirectory(dir=work) as pack_work:
                tmp = Path(pack_work)
                rows, previous = input_rows(inputs, entry, bases[code], tmp)
                report_name = code + "-sa-audit.tsv.gz"
                report_path = (tmp if verify else candidate) / report_name
                expected, stats = review_pack(entry, rows, previous, native, legacy, report_path)
                if verify:
                    require(sha256(candidate / report_name) == stats["fieldReportSha256"],
                            f"{code}: candidate field report differs")
                proposed = entry
                if expected != previous:
                    proposed, filename = proposed_offer(entry, tag)
                    if verify:
                        actual = entries[code, "sa"]
                        for key in ("sha256", "compressedBytes", "uncompressedBytes"):
                            proposed[key] = actual[key]
                    else:
                        build_archive(candidate, proposed, tmp, expected, rows, filename)
                    db = tmp / "verified.db"
                    verify_archive(candidate / filename, proposed["sha256"], proposed["compressedBytes"],
                                   proposed["uncompressedBytes"], db)
                    validate_sidecar(db, proposed, expected, rows, name_validator=valid_name)
                if verify:
                    require(proposed == entries[code, "sa"], f"{code}: invalid candidate offer")
                entries[code, "sa"] = proposed
                stats.update(candidateNamesVersion=proposed["version"], candidateNamesSha256=proposed["sha256"],
                             exactIdAndFieldCoverage=True, baseAndSidecarIntegrity=True)
                summary.append(stats)
                print(f"{code}: {stats['fieldsReviewed']:,} fields, {stats['changedFields']:,} changes, "
                      f"{stats['classification'][policy.MANUAL]:,} manual", flush=True)
        proposed_catalog = {**prior, "packs": [entries[e["packId"], "sa"] if e["language"] == "sa" else e
                                               for e in prior["packs"]]}
        validate_localized_names_manifest(proposed_catalog, "IN", base)
        if verify:
            require(candidate_catalog == proposed_catalog, "Candidate catalog differs, including non-Sanskrit offers")
            archives = {path.name for path in directory.glob("*.db.gz")}
            require(archives == {entries[e["packId"], "sa"]["downloadUrl"].rsplit("/", 1)[-1]
                                for e in offers if entries[e["packId"], "sa"] != e},
                    "Unexpected staged archives")
        else:
            write_json(candidate / "IN.json", proposed_catalog)
        require(sha256(base_path) == base_digest and sha256(prior_path) == prior_digest,
                "Input catalog changed during audit")
        require({p.name: sha256(p) for p in decision_inputs} == decision_hashes,
                "Audit source or evidence changed during review")
        report = {
            "liveNamesCatalog": "https://raw.githubusercontent.com/actionanand/localtell-data/master/catalog/localized-names/IN.json",
            "priorCatalogSha256": prior_digest, "baseManifestSha256": base_digest,
            "candidateCatalogSha256": sha256(candidate / "IN.json"),
            "decisionInputSha256": decision_hashes,
            "candidateReleaseTag": tag, "published": False, "reviewOnly": True,
            "packs": summary, "packsReviewed": len(summary),
            "fieldsReviewed": sum(item["fieldsReviewed"] for item in summary),
            "changedFields": sum(item["changedFields"] for item in summary),
            "displayChanges": sum(item["displayChanges"] for item in summary),
            "classification": {category: sum(item["classification"][category] for item in summary)
                               for category in policy.SOURCE_KIND},
            "corrections": {tag: sum(item["corrections"].get(tag, 0) for item in summary)
                            for tag in sorted({tag for item in summary for tag in item["corrections"]})},
            "unchangedTamilEntries": sum(e["language"] == "ta" for e in prior["packs"]),
        }
        if verify:
            require(read_json(candidate / "review.json") == report, "Candidate aggregate review differs")
        else:
            write_json(candidate / "review.json", report)
            candidate.rename(directory)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path,
                        help="directory containing the retrieved IN.json, manifest.json and exact archives")
    parser.add_argument("--release-tag", required=True, help="future tag used only in the proposed catalog")
    choices = parser.add_mutually_exclusive_group(required=True)
    choices.add_argument("--stage", type=Path)
    choices.add_argument("--verify", type=Path)
    args = parser.parse_args()
    run(args.inputs, args.stage or args.verify, args.release_tag, verify=args.verify is not None)


if __name__ == "__main__":
    main()
