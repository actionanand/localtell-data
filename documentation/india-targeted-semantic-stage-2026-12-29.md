# Indian packs: evidence-backed names and hierarchy, 29 December 2026

## Pinned inputs

- Published baseline manifest SHA-256: `95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.
- Geometry-complete candidate manifest: `c3cfc98f038ff4a02ac316f72e2403c7f0bfb426a19afbe0bf93e66381d73a7a`.
- Formatting candidate manifest: `4ad32a43f2c9c09ff83c2938a2f58bf1a0379d5e9571eafb4f3c2e4a80610286`.
- Formatting publication-review SHA-256: `f7fa66b69d8f39d208a1b4de391e0c670bdfac0688b84e7b75468f061bff7d24`. 52 formatting changes across 11 packs; no removals.
- Targeted reference review SHA-256: `7a126ac5aed6c6fe8e95030a0f65d23c97f9642c0b5a22e8aa7753cb3f8ab89f`. 755 distinct rows; 128/128 OSM checks, zero OSM errors. The DH SOI lookup failed; no DH decision can be based on that missing match.
- [LGD](https://lgdirectory.gov.in/downloadDirectory.do), [pinned village snapshot](https://github.com/vanga/india-local-government-directory/tree/d43ab199f27e472f64f88d291a7cf9511aa899ed/data), generated 2026-05-25; [subdistrict polygons](https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/subdistricts); [OSM Overpass](https://overpass-api.de/api/interpreter). These are reproducible snapshots rather than proof that every geometry is the latest surveyed boundary.

## Exact stage

`stage_india_targeted_semantic.py` stages 61 reviewed rows in 17 packs; cumulative bundle changes 25 of 36 packs relative to live. It advances each affected pack once from its published predecessor, preserving prior unpublished version increments. It validates the full logical database before/after, including coordinates, geometry, RTree, all unrelated records and schema. No DELETE statements. Each modified record has a before/after representative lookup with unchanged winner. The run creates `semantic-changes.json`, `targeted-dispositions.json`, `publication-review.json` and the archive bundle. No publication is authorized by this script.

### 27 display fallbacks

Exact point identities with generic names such as Hamlet, Village, Locality, None, CITY, --- or Railway station, and no verified alternate proper name. District is confirmed by stored parent and independent reference. Preserve every point and its coordinates; replace only display name with the explicit `Administrative area: ... district` fallback. It is not a claim to know the true name. AP 2, HP 1, MH 5, ML 4, OD 1, PB 1, RJ 1, TS 11, UP 1.

### 10 sourced names

| Pack / ID | Old label | New label | Evidence |
|---|---|---|---|
| AP 36399 | Thondur, Sri City, Andhra Pradesh 517646 | Thondur | LGD 595968, Varadaiahpalem reference, nearby OSM node (134.4 m, not proven same node) |
| AP 36422 | Radhakrishna Nagar Telugu + long address | Radhakrishna Nagar రాధాకృష్ణ నగర్ | Exact OSM node now has short spelling; preserve original Telugu, remove address only |
| AS 902 | Rājgarh ,786611 | Rājgarh | Exact OSM node, SOI source tag, English alias |
| ML 148 | Village | Mawkdok | Exact source node name:en plus [Meghalaya village reference](https://megbiodiversity.nic.in/sites/default/files/east-khasi-hills.pdf) and [MBDA](https://mbda.gov.in/sites/default/files/updated-draftvdv-advbatch-iv-khasi-jaintia-region.pdf) |
| TN 21692 | Sengalmedu, Dharmpuri 635205 | Sengalmedu | [TNPSC document](https://tnpsc.gov.in/Document/BulletinEnglish/CESE_OTD130.pdf) corroborates habitation, Dharmapuri and PIN; exact address node |
| TS 15046 | Kodair 509102 | Kodair | LGD 576156 and exact address node |
| WB 4828 | Narayanpur + address | Narayanpur | LGD 319781 and Bhatar geographical reference |
| WB 4829 | Kumarun Purba Barddhaman, West Bengal,713121 | Kumarun | [West Bengal polling station list, p. 10](https://cdn.s3waas.gov.in/s3cf67355a3333e6e143439161adc2d82e/uploads/2021/08/2021082345.pdf#page=10), [PHED village list](https://maps.wbphed.gov.in/house_hold-2020/swajal-gp-school-awc/s-335); exact address way, retained ring |
| WB 4830 | bamunara + address | Bamunara | LGD 319783 and Bhatar reference |
| WB 4831 | Amarun + address | Amarun | LGD 319855, exact local subdistrict, owned geometry; current OSM object not recovered |

### 24 membership corrections

AP 8, GJ 4, JH 1, KA 2, MH 2, MN 1, MP 2, OD 1, RJ 1, TN 1, WB 1. The explicit IDs, fields and row-specific rationale are in the stage script and changes report. For Bapulapadu, corroboration includes the [Krishna district village list](https://krishna.ap.gov.in/villages/) and [current mandal list](https://krishna.ap.gov.in/about_district/administrative-setup/new_mandals/). For Tamil Nadu Komangalam, [Pudukkottai district Viralimalai panchayat list](https://pudukkottai.nic.in/viralimalai-block/) corroborates LGD membership. Langdeibung has exact OSM Kangpokpi county, LGD Kangchup Geljang membership, and both containing stored polygons; the older reference Saitu-Gamphazol is not declared physically resolved. Preserve the currently stored Chhatrapati Sambhajinagar district name where the reference uses Aurangabad.

## Preserved evidence and outstanding findings

- 26 local India names with Latin prefix China are exact OSM node matches inside their home Indian state; many also match local LGD villages. This is a regional name spelling, not a label identifying the country China. No blanket transliteration, renaming or deletion. Dahagram in Birbhum is a different local point from the border enclave.
- Ten Karnataka camps have exact OSM matches and local aliases; preserve genuine camps rather than apply the generic camp rule blindly.
- Eleven numeric names, four opaque AP suffixes and legacy/alias flags require local identity evidence before any substantive change. Whitespace on opaque labels was already corrected. No arbitrary deletion of digits or identifiers.
- District and subdistrict polygon overlap can be real, or stale administrative definitions. The 232 remaining spatial flagged rows are not all confirmed errors. Keep geometry unchanged until exact parent evidence is established. In particular, an [Election Commission delimitation order, p. 76](https://www.eci.gov.in/eci-backend/public/api/download?url=LMAhAK6sOPBp%2FNFF0iRfXbEB1EVSLT41NNLRjYNJJP1KivrUxbfqkDatmHy12e%2FzVx8fLfn2ReU7TfrqYobgIhiQADQNh1HPNNIpCzPe2zyGIAuMOD3csNmvwoUw5xyyUI9w%2FJTNQwZ9yP0eoA0F8XL6e5Fc4qizZTCjAhr034rJ2%2BdBIBswoUnKE3KB7EMq#page=76) describes geographically unusual Tiruchirappalli villages, including Puthakudi and Kappakudi, inside the Viralimalai area. Do not move those solely from spatial containment; Usilampatti has distinct LGD homonyms in both districts. Further verification is required.
- 281 level/dual-role flags do not establish an error. Original OSM can legitimately label settlements as administrative objects; level 7/8 can name lower areas. Retain unless exact source review establishes misuse.
- Preserve all 8 coincident groups at this stage, including the same-name different-type representations. No removal authorized from this broad report.
- Five administrative representative points outside the actual state gate (DH 38,39,46; MH 34550; TR 134): `review_india_targeted_admin_coverage.py` checks the actual stored rings, canonical and SOI state coverage, and proposes a representative point only inside their common intersection. It explicitly supports one merged DH reference or two uniquely matched component references, otherwise reports failure. It does not alter any polygon, settlement or representative. It also inventories the 281 role flags.

The disposition file covers each of the 755 reviewed rows and distinguishes completed corrections from preserved labels, unresolved identity/spatial conflicts, metadata and coverage exceptions. Zero invalid-ring screening on the earlier candidate is not equivalent to zero hierarchy issues. Repeat nationwide geometry and display-script checks against the final cumulative manifest before publishing. Only publish after reviewing the returned QA and remaining issues. All 36 release assets must still match the published baseline before any clobber operation.
