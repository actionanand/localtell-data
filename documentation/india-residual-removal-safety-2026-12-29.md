# Residual Indian geometry: conservative removal policy (2026-12-29)

Baseline: published `cell-data-v3` manifest
`95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.
The read-only screening identified 75 invalid rings in 15 packs, not 75
incorrect or expendable places. The exact residual review supplied by the
maintainer has SHA-256
`4270f07332c818af12c07c9823029dc4af1f00ea6e1ef347b63c8cb2084327eb`
and screening SHA-256
`7daa52106101b70bc0b10771134034081e86cecb389ba57661fb1add183b08c3`.

## Rules

- Invalid topology alone, a suspicious label, proximity, or absence from a
  current source is **not removal authority**. A current source match does
  not prove the complete historical source identity either.
- An open boundary segment may legitimately belong to a complete relation.
  Never discard that relation or its legitimate coverage simply because a
  standalone false polygon was created from one of its ways. Do not change
  OpenStreetMap itself.
- For genuine settlement/administrative owners, preserve the place and
  reconstruct verified geometry where possible. Do not manufacture a boundary
  with `make_valid()`, close an open chain, discard holes, or drop other rings.
- For noncanonical level-4 gates, quantify actual loss under the schema-v3
  client's even/odd ray-casting convention. Compare to the pinned Survey of
  India state reference, neighboring pack gates and canonical boundaries.
  Preserve legitimate state coverage; a grid is diagnostic, not proof of
  continuous geographic correctness.
- For non-state administrative assignments, check the full existing membership
  and containment impact and preserve legitimate lower-level coverage.
- Identical database representations can be investigated for deduplication;
  preserve distinct coincident names or shapes. Never delete merely because
  two coordinates coincide.
- Stage on copies only, compare logical tables, validate RTree, run regression
  lookups, record exact changes and evidence hashes, and review the candidate
  before publishing. Leave conflicting or insufficiently evidenced cases open.

## Prior correction audit (script/QA review, not a new replay of historical releases)

The earlier open-way batch used an explicit set of 45 single-ring level-5/6
administrative artifacts across ten packs. It rechecked source matches, retained
all settlement records and geometry, preserved level-4 state gates, checked
2,990 affected settlement rows and compared lookup outputs; 28 invalid rings
were removed. The published archives were downloaded and checksum-verified.
See `scripts/stage_india_admin_open_ways.py`.

Other correction classes used different safeguards: the AR Tawang open-way
stage checked six open source ways, plus exact duplicate and remaining
hierarchy containment; district-only fixes pinned sources and kept retained
coordinates and state boundaries; MH/RJ and TN/PY/KL/AP local boundary
corrections checked neighboring pack coverage, reviewed masks, representative
points, and control lookups. These were targeted changes, not a universal
guarantee of perfect geodata. Existing historical source disagreements and
resolver coverage gaps were documented rather than asserted as resolved.
See the main screening guide and the corresponding staging scripts.
No new historical database replay has been performed in this review.

## Current disposition

| Class | Invalid rings | Action |
|---|---:|---|
| Exact open-way match, level-4 noncanonical gate | 21 (TN 10, KL 11) | Compare actual gate loss, canonical and reference coverage before deciding |
| Exact open-way match, level-5/6 admin, no same-name relation returned | 5 (KL 1, MH 4) | Check assignments and coverage; no automatic deletion |
| Exact open-way match, lower-level admin with related source candidate | 1 (HR Gurgaon) | Retrieve and inspect full relation |
| Exact open-way match, genuine settlement | 2 (TN Sathakkudi, HR Vatika City) | Preserve place; inspect complete relation and verify identity |
| Other invalid rings without unique exact open-way match | 46 | Keep; obtain stronger full relation, official or historical source evidence |

TN has 11 invalid polygons; every stored ring uniquely matches an open OSM
way in the pinned source review. All have self-intersections, not necessarily
identical real-world roles. Sathakkudi's way 692646793 matches stored ring 293
but relation 9628858 (Census code 639900 in OSM tags) is a candidate for a
complete village boundary. HR Vatika City relation 3730390 and Gurgaon relation
3577685 are also candidates, not proof of appropriate geometry. Current OSM
tags are not independent official Census confirmation. Relevant raw OSM
responses and query timestamps reside in the maintainer's review directory.

Sources:
- OSM Overpass API: https://overpass-api.de/api/interpreter (exact source way
  matching as in the residual review, now full relation/member retrieval).
- https://www.openstreetmap.org/relation/9628858
- https://www.openstreetmap.org/relation/3730390
- https://www.openstreetmap.org/relation/3577685
- Pinned previously used Survey of India-derived state reference
  `soi-states.geojsonl`, SHA-256
  `4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`.
  This is the same input reviewed in earlier SOI comparisons, not new
  surveyed boundary verification.

The 47 identical stored groups and 8 distinct coincident groups are not
changed during this stage. UP current source request failed (429/timeout);
it is not a negative source finding. Other unconfirmed polygons, state
owners and multi-ring owners remain unchanged.

## Run (read only)

```bash
export WORK="$HOME/india-pack-screening.bmWFK9"
RUN="$WORK/residual-review.mRYiYp"
SOI="$HOME/sikkim-name-review.IS2c4c/soi-states.geojsonl"

python3 scripts/test_india_residual_removal_safety.py &&
python3 scripts/review_india_residual_removal_safety.py \
  --release-dir "$RUN/published" \
  --source-review-dir "$RUN/geometry-role-duplicate-review" \
  --soi-states "$SOI" \
  --output-dir "$RUN/removal-safety-review"
```

The script verifies all input hashes, checks exact source matching again
from retained raw OSM responses, reports state-gate difference areas and
representative/grid point diagnostics, checks other exact open-way candidates
for assignment/containment impact, and retrieves candidate relation
membership and way geometry. The diagnostic polygonized even/odd areas are
not proposed replacement boundaries. The three relation fetch errors, if any,
are retained in the output; do not treat them as permission to delete.
`authorizedRemovalCount` is always zero.
