# Baladiya and Ghora Khera follow-up — 29 Dec 2026

The final five-ring candidate aborted before any candidate DB write. Raidih's
genuine Jharkhand counterpart was identified as pack JH place 6820. Its
home-reference gap was 0.000003866 km² and its pre-existing area without
retained local subdistrict geometry was 0.219613179 km². These are WSL
preflight observations, not publication results.

Baladiya (GJ place 3605, geometry 121) has a positive-area intersection with
another village polygon. The previous strict overlap check intentionally stops
rather than risk changing the client winner. The client sorts settlement rings
of the same place type by RTree bounding-box area, place ID, geometry ID.
Splitting an invalid polygon may reduce that area and reverse relative ordering
even if the union of repaired rings is equivalent. Do not bypass the hold.

The new read-only diagnostic obtains the actual competing owner, ring IDs,
intersection area upper bounds, original and hypothetical repaired RTree keys,
per-part overlaps and relative rank inversions. Actual lookup samples include
nearby representative points, regular grid, old edge neighborhoods and each
overlap component. The repair is simulated in a private in-memory SQLite copy.
The candidate's numeric area gate is reused, and the continuity checks and
all observed winner changes are reported. A clean sample alone is insufficient
to authorize a changed ranking; a further review is required if ranking flips.
There is no release or persistent DB modification.

## Rajasthan name follow-up

The original RJ place 20120 is stored as Ghorakhera Ka Pura at
24.2288072, 76.9048977. The LGD normalization removes spaces, so
Ghora Khera Ka Pura and Ghorakhera Ka Pura already compare identically.
Neither is an exact match in the selected LGD roster. Importantly, it contains
two distinct Ghora Khera revenue village entries:

| LGD / Census code | Subdistrict | Name |
|---|---|---|
| 104806 | Manohar Thana (681) | Ghora Khera |
| 104625 | Aklera (680) | Ghora Khera |

Official Census sources:

- District Census Handbook Jhalawar, Part B, Primary Census Abstract:
  https://censusindia.gov.in/nada/index.php/catalog/1057/download/3242/DH_2011_0831_PART_B_DCHB_JHALAWAR.pdf
  (104806 listed as Ghora Khera; PDF page 192).
- District Census Handbook Jhalawar, Part A, village directory:
  https://censusindia.gov.in/nada/index.php/catalog/1056/download/3238/DH_2011_0831_PART_A_DCHB_JHALAWAR.pdf
  (PDF pages 125 and 140, separate 104625 and 104806).
- The Census evidence corroborates both roster spellings but not the exact
  LocalTell representative point or the presence/absence of a local hamlet.
  The Census 2011 source is historical, not proof of current settlement naming.

Both previously downloaded local reference polygons and the retained
Manoharthana Tehsil pack polygon support the proposed correct subdistrict.
The read-only follow-up checks name spacing, alternate transcriptions including
Ghora/Ghoda/Gorya, the closest stored settlements, and matching local records
within 30 km across both RJ and MP. It also queries nearby OSM source names
and preserves all tags, IDs, coordinates, timestamp, and raw response digest.
A similar name, even in the correct tehsil, is not proof that the record denotes
the same revenue village. Do not drop Ka Pura or merge records without evidence.

If further independent village-level geographic confirmation is needed, Survey
of India provides Rajasthan village boundary data:
https://surveyofindia.gov.in/pages/village-boundary-data-base-of-entire-india
(link https://surveyofindia.gov.in/documents/RAJASTHAN.zip).
The National Water Data Portal also lists the Rajasthan village-boundary GeoJSON:
https://nwdp.nwic.gov.in/dataset/village-boundary/resource/fac4d409-954a-477d-8124-6607fcbd5a74.
Those datasets have not yet been downloaded, inspected or used to authorize a
change for this record. A revenue-village polygon match can establish membership,
but it may not establish a hamlet's preferred display spelling.

## Scope

Pinned published baseline, prior numeric candidate, QA and LGD review remain
unchanged. Run the new reviewer before attempting the final stage again.
No names or outlines are changed by this reviewer.
