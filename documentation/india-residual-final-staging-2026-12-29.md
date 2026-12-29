# Final residual geometry candidate — WSL verification, 29 Dec 2026

The WSL run of the final five-ring stage at branch commit
`03d651be7938420dbb552e287857f549731b81d8` passed both diagnostic tests,
all six staging tests and all three geographic pack validations.

- Published baseline manifest SHA-256:
  `95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`
- Cumulative final candidate manifest SHA-256:
  `c3cfc98f038ff4a02ac316f72e2403c7f0bfb426a19afbe0bf93e66381d73a7a`
- Final publication-review.json SHA-256:
  `3a8380d5977e761a262abe8a7879ebd1f1c905efeacd7d2ebd178be493d5b776`
- The staged candidate changes 19 of 36 manifest pack entries and retains
  17 exactly. Compared to the prior numerical candidate, only GJ and RJ
  archive entries differ, and CG is newly added.
- All 75 baseline invalid polygon findings have been addressed in local
  candidates. This is not nationwide certification until the fresh scan.

| Pack | Version | Places | Geometry rows | Final invalid rings addressed |
|---|---:|---:|---:|---:|
| CG | 6 | 5208 | 217 | 1 |
| GJ | 7 | 4060 | 775 | 2 |
| RJ | 6 | 36802 | 549 | 2 |

No genuine settlements removed in this final stage. Three incorrect
cross-state level-6 objects removed only after their retained genuine
counterparts were verified: JH Raidih 6820, MP Chachaura 31250, and MP
Neemuch Nagar 31490. The verified home-reference mismatches (km²) were
0.000003866, 0.000000209 and 0.000000008. Previously missing retained local
subdistrict geometry areas are 0.219613179, 0.009725728 and 0.017097870 km²
respectively. No invented geometry was added to fill them.

Five Rajasthan settlement subdistrict fields updated and their lookups
passed. Ghorakhera Ka Pura retains its OSM-supported display name.
Gujarat retained both Baladiya records and valid ring 120. All 1,105
Baladiya lookup checks passed the exact reviewed exception: 14
same-display record ID switches, zero unapproved switches; all names,
hierarchy fields and representative coordinates retained. The final two
Gujarat repaired rings also passed 1,922 grid and 732 near-edge samples,
along with nine representative checks. All three state geometries,
unrelated logical rows, RTree entries and schema were preserved.

Source methodology and references: see
`india-final-residual-geometry-2026-12-29.md`,
`india-baladiya-ghora-khera-followup-2026-12-29.md` and
`india-baladiya-ghora-khera-disposition-2026-12-29.md`.

The release is **not published or declared ready**. Combine the 19
candidate archives with the 17 exact published archives using the
candidate manifest and rescreen all 36 with Shapely. Confirm complete
archive integrity, zero geometry findings, zero foreign-key failures,
and zero Han/Bopomofo display findings. Review any residual name,
hierarchy and coverage candidates separately; zero invalid polygons alone
does not establish perfect names, geographic hierarchy, or completeness.
Verify the live release has not changed before uploading any assets.
