# Final priority-owner decisions (29 December 2026)

The full source report SHA-256 is
`f5346aee7476e3e4953ed79236cab299559f22fd9d7c1103e84d443fac519b70`.
It was produced from the verified Narbal/ward candidate. No source requests
failed. The following decisions are limited to the reviewed owner cases.

## Maharashtra / Karnataka: remove a misplaced representation only

Official administrative rosters identify Belagavi as a Karnataka taluk
(https://belagavi.nic.in/en/tehsil/) and Chandgad as a Kolhapur, Maharashtra
taluka (https://kolhapur.gov.in/en/tehsil/). The Maharashtra row 34191
and Karnataka row 25402 have the same name, role and representative point.
They are not byte-identical duplicate polygons. The Maharashtra geometry
has 911.751067721 km² inside the Karnataka SOI reference out of
915.663027316 km² total. The complete OSM relation 3773898 identifies
Belagavi taluk (LGD subdistrict 5438); the Karnataka counterpart agrees
with its full geometry except approximately 0.034 km² symmetric
difference. The Maharashtra version overlaps the Karnataka counterpart
over 912.234766977 km².

The removal affects only MH owner 34191 and its two rings (488, 489).
Dhamne (2087), the sole MH representative within the owner, has matching
Kolhapur and Chandgad coverage from the remaining owners. There are no
other MH rows assigned Belagavi. The existing level-6 alternatives cover
the entire affected MH lookup-gated area; the stage rechecks the actual
continuous geometric difference, not just the rounded report value.
KA 25402 and its 157 contained settlement representatives are preserved.
No state boundary is touched and the official interstate border is not
being adjudicated or changed.

The stage verifies all 36 candidate archive digests; pins the report,
original candidate, QA, SOI, and raw OSM response; reconstructs full
source and coverage evidence; compares every retained logical row and
RTree entry; checks both packs' topology and MH geographic validation;
and runs five before/after coordinate regressions. The unpublished MH
candidate version stays unchanged relative to the released predecessor.
All other 27 changed pack archives are copied verbatim. The eight
unchanged packs remain referenced from the original baseline.

## Jammu and Kashmir: preserve genuine tehsils

Narbal and Beerwah overlap 19.045788599 km² in storage and 19.069457628
km² in the complete source. Neither source changes representative-point
containment. Six corroborated membership corrections are already staged;
the other 31 affected records and both tehsil polygons remain unchanged.
No arbitrary clipping.

## Rajasthan: evidence conflict, not a safe geometry replacement

The stored Rajsamand–Beawar overlap is 140.4858234 km²; complete current
OSM sources have zero positive-area overlap. However, Beawar's relation
contains two interior holes that the current flat-ring format cannot
represent directly. Replacing it with the role-aware source excludes
46 retained settlement representative points. Twenty-four of those
records have previous Census/LGD-corroborated Beawar membership.
Keep both district geometries and the reviewed memberships until
independent administrative-boundary evidence resolves the conflict.
The other 22 historical Bhim records remain explicitly unresolved.

## Other closed administrative features

The J&K hospital and both Uttar Pradesh features remain preserved because
the administrative role is not independently established. Source tags
alone do not authorize deletion.

Next: rescan the combined 36 candidate/published archives with Shapely
topology enabled and repeat the display-script gate before publication.
No release assets are uploaded by this stage.
