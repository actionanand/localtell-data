# India residual source ring corrections and special case review (2026-12-29)

## Pinned validated predecessor

Published baseline manifest SHA-256:
`95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.
Unpublished state continuity candidate manifest:
`ede84e60d8fe7c1311fb1e98d897eeefcd038058a245cf377516247cd2327606`.
Its WSL publication-review.json SHA-256:
`f292ea96111d1ecd5e8743ad5ad60a7198c6d9ac1925e012fcd5132092f04b2d`.
Verified 30 of 75 invalid rings corrected, including KL 11 and TN 10
state-gate continuity changes, both now zero invalid rings.
Full source report india-residual-full-relation-review.json SHA-256:
`329e8275201fe13643737caa48d506c169c7977180982e142a348925444b34b7`.
The full review completed with zero request/reference errors; some
individual sources cannot yet be assembled or lack matching area geometry.
Source Overpass https://overpass-api.de/api/interpreter; SOI SHA
`4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`.
Exact raw per-pack OSM and relation response hashes appear in the pinned
reports and are revalidated on WSL.

## Approved for staging, conditional on all actual QA

| Pack | Owner | Stored ring ID | Source kind / OSM ID | Component |
| --- | --- | ---: | --- | ---: |
| BR | Bodhgaya | 13 | way 333285205 | 0 |
| BR | Patna | 23 | relation 21860173 | 0 |
| GA | North Goa | 19 | relation 1997193 | 0 |
| GA | Tiswadi | 35 | relation 10090776 | 0 |
| GJ | Surat | 339 | relation 1952514 | 0 |
| GJ | Bharuch | 402 | relation 8269591 | 0 |
| LD | Lakshadweep district | 5 | relation 9576283 | 3 |
| LD | Minicoy | 36 | relation 10088357 | 2 |
| MH | Mumbai Suburban District | 494 | relation 7964375 | 0 |
| MP | Damoh | 137 | relation 1982903 | 0 |
| MP | Jabera Tahsil | 248 | relation 9687316 | 0 |
| MP | Bahoriband Tahsil | 324 | relation 9695258 | 0 |
| MP | Shahgarh Tahsil | 421 | relation 9701287 | 0 |
| MP | Banda Tahsil | 422 | relation 9701288 | 0 |
| MP | Lakhnadon Tahsil | 460 | relation 9704366 | 0 |
| MP | Sarai Tahsil | 627 | relation 16718477 | 0 |
| MP | Seoni Nagar Tahsil | 631 | relation 16718658 | 0 |
| PB | Dera Bassi Tahsil | 339 | relation 9894878 | 0 |
| PY | Puducherry Taluk | 43 | relation 10088305 | 0 |
| TS | Peddemul mandal | 732 | relation 9841163 | 0 |
| TS | Yelal mandal | 737 | relation 9842323 | 0 |
| TS | Dharoor mandal | 738 | relation 9842347 | 0 |

Source ID links can be resolved at https://www.openstreetmap.org/way/333285205
or https://www.openstreetmap.org/relation/<id>. The reviewed raw snapshots,
not potentially updated live pages, are the evidence. No district
relation substituted for a same-name town (Bodhgaya, Patna) or state
relation for a district (LD, PY). Each accepted source must be valid
and hole-free, have exact same name and administrative level or settlement
role, equal component count, contain its representative and have
no added/lost local representative membership in source report. Require
at least 98% intersection divided by larger area for an exact serialized
source match (including Bodhgaya and island shapes), or at least 99.85%
for strongly corroborated approximate identity. Apply both owner-wide
and component-level ratios. These quantitative thresholds are conservative
QA gates, not proof of surveyed borders. Reproduce the pinned report
using exact raw data and check the source component hash again. Replace
only the flagged component with the complete unsimplified source ring
using binary64 round-trip coordinates, without touching valid siblings.
Reject positive measured overlap with a retained sibling. Preserve every
place row, all other geometry IDs and RTree bounds, canonical state gate,
and all other logical tables. Check actual SQLite/RTree representative
containment and 441 grid samples per accepted ring; settlement named
lookups unchanged at representatives, grid changes limited to source
membership changes involving the target. Validate schema, remaining
invalid IDs, gzip round trip. Defer an owner on source check failure,
or whole pack if actual DB/representative checks fail. No auto-delete
or generic make-valid. Geometry area changes are recorded per target.
Already-staged versions remain the same; a newly staged pack increments
once. If all pass: 52 corrected / 23 remaining, 16 manifest entries
changed; no additional place rows removed. Do not publish.

## Other 23 cases: further evidence, no mutation

| Reason (exclusive grouping for counting) | Count | Cases |
| --- | ---: | --- |
| Genuine state gates | 5 | GA Goa, GJ Gujarat, PB Punjab, PY Puducherry, RJ Rajasthan |
| Non-state relation with holes | 4 | GJ Jamnagar and Jamnagar Taluka, MP Katni, PY Puducherry district |
| Non-state nested relation | 1 | PB Sahibzada Ajit Singh Nagar |
| Ambiguous source member chains | 1 | GJ Chorasi Taluka |
| Shared partially represented component | 2 | RJ Chittorgarh, Rawatbhata |
| Suspect cross-state assignment | 3 | CG Raidih, RJ Chachaura Tahsil, Neemuch Nagar Tehsil |
| No usable current boundary identity | 7 | GJ Baladiya; six LA boundary descriptors |

The Rajasthan state/district/tehsil share a stored ~9.874 km² component
while matching source is ~15.896 km². Do not undo prior geographic
corrections by blindly restoring the source. Assess extra/lost area
against home/neighbor references first. For Raidih and the two Rajasthan
tehsils, current full relation is predominantly outside the pack; retain
all genuine settlements and investigate existing membership/alternative
hierarchy before correcting. No source name match is not removal authority.

Special review reuses cached raw full relation responses: identify
nested role kinds, explicitly ignore only relation members tagged
`subarea` (not outer/inner/unknown), inventory missing way IDs and
ambiguous endpoint degrees, list home settlement representatives in
holes, report local source/old area delta and SOI support. Optional
historical exact-name OSM scan for Baladiya and Ladakh uses GitHub
release publication timestamp as a search anchor, **not** an assumed
original data extraction date. Current and historic source absence
remains unresolved and may need official LGD/Census/SOI or source
history evidence. Source and reference hashes and failures logged.
Special review does not modify any database and is independent of the
22-ring stage. Source release remains unchanged. Android smoke tests
and final nationwide screening still required.
