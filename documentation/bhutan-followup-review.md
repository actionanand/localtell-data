# Bhutan review v2 — NLCS administrative and geographic-name evidence

**Status: review only; publication blocked.** This is a follow-up to the [v1 geographic review](bhutan-geographic-review.md), whose 20 logical SQLite databases were also reproduced on the maintainer's WSL2 environment. The reviewed v1 databases and their report remain unchanged.

## New independent evidence

On 2026-12-31, compared the checksum-pinned OSM source with Bhutan's National Land Commission Secretariat (NLCS) [National Spatial Data Infrastructure](https://nsdi.systems.gov.bt/). The [standardized geographic-name dataset](https://nsdi.systems.gov.bt/portal/sharing/rest/content/items/93ef048cc0254f2ea9260950fe1b3ea8/info/metadata/metadata.xml?format=default&output=html) is a collaborative government village-name resource; the [unstandardized geographic-name dataset](https://nsdi.systems.gov.bt/portal/sharing/rest/content/items/06cf54d1c58a4c5cabc589509e4dfb6d/info/metadata/metadata.xml?format=default&output=html) records locally collected names. Both datasets caution that some coordinates may be imprecise. The [district feature service](https://nsdi.systems.gov.bt/server/rest/services/Hosted/Dzongkhag_Boundary/FeatureServer/0) and [block feature service](https://nsdi.systems.gov.bt/server/rest/services/Hosted/Gewog_Boundary/FeatureServer/0) provide administrative reference data.

The complete [pinned review evidence](reviews/bhutan-followup-evidence.json) records individual inspected feature IDs, source names, approximate distances, query-response SHA-256 values, reference links, and every decision. Reference data was used only to check identities and the source discrepancy. No official polygon dataset or bulk name table is redistributed; the review candidate includes individual factual names and one approximate government village coordinate. Confirm source terms and attribution before public distribution.

## Geographic discrepancy: Haa

The official district service returned 20 valid district polygons. Intersection with the v1 OSM national-minus-district gap shows:

| Measure | Approximate area |
|---|---:|
| OSM national/district gap | 189.499772 km² |
| Gap intersecting the official Haa polygon | 189.499772 km² |
| Gap outside the official district union | 0 km² |

That supports Haa administrative attribution **in Bhutan's official dataset**, not a definitive conclusion about the international border. The candidate retains exactly the v1 OSM pack shapes. It does not extend any district polygon, resolve sovereignty, or make a nearest-place guess in the gap. The two unverified source labels inside that area remain outside all district packs. None of the three NLCS name/point services returned features in the checked rectangles around either of those two labels. This absence is not proof that the localities do not exist.

```mermaid
flowchart LR
    A[OSM national footprint] --> G[Unassigned OSM gap]
    B[20 OSM district footprints] --> G
    G --> C[Compare with NLCS district dataset]
    C --> D[Entire gap lies in official Haa polygon]
    D --> E[Record administrative evidence]
    E --> F[Retain v1 lookup footprint pending boundary policy]
```

The maintainer must decide whether the app should extend Haa coverage in this area, given the unresolved border and lack of verified settlement names. The v2 candidate maintains the safer existing offline behavior; no new territorial coverage is being published.

## Locality decisions

| District | v1 provisional display | v2 review decision |
|---|---|---|
| Paro | Lungnyi Kyichu (ལུང་གཉིས་Kyichu) | Kichhu (སྐྱིད་ཆུ།) |
| Trongsa | Khril Si Sbis (ཁྲིལ་སི་སྦིས།) | Thrisbi (ཁྲིལ་སི་སྦིས།) |
| Lhuntse | Zhaxi Langmuzong (扎西朗木宗) | Withhold until same-identity local evidence is available |
| Lhuntse | Songka'er (松卡尔) | Withhold until same-identity local evidence is available |
| Trashiyangtse | Sengphu Village (excluded in v1) | Sengphu (སེང་ཕུ།), approximate point only |

- **Kichhu:** standardized feature 1610 matches the source Latin root, and a second village point (516) has the same English label. Both the OSM point and standardized reference point lie within official Lamgong Gewog, not Lungnyi. The two names reference the same general locality but the standardized point is about 528 m from the OSM point; other villages also occur nearby. Use this stronger source-backed label for review, without relocating the OSM point or changing its place type. The original mixed-script label remains in the evidence record. The standardized resource classifies Kichhu as a village whereas OSM marks the source point as town; verify the scope before release.
- **Thrisbi:** NLCS unstandardized record 4276 is about 19 m from the OSM polygon's representative point, is classified as a village, and carries closely related Dzongkha spelling. Retain the source OSM script and geometry; accept the locally recorded Latin spelling, not an official-standardization claim.
- **Lhuntse:** the source lacks local-name evidence for both provisional names. Spatial searches of three NLCS geographic-name services did not establish a same-identity match. Around Songka'er there are several distinct named villages, so substituting the closest name would invent a synonym. Withhold these two point rows in v2 while retaining their exact OSM source names/IDs and provisional pinyin in evidence. This is an identity-verification decision, not an exclusion by language or script.
- **Sengphu:** standardized village feature 3158 supplies a point in Toetsho Gewog, independently supported by Bhutan's [standardized distance document](https://dlgdm.gov.bt/storage/upload-documents/2021/9/20/Standardized-Dolam.pdf#page=106) and the name of nearby OSM path 912231839. The OSM village relation 14110880 v4 is mathematically valid, with one outer ring and 15 holes. However, its outer source way is tagged `natural=wood`, the polygon covers about 47.67 km², and the official village point lies inside an excluded inner ring, not within the woodland polygon. An exact schema-v3 cover of 34 simple rings is technically possible, but it would reproduce the wrong footprint for village lookup. Use the approximate standardized village point alone; do not publish the polygon as settlement coverage.

```mermaid
flowchart TD
    A[Sengphu OSM source: forest outer with 15 holes] --> B[Validate topology]
    B --> C[Exact 34-ring cover possible]
    A --> D[Check standardized village point]
    D --> E[Village point falls inside excluded hole]
    C --> F[Reject woodland footprint as locality polygon]
    E --> F
    F --> G[Point-only locality in BT-TY]
```

All names and geographic scope remain subject to final approval. Tamil and Sanskrit generation is still deferred until the canonical base is approved.

## Verification

- v1 confirmed by logical SHA-256 in all 20 databases, SQLite integrity and foreign keys, independently checked RTree bounds.
- v2 changes exactly four district DBs; 16 identical logical databases. Two names corrected, two unresolved point rows withheld, one point-only village restored: 1,193 settlements (v1: 1,194). No existing ID, place coordinates, stored geometries, RTree rows or district extent changed. The withheld point IDs are not reused.
- 660 coordinate/pack checks (33 cases × 20 packs): previous 32 cases plus the actual Sengphu reference point; the latter resolves as Sengphu via nearest-place fallback in BT-TY only.
- Nine Bhutan-specific tests passed (four v1 and five v2); no Android device test performed; existing production pack catalog unchanged.
- [v2 logical hash report](reviews/bhutan-followup-report.json).

## WSL2 reproduction

Run from the pulled feature branch, using the already verified v1 DBs. No fresh map download is needed.

```bash
(
  set -euo pipefail
  cd /mnt/c/AR_Files/code/localtell-data
  ROOT="$HOME/localtell-osm-work/countries/bhutan/inspection"
  test -z "$(git status --porcelain)"
  test ! -e "$ROOT/review-v2"
  python scripts/countries/stage_bhutan_followup.py \
    --candidate "$ROOT/review-v1" \
    --output "$ROOT/review-v2"

  python - "$ROOT/review-v2/review-report.json" <<'PY'
import json, sys
from pathlib import Path
expected = json.loads(Path("documentation/reviews/bhutan-followup-report.json").read_text(encoding="utf-8"))
actual = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
assert actual["status"] == "review-only; publication blocked"
assert actual["databases"] == expected["databases"], "Logical database contents differ; stop and review"
print("PASS: all 20 Bhutan v2 logical databases match")
PY
)
```

Do not merge/publish/activate until the maintainer has reviewed the conservative coverage policy, the remaining two unresolved localities, source-use terms for the single reference village coordinate and names, and final release/Android validation. The v2 candidate is deliberately not a production bundle.

## Approved Haa reference policy and production-format preparation

The maintainer selected **Haa District – Unassigned Border Area (Disputed)** as a Bhutan geographic-reference designation. All 20 approved v2 runtime footprints stay unchanged; neither a new pack nor a nearest-place guess in the area is allowed. The [production preparation and source-use/device gates](bhutan-release-preparation.md) supersede the earlier pending coverage-policy decision. Public release and catalog activation are still separate steps.
