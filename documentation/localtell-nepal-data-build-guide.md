# LocalTell Nepal geographic data build guide

Status: configuration curated against the verified 2026-12-24 discovery snapshot; the original real-data inspection, build, validation, smoke tests and packaging passed on 2026-12-24, but the original databases contain native-script names. **English-first bilingual naming rebuild, two reviewed non-name exclusions, polygon review, repackaging and publication pending**.
India stays the primary country. The India and Sri Lanka source/release paths are unchanged.

## Requirements

Use the same Python environment as the existing data pipeline (Python 3.10+, SQLite with RTree, pyosmium via `python -m pip install osmium`, and npm).
Run commands from the data repository root. Real OSM data is never committed.

## 1. Download and discover (initial or new snapshot)

```sh
npm run data:np:test
npm run data:np:download
npm run data:np:discover
```

The download uses Geofabrik's Nepal latest PBF and MD5 checksum. A local verified file is reused. For this finalized snapshot, skip download/discovery if the verified PBF already exists. Do not force a new download.
The discovery step verifies the local checksum again, records its SHA-256, and writes:

```text
~/localtell-osm-work/countries/nepal/inspection/discovery.json
```

Inspect the report for candidate administrative levels, OSM identifiers, duplicate codes, names, missing geometry, and candidate parent provinces. Counts include neighboring and obsolete features; they are not confirmed Nepal counts. Candidate parents are based on representative points, not complete topology or political boundary verification.

### Progress and compact reports

Country downloads and checksum verification report measured bytes/percentages (when the download server supplies Content-Length). PBF relation indexing and feature collection show start/completion and a heartbeat every 15 seconds; percentages are not fabricated when the parser has no total. Boundary review, pack filtering, SQLite place writing and gzip compression show measured item/byte completion. Individual pack validation, SQLite VACUUM and manifest checks show phases and elapsed time.

The scanner retains the full diagnostic `discovery.json` and also emits a compact `discovery-summary.json` containing country-coded province candidates, other pack candidates and relevant district candidates. It does not print thousands of unnamed boundary member segments. For an existing report, generate the compact report without downloading or scanning again:

```sh
npm run data:np:summary
```

The compact report is a review aid, not proof of district coverage. Share it for manual curation. Keep the complete report locally.

## 2. Curated configuration (completed for pinned snapshot)

The discovery summary had 7 Nepal-coded province relations and 146 district candidates. All 77 selected district relations have one assembled outer ring, unique relation IDs and Wikidata tags, no reported geometry issue, and exactly one Nepal province parent candidate. The other 69 district candidates have incomplete geometry and no Nepal parent; they are not included. This is review of representative points, not proof of full containment or survey-grade boundaries.

Source bytes: `415586645`. Source SHA-256:
`f5dda72d288cf552ec2fe362c74a83fdc00611c67c023434814d157e424e3ebc`.

Province distribution matches the [Nepal Post 2025 annual report, administrative division table](https://giwmscdnone.gov.np/media/pdf_upload/NEPAL%20POST%2C%20ANNUAL%20REPORT%2C%202025%20FINAL_if5i7jx.pdf#page=11).

| Pack | District count | Districts in reviewed source |
|---|---:|---|
| NP-P1 | 14 | Bhojpur, Dhankuta, Ilam District, Jhapa, Khotang, Morang, Okhaldhunga, Panchthar, Sankhuwasabha, Solukhumbu, Sunsari, Taplejung, Tehrathum, Udayapur |
| NP-P2 | 8 | Bara, Dhanusha, Mahottari, Parsa, Rautahat, Saptari, Sarlahi, Siraha |
| NP-P3 | 13 | Bhaktapur, Chitwan, Dhading, Dolakha, Kathmandu, Kavrepalanchok, Lalitpur, Makwanpur, Nuwakot, Ramechhap, Rasuwa, Sindhuli, Sindhupalchowk |
| NP-P4 | 11 | Baglung, Gorkha, Kaski, Lamjung, Manang, Mustang, Myagdi, Nawalpur District, Parbat, Syangja, Tanahun |
| NP-P5 | 12 | Arghakhanchi, Banke, Bardiya, Dang, Eastern Rukum, Gulmi, Kapilvastu, Nawalparasi W, Palpa, Pyuthan, Rolpa, Rupandehi |
| NP-P6 | 10 | Dailekh, Dolpa, Humla, Jajarkot, Jumla, Kalikot, Mugu, Salyan, Surkhet, Western Rukum District |
| NP-P7 | 9 | Achham, Baitadi, Bajhang, Bajura, Dadeldhura, Darchula District (Nepal), Doti, Kailali, Kanchanpur District |

Districts lack ISO3166-2 in this snapshot. The 77 reviewed relation IDs are explicitly mapped to internal codes `NP-OSM-R<relation-id>` through `boundaryIdentityOverrides`. These codes are not ISO subdivision codes. The seven pack IDs use their observed ISO codes. Preserve source-backed names according to the naming policy below. Subdistrict remains disabled.

The original 13 smoke tests cover all provinces, including representative points from ten reviewed districts (including remote and border districts), Kathmandu city and a Birgunj/Raxaul city pair on opposite sides of the India–Nepal border. City coordinates: [Kathmandu UNGEGN](https://ungegn.un.org/dashboard/cities/details?id=101), [Birgunj](https://mapcarta.com/Birgunj), [Raxaul](https://www.latlong.net/place/raxaul-bihar-india-16430.html). Exact border lines are deliberately not used as pass/fail points. The actual lookup must pass before release.

For a newer PBF, return the config to draft, remove the old source pin and re-run discovery before updating the reviewed identities, coordinate tests and source SHA-256. Never bypass the pinned checksum or a failed quality gate.

### Source-backed English naming and narrowly scoped bilingual fallback

Prefer valid existing Latin-script names in the pinned OSM source: `name:en`, then `int_name`, then `name`; secondary source tags are `official_name:en`, `name:latin` and a single `alt_name:en`. Invalid English tags containing non-Latin characters are rejected. A source-backed override keyed by OSM object type and ID may select an existing Latin fragment. The source is checked again during build. For Nepal only, the approved policy now permits explicit bilingual settlement labels when no valid Latin source name exists: `Latin name (exact original OSM name)`. The original is retained verbatim, and AI-assisted romanizations are approximate readings, not verified official English spellings. No bulk translation or automatic guessing of other names is performed.

The raw PBF audit reported 19,335 named candidates: 6,780 valid `name:en`, 5 valid `int_name`, 12,309 Latin `name`, and 241 requiring review (98.75% source-level coverage). Counts include neighboring and other non-retained features; the final pack reports are authoritative for retained features. The first two reviewed examples from the pinned source are node 5984598655 (Chaurpani) and node 5984601681 (Bamruk); both use existing Latin fragments of their mixed-script `name` tags. The subsequent real-data rebuild retained 19,092 entries, of which 185 required review. Twenty more source-backed Latin fragments from the per-pack reports are now configured (for example Maghe Gaun, Kalitar, Karchepani, Jamdi and Mahadewa). The remaining report contains 161 native-script-only names, two ambiguous mixed-script names (a Cyrillic initial in `Нidden Valley` and an incomplete Latin fragment in `छना (Chhanaa) पाली`), and two non-name placeholders (`?` and `3820`). The latest object and GeoNames checks resolved no additional exact-ID or native-name matches in standard tags. The user approved English-first bilingual labels for the 163 native/mixed-script entries: 158 AI-assisted romanizations and five source-supported Latin labels (Hillary Step, Nagre Gagarche, Nwali, Naubise and Ramgram). They are explicitly recorded in `naming.bilingualOverrides` with original name, type, point, pack, method and supporting source evidence where applicable. The mapping changes only unresolved source identities; already-resolved names, including the 22 source-fragment overrides, are unchanged. The two non-name placeholders are explicitly excluded with user approval. Rebuild to confirm the expected 19,090 retained entries, 163 bilingual entries, two audited exclusions and zero unresolved entries. No geometry or administrative hierarchy is changed.

Reuse the pinned PBF. Run:

```sh
npm run data:np:test
npm run data:np:build -- --force --progress
```

Each pack emits `naming-review-NP-P*.json` under the Nepal output directory, with source counts, approved bilingual labels, unresolved OSM IDs, representative coordinates, district and available naming tags, and `excludedNonNames` with reason and original coordinates. To summarize:

```sh
python3 - <<'PY'
import json
from pathlib import Path
root = Path.home() / "localtell-osm-work/countries/nepal/output"
total = 0
unresolved = 0
excluded = 0
bilingual = 0
for index in range(1, 8):
    path = root / f"naming-review-NP-P{index}.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    total += report["total"]
    unresolved += len(report["unresolved"])
    excluded += len(report["excludedNonNames"])
    bilingual += len(report["bilingual"])
    print(report["packId"], report["counts"])
print(f"Retained entries: {total}; unresolved: {unresolved}; excluded: {excluded}; bilingual: {bilingual}")
assert (total, unresolved, excluded, bilingual) == (19090, 0, 2, 163)
PY
```

Review the full report if unresolved entries remain. Source-backed fragment overrides remain in `naming.reviewedOverrides`, for example:

```json
{
  "node:5984598655": {
    "sourceTag": "name",
    "name": "Chaurpani"
  }
}
```

The bilingual fallback is separate from source-fragment overrides. Example: node 10873361315 stores `Saumure Gaun (सौमुरे गाउँ)`, with the exact original in parentheses. An approved fallback cannot replace a valid source English name. The validator allows only the exact configured label at the approved place type, pack and representative coordinate; districts and provinces remain Latin-script only. Missing, duplicate or unauthorized bilingual names fail validation. A new source snapshot requires reviewing both types of overrides again. Never invent a name or discard a valid locality solely to pass the gate. After any override change, rebuild and revalidate. Validation, packaging and manifest generation check the naming fingerprint and every non-null name field. Old databases, archives and manifests are stale; do not upload them. The gate proves configured label consistency, not official spelling accuracy. ### Reviewed exclusions and nearby-place resolution

Only these two pinned OSM nodes may be omitted, because neither contains a meaningful locality name:

| OSM node | Original name | Coordinates | Province / district |
|---|---|---|---|
| [11677633904](https://www.openstreetmap.org/node/11677633904) | `?` | 29.0414714, 83.9884356 | NP-P4 / Mustang |
| [11711526294](https://www.openstreetmap.org/node/11711526294) | `3820` | 28.8075495, 83.8269626 | NP-P4 / Mustang |

The build requires the exact source identity, unresolved name, locality type, representative point and pack. Missing, duplicate or changed exceptions stop the build; no generic deletion rule is used. The excluded nodes are audited in the NP-P4 naming report. No synthetic nearby names or Google Maps-derived names enter the database. The lookup already checks stored province extent, then settlement polygons, then the nearest valid named settlement. The two coordinates are now smoke tests against all seven provinces (expected NP-P4 / Mustang, six wrong packs must reject). Review the actual name, resolution method and distance; do not claim either is Surkhang or Muktinath until the lookup proves it. A nearest result is approximate, not the exact name of the excluded location. Client UI wording is unchanged.

```sh
DB_DIR="$HOME/localtell-osm-work/countries/nepal/output"
python3 scripts/test_locality_lookup.py "$DB_DIR/NP-P4.db" --lat 29.0414714 --lon 83.9884356
python3 scripts/test_locality_lookup.py "$DB_DIR/NP-P4.db" --lat 28.8075495 --lon 83.8269626
```

The 13 original smoke coordinates remain unchanged; the two exclusion coordinates add 14 lookups.

## 3. Build and validate

```sh
npm run data:np:inspect
npm run data:np:build -- --progress
npm run data:np:validate
npm run data:np:smoke
```

Nepal progress is enabled by default. The pack builder uses the same settlement polygon simplification tolerance as Sri Lanka (0.00015 degrees), but keeps Nepal province and district boundary rings unsimplified to protect cross-border and district accuracy. Verify database sizes and location results before publishing; this does not prove full topology correctness.

Use `npm run data:np:build -- --force --progress` only when intentionally replacing existing Nepal output.
Review all quality gates and smoke-test results before manually publishing. Run existing India and Sri Lanka regression tests independently.
The strict checks reject incomplete outer rings and required boundaries with inner holes; schema-v3 does not encode holes. If any required boundary fails, stop: do not bypass the gate or invent geometry. The current lookup checks extent and hierarchy, not exhaustive polygon topology or boundary law; inspect border accuracy independently.

## 4. Verify real coordinates and boundaries before packaging

Run from the repository root after building all seven databases. The smoke command above tests each of the 15 configured coordinates against *every* province: 105 lookups (14 expected inside and 91 expected outside). It checks the expected province code, district when specified, a nonempty settlement name, and any configured maximum fallback distance. Missing databases, unexpected matches and incomplete results fail the command.

For the original pinned-snapshot build, the local WSL run reported all seven packs and all 77 districts inspected and validated, 45 Python unit tests passed, and all 13 smoke coordinates passed across the seven databases. All 12 positive examples resolved via nearest-place fallback. Repeat all checks after the naming rebuild; polygon lookup coverage on actual Nepal data still needs review.

### Manual coordinate examples

Use decimal degrees, latitude first and longitude second. The lookup script mimics the Android schema-v3 lookup without needing a device or another PBF download.

```sh
DB_DIR="$HOME/localtell-osm-work/countries/nepal/output"

# Kathmandu, correct province (Bagamati).
python3 scripts/test_locality_lookup.py "$DB_DIR/NP-P3.db" \
  --lat 27.70877 --lon 85.32716

# Same Kathmandu coordinate, wrong province (must be outside_pack).
python3 scripts/test_locality_lookup.py "$DB_DIR/NP-P1.db" \
  --lat 27.70877 --lon 85.32716

# Birgunj, Nepal side of the international border.
python3 scripts/test_locality_lookup.py "$DB_DIR/NP-P2.db" \
  --lat 27.0135 --lon 84.8764

# Raxaul, Bihar, India side (must be outside_pack).
python3 scripts/test_locality_lookup.py "$DB_DIR/NP-P2.db" \
  --lat 26.979769 --lon 84.851578

# Verify that the India coordinate is rejected by every Nepal province.
for db in "$DB_DIR"/NP-P{1..7}.db; do
  printf '\n%s\n' "$(basename "$db")"
  python3 scripts/test_locality_lookup.py "$db" \
    --lat 26.979769 --lon 84.851578
done
```

| Coordinate | Expected province/district | Observed result on original pre-naming build |
|---|---|---|
| Kathmandu (27.70877, 85.32716), NP-P3 | Bagamati / Kathmandu | डिल्लीबजार, neighbourhood; fallback 204 m |
| Kathmandu, NP-P1 | Outside wrong province | outside_pack |
| Birgunj (27.0135, 84.8764), NP-P2 | Madhesh / Parsa | वीरगञ्ज, city; fallback 3 m |
| Raxaul (26.979769, 84.851578), any Nepal pack | Outside Nepal | outside_pack in all seven |

These observed names describe the original pre-naming build; the rebuilt pack must return existing Latin names or explicitly approved bilingual settlement labels. Do not assume a particular English spelling until the new lookup is run.

Interpret the output:

- `polygon`: the coordinate lies in a stored settlement polygon and the lookup applies the configured settlement priority.
- `nearest_place_fallback`: the coordinate is inside the province but no matching settlement polygon was found; the result is the closest named settlement with a stored coordinate. The distance is not an accuracy guarantee.
- `outside_pack`: the coordinate is outside the stored province extent. Do not return a nearby locality from that pack.
- An empty response or missing resolution method is a failure, not an outside-pack result.

The district representative-point tests intentionally include rural/mountain locations; a fallback several kilometres away does not prove address accuracy. Check populated places separately. The city/border examples are not exact boundary-line tests, and these sampled tests cannot establish full border topology or official boundary accuracy. Review any disputed/mismatched border against authoritative sources; never change India boundaries to make Nepal pass.

### Test stored settlement polygons

This additional review samples a deterministic interior point from a real stored settlement polygon in each province that has a usable one within its extent. The returned name can be a higher-priority overlapping settlement rather than the source polygon name. It must resolve by polygon in the correct pack and be rejected by the other six packs. The script reports provinces without a testable settlement polygon explicitly; investigate missing coverage rather than claiming a pass for such provinces. It does not modify the databases.

```sh
PYTHONPATH=scripts:scripts/countries python3 - <<'PY'
import sqlite3
from pathlib import Path
from build_geographic_pack import interior_point
from test_locality_lookup import contains, parse_ring, SETTLEMENT_TYPES
from smoke_country import lookup

root = Path.home() / "localtell-osm-work/countries/nepal/output"
packs = [root / f"NP-P{i}.db" for i in range(1, 8)]
tested = 0
for db in packs:
    if not db.is_file():
        raise FileNotFoundError(db)
for db in packs:
    with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as conn:
        extent = [
            parse_ring(row[0]) for row in conn.execute("""
                SELECT g.geometry FROM place_geometry g
                JOIN place p ON p.id = g.place_id
                WHERE p.place_type = 'administrative_boundary'
                  AND p.admin_level = '4'
            """)
        ]
        placeholders = ",".join("?" for _ in SETTLEMENT_TYPES)
        rows = conn.execute(f"""
            SELECT p.name, g.geometry FROM place_geometry g
            JOIN place p ON p.id = g.place_id
            WHERE p.place_type IN ({placeholders})
            ORDER BY p.id, g.id
        """, SETTLEMENT_TYPES)
        sample = None
        for name, geometry in rows:
            point = interior_point(parse_ring(geometry))
            if point and any(contains(ring, *point) for ring in extent):
                sample = (name, *point)
                break
    if sample is None:
        print(f"REVIEW {db.stem}: no testable settlement polygon")
        continue
    name, lat, lon = sample
    for other in packs:
        result = lookup(other, {"lat": lat, "lon": lon})
        expected = "polygon" if db == other else "outside_pack"
        if result.get("resolution_method") != expected:
            raise SystemExit(f"FAIL {db.stem} -> {other.stem}: {result}")
        if db == other and result.get("state_code") != db.stem:
            raise SystemExit(f"FAIL incorrect state code: {result}")
        if db == other:
            print(f"PASS {db.stem}: ({lat}, {lon}) "
                  f"{name} -> {result.get('name')} [polygon]")
    print("  Other six packs: outside_pack")
    tested += 1
print(f"Polygon samples passed: {tested}/7 provinces")
if tested == 0:
    raise SystemExit("REVIEW: no real settlement polygon was tested")
PY
```

If a test fails, retain the output and investigate before publication. If a province has no testable settlement polygon, review the source's settlement polygon availability and expected fallback behaviour. This is a sample check, not exhaustive coverage.

### Package and generate the manifest only after review

```sh
npm run data:np:package
npm run data:np:manifest
```

## 5. Manual release

After successful build, validation and review, the output is under `~/localtell-osm-work/countries/nepal/output/`.
The manifest and source provenance sidecar are under `~/localtell-osm-work/countries/nepal/release-test/`.
Review `manifest-NP.json`, all seven gzip assets and their SHA-256 checksums; verify that the provenance revision corresponds to the reviewed source and retain inspection and validation results. Follow the existing manual GitHub Release process using tag `country-np-v1`. Do not deploy until the release assets and Android compatibility are verified. No command auto-publishes.

## 6. Cleanup after successful publication

After independently verifying every published asset and saving provenance, reports, manifest and checksum, remove only the Nepal raw PBF if desired:

```sh
du -sh ~/localtell-osm-work/countries/nepal/source/*
rm -i -- ~/localtell-osm-work/countries/nepal/source/nepal-latest.osm.pbf
```

The latest extract may be different if re-downloaded later. Keep the snapshot or archive it elsewhere if exact reproducibility is required.
