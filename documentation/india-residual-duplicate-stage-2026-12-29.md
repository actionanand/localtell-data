# India residual geometry: exact duplicate and Gurugram staging (2026-12-29)

## Scope and provenance

Read-only baseline: release `cell-data-v3`, manifest SHA-256
`95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.
The prior **unpublished** four-pack candidate manifest is
`27d27374b60868252d5555eb8c18c2af87f0f701b6cd4d69b18df795c9a59884`.
It corrects five proven false lower-level administrative objects in KL/MH and
two genuine settlement geometries (HR Vatika City, TN Sathakkudi) using full
OSM relations, preserving all settlement place rows. Seven invalid rings
were eliminated; 68 of the 75 baseline invalid rings remain in that candidate.

Evidence files (SHA-256; exact copies from the WSL review run):

| File | SHA-256 |
| --- | --- |
| india-residual-geometry-review.json | 4270f07332c818af12c07c9823029dc4af1f00ea6e1ef347b63c8cb2084327eb |
| india-residual-removal-safety.json | a66f1f730e96b6de017f4fd29ec9e295fe269e638200393440b4a1be5a639bd0 |
| india-residual-relation-gate-details.json | 59ee095c87beb464f3af196080f5a1681ea1ad74831429af68278b2c61f47191 |
| india-residual-state-replacement-review.json | 1ef3863f4b5a3054e4667e72c7d7b070d560fde669769b77b01c5cb234784e84 |
| residual-relations-publication-review.json (named publication-review.json in prior candidate) | 6b935115a21dd8cae5a85bdee2f9bee0f7c0b7ac133ff414e3c24517c6a1d201 |

OSM source: https://overpass-api.de/api/interpreter; exact way
https://www.openstreetmap.org/way/754492375 and complete relation
https://www.openstreetmap.org/relation/3577685.
These links identify the source objects, not a claim that their live
contents remain unchanged. The stage revalidates the pinned raw OSM
response, relation evidence and original archive. SOI reference previously
pinned at SHA-256
`4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`.

## Proposed duplicate treatment

Only the 47 *stored-identical* pairs are eligible, not the 8 other groups.
AP 2, BR 1, GA 1, HP 1, KA 1, KL 36, MN 4, TN 1. Every retained pair
must match every place field except ID, coordinates, all owned raw geometry
text and the multiset of RTree bounds. Keep lower ID (existing Python
resolver uses lower place ID on ties). Distinct coincident settlements
remain. No unique settlement identity is removed; 47 redundant settlement
rows are removed, retaining one equivalent representation per pair.
For Bodhgaya BR, IDs 1589/1690 share identical geometry, so redundant
geometry 115 is removed while geometry 13 stays. The remaining invalid
Bodhgaya boundary still requires independent source review.

## Gurugram

Haryana owner 2472 (Gurgaon), geometry 124 is a false area constructed
from open OSM way 754492375, a member of relation 3577685. Its representative
lies outside that relation; it has no contained/assigned settlements or
detected hierarchy coverage loss. Owner 2554 has the correctly named
Gurugram district and a valid ring 209. The full source district area is
1252.819516293 km²; the stored canonical/source intersection is
1252.661914638 km². All 359 source-contained settlement rows have district
Gurugram. Retain owner 2554 and ring 209 exactly, including RTree bounds.
Do not delete any other same-name owner merely because of its name. Remove
only the verified artifact owner/ring 2472/124.

## State-gate continuity: no deletion or replacement authorized

| Pack | Prior lookup area lost if all false state rings deleted (km²) | Home SOI (km²) | Corroborated neighbor-only (km²) | Uncertain (km²) |
| --- | ---: | ---: | ---: | ---: |
| KL (11 rings) | 1.725451573 | 0.241536745 | 1.483915369 | 0 (rounded) |
| TN (10 rings) | 2.163402579 | 0.062140384 | 2.101261818 | 0.000000255 |

The original 7-decimal preview loses a few square meters of home coverage
and introduces conflicts in point checks, so it must not be staged.
The diagnostic `--roundtrip-precision` option preserves the full binary64
coordinate values when encoding the proposed patch. Its point-in-ring and
area comparisons must be reviewed, including any floating point/boundary
disagreements. This is not increased survey accuracy, authoritative
boundary replacement, or Android compatibility certification. No state
rings are changed in this stage.

## QA and publication

`stage_india_residual_duplicates_and_gurugram.py` reopens pinned archives,
replays source checks, compares full logical tables, asserts matching
remaining invalid-ring identities, checks retained duplicate/HR artifact
representatives plus interior/outside controls, validates schema and gzip
round trip, and writes candidate artifacts and per-pack QA to a new
directory only after all checks pass. Previously staged versions are not
incremented twice. Ten entries are expected to change relative to live
(AP, BR, GA, HP, HR, KA, KL, MH, MN, TN), 26 unchanged. Expected invalid
count improvement 75 to 66 (nine removed including prior candidate). This
is a prediction until the real WSL stage succeeds; the full source review
is still incomplete, with UP rate-limited. Neither these changes nor
the proposed state patches are published by this script.

No general deletion rule for invalid polygons. No auto repair or removal
of unconfirmed shapes, or claim that all geometry and hierarchy findings
are resolved. Confirm authoritative replacement for genuine areas,
coverage/hierarchy effects, and all source conflicts before additional
corrections. Preserve backups and separately guard live publishing.
