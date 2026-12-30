#!/usr/bin/env python3
"""Build and validate the Tamil Nadu/Puducherry names-only pilot; never publish."""
import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager, closing
import gzip
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import tempfile
import unicodedata

from validate_runtime_catalog import validate_localized_names_manifest
from tamil_transliteration import TamilTransliterator
from tamil_name_policy import render_qualified_native

MANIFEST_SHA = "e2e3d266f61b92b6d4e846d6b6a4ab93de9cbde1bd94d57537ef114fde9951ae"
PACKS = ("TN", "PY")
FIELDS = ("name", "sub_district", "district", "state")
RELEASE = "localized-names-in-v1"
EVIDENCE_SHA = "88394060ae04cecc7e9cba28a9f99638c3c81259a604306ed943ebf6e2cf4465"
ADMIN_SHA = "6771b8d64941a63287d154a63fda6e294f3bc64d74c10cf296e7a84c55caea02"
ADMIN_EVIDENCE = Path(__file__).resolve().parents[1] / "documentation/reviews/IN-ta-pilot-admin-names.json"
EVIDENCE = Path(__file__).resolve().parents[1] / "documentation/reviews/IN-ta-pilot-evidence.json.gz"
# Published spelling references, paired with the exact labels in the verified base.
TN_REFERENCE = "https://www.tn.gov.in/kyg_template_tn/district_collector.php"
PY_REFERENCE = "https://karaikal.gov.in/ta/"
DISTRICTS = {
    "TN": {
        "Ariyalur": "அரியலூர்", "Chengalpattu": "செங்கல்பட்டு", "Chennai": "சென்னை",
        "Coimbatore": "கோயம்புத்தூர்", "Cuddalore": "கடலூர்", "Dharmapuri": "தர்மபுரி",
        "Dindigul": "திண்டுக்கல்", "Erode": "ஈரோடு", "Kallakurichi": "கள்ளக்குறிச்சி",
        "Kanchipuram": "காஞ்சிபுரம்", "Kanniyakumari": "கன்னியாகுமரி", "Karur": "கரூர்",
        "Krishnagiri": "கிருஷ்ணகிரி", "Madurai": "மதுரை", "Mayiladuthurai": "மயிலாடுதுறை",
        "Nagapattinam": "நாகப்பட்டினம்", "Namakkal": "நாமக்கல்", "Nilgiris": "நீலகிரி",
        "Perambalur": "பெரம்பலூர்", "Pudukkottai": "புதுக்கோட்டை", "Ramanathapuram": "இராமநாதபுரம்",
        "Ranipet": "இராணிப்பேட்டை", "Salem": "சேலம்", "Sivagangai": "சிவகங்கை",
        "Tenkasi": "தென்காசி", "Thanjavur": "தஞ்சாவூர்", "Theni": "தேனி",
        "Thiruvallur": "திருவள்ளூர்", "Thiruvarur": "திருவாரூர்", "Thoothukudi": "தூத்துக்குடி",
        "Tiruchirappalli": "திருச்சிராப்பள்ளி", "Tirunelveli": "திருநெல்வேலி",
        "Tirupattur": "திருப்பத்தூர்", "Tiruppur": "திருப்பூர்",
        "Tiruvannamalai": "திருவண்ணாமலை", "Vellore": "வேலூர்",
        "Viluppuram": "விழுப்புரம்", "Virudhunagar": "விருதுநகர்",
    },
    "PY": {"Puducherry": "புதுச்சேரி", "Karaikal": "காரைக்கால்"},
}
STATES = {"TN": ("Tamil Nadu", "தமிழ்நாடு"), "PY": ("Puducherry", "புதுச்சேரி")}
SCHEMA = """
CREATE TABLE pack_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE localized_place_name (
    place_id INTEGER NOT NULL,
    field TEXT NOT NULL CHECK(field IN ('name','sub_district','district','state')),
    name TEXT NOT NULL,
    source_kind TEXT NOT NULL CHECK(source_kind IN ('verified_name','reviewed_transliteration','generated_transliteration')),
    PRIMARY KEY(place_id, field)
);
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def digest_text(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def read_json(path):
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def normalize(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def tamil_name(value):
    # Reject composite alternative names, non-Tamil scripts, invisible controls,
    # opaque codes, and suspicious labels instead of making speculative corrections.
    if not isinstance(value, str):
        return None
    value = unicodedata.normalize("NFC", value.strip())
    if len(value) > 160 or len(re.findall(r"[\u0b85-\u0bb9]", value)) < 2:
        return None
    if not re.fullmatch(r"[\u0b80-\u0bff 0-9().,\-–/&]+", value):
        return None
    if not ("\u0b85" <= value[0] <= "\u0bb9" or value[0] == "ஃ" or value[0].isdigit()):
        return None
    return value


def embedded_name(value):
    # Only extract a single unambiguous Tamil component from the base label.
    if (qualified := render_qualified_native(value)) is not None:
        return tamil_name(qualified)
    if tamil_name(value):
        return tamil_name(value)
    match = re.fullmatch(r"([\u0b80-\u0bff 0-9.\-]+) \([A-Za-z][^\u0b80-\u0bff]*\)", value)
    if match:
        return tamil_name(match[1])
    match = re.fullmatch(r"[A-Za-z][A-Za-z .'-]*?\s+(?:-\s+)?([\u0b80-\u0bff 0-9.\-]+)", value)
    return tamil_name(match[1]) if match else None


def readonly(path):
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    conn.execute("PRAGMA trusted_schema=OFF")
    return conn


def verified_manifest(base_dir):
    path = base_dir / "manifest.json"
    require(sha256(path) == MANIFEST_SHA, "Live base manifest changed: repeat the name review, do not rebind IDs")
    result = read_json(path)
    entries = {p["id"]: p for p in result["packs"]}
    require(len(entries) == len(result["packs"]) == 36, "Unexpected India base manifest")
    return result, entries


def verify_archive(path, digest, compressed_size, uncompressed_size, output):
    require(path.stat().st_size == compressed_size and sha256(path) == digest,
            f"Archive size/digest mismatch: {path}")
    count = 0
    with gzip.open(path, "rb") as source, output.open("xb") as dest:
        while block := source.read(1024 * 1024):
            count += len(block)
            require(count <= uncompressed_size, "Uncompressed size exceeds manifest")
            dest.write(block)
    require(count == uncompressed_size, "Uncompressed size differs from manifest")


@contextmanager
def open_base(base_dir, entry):
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "base.db"
        archive = base_dir / f"{entry['id']}.db.gz"
        verify_archive(archive, entry["sha256"], entry["compressedBytes"], entry["uncompressedBytes"], target)
        with closing(readonly(target)) as conn:
            require(conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "Base SQLite integrity failed")
            meta = dict(conn.execute("SELECT key,value FROM pack_meta"))
            require((meta["schema_version"], meta["pack_id"], meta["pack_version"]) ==
                    ("3", entry["id"], str(entry["version"])), "Base SQLite identity mismatch")
            yield conn
        require(sha256(archive) == entry["sha256"], "Base changed during review")


def rows_and_rings(conn):
    rows = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM place ORDER BY id")}
    rings = defaultdict(list)
    for row in conn.execute("SELECT place_id,geometry FROM place_geometry ORDER BY id"):
        rings[row["place_id"]].append(row["geometry"])
    return rows, rings


def ring_digest(raw):
    # Invariant to reversed direction and starting vertex; preserve every
    # coordinate (7-decimal storage) rather than guessing based on proximity.
    coords = tuple(tuple(round(float(x), 7) for x in p.split(",")) for p in raw.split(";"))
    require(len(coords) >= 4 and coords[0] == coords[-1], "Invalid stored ring")
    body = coords[:-1]
    minimum = min(body)
    starts = [i for i, p in enumerate(body) if p == minimum]
    forward = min(body[i:] + body[:i] for i in starts)
    rev = body[::-1]
    backward = min(rev[i:] + rev[:i] for i, p in enumerate(rev) if p == minimum)
    return digest_text(json.dumps(min(forward, backward), separators=(",", ":")))


def ring_set(raws):
    return sorted(ring_digest(raw) for raw in raws)


def meta_for(entry, *, country_code="IN"):
    require(re.fullmatch(r"[A-Z]{2}", country_code) is not None, "Invalid sidecar country")
    return {"schema_version": "1", "country_code": country_code, "pack_id": entry["packId"],
            "language": entry["language"], "version": str(entry["version"]),
            "base_pack_version": str(entry["basePackVersion"]), "base_pack_sha256": entry["basePackSha256"]}


def prepare_rows(code, rows, rings, pack_evidence, admin_evidence=()):
    """Revalidate every pinned source match and expand only exact parent labels."""
    chosen, sources = {}, {}
    names = {}
    local = defaultdict(set)
    for item in pack_evidence["names"]:
        i = item["placeId"]
        require(type(i) is int and i in rows and i not in names, "Unknown/duplicate evidence place ID")
        r = rows[i]
        require({k: r[k] for k in ("name", "place_type", "admin_level", "district", "sub_district",
                                   "state", "state_code", "latitude", "longitude")} == item["base"],
                f"Base record identity differs: {code}/{i}")
        name = item["tamil"]
        require(tamil_name(name) == name, f"Invalid Tamil display name: {code}/{i}")
        method = item["method"]
        if method == "base_bilingual":
            require(name == embedded_name(r["name"]), "Embedded Tamil label differs")
        else:
            require(method in ("osm_node", "osm_area") and item["osmType"] in ("node", "way", "relation")
                    and type(item["osmId"]) is int and item["osmId"] > 0
                    and name == tamil_name(item["sourceTamil"])
                    and normalize(r["name"]) in [normalize(x) for x in item["sourceNames"]],
                    f"Invalid OSM identity evidence: {code}/{i}")
            if method == "osm_node":
                require(item["osmType"] == "node" and i not in rings
                        and item["sourcePlace"] == r["place_type"]
                        and item["sourceCoordinate"] == [round(r["latitude"], 7), round(r["longitude"], 7)],
                        f"OSM node identity differs: {code}/{i}")
            else:
                require(item["osmType"] in ("way", "relation") and i in rings
                        and item["sourceRole"] == [r["place_type"], r["admin_level"]]
                        and item["storedRingDigests"] == ring_set(rings[i]),
                        f"OSM area identity differs: {code}/{i}")
        names[i] = item
        if (method == "osm_area" and r["place_type"] == "administrative_boundary"
                and r["admin_level"] == "6" and r["district"] and r["sub_district"] == r["name"]):
            local[(r["district"], r["sub_district"])].add((name, i))

    parents = {}
    base_parents = {(r["district"], r["sub_district"]) for r in rows.values()}
    for item in admin_evidence:
        key = item["district"], item["base"]
        require(key not in parents and key in base_parents,
                "Unknown or duplicate reviewed taluk")
        require(tamil_name(item["tamil"]) == item["tamil"], "Invalid reviewed taluk text")
        parents[key] = item["tamil"]

    def add(i, field, name, source):
        require(tamil_name(name) == name, "Invalid Tamil output")
        key = (i, field)
        chosen[key] = name
        sources[key] = source

    for i, r in rows.items():
        require(r["state_code"] == "IN-" + code, f"Unexpected state identity: {code}/{i}")
        if r["state"] == STATES[code][0]:
            add(i, "state", STATES[code][1], "official_state")
        if r["district"] in DISTRICTS[code]:
            add(i, "district", DISTRICTS[code][r["district"]], "official_district")
        if i in names:
            add(i, "name", names[i]["tamil"], names[i]["method"])
        # Official district/state spelling takes priority for the matching
        # administrative owner only, never a similarly named settlement.
        if r["place_type"] == "administrative_boundary":
            if r["admin_level"] == "4" and r["name"] == r["state"] == STATES[code][0]:
                add(i, "name", STATES[code][1], "official_state")
            elif r["admin_level"] == "5" and r["name"] == r["district"] and r["district"] in DISTRICTS[code]:
                add(i, "name", DISTRICTS[code][r["district"]], "official_district")
        parent_key = (r["district"], r["sub_district"])
        if parent_key in parents:
            add(i, "sub_district", parents[parent_key], "official_taluk")
            if (r["place_type"] == "administrative_boundary" and r["admin_level"] == "6"
                    and r["name"] == r["sub_district"]):
                add(i, "name", parents[parent_key], "official_taluk")
            continue
        matches = local.get(parent_key, set())
        # Require a unique verified source owner for this exact parent.
        if len(matches) == 1:
            name, _ = next(iter(matches))
            add(i, "sub_district", name, "matched_osm_taluk_owner")
    inventory = [(i, field, name, "verified_name") for (i, field), name in sorted(chosen.items())]
    return inventory, sources


def complete_rows(code, rows, rings, pack_evidence, admin_evidence=()):
    """Source-backed rows always win; every populated base field must have Tamil."""
    verified, sources = prepare_rows(code, rows, rings, pack_evidence, admin_evidence)
    names = {(i, field): (name, kind) for i, field, name, kind in verified}
    renderer = TamilTransliterator((rows[i]["district"], rows[i][field], name)
                                  for i, field, name, _ in verified)
    required = {(i, field) for i, row in rows.items() for field in FIELDS
                if isinstance(row[field], str) and row[field].strip()}
    for i, field in sorted(required - names.keys()):
        base = rows[i][field]
        try:
            name, method = renderer.render(base, rows[i]["district"])
            require(tamil_name(name) == name and not re.search(r"(?<![\u0b95-\u0bb9])[\u0bbe-\u0bcc\u0bcd]", name),
                    f"Not a valid Tamil-only display label: {name!r}")
        except ValueError as exc:
            raise ValueError(f"{code}/{i}/{field}: {base!r}: {exc}") from exc
        kind = ("reviewed_transliteration" if method == "reviewed_spellings"
                else "generated_transliteration")
        names[i, field] = (name, kind)
        sources[i, field] = method
    require(set(names) == required, f"{code}: populated-field coverage differs")
    require(all(names[i, f] == (n, k) for i, f, n, k in verified),
            f"{code}: source-backed name changed")
    return [(i, f, n, k) for (i, f), (n, k) in sorted(names.items())], sources


def write_transliteration_review(path, code, rows, expected, sources):
    """Export every fallback with base identity and honest provenance for review."""
    import csv
    with path.open("x", encoding="utf-8", newline="") as dest:
        writer = csv.writer(dest, delimiter="\t", lineterminator="\n")
        writer.writerow(("packId", "placeId", "field", "base", "tamil", "district", "sub_district", "source_kind", "method"))
        for i, field, name, kind in expected:
            if kind != "verified_name":
                writer.writerow((code, i, field, rows[i][field], name, rows[i]["district"],
                                 rows[i]["sub_district"], kind, sources[i, field]))


def validate_sidecar(path, entry, expected, base_ids, *, name_validator=tamil_name, country_code="IN"):
    with closing(readonly(path)) as conn:
        require([tuple(r) for r in conn.execute("PRAGMA integrity_check")] == [("ok",)], "Sidecar integrity failed")
        objects = {(r["type"], r["name"]) for r in conn.execute(
            "SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")}
        require(objects == {("table", "pack_meta"), ("table", "localized_place_name")}, "Unexpected sidecar schema objects")
        with closing(sqlite3.connect(":memory:")) as template:
            template.executescript(SCHEMA)
            for table in ("pack_meta", "localized_place_name"):
                sql = conn.execute("SELECT sql FROM sqlite_master WHERE name=?", (table,)).fetchone()[0]
                expected_sql = template.execute("SELECT sql FROM sqlite_master WHERE name=?", (table,)).fetchone()[0]
                require(" ".join(sql.split()) == " ".join(expected_sql.split()), f"Unexpected table constraints: {table}")
                actual = [tuple(x) for x in conn.execute(f"PRAGMA table_info({table})")]
                reference = [tuple(x) for x in template.execute(f"PRAGMA table_info({table})")]
                require(actual == reference, f"Unexpected sidecar column schema: {table}")
        require(dict(conn.execute("SELECT key,value FROM pack_meta")) == meta_for(entry, country_code=country_code), "Sidecar metadata mismatch")
        actual = [tuple(r) for r in conn.execute("SELECT place_id,field,name,source_kind FROM localized_place_name ORDER BY place_id,field")]
        require(actual == expected and bool(actual), "Sidecar differs from reviewed name inventory")
        require(all(i in base_ids and f in FIELDS and name_validator(n) == n and s in ("verified_name", "reviewed_transliteration", "generated_transliteration")
                    for i, f, n, s in actual), "Invalid sidecar identity or text")


def gzip_file(source, target):
    with source.open("rb") as f, target.open("xb") as out:
        with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0, compresslevel=9) as gz:
            while block := f.read(1024 * 1024):
                gz.write(block)


def load_evidence(evidence_path, admin_path):
    require(sha256(evidence_path) == EVIDENCE_SHA, "OSM evidence digest differs")
    require(sha256(admin_path) == ADMIN_SHA, "Administrative name evidence digest differs")
    evidence = read_json(evidence_path)
    admin = read_json(admin_path)
    require(evidence["manifestSha256"] == MANIFEST_SHA and set(evidence["packs"]) == set(PACKS)
            and set(admin["packs"]) == set(PACKS), "Evidence is not pinned to pilot base manifest")
    return evidence, admin


def build(base_dir, evidence_path, output, existing_manifest=None, admin_path=ADMIN_EVIDENCE):
    base, entries = verified_manifest(base_dir)
    evidence, admin = load_evidence(evidence_path, admin_path)
    if existing_manifest is not None:
        require(read_json(existing_manifest) == {"schemaVersion": 1, "countryCode": "IN", "packs": []},
                "Published India names catalog is no longer empty; do not overwrite it")
    output.mkdir(parents=True, exist_ok=False)
    manifest = {"schemaVersion": 1, "countryCode": "IN", "packs": []}
    report = {"baseManifestSha256": MANIFEST_SHA, "evidenceSha256": sha256(evidence_path),
              "adminEvidenceSha256": ADMIN_SHA, "transliterationRulesSha256": sha256(Path(__file__).with_name("tamil_transliteration.py")), "releaseTag": RELEASE, "packs": {}, "published": False, "reviewOnly": True}
    for code in PACKS:
        base_entry = entries[code]
        with open_base(base_dir, base_entry) as conn:
            rows, rings = rows_and_rings(conn)
            expected, sources = complete_rows(code, rows, rings, evidence["packs"][code], admin["packs"][code])
            name = f"{code}-ta-base-v{base_entry['version']}-names-v1.db.gz"
            entry = {"packId": code, "language": "ta", "version": 1,
                     "basePackVersion": base_entry["version"], "basePackSha256": base_entry["sha256"],
                     "downloadUrl": f"https://github.com/actionanand/localtell-data/releases/download/{RELEASE}/{name}"}
            with tempfile.TemporaryDirectory() as tmp:
                db = Path(tmp) / "names.db"
                with closing(sqlite3.connect(db)) as c:
                    c.executescript(SCHEMA)
                    c.executemany("INSERT INTO pack_meta VALUES (?,?)", sorted(meta_for(entry).items()))
                    c.executemany("INSERT INTO localized_place_name VALUES (?,?,?,?)", expected)
                    c.commit()
                validate_sidecar(db, entry, expected, rows)
                archive = output / name
                gzip_file(db, archive)
                entry.update(sha256=sha256(archive), compressedBytes=archive.stat().st_size,
                             uncompressedBytes=db.stat().st_size)
                roundtrip = Path(tmp) / "roundtrip.db"
                verify_archive(archive, entry["sha256"], entry["compressedBytes"], entry["uncompressedBytes"], roundtrip)
                validate_sidecar(roundtrip, entry, expected, rows)
            manifest["packs"].append(entry)
            counts = Counter(f for _, f, _, _ in expected)
            kind_counts = Counter(k for _, _, _, k in expected)
            primary_kinds = Counter(k for _, f, _, k in expected if f == "name")
            translit_file = output / f"{code}-transliteration-review.tsv"
            write_transliteration_review(translit_file, code, rows, expected, sources)
            coverage = {field: {"translated": counts[field],
                                "populatedBase": sum(isinstance(r[field], str) and bool(r[field].strip()) for r in rows.values()),
                                "missing": sum(isinstance(r[field], str) and bool(r[field].strip()) for r in rows.values()) - counts[field]}
                        for field in FIELDS}
            # Full display coverage is not the same as full officially verified name coverage.
            settlements = {i for i,r in rows.items() if r["place_type"] != "administrative_boundary"}
            names = {i for i, f, _, _ in expected if f == "name"}
            report["packs"][code] = {"baseRecords": len(rows), "baseGeometryRows": sum(map(len,rings.values())),
                    "sidecarRows": len(expected), "fieldCoverage": coverage,
                    "settlements": len(settlements), "settlementsWithTamilName": len(settlements & names),
                    "sources": dict(Counter(sources.values())),
                    "sourceKindCounts": dict(kind_counts),
                    "primaryNameKindCounts": dict(primary_kinds),
                    "transliterationReviewSha256": sha256(translit_file),
                    "allPopulatedFieldsCoveredInTamil": all(x["missing"] == 0 for x in coverage.values()),
                    "entry": entry}
            print(code, json.dumps(report["packs"][code], ensure_ascii=False))
    require(validate_localized_names_manifest(manifest, "IN", base) == len(PACKS), "Invalid candidate manifest")
    write_json(output / "IN.json", manifest)
    report["candidateManifestSha256"] = sha256(output / "IN.json")
    write_json(output / "review.json", report)
    print("PASS: validated names-only candidate; published base and catalog unchanged")


def verify(base_dir, evidence_path, admin_path, candidate):
    base, bases = verified_manifest(base_dir)
    evidence, admin = load_evidence(evidence_path, admin_path)
    manifest = read_json(candidate / "IN.json")
    require(validate_localized_names_manifest(manifest, "IN", base) == 2, "Expected two candidate entries")
    require({p["packId"] for p in manifest["packs"]} == set(PACKS), "Unexpected pilot pack IDs")
    for entry in manifest["packs"]:
        code = entry["packId"]
        filename = f"{code}-ta-base-v{bases[code]['version']}-names-v1.db.gz"
        require(entry["version"] == 1 and entry["language"] == "ta"
                and entry["downloadUrl"] == f"https://github.com/actionanand/localtell-data/releases/download/{RELEASE}/{filename}",
                "Unexpected pilot version or URL")
        with open_base(base_dir, bases[code]) as conn, tempfile.TemporaryDirectory() as tmp:
            rows, rings = rows_and_rings(conn)
            expected, _ = complete_rows(code, rows, rings, evidence["packs"][code], admin["packs"][code])
            db = Path(tmp) / "names.db"
            verify_archive(candidate / filename, entry["sha256"], entry["compressedBytes"], entry["uncompressedBytes"], db)
            validate_sidecar(db, entry, expected, rows)
        print(f"PASS {code}: {len(expected)} exact localized fields verified")
    print("PASS: all pilot assets and manifest match the reviewed base and names")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-dir", required=True, type=Path)
    p.add_argument("--evidence", type=Path, default=EVIDENCE)
    p.add_argument("--admin-evidence", type=Path, default=ADMIN_EVIDENCE)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output-dir", type=Path)
    mode.add_argument("--verify-dir", type=Path)
    p.add_argument("--existing-manifest", type=Path, default=Path(__file__).resolve().parents[1] / "catalog/localized-names/IN.json")
    a = p.parse_args()
    if a.verify_dir:
        verify(a.base_dir, a.evidence, a.admin_evidence, a.verify_dir)
    else:
        build(a.base_dir, a.evidence, a.output_dir, a.existing_manifest, a.admin_evidence)


if __name__ == "__main__":
    main()
