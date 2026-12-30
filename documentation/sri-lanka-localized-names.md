# Sri Lanka Tamil and Sanskrit localized names

## Scope and publication

This review stages two schema-1 names-only sidecars for each of the nine
published Sri Lankan province packs from `country-lk-v1`. The canonical
schema-3 pack IDs, place IDs, English values, administrative assignments,
coordinates and geometry remain unchanged. Empty subdistrict fields remain
absent. All sidecar country metadata is explicitly `LK`. The country catalog
candidate adds only the localized-name discovery pointer for LK; the Indian
catalog (72 offers), Indian geographical manifest and every other country
entry are unchanged. No catalog activation or release is performed by staging.

| Province | Pack | Places | Fields per language |
|---|---|---:|---:|
| Western | LK-1 | 1035 | 3105 |
| Central | LK-2 | 1469 | 4407 |
| Southern | LK-3 | 639 | 1917 |
| Northern | LK-4 | 755 | 2265 |
| Eastern | LK-5 | 280 | 840 |
| North Western | LK-6 | 585 | 1755 |
| North Central | LK-7 | 323 | 969 |
| Uva | LK-8 | 988 | 2964 |
| Sabaragamuwa | LK-9 | 907 | 2721 |
| Total | | 6981 | 20943 |

The initial review contains 41,886 localized fields. In Tamil, 14,538
are source-backed: 13,996 repeated official administrative labels and 542
individual settlement labels. The remaining 6,405 Tamil fields and all
20,943 Sanskrit fields are provisional, requiring linguistic review.
Source-backed means that the name has documented geographical evidence; it
does not mean that a native speaker has reviewed every entry.

## Sources and attribution

* Survey Department of Sri Lanka / OCHA, [Sri Lanka administrative
  boundaries](https://data.humdata.org/dataset/cod-ab-lka), structured trilingual
  administrative workbook (CC BY-IGO 3.0).
  The workbook includes province, district, divisional-secretariat and
  grama-niladhari names. The exact province and district identity is required
  for official name selection. Twelve district suffixes truncated in the
  source are restored without modifying their proper names. Lower-level
  same-name, same-district entries supply spelling hints only, not proof of
  the settlement's geographic identity. The government Department of Census
  and Statistics [administrative table](https://www.statistics.gov.lk/abstract2021/CHAP1/1.2)
  was also inspected; its legacy-font PDF text was not used for automatic
  spelling extraction. Workbook SHA-256:
  `ceadc08ca75b63ed4d7434bcadbbf0281e6172106e89dd98a3189665abd3250a`.
* © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
  ODbL 1.0; [Geofabrik dated Sri Lanka extract](https://download.geofabrik.de/asia/sri-lanka/sri-lanka-261229.osm.pbf).
  SHA-256:
  `76a7e6ab4b98d6d1ef0195156a8e1abfa654f215d08c0c38401841505d2a5098`.
  The extractor records uniquely matching OSM nodes with exact canonical
  name or English name, matching place type and point distance <=30 metres.
  The snapshot provides 669 matching nodes, including 541 usable exact Tamil
  names and 231 Sinhala labels (some nodes have both). Of the 541 Tamil labels,
  406 occur in the Northern Province. Source node IDs and coordinates are
  preserved in evidence. No way/relation or fuzzy match is promoted.
* [Elephant Pass road-sign photograph](https://exploresrilanka.lk/northward-bound-elephant-pass/?pdf=4074#page=1)
  documents ஆனையிறவு; the rule is restricted to the exact Kilinochchi
  town identity and coordinates.
* [Anuradhapura Sanskrit dictionary entry](https://www.wisdomlib.org/definition/anuradhapura)
  supports a historical stem, but not necessarily the exact modern city.
  अनुराधपुरम् is therefore provisional; historical or religious names
  are never assigned to modern entities solely because of a similar spelling.

The compact derived evidence is in `config/sri-lanka-name-evidence.json.gz`;
SHA-256 `c1bfa64f1f62ea6b665a8937f1c3825a0bede1693ba9b61391cf41add158bec3`.
Retain the original source attributions and applicable licenses when
redistributing this evidence or the resulting localized names. The
dated source extract itself is not committed. The extraction program
`scripts/prepare_sri_lanka_name_evidence.py` is deterministic and can
regenerate the evidence using the pinned workbook and PBF, with Python and
openpyxl; see its command-line help.

## Naming policy

Tamil uses attested local Tamil labels before conversion from Sinhala or
Roman spelling. This preserves Sri Lankan Tamil usage, including
யாழ்ப்பாணம், கொழும்பு, பருத்தித்துறை and திருகோணமலை, rather than
mechanical English readings. Native Tamil and Sinhala evidence is scoped to
the matching place; weaker hints and Roman-only conversions remain generated.
Northern and Eastern fallback rules handle locally corroborated Tamil
name endings, but do not establish that every spelling is correct.

Sanskrit uses Devanagari with explicit halants wherever the native
pronunciation requires them. Do not blindly add a Sanskrit grammatical
ending or rely on Hindi schwa deletion. When an authentic Sanskrit name is
attested for the same geographical entity it is preferred; no modern LK
settlement Sanskrit spelling is promoted to verified in this review.
Otherwise use the native Tamil or Sinhala pronunciation when supplied,
falling back to the canonical Roman spelling. Tamil ழ has no exact
classical Sanskrit equivalent, and Sinhala vowel distinctions, aspiration
and prenasalized sounds may require approximation. Those cases remain
provisional. Preserve all meaningful numerical, directional and
administrative qualifiers; no English alphabet is permitted in the
localized display fields. No additional name or transliteration is
appended in parentheses unless it is part of a source qualifier.

## Verification and release gate

`scripts/stage_sri_lanka_languages.py` checks exact pinned parent
manifests and catalog, schema and country, input checksums, all IDs and
fields, candidate reconstruction, SQLite integrity, archive hashes and
sizes, field review rows, script and numeric preservation, all 18
distinct pack/language combinations, and the country pointer change.
Use its `--verify-dir` option to validate a review bundle. The 18
sidecars passed these checks and 87 locally available localized-name
regression tests passed (14 new). The actual Android client was not
executed for this candidate. Before activation, independently verify the
live parents again, upload and verify the 18 unchanged archived assets,
then activate the LK catalog and country discovery pointer together.
No India catalog update or geographical database release is needed.
