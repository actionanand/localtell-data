# India-priority border coverage — review-only staging

## Decision and scope

The India territorial reference follows the Survey of India (SOI) representation,
including territory claimed by India but administered by Pakistan or China. This
is a **map representation policy**, not a statement about effective control.
The same policy applies to Jammu & Kashmir, Ladakh, Punjab, Rajasthan, Gujarat,
Himachal Pradesh, Uttarakhand, Sikkim and Arunachal Pradesh. Pakistan/China packs
must never resolve coordinates inside the India-priority exclusion mask.

The prior published locality packs are not an exhaustive territorial reference.
Simply using the union of their gates as the Pakistan exclusion mask would leave
large Indian-claimed areas available to a foreign pack.

## Exact sources

* Government of India's [political map](https://surveyofindia.gov.in/pages/political-map-of-india)
  and [SOI portal](https://onlinemaps.surveyofindia.gov.in/AboutPortal.aspx) establish the
  reference policy. The machine-readable input used here is the previously reviewed
  SOI-derived [state boundary mirror](https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/states).
  This does not independently authenticate a newly issued official dataset.
* Extracted `SOI_States.geojsonl` SHA-256:
  `4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`.
* Published `cell-data-v3/manifest.json` SHA-256:
  `935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173`.
* Published `catalog/localized-names/IN.json` SHA-256:
  `cddea759c764b772cb86b4f7f6ce509e2a1cdcb642b1265437b87722bd262ddc`.

All 36 source archives are verified against the manifest, including SQLite
integrity, schema version, pack identity and the actual stored level-4 geometry.
All 36 LGD state/UT codes are matched, plus the source's four domestic unassigned
pieces. Invalid source features are repaired by polygonal make-valid and the
repair list is recorded. No live pack ring needs that repair. Equal-area
measurements are diagnostics, not official area statistics.

## Two distinct layers

```mermaid
flowchart TD
    S[Checksum-pinned SOI-derived state geometries] --> T[Territorial reference: all 36 states and UTs]
    I[36 currently published India pack gates] --> E[Conservative foreign exclusion]
    T --> E
    T --> R[JK and LA corrected review gates]
    I --> L[Original locality lookup gates retained]
    R --> A[Future client: India region-only where locality data is absent]
    L --> A
    E --> P[Future Pakistan and China candidate clipping and zero-overlap verification]
    A -. Publication blocked .-> C[Existing Play Store app]
```

* `india-territorial-reference.geojson.gz`: all reference features with their
  state/UT identities; represents claims, not settlement data.
* `india-priority-exclusion.geojson.gz`: union of the reference and all published
  India gates. The union is intentionally conservative: source disagreement
  outside the reference stays excluded from future foreign packs until reviewed.
  This geometry is **not** itself a new official national boundary.
* JK and LA review candidates: use the exact reference for the level-4 territorial
  gate. Original gates are preserved verbatim in the auxiliary
  `locality_lookup_gate` table. Existing names, IDs, lower-level geometries and
  RTree rows remain unchanged; only the level-4 rings/index and version/metadata
  change. The source contains a small hole in each reference polygon; split into
  simple rings using the established schema-v3 technique, retaining the holes.
* Four Tamil/Sanskrit sidecars: identical localized rows and provenance; only
  exact base version/hash binding and sidecar revision change. Candidate entries
  intentionally omit production URLs.

## Verified results

| Pack | Reference area km² | Live gate km² | Reference missing from own gate km² | Existing representatives excluded by naïve replacement |
|---|---:|---:|---:|---:|
| JK | 54,648.68 | 42,196.01 | 12,483.80 | 0 |
| LA | 168,225.01 | 65,006.43 | 103,340.30 | 1 |
| PB | 50,371.37 | 50,334.32 | 73.41 | 1 |
| RJ | 342,200.49 | 342,217.25 | 67.79 | 0 |
| GJ | 183,734.94 | 186,376.71 | 944.24 | 12 |
| HP | 55,862.81 | 55,678.89 | 307.98 | 4 |
| UK | 53,413.28 | 53,422.24 | 141.48 | 2 |
| SK | 7,100.26 | 7,105.58 | 9.91 | 0 |
| AR | 82,100.18 | 83,119.63 | 1,473.99 | 13 |

The exact JK/LA candidates preserve all 6,110 place records and 46,856 localized fields. All seven representative coordinate checks are present in the territorial gates; five are outside the old locality gates. For example, the current nearest-place implementation would be able to return a settlement more than 200 km away at the Gilgit test coordinate; this is why a region-only result is required.

Zoji La (LA place ID 11) is outside the LA reference polygon but inside the published LA gate. The record is preserved and its cross-UT assignment must be reviewed before any release. It still belongs in the India-wide territorial reference; do not discard it or assign it outside India.

## Required future client contract — do not publish the candidates yet

Current LocalTell Android `OfflineLocalityResolver` first checks level 4; if inside
and no settlement polygon matches, it returns the nearest settlement from a
16-row shortlist, without a maximum distance. It does **not** read the new
auxiliary table. The review DBs are valid SQLite/schema-v3-shaped data, but are
**not backward-compatible in lookup behaviour** on the live client.

```mermaid
flowchart TD
    GPS[GNSS coordinate] --> Q{Inside territorial gate?}
    Q -->|No| O[Outside pack]
    Q -->|Yes| L{Inside retained locality lookup gate?}
    L -->|Yes| N[Unchanged existing locality resolver]
    L -->|No| R[Region only: locality information unavailable]
    R --> X[No invented nearest village or district]
```

Before publication, implement that contract and version-gate the new geometry
for compatible Android builds; keep existing Play Store clients on their old
base and matching sidecars. Add runtime and upgrade tests (including offline and
Tamil/Sanskrit display). Do not use the auxiliary table as a generic new schema
until its contract has been agreed. The candidate marker
`territorial_boundary_review_only=true` is not enforcement by the live app.

The remaining seven border states require targeted review, not wholesale
replacement: differences can include domestic state boundaries, islands,
coastal waters, source precision and genuine disputed areas. Existing valid
settlement names (e.g. Neelang, Kaurik, Arunachal localities and Gujarat ports)
must not be removed merely because one reference geometry disagrees.

The separate Nepal/Bhutan audit counts positive-area overlaps; it does not amend
those countries. Address them before activating any India reference gate that
would conflict with these published packs. 
The published Nepal (7 packs) and Bhutan (20 packs) releases passed archive and SQLite verification. Their union overlaps the wider reference as follows:

| Country | Reference overlap km² | Conservative exclusion overlap km² |
|---|---:|---:|
| NP | 36.470295 | 37.843704 |
| BT | 15.490454 | 15.490454 |

See [neighbor report](reviews/india-priority-neighbour-overlap-review.json). Pakistan must remain draft until the
new exclusion mask is applied, serialized, and independently verified against
both the claimed reference and the current India footprints.

## Reproduce in WSL2

Run from the reviewed feature branch in `localtell-data`. No writes occur to
catalogs, releases, source DBs or the app.

```bash
(
  set -euo pipefail
  cd /mnt/c/AR_Files/code/localtell-data
  ROOT="$HOME/localtell-osm-work/india-priority-border-review"
  mkdir -p "$ROOT/base" "$ROOT/names" "$ROOT/reference"
  test ! -e "$ROOT/candidate"
  export GH_PAGER=cat

  gh release download cell-data-v3 --repo actionanand/localtell-data \
    --dir "$ROOT/base" --pattern 'manifest.json' --pattern '*.db.gz' --skip-existing

  gh release download localized-names-in-v9 --repo actionanand/localtell-data \
    --dir "$ROOT/names" --pattern 'JK-*.db.gz' --pattern 'LA-*.db.gz' --skip-existing

  curl -fL --retry 3 https://raw.githubusercontent.com/actionanand/localtell-data/master/catalog/localized-names/IN.json \
    -o "$ROOT/base/IN.json"
  curl -fL --retry 3 https://github.com/ramSeraph/indian_admin_boundaries/releases/download/states/SOI_States.geojsonl.7z \
    -o "$ROOT/reference/SOI_States.geojsonl.7z"
  # Install p7zip-full separately if 7z is unavailable.
  7z x -y "-o$ROOT/reference" "$ROOT/reference/SOI_States.geojsonl.7z"

  python -m pip install 'shapely==2.2.0' 'pyproj==3.8.0'

  python scripts/countries/stage_india_priority_boundary.py \
    --base "$ROOT/base" \
    --reference "$ROOT/reference/SOI_States.geojsonl" \
    --catalog "$ROOT/base/IN.json" \
    --names "$ROOT/names" \
    --output "$ROOT/candidate"

  python scripts/countries/verify_india_priority_boundary.py \
    --base "$ROOT/base" \
    --reference "$ROOT/reference/SOI_States.geojsonl" \
    --catalog "$ROOT/base/IN.json" \
    --names "$ROOT/names" \
    --candidate "$ROOT/candidate"

  (cd "$ROOT/candidate" && sha256sum -c SHA256SUMS)
)
```

The script rejects a changed manifest, reference file, localized catalog, base
identity, or archive. The candidate output is not a publishable release bundle.
Generated gzip bytes may differ with SQLite/GEOS/zlib versions; review logical
content, all hashes of the specific generated bundle, and exact inputs before
publication. 

To reproduce the separate already-published neighbor audit after the primary
staging step (still read-only):

```bash
(
  set -euo pipefail
  cd /mnt/c/AR_Files/code/localtell-data
  ROOT="$HOME/localtell-osm-work/india-priority-border-review"
  mkdir -p "$ROOT/nepal" "$ROOT/bhutan"
  gh release download country-np-v1 --repo actionanand/localtell-data \
    --dir "$ROOT/nepal" --pattern 'manifest-NP.json' --pattern '*.db.gz' --skip-existing
  gh release download country-bt-v1 --repo actionanand/localtell-data \
    --dir "$ROOT/bhutan" --pattern 'manifest-BT.json' --pattern '*.db.gz' --skip-existing
  python scripts/countries/audit_india_priority_neighbours.py \
    --reference "$ROOT/reference/SOI_States.geojsonl" \
    --exclusion "$ROOT/candidate/india-priority-exclusion.geojson.gz" \
    --nepal "$ROOT/nepal" --bhutan "$ROOT/bhutan" \
    --output "$ROOT/neighbour-report.json"
)
```

The [machine-readable review report](reviews/india-priority-border-review.json)
records the exact locally generated hashes, coordinate witnesses and affected
representatives. The full Python suite passed 292 tests in Linux; independent
verification reopened both compressed candidate DBs and all four compressed
sidecars. No Android runtime test was performed and no release was activated.
