# LocalTell Nepal geographic data build guide

Status: implementation scaffold; **not released or geographically validated**.
India stays the primary country. The India and Sri Lanka source/release paths are unchanged.

## Requirements

Use the same Python environment as the existing data pipeline (Python 3.10+, SQLite with RTree, pyosmium via `python -m pip install osmium`, and npm).
Run commands from the data repository root. Real OSM data is never committed.

## 1. Download and discover (draft)

```sh
npm run data:np:test
npm run data:np:download
npm run data:np:discover
```

The download uses Geofabrik's Nepal latest PBF and MD5 checksum. A local verified file is reused.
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

## 2. Finalize the configuration manually

Edit `config/countries/nepal.json` only after reviewing the actual report:

- Verify the candidate levels 4 (province) and 6 (district), expected seven provinces and 77 districts.
- Resolve all names, IDs, district assignments, obsolete/foreign boundaries and border issues from actual data. Keep subdistricts disabled initially.
- Supply the observed `sourceSha256`, enabled `packs`, ordered `requiredPackIds`, province/district identifiers, versions and display order; use globally unique country-prefixed IDs. Use actual source names consistent with the configured naming policy.
- If a subdivision does not have ISO3166-2, a reviewed OSM object may be explicitly mapped with `boundaryIdentityOverrides` from `relation:<id>` or `way:<id>` to a stable country-prefixed **internal** identifier. Do not assert that an internal identifier is an ISO code.
- Supply reviewed `coordinateTests`: each entry has `lat`, `lon`, `expectedPackId` (null means outside all Nepal packs), optional `label`, `expectedDistrict`, and `maxDistanceMetres`. Cover every province, major towns, rural/remote places and both sides of the India–Nepal border.
- Only then set `status` to `finalized`. Build/inspect/validate/smoke/package/manifest/all commands reject draft configs, and the build/inspection require the pinned source checksum.

Do not force a new download after finalization. A newer extract requires new discovery and review of the source hash and hierarchy.

## 3. Build and validate

```sh
npm run data:np:inspect
npm run data:np:build -- --progress
npm run data:np:validate
npm run data:np:smoke
npm run data:np:package
npm run data:np:manifest
```

Nepal progress is enabled by default. The pack builder uses the same settlement polygon simplification tolerance as Sri Lanka (0.00015 degrees), but keeps Nepal province and district boundary rings unsimplified to protect cross-border and district accuracy. Verify database sizes and location results before publishing; this does not prove full topology correctness.

Use `npm run data:np:build -- --force --progress` only when intentionally replacing existing Nepal output.
Review all quality gates and smoke-test results before manually publishing. Run existing India and Sri Lanka regression tests independently.
The strict checks reject incomplete outer rings and required boundaries with inner holes; schema-v3 does not encode holes. If any required boundary fails, stop: do not bypass the gate or invent geometry. The current lookup checks extent and hierarchy, not exhaustive polygon topology or boundary law; inspect border accuracy independently.

## 4. Manual release

After successful build, validation and review, the output is under `~/localtell-osm-work/countries/nepal/output/`.
The manifest and source provenance sidecar are under `~/localtell-osm-work/countries/nepal/release-test/`.
Review `manifest-NP.json`, all seven gzip assets and their SHA-256 checksums; verify that the provenance revision corresponds to the reviewed source and retain inspection and validation results. Follow the existing manual GitHub Release process using tag `country-np-v1`. Do not deploy until the release assets and Android compatibility are verified. No command auto-publishes.

## 5. Cleanup after successful publication

After independently verifying every published asset and saving provenance, reports, manifest and checksum, remove only the Nepal raw PBF if desired:

```sh
du -sh ~/localtell-osm-work/countries/nepal/source/*
rm -i -- ~/localtell-osm-work/countries/nepal/source/nepal-latest.osm.pbf
```

The latest extract may be different if re-downloaded later. Keep the snapshot or archive it elsewhere if exact reproducibility is required.
