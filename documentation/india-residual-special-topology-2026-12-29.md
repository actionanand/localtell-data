# Residual special cases — source identity and coverage-preserving topology (29 Dec 2026)

## Status and scope

All 36 packs were screened against published manifest
`95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.
The previous cumulative **unpublished** source-rings candidate
`1a07b4101a35799b1a9ff31163596202835bf9f4fa14f946e381e05b5419ce67`
removed 52 of 75 invalid ring findings (including 22 actual source-component replacements),
leaving 23. Its publication-review hash is
`b7836569179e1edfd55a1fb7838f193b7c96658be8418a17c1027c3440b31429`
(reconstructed from the WSL JSON result; script checks actual file).

The special review SHA-256 is
`9420889f20cbb4b799548602b1ce998509cd23ea8659fedf1a2e06dc03da3c38`.
It had no reported historical-source or state-reference errors. This review is
diagnostic, not deletion authority by itself.

### Six Ladakh false-area candidates

Historical Overpass query date: 2026-09-27T10:11:38Z (release publication date,
not proof of the exact extraction date). Raw historical response SHA-256
`d0a360f8e10bf55c7f40fe1249b660b144e04f205246f927db753ed7dda14f49`.

| Place ID | Stored geometry | Boundary descriptor | Historical OSM way | Settlement representatives in parity area |
|---:|---:|---|---:|---:|
| 1251 | 16 | Zanskar-Kargil boundary | 754046400 | 0 |
| 1252 | 17 | Leh-Nubra | 754090661 | 14 |
| 1253 | 18 | Nubra-Sham Valley | 754090662 | 0 |
| 1254 | 19 | Leh-Sham Valley | 754090665 | 17 |
| 1280 | 45 | Drass-Kargil boundary | 1327828454 | 0 |
| 1281 | 46 | Drass-Sankoo tehsil boundary | 1327828455 | 0 |

Each is an exact, unique historical **open** way match using the generator
simplification/serialization, not a valid standalone administrative polygon.
The script independently reproduces the evidence from pinned raw JSON and
rejects a descriptor used as retained district/subdistrict metadata. Only
those six false level-5 objects may be removed, not any settlement. It
compares actual lookup results for the affected 31 settlements, checks the
other containing owners and records any missing genuine district coverage.
There is no claim that the historical district roster or boundary extent has
been updated. Existing Ladakh district coverage gaps must remain explicit.

### Twelve genuine administrative owners: topology-only repair

| Pack | Owner | Geometry | OSM relation |
|---|---|---:|---:|
| GA | Goa | 40 | 11251493 |
| GJ | Gujarat | 272 | 1949080 |
| GJ | Jamnagar | 421 | 8271162 |
| GJ | Jamnagar Taluka | 523 | 9656807 |
| MP | Katni | 147 | 1982960 |
| PB | Punjab | 264 | 1942686 |
| PB | Sahibzada Ajit Singh Nagar | 281 | 9513166 |
| PY | Puducherry UT | 8 | 107001 |
| PY | Puducherry district | 24 | 5335580 |
| RJ | Rajasthan | 128 | 1942920 |
| RJ | Chittorgarh | 167 | 9510594 |
| RJ | Rawatbhata Tehsil | 281 | 9639007 |

All have genuine matched administrative source identities. A complete
relation can be assembled after excluding only explicit non-geometric
`subarea` relation members. This is not authorization to replace historic
pack boundaries with the newest source outlines. Among other conflicts:

* Goa's current source extent differs on both sides of its state boundary.
* Gujarat's source would lose one stored settlement representative; the
  Jamnagar Taluka source hole covers eight stored representatives.
* Katni has a 2.223722146 km² source hole.
* Punjab and its Mohali district have small source extent differences,
  including cross-state differences.
* Puducherry's source hole is about 7.718 km², including 0.126906033 km² within
  the pinned home SOI reference.
* Replacing the previously clipped shared Rajasthan/Chittorgarh/Rawatbhata
  ring would add about 6.0278 km², including 0.1314 km² within the MP reference.

Thus the repair reconstructs the **existing client even/odd interior** from
noded linework, partitions any holes of that interior without filling them,
and serializes valid, nonoverlapping polygons at full binary64 precision.
It does not adopt current OSM holes or wider source areas. The round-trip
polygon union must preserve the previous parity area with no gain/loss
above 0.00000001 km² (tiny numerical overlay tolerance). This is a
topological representation correction, not independently surveyed accuracy.

All place rows, coordinates, metadata other than necessary pack version,
schema, untouched geometry, and unrelated RTree rows must remain identical.
Each modified ring is checked at every pack record representative in its
bbox, a 31×31 grid, and selected edge-neighborhood points against the *actual*
SQL/RTree and client point-in-ring function. A failed check withholds the
entire affected pack. Valid state-gate membership at tested coordinates
is preserved because level-4 ring coverage is equivalent and no other
state/settlement geometry or ranking input changes. Exact boundary
floating-point behavior is not exhaustively proven for every possible point.

### Five withheld cases

| Pack | Owner | Geometry | Why no change yet |
|---|---|---:|---|
| CG | Raidih | 212 | Matched source principally in Jharkhand; resolve the local administrative coverage first. |
| GJ | Baladiya | 121 | Real Gujarati village record; neither current nor historical exact source geometry matched. No deletion or guessed polygon. |
| GJ | Chorasi Taluka | 663 | Ambiguous source relation member assembly. Obtain complete authoritative boundaries. |
| RJ | Chachaura Tahsil | 438 | Source principally in MP; 4 local settlements have this subdistrict assignment. Verify alternatives. |
| RJ | Neemuch Nagar Tehsil | 498 | Source principally in MP; Achari has this subdistrict assignment. Verify alternatives. |

For Chachaura the affected Rajasthan records are Semlihat, Maharajpura,
Kanwa and Ghorakhera Ka Pura. Preserve all five named settlements in the two
Rajasthan cases. Correct hierarchy only when actual village membership is
confirmed from local district / LGD evidence. No cross-state object is
deleted in this stage.

## References and checks

- Raw current/historical OpenStreetMap evidence:
  https://overpass-api.de/api/interpreter
- The previous complete OSM relation review SHA-256:
  `329e8275201fe13643737caa48d506c169c7977180982e142a348925444b34b7`.
- Pinned SOI state reference:
  `4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`.
  SOI was used in the source delta review; these topology-only repairs do
  not assert that present stored outlines are official or replace them.
- Future independent roster reference: https://lgdirectory.gov.in/downloadDirectory.do
  (not acquired as part of this stage).
- Script: `scripts/stage_india_residual_special_topology.py`.
- Tests: `scripts/test_india_residual_special_topology.py`.

If all 18 tentative changes pass, 70 of the original 75 invalid rings will
have been eliminated; five remain. Until real WSL run, no corrections in
this stage are represented as having passed. No new database archive has
been published. Full nationwide release/rescreen still required.
