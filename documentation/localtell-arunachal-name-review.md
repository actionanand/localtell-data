# Arunachal Pradesh English-name review

Unlike other India packs, AR is being reviewed for English-only names (not native
text plus romanization). Retain all existing English names, and never substitute
a nearby settlement or transliterate a Chinese exonym as a guessed Indian name.
Use exact OSM feature identity and Indian government/locality references; older
Census references may use historical district boundaries.

The reviewed AR v3 archive has 2,562 place records. This cumulative fourth pass approves 38
native-only locality names and two verified mixed-script names, 240 district field repairs (157 Dibang Valley, 82
Upper Siang, 1 Upper Subansiri), and removal of one conflicting level-5 boundary
(ID 2356) and only its geometry/index entries. District assignment requires the
stored Indian state, district and matching circle polygons to contain the point.
Existing English locality names, state extent, other geometry, and pack metadata
must remain unchanged. This is not a change to the published state boundary.

## Generate an isolated preview (no publication)

From the repository root:

```sh
AUDIT="$HOME/localtell-osm-work/india-name-review/20261225-200827"
BASE="$AUDIT/arunachal-baseline-v3"
OUT="$AUDIT/arunachal-review-4"
mkdir -p "$BASE"
gh release download cell-data-v3 --repo actionanand/localtell-data \
  --pattern manifest.json --pattern AR.db.gz --dir "$BASE" --skip-existing
python3 scripts/apply_arunachal_review.py \
  --release-dir "$BASE" \
  --mapping config/name-corrections/IN-AR-v3-review.json \
  --output-dir "$OUT"
jq '{records,districtCounts,nameChanges,pendingRecords,pendingFields,releaseReady}' \
  "$OUT/review-report.json"
```

Choose a fresh output directory for each run. The source archive hash, source
row identity, spatial containment, all remaining rows/indexes and SQLite
integrity are checked. The review produces `AR-review.db`, a report and
`unresolved-names.json`; it deliberately produces no release manifest or gzip.
On this fourth pass expect 2,561 rows (one removed non-settlement boundary), 40
corrected names and 206 pending native-only name records. Both mixed-script
records are corrected by retaining their existing verified English suffix.
No release asset, catalog version, or client code changes are made.

## Continue review

Check exact coordinates and OSM object tags for each unresolved record. Seek
official corroboration from government village lists, Census, Survey of India
or other appropriately licensed sources. Record original row identity, coordinates,
OSM object, and evidence for each approved English name. Do not guess. The two mixed-script records have now been resolved. All remaining candidates
require identity review before changing the original name.
Use the original v3 archive as the immutable baseline for the next mapping.
Before any v4 release, resolve the remaining records, perform complete Unicode
audit and coordinate/border regression tests, and verify unchanged English names
and geographic data. Publish only after separate review and authorization.

Example preview lookup (actual coordinates from the review):

```sh
python3 scripts/test_locality_lookup.py "$OUT/AR-review.db" \
  --lat 28.1991962 --lon 94.7163471
```

Automated tests:

```sh
python3 -m unittest discover -s tests -p 'test_arunachal_review.py'
```

## Open PMGSY habitation reference (second pass)

Attribution: Ministry of Rural Development, 2022. PMGSY Rural Connectivity
Datasets, https://geosadak-pmgsy.nic.in/opendata/, Government Open Data License -
India (https://data.gov.in/government-open-data-license-india). Mirror:
https://github.com/datameet/pmgsy-geosadak. Verified archive Git blob
`a7639d86e0c647894d6ee1694817fce264c6635b`.

The reference archive contains 5,205 habitation points. In the 228-record first
preview, 82 unresolved coordinates had a reference point within 500 metres.
A nearby point is not evidence of identity by itself: some names are already
represented by a different English-named feature, and some sources disagree.
The second pass adds 12 corroborated native-only names and preserves the
existing English suffix of two mixed-script names (Pistana and Bidak).

Use the following read-only candidate report to continue verification. The
report includes nearby already-English settlement rows and any English record
with the same PMGSY name nearby, helping prevent duplicate or false renames:

```sh
curl --fail --location --retry 2 \
  https://raw.githubusercontent.com/datameet/pmgsy-geosadak/master/data/Habitation/ArunachalPradesh.zip \
  -o "$AUDIT/arunachal-pmgsy-habitation.zip"
python3 scripts/review_arunachal_pmgsy.py \
  --database "$OUT/AR-review.db" \
  --pmgsy-zip "$AUDIT/arunachal-pmgsy-habitation.zip" \
  --output "$OUT/pmgsy-candidate-review.json"
```

No new names are automatically applied by the candidate report. No source
geometry or population counts are imported into the LocalTell database.


## Third pass: corroborated names

The second preview had 214 unresolved names, with 73 PMGSY candidates within
500 metres and 126 within 2 km. Counts indicate candidate coverage, not verified
settlement identity. Five additional names were independently reviewed:

| Row | English name | Evidence |
| --- | --- | --- |
| 101 | Gapo | Exact OSM Latin alias, PMGSY 798 m, Shi Yomi village list and TRAI village table |
| 247 | Henkar | Exact OSM English tag; TRAI locality reference |
| 624 | Labukar | Exact OSM Lebukar, PMGSY Libukar 184 m, official Monigong village list and VVP census code 263367 |
| 1697 | Lish | Explicit FNVA crosswalk Licuo to Lish, PMGSY 22 m, Census Dirang village list |
| 1941 | Dukum | Exact OSM Dakum, PMGSY Dukum 36 m, Census code 265164 |

The mapping retains original row identities and references. Evidence with
different spellings requires manual review, not an automatic closest-point
replacement. The validator checks the pinned evidence source, distances,
explicit crosswalk or exact OSM alias, and rejects a nearby existing record
with the proposed name. No remaining unresolved record is deleted or guessed.


## Fourth pass: Survey of India candidate review

Reference: https://nwdp.nwic.gov.in/dataset/village-boundary/resource/e47e23ab-7f6a-432a-8218-aa7e778e170c
(Survey of India via National Water Data Portal, EPSG:7755; archive SHA-256
`1eaa54b0b4e2ec9813d569d1ef50de98dd89ed9a38d4f25a63b03b1dd32a02db`).
The user reviewed 5,803 features (5,799 valid polygons). All 205 containing
polygons were placeholders, with four points outside. The named-polygon
search found 82 records with a common nearby name in PMGSY, but only 32 had
the same nearest name in both datasets; eight of those already had nearby
English-name records. Even the remaining 24 are candidates, not exact
identity matches. No nearest village name is applied automatically.

Three additional names were reviewed with specific identity evidence:
Rachrath (exact OSM alias and IWAI/CWC reports); Lhatsa Gompa (exact OSM alias
and GeoNames same-circle reference 1.65 km away); Talung Dzong (GeoNames
78 m away, historical/ICAR map evidence and corresponding native name).
GeoNames is a corroborating gazetteer rather than an official Indian source.
The latter two use a manually reviewed gazetteer evidence method, not
nearest-point replacement. No geometry or other rows are modified.

## Fifth pass: historic OSM names

The user queried 206 pending locality records; 14 yielded Latin-script
historical candidates, 192 yielded none, and no request failed.
Ebalin (row 360) is accepted as a historic hamlet name: versions 1–5 of OSM
node 5187607459 show the same original name, and version 6 retains the English
alias. The 2006 Mathun Valley expedition map and Indian Lepidoptera catalogue
independently record the name. This is not a claim that Ebalin is the official
Census spelling (nearby Abali is Census code 265919). The validator requires
consistent history, same-object coordinates within 25 m, two external references
and no nearby existing English duplicate. Other candidates are withheld:
conflicting names, duplicate same-name objects, unverified aliases, distant
namesakes, or potentially Chinese romanization. Expected review: 41 corrected
names, 205 pending. No release assets are generated.
