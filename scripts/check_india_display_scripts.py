#!/usr/bin/env python3
"""Read-only display-script gate for a complete, checksum-pinned India manifest."""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unicodedata

from audit_india_names import COLUMNS
from state_tools import enabled_packs, load_config, sha256

# Han ideograph ranges include supplementary and compatibility blocks, even
# on Python versions whose Unicode database predates newer extensions.
# Bopomofo is also excluded from the India display policy. This is a script
# check, not language, ethnicity, jurisdiction or official-name inference.
# Keep other scripts (including Tibetan, Urdu and all Indic scripts).
HAN_RANGES = (
    (0x2E80,0x2EFF), (0x2F00,0x2FDF),  # CJK / Kangxi radicals
    (0x31C0,0x31EF),                     # CJK strokes
    (0x3400,0x4DBF), (0x4E00,0x9FFF), (0xF900,0xFAFF),
    (0x20000,0x2A6DF), (0x2A700,0x2B73F), (0x2B740,0x2B81F),
    (0x2B820,0x2CEAF), (0x2CEB0,0x2EBEF), (0x2EBF0,0x2EE5F),
    (0x2F800,0x2FA1F), (0x30000,0x3134F), (0x31350,0x323AF),
    (0x323B0,0x3347F),
)
BOPOMOFO = ((0x3100,0x312F), (0x31A0,0x31BF))


def prohibited(ch):
    cp=ord(ch)
    return cp in (0x3005,0x3007,0x303B,0x16FE2,0x16FE3) or any(
        lo<=cp<=hi for lo,hi in HAN_RANGES+BOPOMOFO)


def script_hits(value):
    if not isinstance(value,str) or value.isascii(): return []
    # NFC preserves the text; do not strip or transliterate source labels.
    chars=sorted({c for c in unicodedata.normalize("NFC",value) if prohibited(c)},key=ord)
    return [{"character":c,"codePoint":f"U+{ord(c):04X}"} for c in chars]


def matching_archive(entry, candidates):
    for path in sorted(candidates,key=str):
        if path.stat().st_size==entry["compressedBytes"] and sha256(path)==entry["sha256"]:
            return path
    raise ValueError(f"No cached archive matches manifest SHA-256: {entry['id']}")


def scan_pack(entry, archive):
    pid=entry["id"]
    matches=[]; fields=defaultdict(int); records=0
    with tempfile.TemporaryDirectory(prefix=f"india-script-{pid}-") as tmp:
        db=Path(tmp)/f"{pid}.db"
        with gzip.open(archive,"rb") as src, db.open("wb") as dest:
            shutil.copyfileobj(src,dest)
        if db.stat().st_size!=entry["uncompressedBytes"]:
            raise ValueError("Uncompressed size mismatch")
        with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True)) as conn:
            conn.row_factory=sqlite3.Row
            meta=dict(conn.execute("SELECT key,value FROM pack_meta"))
            if (meta.get("schema_version"),meta.get("pack_id"),meta.get("pack_version"))!=(
                    "3",pid,str(entry["version"])):
                raise ValueError("Unexpected pack metadata")
            # Map display data: all text in the schema-v3 place row (not just
            # name), including subdistrict, district, state and state_code.
            # Audit-only raw OSM references are deliberately not pack data.
            for raw in conn.execute("SELECT "+", ".join(COLUMNS)+" FROM place ORDER BY id"):
                records+=1; row=dict(raw)
                found={}
                for field,value in row.items():
                    hits=script_hits(value)
                    if hits:
                        found[field]=hits
                        fields[field]+=1
                if found:
                    matches.append({"record":row,"fields":found})
    if records==0: raise ValueError("Empty pack")
    manifest_hits=script_hits(entry["name"])
    return {"packId":pid,"version":entry["version"],"sha256":entry["sha256"],
            "archive":str(archive),"records":records,
            "affectedRecords":len(matches),"affectedFields":dict(fields),
            "manifestNameFindings":manifest_hits,"findings":matches}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--archive-root",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.output.exists(): raise FileExistsError("Choose fresh output path")
    manifest=json.loads(a.manifest.read_text(encoding="utf-8"))
    entries=manifest["packs"]
    expected={x["id"] for x in enabled_packs(load_config())}
    if manifest.get("schemaVersion")!=2 or len(entries)!=len(expected) or {x["id"] for x in entries}!=expected or len(expected)!=36:
        raise ValueError("Expected all 36 distinct configured Indian packs")
    cached=defaultdict(list)
    for path in a.archive_root.rglob("*.db.gz"):
        if path.is_file(): cached[path.name].append(path)
    results=[]; errors=[]
    for i,entry in enumerate(sorted(entries,key=lambda x:x["id"]),1):
        pid=entry["id"]
        try:
            archive=matching_archive(entry,cached[pid+".db.gz"])
            result=scan_pack(entry,archive)
            results.append(result)
            print(f"[{i}/36] {pid} v{entry['version']}: {result['records']:,} records, "
                  f"{result['affectedRecords']} flagged, {len(result['manifestNameFindings'])} manifest characters",flush=True)
        except Exception as error:
            errors.append({"packId":pid,"version":entry["version"],"error":str(error)})
            print(f"[{i}/36] {pid}: ERROR {error}",flush=True)
    affected=sum(x["affectedRecords"] for x in results)
    manifest_affected=sum(bool(x["manifestNameFindings"]) for x in results)
    report={"manifestSha256":sha256(a.manifest),"checkedUtc":datetime.now(timezone.utc).isoformat(),
            "expectedPacks":36,"scannedPacks":len(results),"failedPacks":len(errors),
            "records":sum(x["records"] for x in results),"affectedRecords":affected,
            "affectedManifestNames":manifest_affected,
            "flaggedPackIds":[x["packId"] for x in results if x["affectedRecords"] or x["manifestNameFindings"]],
            "errors":errors,"packs":results,"pass":not errors and len(results)==36 and not affected and not manifest_affected,
            "reviewOnly":True,"databaseModified":False,"releasePublished":False,
            "note":"Exact Han/Bopomofo display-script scan of all place text and manifest pack names; no language or name-origin inference. Latin transcriptions are covered by separate source-name reviews."}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="packs"},indent=2,ensure_ascii=False))
    if not report["pass"]: raise SystemExit(1)


if __name__=="__main__": main()
