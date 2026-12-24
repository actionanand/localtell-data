# LocalTell Nepal geographic data build guide

Status: configuration curated against the verified 2026-12-24 discovery snapshot; **production inspection, build, validation and release pending**.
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

Districts lack ISO3166-2 in this snapshot. The 77 reviewed relation IDs are explicitly mapped to internal codes `NP-OSM-R<relation-id>` through `boundaryIdentityOverrides`. These codes are not ISO subdivision codes. The seven pack IDs use their observed ISO codes. Preserve source names. Subdistrict remains disabled.

The 13 smoke tests cover all provinces, including representative points from ten reviewed districts (including remote and border districts), Kathmandu city and a Birgunj/Raxaul city pair on opposite sides of the India–Nepal border. City coordinates: [Kathmandu UNGEGN](https://ungegn.un.org/dashboard/cities/details?id=101), [Birgunj](https://mapcarta.com/Birgunj), [Raxaul](https://www.latlong.net/place/raxaul-bihar-india-16430.html). Exact border lines are deliberately not used as pass/fail points. The actual lookup must pass before release.

For a newer PBF, return the config to draft, remove the old source pin and re-run discovery before updating the reviewed identities, coordinate tests and source SHA-256. Never bypass the pinned checksum or a failed quality gate.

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
