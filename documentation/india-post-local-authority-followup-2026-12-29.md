# Post-local-authority follow-up

The checksum-pinned candidate manifest is
`7c55bde0705dec7ced844b94d9fba9393161e32eaf57309a41e781d408d75eac`.
The complete Shapely-enabled screening reports 36/36 packs,
313,608 places, 13,445 geometry rows, zero geometry findings,
zero FK violations and zero outside-state representative exceptions.
The subsequent Han/Bopomofo display scan passed for all 36 packs.
These checks do not certify the current geographic hierarchy or complete coverage.

## Scope, not raw flag hunting

The 613 targeted rows contain 49 name-review rows and 564 hierarchy-review rows.
The latter include 322 role flags and 245 spatial flags with three rows in both
subcategories. The role flags include the 41 already-corrected civic objects:
the legacy screening rule marks administrative levels other than 4/5/6.
These flags are not a reason to undo verified civic roles. The current evidence
contains 62 stored settlement overlap groups (238 group memberships; some
settlements are in both a district and subdistrict group). The largest groups
are Rajasthan Rajsamand/Beawar (46) and JK Narbal/Beerwah (37).
There are eight distinct coincident-coordinate groups, previously retained
pending identity verification. No new deletion is approved.

The 49 name findings include 26 retained local China/Chinna-type names,
10 previously reviewed named camps, nine numbered Kerala localities,
one other unresolved numeric label in Gujarat, two legacy-name flags and the
previously reviewed independent Dahagram name. They are not a reason to
change verified local names. Uncertain labels remain preserved.

## Narbal membership, no boundary modifications

The source district website lists Narbal and Beerwah as separate tehsils:
https://budgam.nic.in/tehsil/

The district's signed rural revenue-rate schedule, section 8 Tehsil Narbal,
printed pages 34–35, gives named localities under Narbal:
https://cdn.s3waas.gov.in/s31141938ba2c2b13f5505d7c424ebae5f/uploads/2023/01/2023010755.pdf

The previously reviewed official-directory LGD snapshot (May 25, 2026,
commit d43ab199f27e472f64f88d291a7cf9511aa899ed) independently identifies
these village memberships in Budgam district, subdistrict code 6813
(Narbal). Stored points lie in both existing Narbal and Beerwah polygons.
The older spatial reference places them in Beerwah; preserve that conflict
as a boundary-vintage discrepancy rather than clipping either polygon.

| Place ID | Existing display name | LGD village code |
|---|---|---|
| 686 | kawoosa Khalisa | 425 |
| 3974 | Narbal | 421 (Nar Bal) |
| 4210 | Yarigund | 423 |
| 4212 | Chewa | 629 |
| 4513 | Gund I Khalil | 422 |
| 4642 | Kawoosa Khalisa | 425 |

The official schedule uses spelling variants for Chewa and Gund I Khalil.
Only the exact current records with the independently matching roster
identity and current containment checks are eligible. Preserve both
representations of Kawoosa Khalisa, every name and coordinate, and the
remaining 31 overlap cases. Do not assume a name similarity or neighbourhood
suffix alone proves membership. Previously corrected Wadwan is not edited.

## Kerala Ward 18 administrative representative

ID 9375, geometry 228, Ward 18 Changaramkulam Town, retained its level 6
metadata because the administrative representative failed the own/parent
containment test. All other previous checks passed. Its ward polygon is
99.9576% within the named gram panchayat. Recheck exact identity, valid
stored geometry, existing revenue owners, and the one previously affected
settlement (1440). Preview a point strictly inside the intersection of
the ward, retained parent panchayat, Malappuram, Ponnani, canonical
Kerala gate and pinned SOI reference. Verify actual client ring hits.
Only if those checks succeed change this administrative representative
and level 6 to level 10. No settlement coordinate or ring may change.
If no verified interior candidate is available, preserve the prior row.

Both packs are already cumulatively staged at their next version.
Preserve their existing candidate versions, all other archives byte-for-byte,
and compare every logical table including RTree shadows. Verify same
lookup winner at changed points and ward settlement, with only the
approved Narbal membership changes in lookup text. No upload.

## Next focused read-only owner review

The follow-up inspector uses the same manifest and current evidence to
inventory 62 overlap groups; for four unusual administrative owners
(UP 5135 and 5230, MH 34191, JK 4712) and the four owners from the two
largest groups, it measures stored topology, SOI intersection,
affected/assigned settlements and alternatives. It retrieves the exact
same-name OSM ways and relation tags with local bounding boxes, recording
raw source responses. A request error is explicitly an unknown source,
not evidence of absence. No complete relation geometry, hole handling,
village boundary authority or removal is asserted by this review.
The existing 22 historical Bhim membership cases remain explicit.

Tests protect the Narbal roster/containment identity, missing parent,
unauthorized field/geometry updates, and the synthetic ward interior.
Production candidate checks must be run on WSL with Shapely and the
exact hash-pinned inputs. No release is published by either script.
