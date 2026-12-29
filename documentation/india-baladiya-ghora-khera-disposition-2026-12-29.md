# Baladiya lookup continuity and Ghorakhera name disposition

The WSL diagnostic and both regression tests passed. The diagnostic report
`baladiya-ghora-khera-review.json` is pinned by SHA-256
`7bd757876cb9ce4934762b17f8c7c475247fa7312eb567212324d531f0cc289a`.
See the preceding follow-up documentation for the Census, LGD and geographic
source URLs. The review still targets the unpublished numeric candidate.
No publication has been performed.

## Baladiya: preserve both existing records

- GJ 3604, valid ring 120, representative 23.09342467181447,
  69.60901411277106.
- GJ 3605, invalid ring 121, representative 23.09173015,
  69.60275705897138.
- Both records have exactly identical non-ID and non-coordinate fields:
  bilingual name બળધિયા (Baladiya), village, Bhuj Taluka, Kutch, Gujarat, IN-GJ,
  no admin level. Neither is a confirmed redundant representation.
- The three serialized parts have zero angular union loss and gain (GEOS
  floating-point overlay, conservative area calculation), and the original
  ring continuity check passed. The valid neighbor ring is not replaced.
- Only one competing village ring intersects, ring 120, with an overlap
  upper bound of 0.545657 square metres. Relative sorting by RTree box
  area inverts only for the third repaired part (776).
- 1,105 lookup coordinates tested, 14 ID switches, all 3604 -> 3605. The
  displayed fields are unchanged; this is not a claim that every internal
  identifier or representative coordinate is unchanged at every query point.
  Both records, representative coordinates and valid ring 120 are retained.
- The nearby OSM snapshot includes a Baladiya node 6754188200 and multiple
  residential ways with the same Gujarati and English name, postal code
  370427, sector notes (e.g. 763979976 Sector 1, 763979975 Sector 2).
  This corroborates a village represented by several residential areas.
  The report uses centers/tags, not exact source polygon geometries; no
  sector labels are assigned to stored records. Source:
  https://www.openstreetmap.org/node/6754188200,
  https://www.openstreetmap.org/way/763979976 and
  https://www.openstreetmap.org/way/763979975.
  LGD village 506907 corroborates the village identity (see prior report).

The updated staging gate is narrow: it checks the exact review hash, re-runs
the diagnostic before writing and against the actual staged DB, requires the
same full diagnostic result including the 14 precise coordinates and winner
pairs, and confirms both old and new changed winners are polygon hits.
Only the approved same-display pair is allowed. Any unrelated overlap, lookup
change, coverage loss, altered displayed field or changed evidence aborts.
The general overlap guard has not been relaxed for arbitrary same-name records.

## Rajasthan

OSM node 8221520041 maps exactly to RJ place 20120 (24.2288072, 76.9048977)
with name Ghorakhera Ka Pura and place=village:
https://www.openstreetmap.org/node/8221520041.
OSM has no alternate spelling tag on that node in the captured response.
The nearest name-variant pack records are Gorya Khera (8.88 km) and
Goraya Khera (21.09 km), both distinct mapped places, also corroborated by the
nearby OSM response; the two exact short Ghora Khera records in the pack
inventory are more than 219 km away. The local Census/LGD name Ghora Khera
(104806, Manohar Thana) is plausible but not a demonstrated exact revenue
village identity for this point; the other Census entry is 104625 in Aklera.
The nearby Salya Khera and Balbatpura records, roughly 1.29 and 1.62 km away,
are consistent with the locality but do not establish a name equivalence.
Keep the entire OSM-derived display name; change only its verified tehsil to
Manoharthana Tehsil. No name merge, fuzzy LGD code assignment, deletion or
spacing change is authorized. The raw nearby response is checked against
the recorded response digest and timestamp in staging, and the exact node
identity and spelling are recorded with the candidate.

## Verification

The five-ring stage still preflights all CG/GJ/RJ cases, checks both correct
MP counterparts, updates only five verified Rajasthan subdistrict fields,
and performs exact DB logical diffs, state gate preservation, full geographic
validation, deterministic gzip and source hash checks. Any pre-existing
coverage gaps remain documented. Run the updated stage with
`--baladiya-review "$RUN/baladiya-ghora-review/baladiya-ghora-khera-review.json"`.
The raw `nearby-osm.json` from the same review must remain alongside it.
A fresh 36-pack validation is required before publication.
