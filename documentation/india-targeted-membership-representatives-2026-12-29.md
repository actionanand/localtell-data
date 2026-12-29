# India targeted membership and administrative representative follow-up — 29 Dec 2026

## Inputs and scope

This is a review-only candidate on top of the verified semantic candidate
(manifest SHA-256 `bda301e71a3dc296a80c2a163aba04036a5816b4ef0ef3041d6877abd3e16098`).
The published baseline remains `95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.
The staging script pins the exact manifest, publication QA, 755-row dispositions,
source reference review, representative coverage review and SOI extract.
It validates the cumulative archives and keeps pack versions at the published
version + 1 for each changed pack. The entire prior evidence/disposition report
is retained; new decisions are appended, not used to erase reference conflicts.

## Membership — 30 exact rows

* **RJ (24):** the 2011 Census Rajsamand district handbook identifies the
  historical Bhim village codes. The pinned May 2026 LGD-extracted roster
  records the same code and name in Beawar district, Beawar subdistrict
  (609); the stored district is already Beawar and the stored Beawar polygon
  contains the representative. Change Bhim Tehsil to Beawar Tehsil, not the
  coordinates, district boundary or historical reference. The 24 ID/code pairs
  are explicit in the script. Do not extend this to same-name or loosely
  transliterated candidates. Two Nayagaon rows (15429, 33675), for example,
  require evidence distinguishing historical codes 96410 and 96426.
* **TN (2):** Kattathi (6587, 22426), both in the retained Karambakudi taluk
  polygon; LGD code 639661 and district panchayat roster corroborate
  Pudukkottai. Preserve both distinct point and polygon representations.
* **JK (1):** Wadwan (4219), LGD 628 and district document corroborate Narbal
  Tehsil. Maintain Budgam and both pre-existing overlapping polygons.
* **TS (1):** Jillellapally (9507), exact OSM 5609081526, matching
  Mutharam (Manthani) reference subdistrict 4406, stored mandal geometry and
  district education roster. Retain existing pack spelling
  Mutharam_Manthani mandal for consistency.
* **MH (1):** Ambad (34398), genuine town with level-6 geometry and no
  subdistrict field. Jalna lists Ambad tehsil. Fill only subdistrict, preserve role.
* **UP (1):** Etmadpur (5358), same dual-role situation; Agra lists Etmadpur
  tehsil. Fill only subdistrict, preserve role.

## Exact GJ spelling

Kheda district official listing and LGD subdistrict 6531 identify Nadiad City.
Pinned owner 4038 is named Nadlad City Taluka and record 89 uses this
subdistrict. Enumerate exact matching name/subdistrict fields across the
verified Gujarat archive; only correct this precise typo in Kheda, fail if
an unexpected owner or district is encountered. No fuzzy name editing.

## Administrative representative points only

| Pack | ID | Identity | Old latitude/longitude | Reviewed preview latitude/longitude |
|---|---:|---|---|---|
| DH | 38 | UT | 20.0474006, 73.17891653016162 | 20.2037342, 73.00621282143999 |
| DH | 39 | Dadra and Nagar Haveli | 20.0474006, 73.17891653016162 | 20.2037342, 73.00621282143999 |
| DH | 46 | Nagar Haveli | 20.0474006, 73.17891653016162 | 20.2037342, 73.00621282143999 |
| MH | 34550 | Kudal Taluka | 15.88697745, 73.46408269 | 16.06352675, 73.83920632264164 |
| TR | 134 | Rajnagar | 23.0574482, 91.39670175330033 | 23.21779245, 91.35687227765771 |

All old points were outside their own geometry and the actual state gate.
The new point is computed from the representative point of the largest
polygon in own geometry intersected with actual state gate and pinned SOI.
Require the exact reviewed identity, ring IDs, actual Android-style gate,
canonical state containment, and SOI containment again on the semantic
archive. The DH alias is independently matched to the merged SOI feature;
three shared coordinates are legitimate nested administrative representatives,
not coincident settlement duplicates. These points are NOT GPS positions of
settlements and do not change the state coverage or the geometry.

## References

* Census 2011 Rajsamand district handbook (historical Bhim village codes):
  https://censusindia.gov.in/nada/index.php/catalog/1044/download/3190/DH_2011_0825_PART_A_DCHB_RAJSAMAND.pdf
* Official LGD: https://lgdirectory.gov.in/downloadDirectory.do
* Pinned derivative snapshot (2026-05-25):
  https://github.com/vanga/india-local-government-directory/tree/d43ab199f27e472f64f88d291a7cf9511aa899ed/data
* Spatial reference (older boundary, not authoritative current membership):
  https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/subdistricts
* Pinned SOI state geography SHA-256
  `4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`.
* https://pudukkottai.nic.in/karambakudi-block/
* https://cdn.s3waas.gov.in/s31141938ba2c2b13f5505d7c424ebae5f/uploads/2026/07/17837678675753.pdf#page=143
* https://peddapallideo.com/download/image/26-06-2024-1719406854-Peddapalli%20District%20-%20Clear%20%26%20Long%20Standing%20Vacancies%20as%20on%2026.06.2024%20%28without%20Zero%20enrollment%20Schools%29.pdf#page=11
* https://jalna.gov.in/en/about-district/administrative-setup/subdivision-blocks/
* https://agra.nic.in/tehsil/
* https://kheda.nic.in/about-district/
* https://overpass-api.de/api/interpreter (pinned source review).

## Safety and open items

No records removed. No settlement coordinates, schema, geometry, RTree
or unrelated logical fields changed. All old/new representative and selected
membership lookup winners must be identical, except the explicitly approved
display fields. Require schema and gzip validation. Output remains
`reviewOnly=true`, `releasePublished=false`, `releaseReady=false`.

Remaining historical-vs-current spatial conflicts are not automatically
errors. Do not clear other town/village administrative levels wholesale:
many represent a genuine dual-tag role. Delhi's three missing-subdistrict
settlements need separate evidence; do not infer from the district alone.
Preserve ambiguous name suffixes, homonyms, legitimate local names
and retained source aliases until a specific identity is corroborated.
This does not fix pre-existing state coverage mismatch or adjudicate the
boundaries of newly reorganized districts.
