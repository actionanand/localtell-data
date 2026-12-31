#!/usr/bin/env python3
"""Portable exact-name coverage verification for the pinned LTW2 marine base.

Requires only Python's standard library. This does not rerasterize geography;
the full GDAL/Shapely verifier remains a separate release gate.
"""
from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import json
import re
import struct
import unicodedata
from pathlib import Path

BASE_SHA = "294f8449b4a664475c40d7455527f35cd4d5cdec66222402f7f246f31df69aba"
DETECTOR_SHA = "7600474f629278d96e5a091a15266a44dbb16efe2f74d19940a9bd64aefa4250"
BASE_BYTES = 315622
DETECTOR_BYTES = 271492
COUNT = 253
VERSION = 2
PACK_ID = "WORLD-MARINE"
TAG = "world-marine-v2"
RELEASE = f"https://github.com/actionanand/localtell-data/releases/download/{TAG}/"
TABLE = Path(__file__).resolve().parents[2] / "config/marine/full-name-labels-v2.tsv"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def unique_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"{path}: duplicate JSON key {key}")
            result[key] = value
        return result
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)

def valid_label(label, lang):
    # A single localized display string; no Latin letters, other scripts,
    # hidden formatting controls or Hindi-only nukta/extra vowel signs.
    if not isinstance(label, str) or not 0 < len(label) <= 160 or label != label.strip():
        return False
    if label != unicodedata.normalize("NFC", label):
        return False
    lo, hi = {"ta": (0x0B80, 0x0BFF), "sa": (0x0900, 0x097F)}[lang]
    return (any(lo <= ord(c) <= hi and unicodedata.category(c).startswith("L") for c in label)
            and all(c in " -" or (lo <= ord(c) <= hi and unicodedata.category(c)[0] in "LMN")
                    for c in label)
            and (lang != "sa" or not any(c in "़ऍॅऑॉ" for c in label)))

def read_identities(path):
    """Read every named feature from the exact pinned serialized LTW2 base."""
    require(path.stat().st_size == BASE_BYTES and sha256(path) == BASE_SHA, "Unexpected LTW2 base")
    with gzip.open(path, "rb") as stream:
        def read(n):
            b = stream.read(n)
            require(len(b) == n, "Truncated binary")
            return b
        def count(maximum, minimum=0):
            n = struct.unpack(">i", read(4))[0]
            require(minimum <= n <= maximum, "Invalid binary count")
            return n
        def string():
            return read(struct.unpack(">H", read(2))[0]).decode("utf-8")
        def skip_varint():
            for i in range(5):
                b = read(1)[0]
                if b < 128:
                    require(i < 4 or b <= 15, "Binary varint overflow")
                    return
            raise ValueError("Overlong binary varint")
        require(read(4) == b"LTW2", "Wrong binary format")
        ids = {}
        total_vertices = 0
        features = count(100000, 1)
        require(features == 4705, "Unexpected feature count")
        for _ in range(features):
            require(read(1) == b"\x00", "Non-marine feature")
            kind, raw = string(), string()
            require(kind in ("SEA", "OCEAN"), "Invalid marine type")
            if raw:
                values = raw.split("\t")
                require(len(values) == 2 and re.fullmatch(r"NE-[0-9]{1,12}", values[0]), "Invalid named area")
                id_, english = values
                require(0 < len(english) <= 160 and english == english.strip(), "Invalid English label")
                require(ids.setdefault(id_, (kind, english)) == (kind, english), "Conflicting identity")
            count(10000)
            read(16)
            for _ in range(count(10000, 1)):
                n = count(2_000_000, 4)
                total_vertices += n
                require(total_vertices <= 2_000_000, "Too many vertices")
                for _ in range(n * 2):
                    skip_varint()
        seen = set()
        for _ in range(count(16200)):
            key = count(16199)
            require(key not in seen, "Duplicate grid key")
            seen.add(key)
            for _ in range(count(100000)):
                count(features - 1)
        require(not stream.read(1), "Trailing bytes")
    require(len(ids) == COUNT, f"Expected {COUNT} named IDs, got {len(ids)}")
    return {id_: english for id_, (_, english) in ids.items()}

def read_table(path, identities):
    with path.open(encoding="utf-8", newline="") as fp:
        rows = list(csv.DictReader(fp, delimiter="\t"))
    require(len(rows) == len(identities), "Label table row count mismatch")
    result = {}
    for row in rows:
        id_ = row["id"]
        require(id_ not in result and identities.get(id_) == row["english"], f"Duplicate/mismatched table ID {id_}")
        for lang, column in (("ta", "tamil"), ("sa", "sanskrit")):
            require(valid_label(row[column], lang), f"Invalid {lang} label at {id_}")
        if row["sanskritStatus"] in ("modern_sanskrit_attestation", "attested_root_with_directional_qualifier"):
            require(row["evidenceUrl"].startswith("https://") and bool(row["evidenceNote"]), f"Missing evidence at {id_}")
        result[id_] = row
    require(set(result) == set(identities), "Incomplete ID table")
    return result

def validate_names(names, identities, lang, expected=None):
    require(isinstance(names, dict) and set(names) == set(identities), f"{lang}: missing or extra named IDs")
    require(all(valid_label(v, lang) for v in names.values()), f"{lang}: invalid script/empty/non-NFC label")
    if expected is not None:
        require(names == expected, f"{lang}: labels differ from reviewed inventory")
    return len(names)

def verify(candidate, table=TABLE, *, quiet=False):
    manifest = unique_json(candidate / "manifest-marine.json")
    require(manifest["schemaVersion"] == 2 and manifest["id"] == PACK_ID and manifest["reviewOnly"] is True,
            "Expected review-only manifest")
    base = manifest["base"]
    require(base == {"version": 2, "url": RELEASE + "world-marine-v2.ltwz", "sha256": BASE_SHA, "bytes": BASE_BYTES},
            "Base manifest changed")
    ids = read_identities(candidate / "world-marine-v2.ltwz")
    detector = candidate / "marine-water.ltwz"
    require(detector.stat().st_size == DETECTOR_BYTES and sha256(detector) == DETECTOR_SHA, "Detector changed")
    rows = read_table(table, ids)
    require(set(manifest["names"]) == {"ta", "sa"}, "Missing/extra language offer")
    evidence = unique_json(candidate / "names-evidence.json")
    require(len(evidence) == COUNT and len({row["id"] for row in evidence}) == COUNT, "Evidence coverage mismatch")
    evidence = {row["id"]: row for row in evidence}
    require(set(evidence) == set(ids), "Evidence ID set differs")
    for lang, column in (("ta", "tamil"), ("sa", "sanskrit")):
        filename = f"world-marine-{lang}-v{VERSION}.json"
        path = candidate / filename
        offer = manifest["names"][lang]
        require(offer == {"version": VERSION, "url": RELEASE + filename, "sha256": sha256(path),
                          "bytes": path.stat().st_size, "baseSha256": BASE_SHA}, f"{lang}: manifest/checksum mismatch")
        value = unique_json(path)
        require(value["schemaVersion"] == 1 and value["id"] == PACK_ID and value["language"] == lang
                and value["version"] == VERSION and value["baseSha256"] == BASE_SHA, f"{lang}: incompatible metadata")
        labels = value["names"]
        validate_names(labels, ids, lang, {id_: row[column] for id_, row in rows.items()})
        for id_, label in labels.items():
            row = evidence[id_]
            require(row["english"] == ids[id_] and row["languages"][lang]["label"] == label,
                    f"{lang}: evidence mismatch at {id_}")
            status = rows[id_]["tamilStatus" if lang == "ta" else "sanskritStatus"]
            require(row["languages"][lang]["status"] == status, f"{lang}: evidence status mismatch")
    report = unique_json(candidate / "review-report.json")
    require(report["representedEnglishAreas"] == report["tamilCandidates"] == report["sanskritCandidates"] == COUNT
            and report["positiveCells"] == 16172489 and report["reviewOnly"] is True
            and report["base"]["sha256"] == BASE_SHA and report["detector"]["sha256"] == DETECTOR_SHA
            and report["names"] == manifest["names"], "Review report mismatch")
    if not quiet:
        print(f"PASS: {COUNT}/{COUNT} Tamil and {COUNT}/{COUNT} Sanskrit names; exact base and detector bytes; no GDAL required")
        print("Geographic mask is pinned; rerasterization is performed separately with verify_split_marine.py")
    return ids

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--labels", type=Path, default=TABLE)
    args = parser.parse_args()
    verify(args.candidate, args.labels)
