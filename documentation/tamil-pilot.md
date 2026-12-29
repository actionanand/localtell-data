# Tamil localized names pilot (TN and PY)

Status: review-only, no release or catalog publication. This is a sparse,
source-backed Tamil display-name layer, not a complete Tamil translation of
all localities. It does not edit the geographic packs or change any location,
hierarchy, identity, geometry, or English/default name.

## Baseline and coverage

Pinned India base manifest SHA-256:
`e2e3d266f61b92b6d4e846d6b6a4ab93de9cbde1bd94d57537ef114fde9951ae`.
Tamil Nadu base v7 and Puducherry base v5 are used; each Tamil sidecar has
independent names revision 1 and SQLite schema 1. The base remains schema 3.
If the base manifest changes, stop and review/rebind source evidence, rather
than bypassing the checks or applying name rows to possibly different IDs.

| Field | TN | PY |
|---|---:|---:|
| All place rows | 22,653 | 111 |
| Non-administrative place names | 5,384 / 22,350 | 70 / 100 |
| All primary names (including administrative objects) | 5,674 / 22,653 | 81 / 111 |
| Populated subdistrict labels | 22,128 / 22,364 | 111 / 111 |
| District labels | 22,653 / 22,653 | 111 / 111 |
| State/UT labels | 22,653 / 22,653 | 111 / 111 |
| Localized field rows | 73,108 | 414 |

The primary-name coverage is **24.1% of TN non-administrative places** and
**70% of PY non-administrative places**. Missing fields fall back individually
to existing base fields (which may be bilingual or in another local script).
Report this limitation before making a pilot available. Do not label it as
complete Tamil coverage. No language dataset has been published by this work.

Five scoped TN taluk labels remain unmapped (236 nonempty subdistrict fields):
Dindigul/Dindigul, Thanjavur/Karambakudi taluk, Thiruvallur/Ambattur,
Thiruvallur/Madhavaram, Tiruchirappalli/Tiruchirappalli. No administrative
membership correction is implied. Mahe and Yanam are outside the successful
OSM capture bbox; an additional request timed out. No local spelling was
fabricated for those places.

## Source provenance

- OpenStreetMap contributors, ODbL, https://www.openstreetmap.org/copyright
  and https://wiki.openstreetmap.org/wiki/Key:name:ta. Explicit `name:ta` only.
  Current OSM contributor names are source-backed, not certified spellings.
- Node capture: bbox (7.9,76.0,13.7,80.6) in south,west,north,east order;
  place city/town/village/hamlet/suburb/neighbourhood/locality with name:ta;
  Overpass Kumi mirror, https://overpass.kumi.systems/api/interpreter,
  source timestamp 2026-12-29T15:05:03Z; raw capture SHA-256
  `afa7a60559f9d9bfe423774e8e6405ea96e2643cd13e7cbac2c942fe775dc688`.
- Way/relation capture: same bbox, settlement place or administrative
  boundary and name:ta, full geometry, source timestamp
  2026-12-29T15:06:06Z; raw capture SHA-256
  `1d152ce243672ad210546643e7be26a02bb83fd3d272711efe4cf60363773179`.
- Tamil Nadu government district roster:
  https://www.tn.gov.in/kyg_template_tn/district_collector.php
- TNPSC English and Tamil district/taluk rosters:
  https://www.tnpsc.gov.in/english/districts.html and
  https://www.tnpsc.gov.in/Tamil/districts.html
- Puducherry district administration Tamil revenue/taluk names:
  https://puducherry-dt.gov.in/ta/ and https://karaikal.gov.in/ta/
  (specific reference URLs are in the admin evidence file).
- Existing unambiguous Tamil components of bilingual base labels are retained.
- A pinned LGD village roster (18,681 TN and 129 PY rows) had no local-language
  names for these packs; it supplied no Tamil settlement translations.

The base does not contain stable OSM object IDs. The collector accepts exact
normalized name/name:en, type and seven-decimal coordinate matches for nodes,
and matching complete closed ring multisets (including the generator's
simplification) for eligible polygons. Ambiguous identities, open ways,
unsupported relation roles/holes, and non-Tamil or composite labels are
withheld. Administrative fields use explicit district-scoped name mappings,
including reviewed spelling aliases. Source identities and tags, pinned base
identities, ring digests and capture hashes are preserved in
`documentation/reviews/IN-ta-pilot-evidence.json.gz`; the compact review
evidence, not the complete raw Overpass responses, is checked in. Taluk
mappings and reference URLs are in
`documentation/reviews/IN-ta-pilot-admin-names.json`.
`verified_name` in the sidecar denotes this evidence-backed name, not
government certification. No automatic transliteration is included.

## Build a fresh candidate on WSL2

Run from the feature branch or the merged data repository root. The builder
never writes into the base directory or the live catalog.

```bash
set -euo pipefail
WORK=$(mktemp -d "$HOME/localtell-tamil-pilot.XXXXXX")
mkdir "$WORK/base"
gh release download cell-data-v3 --repo actionanand/localtell-data \
  --pattern manifest.json --pattern TN.db.gz --pattern PY.db.gz \
  --dir "$WORK/base"
python3 scripts/validate_runtime_catalog.py
python3 -m unittest discover -s tests -p 'test_*catalog.py' -v
python3 -m unittest discover -s tests -p 'test_tamil_pilot.py' -v
python3 scripts/stage_tamil_pilot.py --base-dir "$WORK/base" \
  --output-dir "$WORK/candidate"
python3 scripts/stage_tamil_pilot.py --base-dir "$WORK/base" \
  --verify-dir "$WORK/candidate"
cat "$WORK/candidate/review.json"
printf 'Candidate directory: %s\n' "$WORK/candidate"
```

The directory contains IN.json, review.json and two versioned .db.gz assets.
Use the manifest/checksums generated by the local run (SQLite builds can differ
across versions). The stager independently verifies the archive size/digest,
decompression, schema, base identity, IDs, field uniqueness, UTF-8 Tamil
names, source evidence and exact logical contents. It refuses a nonempty
existing localized manifest, as this is a first-publication workflow.

## Publication gate

Review coverage and test the updated client with the candidate first.
Confirm name fallback, English/default display, switching language, offline
lookups, and installation/update/removal without losing the base. The Android
client is not tested by these host checks. Do not force an app update; legacy
clients ignore the optional localized manifest.

Only once the pilot coverage and device test are accepted:

1. Merge the feature branch to master and push with the existing empty
   localized catalog unchanged. Re-download the current base manifest and
   compare it with the pinned base. Stop on any mismatch.
2. Create a **new** release `localized-names-in-v1` on the data repository with
   the two generated .db.gz files, never clobbering an existing release or
   uploading to cell-data-v3. Describe the partial coverage and attribution.
3. Download both new archives into a fresh verification directory, copy the
   candidate IN.json into that directory, and run the stager in
   `--verify-dir` mode against it. Only proceed if both assets pass.
4. Copy the verified candidate IN.json to `catalog/localized-names/IN.json`.
   Run `python3 scripts/validate_runtime_catalog.py --base-manifest IN="$WORK/base/manifest.json"`.
   Review the diff (only that localized manifest should change). Commit and
   push master. Confirm the published manifest matches the verified candidate.
   Do not change the original base release, archive versions or app min version.

For a subsequent revision, use new immutable asset filenames and a separately
reviewed publication workflow instead of reusing this pinned pilot.

## Next work

Collect paired, location/parent-scoped Tamil village and habitation names from
government rosters and reliable local-language sources, review ambiguous
matches and improve coverage before describing the maps as fully localized.
Expand to other Indian states or countries only with explicit language and
identity evidence. Sanskrit has no assets in this pilot.
