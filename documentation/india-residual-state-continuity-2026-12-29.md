# Residual state-gate continuity and full-source geometry review (2026-12-29)

## Pinned evidence and validated predecessor

The published baseline remains release `cell-data-v3` manifest SHA-256
`95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.
The ten-pack duplicate/Gurugram candidate has passed WSL checks; it is
unpublished. Its manifest SHA-256 is
`6dcf9cb186375b6da4fabef260f8f790c5f6d5e926297ea73db6246b483978bd`,
and its publication-review.json SHA-256 is
`8ae762d95f67fdcd5d97cf3307d8c1d3aa8666b8699d4834e1cbb810d9fc5173`.
Nine invalid rings eliminated, 66 remain. Forty-seven redundant rows
were removed only after matching all place fields, geometry and RTree;
all eight distinct coincident groups retained. Six false administrative
objects removed. No unique settlement identity was lost.

Full precision read-only report
`india-residual-state-full-precision-review.json` SHA-256
`9895e7e15db6104e4b1ecab1d4aa4a6533dd5080146189930da3a77a49b81f6c`.
Related exact raw OSM source evidence, Survey of India state reference,
and previous review hashes are pinned in
`stage_india_residual_state_replacements.py` and the preceding
removal/duplicate documentation. OSM source endpoint:
https://overpass-api.de/api/interpreter.

## State-level correction rationale

The 21 noncanonical state owners represent exact open boundary/descriptor
ways erroneously forced closed in the historical generator. Their old
even/odd lookup interiors must not simply be deleted. Keep the canonical
state owner and *all* its original rings and RTree entries; append only
the valid connected components of the coverage-preserving patch. Delete
only the confirmed false single-ring owners. No settlement rows,
lower-level boundaries, unrelated state rings or pack schema changed.
The already-staged pack version is retained (KL 7, TN 7).

| Measure | Kerala | Tamil Nadu |
| --- | ---: | ---: |
| False source owners/rings | 11 | 10 |
| Valid patch pieces | 27 | 46 |
| Existing lookup area lost without patch (km²) | 1.725451573 | 2.163402579 |
| Home SOI supported (km²) | 0.241536745 | 0.062140384 |
| Corroborated neighbor-only area (km²) | 1.483915369 | 2.101261818 |
| Uncertain area retained (km²) | 0 (rounded) | 0.000000255 |
| Measured home loss after patch (km², rounded to 9 decimal places) | 0 | 0 |
| Measured added area (same rounding) | 0 | 0 |
| Grid checks / changed gates | 4851 / 108 | 4410 / 65 |
| Own settlement representative gate losses | 0 | 0 |
| Neighbor representatives no longer falsely accepted | 0 | 1 |
| Conflicting sampled gate transitions | 0 | 0 |

TN's one changed neighbor representative is Kerala village Urambu
(KL ID 6939); it remains inside the Kerala canonical boundary and SOI
Kerala reference. Every changed sample is outside the home SOI and
inside the canonical neighbor boundary and corresponding SOI reference.
The patch retains uncertain previous coverage, rather than assuming
which jurisdiction is correct. No new surveyed boundary is asserted.
Binary64 coordinate text removes seven-decimal serialization loss; zeros
are rounded measurements, not a proof of exact arithmetic. The stage
reproduces the complete pinned preview, rechecks original and prior
state rows/geometry/RTree fingerprints, then measures actual SQLite
gate transitions at the same settlement/grid coordinates. It closes
RTree cursors, compares all logical data, validates schema, checks
topological validity and gzip round-trip. Android parser/runtime has
not been separately verified; a client smoke test should precede release.

## Remaining invalid rings

After state-stage validation, expected remainder 45, not a zero-error
claim. The read-only script `review_india_residual_full_relations.py`
checks unchanged target archives against the exact original owner
and geometry evidence. It deliberately uses the pinned duplicate
candidate because those target packs are unaffected by the new state
patches. Per-pack inventory: BR2, CG1, GA3, GJ7, LA6, LD2, MH1, MP9,
PB3, PY3, RJ5, TS3. It requests only previously identified exact-name
OSM relation IDs, with complete way-member geometry and pinned cached
closed-way matches, to compare unsimplified source validity, stored
component overlap, source role, shape/containment and home SOI.
Nested/ambiguous/incomplete relations and holes are explicitly reported;
no forced closure or blind make-valid. Exact same-name relations alone
are not proof of identity, e.g. city versus district. Missing current
sources (notably Ladakh candidates) require additional authoritative
or historical evidence, not deletion. Source/network errors are
reported separately, not suppressed. The report uses diagnostic
Shapely containment, not actual Android resolver results. No automatic
geometry updates from this review.

Expected combined candidate has 30 invalid rings eliminated and 45
remaining relative to the original residual scan, with 10 changed
manifest entries and 26 untouched. The completed WSL run and fresh
release-wide display/geometry screening must confirm the prediction.
No release upload authorized.
