#!/usr/bin/env python3
"""Prepare only the 14 already-screened AR name candidates for source review."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
from contextlib import closing

OLD = "b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346"
CURRENT = "5362340767db470eb725f977629cef12fd9d92b13ebd7f901df46ed829cb9980"
PRIORITY = "ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46"
ARCHIVE = "96d0fff5b85e87483b09909424e513c89e37558a792ee43b5dddedd131f3cee6"
CENSUS = "https://censusindia.mha.gov.in/nada/index.php/catalog/40939"
CENSUS_TV = "https://censusindia.gov.in/nada/index.php/catalog/6451/study-description"
HANDBOOK = "https://censusindia.gov.in/nada/index.php/catalog/162/download/298/DH_2011_1216_PART_A_DCHB_ANJAW.pdf"
# Record ID: (original name, census location code, census name, proposed display).
# Preserve the established local romanization where the official code confirms
# the identity but the source spelling is a variant. No village/type changes.
TARGETS = {
    245: ("place", None, None, None),
    653: ("Thamptong 266699", "266699", "Thamptong", "Thamptong"),
    657: ("Khuiliang 266751", "266751", "Khuiliang", "Khuiliang"),
    678: ("Khupa Village 266673", "266673", "Khupa village(khupaliang)", "Khupa Village"),
    698: ("Hoiliang 266714", "266714", "Hoiliang", "Hoiliang"),
    701: ("Chingraliang 266703", "266703", "Chingraliang", "Chingraliang"),
    705: ("Upper Traflagam 266829", "266829", "Upper Taflagaon", "Upper Traflagam"),
    709: ("Matiliang 266674", "266674", "Matiliang", "Matiliang"),
    710: ("Chirang 266667", "266667", "Chirang", "Chirang"),
    718: ("Machinla 266715", "266715", "Machinla", "Machinla"),
    721: ("Chiphugam 266713", "266713", "Chiphugam", "Chiphugam"),
    730: ("Mele 266697", "266697", "Mele", "Mele"),
    2216: ("Pangung 266741", "266741", "Pangung", "Pangung"),
    2233: ("266835", "266835", "Geningko", "Geningko"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def selected(report):
    require(report["sourceManifestSha256"] == OLD and report["reviewOnly"] and
            not report["databaseModified"], "Wrong priority review")
    pack = next(p for p in report["packs"] if p["packId"] == "AR")
    require(pack["sourceVersion"] == 5 and pack["sourceSha256"] == ARCHIVE,
            "Wrong AR review version")
    candidates = {x["record"]["id"]: x for x in pack["nameCandidates"]}
    require(len(pack["nameCandidates"]) == len(TARGETS) and
            set(candidates) == set(TARGETS), "Wrong candidate scope")
    for i, (old, code, census, display) in TARGETS.items():
        x = candidates[i]
        r = x["record"]
        require(r["name"] == old and r["state_code"] == "IN-AR" and
                r["admin_level"] is None and x["packId"] == "AR" and
                r["latitude"] is not None and r["longitude"] is not None,
                f"Reviewed row differs: {i}")
        if code is not None:
            require(old.split()[-1] == code and r["district"] == "Anjaw district" and
                    any(v["id"] == 2360 and v["level"] == "5"
                        for v in x["containingAdministrativePolygons"]),
                    f"Anjaw code identity differs: {i}")
    return candidates


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for n in ("release-dir", "current-manifest", "priority-evidence", "output-dir"):
        ap.add_argument("--" + n, type=Path, required=True)
    a = ap.parse_args()
    require(not a.output_dir.exists(), "Choose a fresh output directory")
    src = a.release_dir / "manifest.json"
    archive = a.release_dir / "AR.db.gz"
    require(sha(src) == OLD and sha(a.current_manifest) == CURRENT and
            sha(a.priority_evidence) == PRIORITY and sha(archive) == ARCHIVE,
            "Wrong pinned inputs")
    old, current = (next(p for p in read(path)["packs"] if p["id"] == "AR")
                    for path in (src, a.current_manifest))
    require(old == current and old["version"] == 5 and old["sha256"] == ARCHIVE and
            old["compressedBytes"] == archive.stat().st_size, "AR source changed")
    candidates = selected(read(a.priority_evidence))
    audit, evidence = [], []
    with tempfile.TemporaryDirectory(prefix="ar-census-review-") as tmp:
        db = Path(tmp) / "AR.db"
        with gzip.open(archive, "rb") as source, db.open("wb") as target:
            shutil.copyfileobj(source, target)
        require(db.stat().st_size == old["uncompressedBytes"], "Wrong DB size")
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            require(conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok",
                    "Database integrity check failed")
            table = [dict(r) for r in conn.execute("SELECT * FROM place ORDER BY id")]
            records = {r["id"]: r for r in table}
            require(len(records) == 2786, "Unexpected AR record count")
            meta = dict(conn.execute("SELECT key,value FROM pack_meta"))
            require((meta["pack_id"], meta["pack_version"], meta["schema_version"]) ==
                    ("AR", "5", "3"), "Wrong pack metadata")
            for i, (old_name, code, census, display) in TARGETS.items():
                reviewed = candidates[i]
                r = records[i]
                require(r == reviewed["record"], f"Actual source row differs: {i}")
                g = conn.execute("SELECT count(*) FROM place_geometry WHERE place_id=?", (i,)).fetchone()[0]
                same = [x for x in table if x["id"] != i and
                        (x["latitude"], x["longitude"]) == (r["latitude"], r["longitude"])]
                names = [x for x in table if x["id"] != i and display and
                         x["name"].strip().casefold() == display.casefold()]
                audit.append(dict(r, packId="AR"))
                evidence.append(dict(reviewed, geometryCount=g, censusVillageCode=code,
                                     censusName=census, proposedDisplayName=display,
                                     sameCoordinateRecords=same, existingDisplayNameRecords=names))
    a.output_dir.mkdir(parents=True)
    (a.output_dir / "ar-osm-input.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in audit), encoding="utf-8")
    report = {"packId": "AR", "sourceVersion": 5, "sourceSha256": ARCHIVE,
              "sourceManifestSha256": OLD, "currentManifestSha256": CURRENT,
              "priorityEvidenceSha256": PRIORITY, "reviewedRecords": len(evidence),
              "censusCodeRecords": 13, "genericWithoutCodeRecords": 1,
              "sources": [CENSUS, CENSUS_TV, HANDBOOK],
              "sourceAccessDate": "2026-12-28", "records": evidence,
              "reviewOnly": True, "databaseModified": False, "releasePublished": False,
              "note": "Census 2011 village-code matches support identity, not current boundaries. "
                      "Preserve existing local spelling variants. Proposed names require final review; "
                      "no automatic fallback for generic place."}
    (a.output_dir / "ar-census-name-review.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("PASS: 14 pinned AR source rows reviewed; 13 Census-code candidates, 1 generic label.")
    print(f"Reports: {a.output_dir}; no database changes")


if __name__ == "__main__":
    main()
