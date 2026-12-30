# Bangladesh schema-v3 review-only candidate

> Follow-up: this historical review candidate is kept unchanged. The [production
> preparation](bangladesh-release-preparation.md) adds readable Romanization
> to the 289 Bengali fallback labels while retaining the original Bengali.
> Do not publish the earlier Romanization-free production bundle.

The eight Bangladesh lookup packs have been staged and independently checked. A subsequent [dedicated production-format release preparation](bangladesh-release-preparation.md) promotes only the verified dataset, not an unreviewed source rebuild.
**Do not publish these databases yet.** They are review artifacts marked
`review_only=true`. The Bangladesh production config is still draft with no
enabled pack IDs. No production archive, release manifest, country catalog,
announcement, app code, or existing India pack was modified.

## Boundary resolution: protect installed coverage

The [initial audit](bangladesh-boundary-review.md) found 11 positive-area
intersections with the actual India reference packs. These are lookup-geometry
differences, not a territorial finding. The candidate uses the exact
SHA-256-pinned India manifest and five published database archives, not a new
international boundary source.

A direct polygon difference at full precision did not survive schema-v3
seven-decimal serialization: the decoded candidate regained approximately
0.000361 km² of overlap. A small clearance of two precision grid units
(0.0000002 degrees, roughly two centimetres) was then applied around the
installed India geometry **only in the prospective Bangladesh lookup footprint**.
Each district was processed with the same precision and exclusion mask; each
division was derived from the exact union of its candidate districts. All
resulting polygons were encoded and decoded with the actual schema-v3 format
and rechecked at normal floating-point precision, without a hidden precision
model or permissive intersection threshold.

| Check | Result |
|---|---:|
| Original sum of pairwise India intersection estimates | 5.120409 km² |
| Candidate area removed from source division footprints | 5.175418 km² |
| Candidate area added by rounding new intersection vertices | 0.000598 km² |
| Positive-area intersection with installed India | **0** |
| Exact union of district footprints matches division | 8/8 |
| Candidate division polygons / logical divisions | 9 / 8 |
| Candidate district polygons / logical districts | 65 / 64 |
| Existing India archives modified | **0** |

These are approximate areas, not surveyed legal boundaries. The extra clearance
can leave a centimetre-scale unassigned lookup strip along a shared boundary,
and rounding can add tiny areas around intersection vertices; both effects are
reported rather than concealed. The code rejects a changed source, India
manifest, approved identity set, name-decision set, excessive total footprint
adjustment, district or settlement assignment change, geometry hole, gap,
positive-area overlap or invalid stored polygon.

```mermaid
flowchart LR
    S[Source 64 districts] --> M[One precision-grid exclusion mask]
    I[Published India geometry: read-only] --> M
    M --> D[64 candidate districts]
    D --> V[Union into 8 candidate divisions]
    V --> E[Encode and decode schema-v3 rings]
    E --> Q{Exact hierarchy and zero India overlap?}
    Q -->|Yes| C[Review-only SQLite packs]
    Q -->|No| F[Reject candidate]
    I -. unchanged .-> O[Existing India coverage]
```

All 5,889 accepted settlement points are retained in their original unique
division and district. All 112 previously outside points remain outside.
The following records retain their **original named representative points**
without crossing source polygons:

| OSM identity | Name | Reason |
|---|---|---|
| `way:790315348` | N'Mouja | Crosses Sylhet extent and Tripura geometry |
| `way:1470860122` | Hoglabunia | Crosses Barishal extent |
| `way:1556817344` | Jhalangi | Crosses Rangpur extent and West Bengal geometry |

No other settlement polygon was removed. No administrative representative
point changed. Rangpur's extent and one district have two encoded rings
belonging to a single logical place; no hole filling or schema change is needed.

## Source-backed names, no fabricated transliteration

The approved fallback is source-backed Latin when a complete reliable source
variant exists, otherwise the original Bengali. All 308 name decisions are
[recorded explicitly](reviews/bangladesh-name-decisions.json) against the exact
OSM object, native label, original source tag/value, coordinates, division and
district. The build rejects changed evidence. Neither generated Romanization
nor artificial prefixes are used.

| Name handling | Settlement rows |
|---|---:|
| Existing source Latin | 5,581 |
| Reviewed complete source Latin fragment or alternate | 18 |
| Original Bengali | 288 |
| Complete Bengali fragment preserving a missing Latin qualifier | 1 |
| Exact numeric source label | 1 |
| **Total** | **5,889** |

For example: গিলাতলা → Gilatala (source variant); মাইজবাগ remains মাইজবাগ;
লকনাহাড় খাড়িপাড়া remains complete rather than dropping the Loknahar
qualifier; ৩২ uses the source's exact ASCII label 32. The ambiguous Latin
variants for তুষভান্ডার are not chosen automatically. The names are tied to
source evidence, not represented as government-certified or fully manually
linguistically verified.

## Result

The review-only candidate comprises 5,961 place rows, 350 encoded geometry
rows and eight SQLite databases totaling 5,873,664 bytes in the reviewed
environment. Each database passed integrity, foreign-key, stored-name,
hierarchy, exact geometry encoding and RTree checks. The independent verifier
opens the generated DBs, checks the stored polygons and all 308 scoped
name decisions, and runs the existing repository's schema-v3 lookup mimic for
26 reference coordinates:

- eight division cities;
- eleven previously overlapping source/India interior witness coordinates,
  each rejected by Bangladesh and still resolved by its original India pack;
- seven retained name or point-only examples.

This is a Python reference lookup validation, not an Android device test.
The 15 Bangladesh-focused tests passed. The full suite retains the previously
known Sri Lanka localized-catalog fixture error.

See the [exact candidate output report](reviews/bangladesh-candidate-review-report.json)
and [reference coordinate suite](reviews/bangladesh-candidate-coordinate-tests.json).
Physical database checksums are those from this build environment; SQLite
versions may encode the same logical database differently in WSL2. The local
build writes its own checksums, and the separate verifier reads back geometry,
names and coordinates rather than assuming byte-identical cross-platform output.

## Reproduce using the existing WSL2 source

No new Bangladesh PBF or candidate ZIP is required. Use the existing
SHA-256-pinned PBF and checksum in `~/localtell-osm-work/countries/bangladesh/source/`.
Do not replace it with a latest extract; a changed input requires a new
geographic and name review.

```bash
(
  set -euo pipefail
  cd /mnt/c/AR_Files/code/localtell-data
  conda activate wsl2

  REF="$(mktemp -d "$HOME/localtell-bd-india-ref.XXXXXX")"
  gh release download cell-data-v3 \
    --repo actionanand/localtell-data --dir "$REF" \
    --pattern manifest.json \
    --pattern AS.db.gz --pattern ML.db.gz --pattern MZ.db.gz \
    --pattern TR.db.gz --pattern WB.db.gz

  printf '%s  %s\n' \
    935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173 \
    "$REF/manifest.json" | sha256sum -c -

  OUT="$HOME/localtell-osm-work/countries/bangladesh/inspection/candidate-v1"
  test ! -e "$OUT"

  python scripts/countries/stage_bangladesh_candidate.py \
    --india-manifest "$REF/manifest.json" \
    --india-assets "$REF" --output "$OUT"

  python scripts/countries/verify_bangladesh_candidate.py \
    --candidate "$OUT" \
    --india-manifest "$REF/manifest.json" --india-assets "$REF"
)
```

The source collection can take several minutes. The scripts refuse stale inputs
and refuse to overwrite an existing candidate. The inspection directory is
separate from the normal country output and release directories. Do not rename
or copy these review-only databases into production output for publication.

## Remaining publication gates

1. Verify this candidate on the maintainer's WSL2 machine and confirm the
   conservative lookup-clearance policy.
2. Wire the approved identity-scoped Bengali fallback and checksum-pinned
   boundary protection into an explicit Bangladesh-only production pipeline and
   production validations. Do not relax the existing strict name validation
   for other countries.
3. Confirm real Android lookups, including border locations and Bengali font
   rendering, against the final production candidate.
4. Review manifest and archives before separate release and runtime catalog
   activation. Tamil/Sanskrit sidecars follow the finalized base identifiers.

Bhutan and Pakistan remain separate pending reviews; this change does not
enable either country.
