# Final five residual invalid-ring decisions — 29 Dec 2026

The previously staged numeric-topology candidate (manifest SHA-256
`10e796e484b14dad1ad4a5c4abfd3bac6d34ba7d097b5679c07a54f0b8f7baa2`)
has passed its WSL checks: 70 of the 75 invalid rings in the published
baseline have been addressed. This is a cumulative **unpublished** candidate.
The current published manifest remains
`95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.

The read-only LGD review (SHA-256
`9aee8c22cc7bbbc2217b9a3807078be0cc2b951cf2ae83d8d544cfbdbf79f4ee`)
checked 8,443 village roster rows and 68 subdistrict reference geometries.
It distinguishes incorrect cross-state administrative representations from
genuine local places. Invalid topology by itself is not deletion authority.

## Scope and evidence

| Pack | Stored owner / ring | Evidence and proposed action |
|---|---|---|
| CG | Raidih / 5203 / 212 | LGD 2716 belongs to Gumla, Jharkhand. No affected settlement rows. Its home-state portion falls within official Jashpur (3257), which also has retained local administration. Remove only the incorrect CG representation after verifying the valid JH counterpart. |
| GJ | બળધિયા (Baladiya) / 3605 / 121 | Genuine Bhuj village, LGD village 506907, subdistrict 3726. Retain bilingual name, coordinates and entire place row. Repair only the invalid ring using the existing client ray-cast coverage, not an assumed new official outline. |
| GJ | Chorasi Taluka / 3992 / 663 | Genuine Surat taluka, LGD 3938. Retain row, rings 662 and 664 and all seven associated settlement records. Repair only ring 663 with existing coverage continuity; current source extent differs and is not adopted. |
| RJ | Chachaura Tahsil / 36704 / 438 | LGD 3683 belongs to Guna, Madhya Pradesh. Four affected settlements are inside the local Manohar Thana (681) reference and stored Manoharthana Tehsil. Correct those fields, then remove incorrect RJ representation after verifying the MP counterpart. |
| RJ | Neemuch Nagar Tehsil / 36763 / 498 | LGD 7035 belongs to Neemuch, Madhya Pradesh. Achari belongs to Chhoti Sadri (698). Correct its field, then remove incorrect RJ representation after verifying the MP counterpart. |

| RJ place ID | Settlement | Correct stored subdistrict | Evidence |
|---:|---|---|---|
| 20115 | Semlihat | Manoharthana Tehsil | exact LGD village 104814, local reference and stored geometry |
| 20116 | Maharajpura | Manoharthana Tehsil | exact LGD village 104813, local reference and stored geometry |
| 20117 | Kanwa | Manoharthana Tehsil | exact LGD village 104812, local reference and stored geometry |
| 20120 | Ghorakhera Ka Pura | Manoharthana Tehsil | local reference and stored geometry; no exact LGD village identity |
| 22466 | Achari | Chhoti Sadri Tehsil | exact LGD village 108365, local reference and stored geometry |

The spatial-only evidence for Ghorakhera Ka Pura is sufficient to propose the
subdistrict field, not a replacement name or claimed roster identity. No
settlement coordinates, names or districts change in this stage. In particular,
Suvali Beach and other Chorasi-associated records are retained without changes.
The existing discrepancy between Chorasi's stored extent and the external
reference, plus its administrative representative-point-derived hierarchy,
is not claimed to be corrected by a topology-only repair.

## Pinned reference sources

- Official LGD download: https://lgdirectory.gov.in/downloadDirectory.do.
  Dated mirror, commit d43ab199f27e472f64f88d291a7cf9511aa899ed:
  https://github.com/vanga/india-local-government-directory/tree/d43ab199f27e472f64f88d291a7cf9511aa899ed/data.
  Parquet SHA-256 `3e67b5528351a49b50a4c7e2d9e54005b4be4d679c60e2d5d4156dc20bc51e1b`;
  metadata SHA-256 `50e7a59cde7aa1eff46c85d05342bd55969f8889dadddfa0dd1652a86bd530aa`.
- BharatMaps/LGD subdistrict mirror:
  https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/subdistricts.
  SHA-256 `342fd020fd0fb3a0195c7b04112b84cbc81023e32b60cc39223a7f19abc7d09f`.
- Pinned Survey of India state reference SHA-256
  `4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`.
- District government identity corroboration:
  https://gumla.nic.in/subdivision/raidih/;
  https://jashpur.nic.in/en/subdivision-blocks/;
  https://guna.nic.in/en/tehsil/;
  https://neemuch.nic.in/en/revenue-administration/;
  https://kachchh.nic.in/village-panchayats/;
  https://surat.nic.in/taluka/.
- Historical/current OSM source evidence and numerical-stage review:
  see `india-residual-numeric-and-lgd-review-2026-12-29.md`, and the
  earlier residual source-way and special-case reports. LGD mirrors are snapshots,
  not new official surveys. The topology-only repair conserves stored lookup
  coverage rather than certifying a surveyed boundary.

## Acceptance gates

The script `stage_india_final_residual_geometry.py` recomputes the selected
LGD and local geometry evidence from pinned files. Before modifying any
candidate DB, it checks all five plans, exact identifiers and source hashes.
For each cross-state object a uniquely matching, valid retained administrative
owner in the correct neighboring pack must cover at least 90% of its reference
area, and valid local alternative administration and reference evidence must
exist. Any area already lacking retained valid local subdistrict geometry is
reported separately, not silently filled with invented geometry. The candidate
requires no change in the actual settlement lookup identity at the affected
representative points and preserves all state gates.

For the two genuine rings use the numerical-stage angular-area continuity
bound (0.01 square metres) with serialized partitions, representative, grid and
near-edge checks. Baladiya additionally rejects positive-area intersections with
other same-priority village polygons and checks actual winner IDs at the
sampled points. This is not proof of an official boundary or exhaustive
continuous lookup equivalence. Any failed gate aborts the final candidate.

Exact SQLite place, geometry, RTree and schema diffs, pack validation and gzip
round-trip checks are required. All genuine records are retained in this stage,
with exactly five reviewed subdistrict field updates and three incorrect
administrative representations removed only on success. The candidate should
then include 19 changed archives and preserve 17 manifest entries. Five local
fixture tests passed; real database gates are pending WSL. Do not publish until
the candidate is staged successfully, all 36 packs are rescanned with Shapely,
the display-script scan passes, outstanding findings are assessed, and the
live release and checksums are verified.

A zero invalid-ring count is not equivalent to zero hierarchy, naming or
coverage findings. Keep those distinct in the final nationwide report.
