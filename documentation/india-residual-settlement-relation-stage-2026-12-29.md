# Residual relation correction, verified admin candidate and state continuity review

## Inputs and exact source evidence (2026-12-29)

- Latest published baseline manifest: `95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.
- Original source review: `4270f07332c818af12c07c9823029dc4af1f00ea6e1ef347b63c8cb2084327eb`.
- Removal safety review: `a66f1f730e96b6de017f4fd29ec9e295fe269e638200393440b4a1be5a639bd0`.
- Per-ring and source-relation details: `59ee095c87beb464f3af196080f5a1681ea1ad74831429af68278b2c61f47191`.
- KL/MH validated candidate QA: `686330f4ae12450473b08ab1a4cc0a27c48cff7c256a60a811625f3b0c42a773`.
- Candidate manifest: `f803108367dcdfc3e15a8f459d692bbd9b6ce64cd83d3c3d7f72d4b56ab395fc`.
  KL v7 archive `70895f710823431b97410bd952fdc85e033a18970fbfcb36251eb97e32ff8b21`;
  MH v6 archive `3816764446df70fd06c86312fc2dc48383b42cc87a92faac8a720ed3d7029ec2`.
  Five false standalone level-6 polygons resolved, 13 coordinate regressions
  passed, state gates and all settlement data unchanged. No publication yet.

## All 21 state-level invalid rings remain blocked for simple deletion

Each of the 11 KL and 10 TN rings has strictly positive own-state SOI
coverage loss under the worst-case combined deletion. The individual and
combined losses agree for each ring in the submitted review. Do not remove
any of them on that basis alone. The separate read-only state replacement
script partitions the combined loss into source-supported home area,
corroborated neighbor-only area, and unresolved area; it previews coverage
continuity and representability at schema-v3 precision. It does not certify
a replacement boundary or authorize removal. Numerical slivers, holes and
grid changes must be explicitly reviewed rather than ignored. The pinned SOI
reference SHA-256 is
`4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`.

## Scoped settlement relation stage

### TN Sathakkudi
Source https://www.openstreetmap.org/relation/9628858, exact open member
https://www.openstreetmap.org/way/692646793, Census code 639900 **as tagged
in OSM** (not independently verified from Census in this stage). Raw source
SHA-256 `67abe08a20aa760e10c25e3fef8b144853c9cbf26c298becc7d498363b9ee7fe`.
Current valid source area 3.935932801 km²; existing two valid rings (701,
702) of place 22444 overlap 3.921697337 km² (99.64% of source area), though
not exact matches to current full or simplified source. Original false ring
293 is an artificially closed member area and includes 0.042418294 km²
outside the complete relation. All three stored same-name records have
representatives inside the actual relation. Retain every place record
(including the original named point 4303 and the point representation 22144)
and all coordinates and hierarchy labels; remove only false geometry 293
and replace the two valid but differing rings of existing owner 22444 with
the exact current complete source relation at original database precision.
Do not create another village polygon or claim full official geographical
verification. Settikkadu (6948) and Sirukasavayal (6949) are protected
representative controls along with all other settlements in the affected
bounding box.

### HR Vatika City
Source https://www.openstreetmap.org/relation/3730390, exact open member
https://www.openstreetmap.org/way/280717584. Raw SHA-256
`c188524da4c11d95619a7775aaca5d8dfa26588701d9206882e7de1f11ffe93a`.
The real relation covers 0.155113839 km² and contains owner 2442. No other
stored representative is inside either the old or new area; no same-name
owner was found. Replace ring 94 and RTree bounds only. Preserve record,
coordinates and administrative labels.

### HR Gurgaon/Gurugram
Source https://www.openstreetmap.org/relation/3577685, raw source SHA-256
`d5dc96370071390355dadd6cc98d7122f66ee62f80d5c68470b7e2f3c513ebe0`.
Complete source area is 1252.819516293 km². False member-derived place 2472
has representative outside the source relation and Jhajjar hierarchy. The
four previously reviewed same-name boundary peers do not individually
match the full source. Do not replace this member's geometry with the
district or delete other peers. Review all official-name Gurugram and
legacy-name Gurgaon district objects (level 5), their relation area, and
stored district assignments before further decisions.

All three OSM raw source queries report base timestamp
2026-12-28T20:36:08Z via https://overpass-api.de/api/interpreter.
The staging script replays raw source/peer checks, pins all inputs and
will fail if any existing named settlement representative in the affected
window changes its user-facing lookup. It compares all logical place rows
exactly, limits edits to listed geometry and RTree rows, confirms the
precise invalid-ring reduction, samples a 21x21 grid and preserves state
gates, validates DB and gzip. Grid lookup changes are expected where
source geometry corrects coverage; do not characterize them as zero
changes. No genuine settlement record is deleted. After candidate
validation, the earlier KL/MH archives and TN/HR updates are combined
into one review-only manifest (32 unaffected entries). No release upload.
