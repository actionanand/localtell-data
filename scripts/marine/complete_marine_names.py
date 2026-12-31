#!/usr/bin/env python3
"""Stage the complete V2 name sidecars without modifying the reviewed geometry."""
import argparse
import json
import shutil
from collections import Counter
from pathlib import Path
from verify_complete_marine_names import (
    BASE_SHA, DETECTOR_SHA, PACK_ID, RELEASE, TABLE, VERSION, read_identities, read_table,
    sha256, unique_json, require, verify,
)

SOURCE_V1_NAME_HASHES = {
    "ta": "a22ad31f0a58efde2ff7e65c3ffd7b86efde5c80c5e0a57de558bae8d1b495ff",
    "sa": "b221098673c3f506efe8bf21397e783d7cb1e604bcace9c5868408a2f10658ef",
}

def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

def stage(prior, output, table):
    require(not output.exists(), "Output directory already exists")
    ids = read_identities(prior / "world-marine-v2.ltwz")
    require(sha256(prior / "marine-water.ltwz") == DETECTOR_SHA, "Review detector changed")
    rows = read_table(table, ids)
    manifest = unique_json(prior / "manifest-marine.json")
    require(manifest["reviewOnly"] is True and manifest["base"]["sha256"] == BASE_SHA, "Wrong starting manifest")
    previous = {}
    for lang, digest in SOURCE_V1_NAME_HASHES.items():
        p = prior / f"world-marine-{lang}-v1.json"
        require(sha256(p) == digest == manifest["names"][lang]["sha256"], f"Unexpected old {lang} candidate")
        previous[lang] = unique_json(p)["names"]
    evidence = unique_json(prior / "names-evidence.json")
    require(len(evidence) == len(ids) and {r["id"] for r in evidence} == set(ids), "Invalid previous evidence inventory")
    for row in evidence:
        require(row["english"] == ids[row["id"]], "Prior evidence identity mismatch")
        for lang in previous:
            require(row["languages"][lang]["label"] == previous[lang].get(row["id"]), "Prior evidence mismatch")
    output.mkdir(parents=True)
    for filename in ("world-marine-v2.ltwz", "marine-water.ltwz", "review-cells.npz", "index-labels.json"):
        shutil.copyfile(prior / filename, output / filename)
    new = {}
    for lang, column, status_column in (("ta", "tamil", "tamilStatus"), ("sa", "sanskrit", "sanskritStatus")):
        names = {id_: row[column] for id_, row in rows.items()}
        filename = f"world-marine-{lang}-v{VERSION}.json"
        path = output / filename
        dump(path, {"schemaVersion": 1, "id": PACK_ID, "language": lang, "version": VERSION,
                    "baseSha256": BASE_SHA, "names": names})
        manifest["names"][lang] = {"version": VERSION, "url": RELEASE + filename, "sha256": sha256(path),
                                   "bytes": path.stat().st_size, "baseSha256": BASE_SHA}
        new[lang] = names
    dump(output / "manifest-marine.json", manifest)
    for row in evidence:
        id_ = row["id"]
        entry = rows[id_]
        for lang, status_col in (("ta", "tamilStatus"), ("sa", "sanskritStatus")):
            prior_entry = row["languages"][lang]
            row["languages"][lang] = {"label": new[lang][id_], "status": entry[status_col],
                "previousLabel": prior_entry["label"], "previousStatus": prior_entry["status"],
                "externalEvidenceUrl": entry["evidenceUrl"] or None, "evidenceNote": entry["evidenceNote"] or None}
    dump(output / "names-evidence.json", evidence)
    by_english = {english: id_ for id_, english in ids.items()}
    require(len(by_english) == len(ids), "Ambiguous English label for witness")
    witnesses = unique_json(prior / "witness-results.json")
    require(len(witnesses) == 38, "Unexpected witness count")
    for witness in witnesses:
        id_ = by_english.get(witness["actual"])
        witness["tamil"] = new["ta"].get(id_)
        witness["sanskrit"] = new["sa"].get(id_)
    dump(output / "witness-results.json", witnesses)
    report = unique_json(prior / "review-report.json")
    report.update(tamilCandidates=len(new["ta"]), sanskritCandidates=len(new["sa"]), names=manifest["names"],
                  languageStatus="Every named ID present in both languages. Modern Sanskrit attestations where recorded; other names are phonetic or descriptive candidates, pronunciation review pending.",
                  nameReviewVersion=VERSION, inventorySha256=sha256(table),
                  previousNames={lang: {"count": len(previous[lang]), "sha256": SOURCE_V1_NAME_HASHES[lang],
                    "newLabels": len(set(new[lang]) - set(previous[lang])),
                    "changedExisting": sum(new[lang][k] != v for k, v in previous[lang].items())}
                    for lang in new},
                  linguisticStatus={"ta":dict(Counter(r["tamilStatus"] for r in rows.values())),
                                    "sa":dict(Counter(r["sanskritStatus"] for r in rows.values()))})
    dump(output / "review-report.json", report)
    verify(output, table)
    print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prior", type=Path, required=True, help="previous split V1 names candidate")
    p.add_argument("--labels", type=Path, default=TABLE)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    stage(a.prior, a.output, a.labels)
