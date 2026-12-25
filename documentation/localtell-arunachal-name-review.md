# Arunachal Pradesh English-name review

Unlike other India packs, AR is being reviewed for English-only names (not native
text plus romanization). Retain all existing English names, and never substitute
a nearby settlement or transliterate a Chinese exonym as a guessed Indian name.
Use exact OSM feature identity and Indian government/locality references; older
Census references may use historical district boundaries.

The reviewed AR v3 archive has 2,562 place records. This first pass approves 18
native-only locality names, 240 district field repairs (157 Dibang Valley, 82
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
OUT="$AUDIT/arunachal-review-1"
mkdir -p "$BASE"
gh release download cell-data-v3 --repo actionanand/localtell-data \
  --pattern manifest.json --pattern AR.db.gz --dir "$BASE"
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
On this first pass expect 2,561 rows (one removed non-settlement boundary), 18
corrected names and 228 pending name records (226 native-only and two mixed).
No release asset, catalog version, or client code changes are made.

## Continue review

Check exact coordinates and OSM object tags for each unresolved record. Seek
official corroboration from government village lists, Census, Survey of India
or other appropriately licensed sources. Record original row identity, coordinates,
OSM object, and evidence for each approved English name. Do not guess. The two
mixed-script records also require source review before removal of foreign text.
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
