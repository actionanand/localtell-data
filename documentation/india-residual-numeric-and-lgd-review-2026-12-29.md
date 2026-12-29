# Last nine invalid-ring dispositions — 29 Dec 2026

The prior special stage completed 14 additional corrections: six exact historical
open-way artifacts in Ladakh and eight coverage-equivalent repairs in MP, PB, PY,
RJ. All seven WSL regression tests passed. All 31 Ladakh affected settlements
retained named lookups and genuine district geometry checks passed. No additional
genuine settlement rows were removed. The cumulative staged manifest
`000275e41c1fd4c2d2587d926569c5cf719e138b9cedd96a8f029f42dc5cf453`
and its QA report
`374fa39e8b77cbf5003b70ca6e16dc16be6c411efc8e8225a5b5f070fab940d9`
are pinned. Published baseline is still
`95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.
66/75 invalid rings have been eliminated in cumulative local candidates, not
published assets.

## Four numerical holds

| Pack | Geometry | Owner | Disposition |
|---|---:|---|---|
| GA | 40 | Goa | projected apparent loss 1.303 m², held |
| GJ | 272 | Gujarat | projected apparent loss 0.656 m², held |
| GJ | 421 | Jamnagar | pack withheld with Gujarat |
| GJ | 523 | Jamnagar Taluka | pack withheld with Gujarat |

The two projected-area checks failed the original 0.01 m² tolerance. The earlier
check projectively transforms overlay vertices and joins projected coordinates
with straight chords. When a split inserts a vertex on a lon/lat straight segment,
the corresponding projected chords can create a nonzero apparent area even for
an angular overlay that is effectively identical. This is a hypothesis to test,
not a finding that the differences are harmless.

The numerical retry keeps the **same 0.01 m² upper bound**, computes the exact
rational shoelace area of the binary64 lon/lat overlay vertices (holes subtracted,
polygonal components added), multiplies by a conservative WGS84 area upper bound
of 12,500 km² per square degree, and checks loss and gain independently. GEOS
overlay computation itself still uses floating point; this is not exact
geodetic surveying or proof of equivalence everywhere. Both the projected chord
area and angular upper bound are recorded. The same bound is used for the
serialized union, each hole partition and any component overlap. A genuine
difference above the limit is rejected. Actual per-ring coordinate/edge/grid
continuity checks and full SQLite logical diff, RTree, validator and gzip checks
are still required. No new source boundary outline is adopted.

## Five unresolved identity cases

District government evidence now corroborates the administrative identities:

- Raidih is a Gumla, Jharkhand block on the Chhattisgarh border:
  https://gumla.nic.in/subdivision/raidih/ and
  https://gumla.nic.in/villages/villages-of-raidih-block/.
  The Jashpur tehsil directory is https://jashpur.nic.in/en/subdivision-blocks/.
- Chachoda/Chachaura is a Guna, MP tehsil:
  https://guna.nic.in/en/tehsil/.
- Neemuch Nagar is listed under Neemuch district, MP:
  https://neemuch.nic.in/en/revenue-administration/.
- Baladiya is a genuine Bhuj, Kachchh village; the Kachchh district panchayat roster
  https://kachchh.nic.in/village-panchayats/ and government Jal Jeevan Mission
  village profile (LGD village code 506907) corroborate the identity. Neither
  source proves the stored geometry outline. Preserve its bilingual name.
- Chorasi is a genuine Surat taluka:
  https://surat.nic.in/taluka/ and
  https://surat.nic.in/village-panchayat/. Its OSM source assembly remains
  ambiguous at degree-four outer endpoint 7074280625. Preserve the valid two
  other stored geometry rings (662 and 664).

The read-only reviewer uses the May 2026 pinned LGD village snapshot already
acquired for Tawang:
https://github.com/vanga/india-local-government-directory/tree/d43ab199f27e472f64f88d291a7cf9511aa899ed/data
(official source https://lgdirectory.gov.in/downloadDirectory.do), SHA-256
`3e67b5528351a49b50a4c7e2d9e54005b4be4d679c60e2d5d4156dc20bc51e1b`.
The previously downloaded BharatMaps/LGD subdistrict mirror:
https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/subdistricts
SHA-256 `342fd020fd0fb3a0195c7b04112b84cbc81023e32b60cc39223a7f19abc7d09f`.
These are dated third-party mirrors of reference data, not a fresh official
download. The script records matching LGD codes from OSM source relations:
2716 Raidih, 3938 Chorasi, 3683 Chachaura, 7035 Neemuch Nagar. It inventories
affected records, actual stored admin membership, reference coverage and
district-specific exact matches, providing fuzzy suggestions only as explicitly
unconfirmed candidates. The suspected Rajasthan alternatives for Semlihat,
Maharajpura, Kanwa, Ghorakhera Ka Pura and Achari will only be accepted after
matching roster membership and geographic evidence. No geometry or hierarchy is
changed by this read-only step.

## Execution

Use `stage_india_residual_numeric_topology.py` against the special candidate,
then `review_india_final_residual_hierarchy.py` against the same pinned special
candidate and earlier LGD reference files. The latter is intentionally
independent of acceptance/withholding of the numeric corrections. Both outputs
are for review only. The four-ring stage is not asserted to pass until WSL
runs. The subsequent full pack re-screen and publishing gate remain required.
