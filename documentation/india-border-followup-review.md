# Seven-state India territorial reference follow-up (review only)

This follows the published `india-territorial-preview-v1` for Jammu and Kashmir
(JK) and Ladakh (LA). No live manifest, localized catalog, announcement or
coverage file is changed. The reference is the reviewed SOI-derived **India
territorial reference** used for LocalTell's India-priority policy, not a
determination of effective administration or complete settlement coverage.

## Exact input and output contract

- Base manifest SHA-256: `935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173`.
- India localized catalog SHA-256: `cddea759c764b772cb86b4f7f6ce509e2a1cdcb642b1265437b87722bd262ddc`.
- Published preview reference archive SHA-256: `34c88f9a8d142975fff0fc0a640e85ad4851c8a26e367098fc4fed1c8ecd8a30`.
- The underlying state snapshot SHA-256 is
  `4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`,
  shared with the in-app India priority index. The in-app index is simplified
  and has a conservative uncertainty margin; it is not an exact database ring.
- Seven bases use schema-v3, preserve all `place` records and all non-level-4
  geometry/RTree rows. Original state rings are stored verbatim in
  `locality_lookup_gate`. New level-4 geometry reproduces the pinned reference
  (including holes, serialized as hole-free pieces below Android's ring limit).
- Tamil and Sanskrit sidecars contain exact original localized text, source
  kinds, IDs and fields. Both sidecars advance version and bind to the exact
  candidate base version and archive SHA-256. No language retranslation or
  manual attestation is implied.

| Pack | Base preview version | Canonical rows | Fields per language | Previously inside, now outside |
|---|---:|---:|---:|---:|
| Punjab PB | 7 | 8,058 | 32,232 | 1 |
| Rajasthan RJ | 7 | 36,802 | 147,208 | 0 |
| Gujarat GJ | 8 | 4,060 | 16,207 | 12 |
| Himachal Pradesh HP | 7 | 14,585 | 58,340 | 4 |
| Uttarakhand UK | 5 | 14,508 | 58,032 | 2 |
| Sikkim SK | 5 | 134 | 536 | 0 |
| Arunachal Pradesh AR | 8 | 2,779 | 11,111 | 13 |
| **Total** | | **80,926** | **323,666** | **32** |

## Why production activation is blocked

The new reference and old coverage disagree, including Gujarati coastal
features, inter-state representation (Dadra, Garhi Nazir, Likabali) and
Himalayan border points. For example, Gujarat's source footprint removes
approximately 3,586 km² and adds 944 km² relative to the old pack; this is a
geometric comparison including coastal/water shapes, not a sovereignty or
land-area claim. Arunachal Pradesh removes approximately 2,493 km² and adds
1,474 km² relative to old pack geometry. Do not infer administration from the
difference. The 32 preserved records have no automatic renaming,
reassignment or fabricated geometry. The earlier LA Zoji La discrepancy is
separate. Verify against suitable, licensed, geographically scoped evidence
before approving coverage loss, any transfers, or production activation.

The app's conservative exclusion index uses the exact previously published
reference/old-pack union, suppressing contradictory foreign recommendations
when the primary reference cannot classify a coordinate. It does not assign
a state or new locality. Legacy Indian packs can still resolve inside their
own installed geometry at such disagreements; the new candidates remain
blocked. Six formerly China-suggesting points are included in regression
tests. The world asset outside the layers remains byte-identical. In expanded
areas inside a future compatible territorial pack but outside the original
locality gate, a region-only result prevents invented locality or district.
A nearest representative outside either stored ring is also withheld.

```mermaid
flowchart TD
  Ref[Reviewed India state reference] --> Base[Seven review-only base DBs]
  Old[Original India base DBs] --> Base
  Old --> Gate[Original locality lookup gate]
  Gate --> Base
  Base --> Hash[Exact base version and SHA-256]
  Hash --> TA[Tamil sidecar]
  Hash --> SA[Sanskrit sidecar]
  Ref --> Index[Bundled India recommendation index]
  Old --> Guard[Conservative exclusion guard]
  Index --> Match[Recommend only confident state]
  Guard --> Match
  Base --> Verify[Independent geometry and identity checks]
  TA --> Verify
  SA --> Verify
  Match --> Verify
  Verify --> Hold[Hold production: source conflicts and Android validation]
```

## Reproduction

Use the seven original compressed base assets plus the exact manifest, 14 old
Tamil/Sanskrit archives, the current 72-entry IN catalog, and the reference
archive from `india-territorial-preview-v1`. Use Shapely 2.2.0 and the
repository's normal Python environment. Output must be a new directory.

```sh
python scripts/countries/stage_india_border_followup.py \
  --base /path/to/base --catalog /path/to/IN.json \
  --names /path/to/old-sidecars \
  --reference /path/to/india-territorial-reference.geojson.gz \
  --output /path/to/new-candidate
python scripts/countries/verify_india_border_followup.py \
  --base /path/to/base --catalog /path/to/IN.json \
  --names /path/to/old-sidecars \
  --reference /path/to/india-territorial-reference.geojson.gz \
  --candidate /path/to/new-candidate
```

The independent verification checked 21 archives, 647,332 localized fields,
38 geometric witnesses and exact original locality gates. All 296 data
repository tests passed. The app asset-reader review checked 14 interior
coordinates and all 32 displaced representative coordinates, with no
foreign suggestions after the guard. All 41 app Python tests passed.
These are not Android runtime or real-device validation claims.

See the exact per-pack [candidate report](reviews/india-border-followup-report.json)
and [guidance audit](reviews/india-border-followup-guidance.json).

No application deployment or production map activation is authorized by
these tests. Resolve the source conflict register, verify source reuse terms,
complete app CI and device tests, then create a new compatible base and
paired language catalog with a version-aware activation mechanism for the
updated app. Do not make old clients download the territorial preview.
