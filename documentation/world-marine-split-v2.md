# Worldwide marine map — separate geography and language files

Status: **review-only; no release or live catalog activation**.

The physical-water proof remains the previous conservative 0.05° grid.
The bundled detector contains type only; the optional world map adds stable
Natural Earth IDs and English names, not new water cells. Both use the
same previous mask (16,172,489 positive cells). The English base is shared
and Tamil/Sanskrit are independent, exact-base SHA-256-bound JSON sidecars.
No country, land schema-v3 database, country catalog, territorial boundary
or announcement is changed.

| Asset | Format | Version | Bytes | Named areas |
|---|---|---:|---:|---:|
| marine-water.ltwz | LTW1 generic detector | 1 | 271492 | 0 |
| world-marine-v2.ltwz | LTW2 English geo | 2 | 315622 | 253 |
| world-marine-ta-v1.json | localized names | 1 | 7057 | 103 |
| world-marine-sa-v1.json | localized names | 1 | 2819 | 37 |

Tamil labels are source-scoped Wikidata candidates or the prior curated draft;
Sanskrit labels are prior linguistic drafts, not all independently attested.
Missing or invalid-script name candidates are withheld. The source inventory,
original names and exact per-language evidence/status are preserved in the
review report. Do not describe the language data as completely verified.
13 of 266 eligible source areas are not represented by this conservative
coverage. Narrow channels may return unknown, not a guessed water name.
A later fine coastal dataset requires a separate review.

```mermaid
flowchart LR
  A[Pinned previous positive water mask] --> B[Generic bundled detector]
  A --> C[English geography and stable IDs]
  D[Natural Earth / scoped name evidence] --> C
  D --> E[Tamil labels]
  D --> F[Sanskrit labels]
  C -->|exact base SHA-256| E
  C -->|exact base SHA-256| F
```

The source lock and previous mask provenance are documented in
[world-marine-pack.md](world-marine-pack.md). The builder verifies the
previous serialized asset and cells, the exact source shapefile components,
name evidence and witness inputs before encoding. The independent verification
decodes all geometries, reconstructs grid coverage, requires identical admitted
cells and validates each sidecar ID/checksum, evidence and coordinate witness.

```bash
python scripts/marine/split_marine_pack.py \
  --prior "$REVIEW_V1/candidate" \
  --marine-names "$INPUT/ne_10m_geography_marine_polys/ne_10m_geography_marine_polys.shp" \
  --labels config/marine/preview-labels.json \
  --wikidata config/marine/wikidata-marine-labels.json \
  --witnesses config/marine/witnesses.json \
  --output "$OUT"

python scripts/marine/verify_split_marine.py --candidate "$OUT" --prior "$REVIEW_V1/candidate"
python -m unittest discover -s tests -p '*marine_pack.py' -v
```

- [Review manifest](reviews/world-marine-split-v2-manifest.json)
- [Build report](reviews/world-marine-split-v2-report.json)
- [Name evidence](reviews/world-marine-split-v2-names-evidence.json)
- [Coordinate results](reviews/world-marine-split-v2-witnesses.json)

Attribution: © OpenStreetMap contributors (ODbL 1.0; [copyright and license](https://www.openstreetmap.org/copyright)),
Natural Earth (public domain), Wikidata (CC0). Source lock is
`config/marine/source-lock.json`. Retain the source and derived-database
license notices on redistribution.

The draft schema-2 manifest uses prospective asset URLs and **reviewOnly: true**.
It is not a live catalog. Publish the exact reviewed assets only after Android
and name review, then activate a separate `catalog/marine/world.json` using
an explicitly approved production manifest. Old apps and country catalogs
stay unchanged. Do not change the live home announcement for this candidate.
