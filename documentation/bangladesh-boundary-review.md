# Bangladesh geographic pack review

**Status: reviewed discovery; production still blocked.** The subsequent [review-only schema-v3 candidate](bangladesh-candidate-review.md) verifies a conservative lookup-footprint adjustment and the approved source-name fallback without activating Bangladesh. No new pack, release, runtime
catalog entry or announcement is activated. India, Sri Lanka, Nepal and Maldives
remain unchanged. This document reports the exact source snapshot and the actual
published India geometry, not a claim about legal or international boundaries.

## Pinned inputs

- Geofabrik Bangladesh extract:
  `da4296c71a81c0c950bc2cb2081dafc64b007bc37c826a2cef8c8cecb3510a74`
  (356,475,835 bytes).
- India manifest SHA-256:
  `935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173`.
- Actual schema-v3 border-state database archives from `cell-data-v3`:
  Assam v6, Meghalaya v5, Mizoram v3, Tripura v5, West Bengal v6.
  Each archive was verified against that manifest and each database passed
  SQLite integrity checks. The reference hashes are in the audit report.
- [Exact division and district OSM identities](reviews/bangladesh-boundary-identities.json).

The collector processed 7,690 source features (5,719 nodes, 654 ways, 1,317
relations); 166 relations lacked eligible rings. The reviewed 72 administrative
relations all have valid polygons. Other extract objects are not implicitly
admitted simply because they are in the extract.

## Verified internal hierarchy

| Division | Districts | In-division settlement candidates | Unresolved Latin names |
|---|---:|---:|---:|
| Barishal (BD-A) | 6 | 194 | 21 |
| Chattogram (BD-B) | 11 | 2,247 | 47 |
| Dhaka (BD-C) | 13 | 1,105 | 20 |
| Khulna (BD-D) | 10 | 471 | 70 |
| Rajshahi (BD-E) | 8 | 557 | 118 |
| Rangpur (BD-F) | 8 | 644 | 14 |
| Sylhet (BD-G) | 4 | 234 | 1 |
| Mymensingh (BD-H) | 4 | 437 | 17 |
| **Total** | **64** | **5,889** | **308** |

All eight division polygons and 64 district polygons are valid. No positive-area
division overlap, district overlap, district outside its reviewed parent, or
uncovered division area was detected. All 5,889 eligible in-division settlement
representative points belong to exactly one district within exactly one division.
112 other candidate points are outside every Bangladesh division, of which 96
fall inside published Indian geometry; the remaining 16 are outside both sets
of tested extents. All 112 are excluded from prospective Bangladesh membership,
not deleted from the source. 

## Why a complete build is still blocked

Comparing every division polygon against the five existing India border-state
polygons found the following positive-area intersections:

| Bangladesh division | India pack | Approximate km² |
|---|---|---:|
| Chattogram | Mizoram | 0.538243 |
| Chattogram | Tripura | 1.055050 |
| Khulna | West Bengal | 0.503303 |
| Rajshahi | West Bengal | 0.407350 |
| Rangpur | Assam | 0.056241 |
| Rangpur | Meghalaya | 0.000251 |
| Rangpur | West Bengal | 1.725728 |
| Sylhet | Assam | 0.187244 |
| Sylhet | Meghalaya | 0.185126 |
| Sylhet | Tripura | 0.385669 |
| Mymensingh | Meghalaya | 0.076206 |
| **Sum of pairwise estimates** | | **5.120409** |

These small intersections are diagnostic evidence of different installed and
source extents, not a territorial assessment. Areas are approximate (square
degrees scaled by cosine of centroid latitude). No accepted Bangladesh
representative point was inside any of the five India extents, **but two
settlement polygons did intersect the published India geometry**:

- `way:790315348`, N'Mouja, Sylhet: 0.077901 km² with Tripura.
- `way:1556817344`, Jhalangi, Rangpur: 0.001101 km² with West Bengal.

N'Mouja and Hoglabunia (`way:1470860122`, Barishal) also have polygon area
outside their assigned Bangladesh divisions. All available in-division
settlement rings inspected were valid. The report contains exact point
coordinates, names and source identities.

The recommended candidate policy is to preserve the installed India geometry
unchanged and investigate the border differences using source-consistent
evidence. A diagnostic, **non-published** geometry-difference experiment found
that removing the India intersection from six affected divisions results in
valid polygons, with Rangpur split into two components and no holes at that
stage. This does not prove district and settlement coverage, schema-v3
serialization behavior or client lookup precedence. Do not automatically
apply the difference or globally change the resolver. Verify the exact final
encoded rings and representative points on both sides of the border before
publication, and obtain maintainer scope approval.

```mermaid
flowchart TD
    A[Pinned Bangladesh source] --> B[8 divisions and 64 districts]
    B --> C[Internal coverage: passed]
    C --> D[Compare published India border packs]
    D --> E[11 polygon intersections; 2 settlement polygons]
    E --> F[Review boundary differences and preserve India]
    C --> N[308 unresolved Latin source names]
    N --> R[Source-backed name review]
    F --> G{Schema-v3 and naming gates passed?}
    R --> G
    G -->|Not yet| H[Keep Bangladesh draft]
    G -->|Yes| I[Build unpublished candidate]
    I --> J[Independent validation and maintainer approval]
    J --> K[Separate release and catalog activation]
```

## Names

5,581 selected settlement names are Latin-script source labels. These are not
asserted to be official or manually linguistically verified. 308 names remain
unresolved under the strict naming policy, with the original label, source tags,
OSM identity, location and district recorded in
[the district-scoped name report](reviews/bangladesh-unresolved-names-districts.json).

[Source Latin evidence candidates](reviews/bangladesh-latin-evidence-candidates.json)
records 18 possible Latin fragments or alternate labels, two ambiguous/incomplete
cases and one numeric neighbourhood case. For example, the source offers
`Gilatala` beside গিলাতলা. The label লকনাহাড় খাড়িপাড়া has only the
partial Latin fragment `KHARIPARA`; do not discard its qualifier. Avoid
inventing "Ward 32" from the neighbourhood label ৩২ (source ASCII variant 32).
No production overrides were created. Retain the native source spelling during
review and use only verified source-backed Latin names or explicitly approved
native-preserving transliteration fallbacks. Tamil/Sanskrit sidecars should be
created after the canonical base is frozen.

## Reproduce in WSL2

Use the existing pinned Bangladesh PBF and checksum in
`~/localtell-osm-work/countries/bangladesh/source/`. Avoid downloading a newer
source without repeating the identity audit.

```bash
cd /mnt/c/AR_Files/code/localtell-data
conda activate wsl2
python -m pip install 'shapely>=2.1,<3'

REF="$(mktemp -d "$HOME/localtell-bd-india-ref.XXXXXX")"
gh release download cell-data-v3 \
  --repo actionanand/localtell-data \
  --dir "$REF" \
  --pattern manifest.json \
  --pattern AS.db.gz --pattern ML.db.gz --pattern MZ.db.gz \
  --pattern TR.db.gz --pattern WB.db.gz

printf '%s  %s\n' \
  935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173 \
  "$REF/manifest.json" | sha256sum -c -

python scripts/countries/audit_bangladesh_boundaries.py \
  --india-manifest "$REF/manifest.json" \
  --india-assets "$REF" \
  --output "$HOME/localtell-osm-work/countries/bangladesh/inspection/boundary-audit.json"
```

Stop if the manifest differs: re-audit against current published data. The
script verifies the local PBF checksum and SHA-256, each India archive hash
and DB integrity; it does not write databases or change publication inputs.
The checked-in [boundary audit](reviews/bangladesh-boundary-audit.json) and
district-scoped name report contain the same audited rows in two files.

The Bangladesh config remains draft with no enabled pack IDs. The six targeted
audit regressions pass. Existing production builder, schema, naming policies,
catalog and app are unchanged.

## Following countries

- **Bhutan:** repair the missing Chukha boundary member in a complete pinned
  source before claiming 20/20 districts, then review 4 unresolved names and
  the India boundary comparison.
- **Pakistan:** resolve Sindh inner-ring geometry and review source-coded
  territorial scope against the published India packs before enabling any pack.
  Neither source ISO codes nor source extract limits define publication scope.
