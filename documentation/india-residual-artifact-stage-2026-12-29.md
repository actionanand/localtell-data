# Residual polygon safety: first verified stage (2026-12-29)

The maintainer ran all eight removal-safety tests successfully (Shapely 2.2).
The new safety review SHA-256 is
`a66f1f730e96b6de017f4fd29ec9e295fe269e638200393440b4a1be5a639bd0`.
It uses the pinned published manifest, original residual-source report and
SOI reference in the previous safety document.

## State gate findings — no batch deletion

| Pack | Combined gate loss (km²) | Loss inside own SOI (km²) | Grid loss points inside own SOI | Own settlement representative loss |
|---|---:|---:|---:|---:|
| KL | 1.725451573 | 0.241536745 | 28 | 0 |
| TN | 2.163402579 | 0.062140384 | 4 | 0 |

The TN loss covers 2.000618357 km² inside KL SOI and 0.100643531 km² inside
AP SOI; one Kerala representative, Urambu (KL 6939), no longer passes the
hypothetical TN gate but still passes Kerala's canonical gate. KL loss
covers 0.470772795 km² inside TN SOI and 1.013142581 km² inside KA SOI.
These are diagnostic areas, not newly surveyed borders. Zero loss at
settlement representatives alone does not guarantee coverage at arbitrary
GPS coordinates. Do not remove all 21 level-4 rings as a batch. The next
read-only review calculates both individual and worst-case combined loss,
including intersections with neighboring canonical gates and independent
SOI references. It never authorizes deletion.

## Five verified standalone lower-level artifacts

| Pack | Place ID | Ring ID | Exact open OSM way | Label |
|---|---:|---:|---:|---|
| KL | 9361 | 214 | 1338782420 | Ward 12, Kokkur West, Alamkode Grama Panchayath, Malappuram District |
| MH | 33932 | 159 | 552902324 | T |
| MH | 33933 | 160 | 557753708 | R/C |
| MH | 34016 | 243 | 980672957 | R/C |
| MH | 34155 | 382 | 1534912041 | R/N |

Every listed object is a single invalid ring with exact open OSM
administrative level-6 source geometry. None contains a settlement
representative or contributes legitimate hierarchy coverage in the reviewed
stored data. No same-name relation was returned by the earlier query
(which is **not** proof that no relation or real ward exists). R/N has four
stored assignments (MH 464,1511,1512,33166); they are unchanged. The
standalone area artifacts, not geographical settlements or ward data in
OSM, are removed from the local staged database. Actual ward coverage
completeness remains a separate issue.

The staging script checks input and raw-source hashes again, confirms
identities and repeats containment/assignment checks. Its reused exact
logical-table comparison allows only the five listed objects, their rings
and RTree entries and pack version changes. No state gate, settlement row,
settlement geometry, representative coordinate or assigned label may change.
Target and control lookup outputs must be equal. Failure prevents publication
of a candidate directory. This stages KL v7 and MH v6 only, with 34 manifest
entries identical and a separate review bundle.

## Complete relations

The source query returned full outer member chains:
- TN Sathakkudi (9628858): two valid rings, 63 and 54 vertices. Original
  invalid source way 692646793 is a relation member. Existing named node
  and relation-like peer 22444 must be examined, not blindly duplicated.
- HR Vatika City (3730390): one valid ring, 34 vertices. Original invalid
  open source way 280717584 is a member. Preserve settlement.
- HR Gurgaon (3577685): one valid ring, 885 vertices. Original invalid
  open source way 754492375 is a member. Several same-name objects exist;
  check which owns the complete relation before replacing or deduplicating.

Source hashes: Sathakkudi
`67abe08a20aa760e10c25e3fef8b144853c9cbf26c298becc7d498363b9ee7fe`;
Vatika City
`c188524da4c11d95619a7775aaca5d8dfa26588701d9206882e7de1f11ffe93a`;
Gurgaon
`d5dc96370071390355dadd6cc98d7122f66ee62f80d5c68470b7e2f3c513ebe0`.
Overpass source timestamp reported: 2026-12-28T20:36:08Z.
Source URLs: https://overpass-api.de/api/interpreter and
https://www.openstreetmap.org/relation/9628858,
https://www.openstreetmap.org/relation/3730390,
https://www.openstreetmap.org/relation/3577685.
The follow-up verifies raw member data, source closure and quantized geometry,
compares source and peer geometry (full and historical simplification), and
reports representative containment changes. A valid relation does not by
itself prove that the existing settlement labels and coordinates are correct.

All 21 state rings, 3 relational cases, 46 other unconfirmed invalid rings,
distinct coincident records, and exact duplicate groups are otherwise
unchanged. No release publication is performed by either script.
