#!/usr/bin/env python3
"""Read-only audit of native/mixed-script names in published India schema-v3 packs."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unicodedata

from state_tools import load_config, enabled_packs

FIELDS = ("name", "sub_district", "district", "state")
COLUMNS = (
    "id", "name", "place_type", "admin_level", "sub_district",
    "district", "state", "state_code", "latitude", "longitude",
)


def classify(value):
    """Classify scripts, not languages; mixed text requires manual source review."""
    if not value:
        return None
    letters = [unicodedata.name(ch, "") for ch in unicodedata.normalize("NFC", value) if ch.isalpha()]
    non_latin = [name for name in letters if "LATIN" not in name]
    if not non_latin:
        return None
    return {
        "kind": "mixed-script" if any("LATIN" in name for name in letters) else "native-only",
        "scripts": sorted({name.split(" ", 1)[0] or "UNKNOWN" for name in non_latin}),
    }


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit_pack(entry, release_dir, stage):
    pack_id = entry["id"]
    archive = release_dir / f"{pack_id}.db.gz"
    if archive.stat().st_size != entry["compressedBytes"] or sha256(archive) != entry["sha256"]:
        raise ValueError(f"published archive checksum/size mismatch: {pack_id}")
    report = stage / f"naming-review-IN-{pack_id}.jsonl"
    total = affected = 0
    fields, kinds, scripts = Counter(), Counter(), Counter()
    distinct = set()
    examples = []
    with tempfile.TemporaryDirectory(prefix=f"india-name-audit-{pack_id}-") as tmp:
        database = Path(tmp) / f"{pack_id}.db"
        with gzip.open(archive, "rb") as source, database.open("wb") as output:
            shutil.copyfileobj(source, output)
        if database.stat().st_size != entry["uncompressedBytes"]:
            raise ValueError(f"uncompressed size mismatch: {pack_id}")
        with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as conn, report.open("w", encoding="utf-8") as out:
            conn.row_factory = sqlite3.Row
            meta = dict(conn.execute("SELECT key, value FROM pack_meta"))
            if meta.get("schema_version") != "3" or meta.get("pack_id") != pack_id or meta.get("pack_version") != str(entry["version"]):
                raise ValueError(f"pack metadata mismatch: {pack_id}")
            query = "SELECT " + ", ".join(COLUMNS) + " FROM place ORDER BY id"
            for raw in conn.execute(query):
                total += 1
                row = dict(raw)
                findings = {}
                for field in FIELDS:
                    result = classify(row[field])
                    if result is None:
                        continue
                    findings[field] = result
                    fields[field] += 1
                    kinds[result["kind"]] += 1
                    scripts.update(result["scripts"])
                    distinct.add((field, row[field]))
                if not findings:
                    continue
                affected += 1
                item = {"packId": pack_id, **row, "findings": findings}
                out.write(json.dumps(item, ensure_ascii=False) + "\n")
                if len(examples) < 5:
                    examples.append(item)
    if total == 0:
        raise ValueError(f"empty pack: {pack_id}")
    return {
        "packId": pack_id, "version": entry["version"], "sha256": entry["sha256"],
        "records": total, "affectedRecords": affected, "affectedFields": dict(fields),
        "scriptKinds": dict(kinds), "scriptLabels": dict(scripts),
        "distinctFieldNames": len(distinct), "report": report.name, "examples": examples,
    }


def run(release_dir, output_dir, config, selected=None):
    release_dir = Path(release_dir).resolve()
    output_dir = Path(output_dir).resolve()
    if output_dir.exists():
        raise FileExistsError(f"choose a new audit output directory: {output_dir}")
    manifest = json.loads((release_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schemaVersion") != 2 or not isinstance(manifest.get("packs"), list):
        raise ValueError("expected India manifest schema version 2")
    configured = {p["id"] for p in enabled_packs(config)}
    entries = {p["id"]: p for p in manifest["packs"]}
    if len(entries) != len(manifest["packs"]) or set(entries) != configured:
        raise ValueError("published pack IDs do not match enabled India configuration")
    selected = list(dict.fromkeys(selected or sorted(configured)))
    if not selected or any(pack_id not in configured for pack_id in selected):
        raise ValueError("unknown India pack selection")
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".india-name-audit-", dir=output_dir.parent) as temp:
        stage = Path(temp) / "reports"
        stage.mkdir()
        summaries = []
        count = len(selected)
        print(f"[0/{count} | 0%] Checking published India packs", flush=True)
        for i, pack_id in enumerate(selected, 1):
            print(f"[{i-1}/{count} | {(i-1)*100/count:.1f}%] Verifying and scanning {pack_id}...", flush=True)
            item = audit_pack(entries[pack_id], release_dir, stage)
            summaries.append(item)
            print(f"[{i}/{count} | {i*100/count:.1f}%] {pack_id}: {item['records']:,} records; {item['affectedRecords']:,} affected", flush=True)
        fields = Counter()
        kinds = Counter()
        for item in summaries:
            fields.update(item["affectedFields"])
            kinds.update(item["scriptKinds"])
        summary = {
            "source": "published cell-data-v3",
            "manifestSha256": sha256(release_dir / "manifest.json"),
            "selectedPacks": selected, "packCount": count,
            "records": sum(x["records"] for x in summaries),
            "affectedRecords": sum(x["affectedRecords"] for x in summaries),
            "affectedPacks": sum(x["affectedRecords"] > 0 for x in summaries),
            "affectedFields": dict(fields), "scriptKinds": dict(kinds),
            "packs": summaries,
        }
        (stage / "india-name-audit-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        stage.rename(output_dir)
    print(f"[100%] Audit complete. Reports: {output_dir}", flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-dir", required=True, type=Path, help="Local manifest.json and published .db.gz files")
    parser.add_argument("--output-dir", required=True, type=Path, help="New directory for review JSONL and summary")
    parser.add_argument("--pack", action="append", help="Optional repeated pack ID; default audits every configured India pack")
    parser.add_argument("--config", type=Path)
    args = parser.parse_args()
    run(args.release_dir, args.output_dir, load_config(args.config), args.pack)


if __name__ == "__main__":
    main()
