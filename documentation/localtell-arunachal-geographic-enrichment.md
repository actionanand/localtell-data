# Arunachal Pradesh geographic enrichment experiment

**Published checkpoint (27 December 2026):** AR v5 is live in the existing [`cell-data-v3` release](https://github.com/actionanand/localtell-data/releases/tag/cell-data-v3). The maintainer verified the downloaded archive and manifest against the WSL2 candidate. The original AR v3 archive and pre-release manifest are retained in the [v3 backup release](https://github.com/actionanand/localtell-data/releases/tag/india-ar-baseline-v3). Version 4 was a local intermediate only. Device smoke testing and outstanding source-rights verification have not been independently confirmed. All 205 unresolved identities remain in the research ledger.

The sections below describe the historical QA stages, not the current release state.

Date: 2026-12-26. Branch: `feature/arunachal-geographic-enrichment`.
This is a **data-only, non-release experiment**, based on the tested v4
candidate. It is not a v5 release. The previous name-correction branch and
its outstanding 205-identity ledger are unchanged.

## Latest review checkpoint (27 December 2026)

The current conservative v5 review candidate has **2,786 place records**:
2,581 ordinary named records, 32 explicitly approximate nearby labels and
**173 administrative-area fallbacks** across 21 districts. There are zero
`Locality name unavailable` labels. All 205 original unresolved identities
remain in the research ledger. All 2,563 settlement coordinate regression
checks passed. This is not a published v5 release. The downloaded live manifest
was checked on 27 December 2026: AR is still **version 3**. A local v4
intermediate was independently rebuilt from the pinned v3 archive in WSL2
and passed 499/499 coordinate regressions; it is not a published release.
Use that local v4 candidate as the enrichment baseline, not the live v3 asset.

- [All 173 administrative-area coordinates, grouped by district](localtell-arunachal-administrative-fallbacks.md)
- [Machine-readable coordinate register (CSV)](reviews/IN-AR-administrative-area-fallbacks.csv)
- [Complete data-source inventory, download links, fingerprints and verification procedure](localtell-arunachal-data-sources.md)


## Sources and method

* PMGSY Rural Connectivity Datasets, Ministry of Rural Development (2022),
  habitation points: https://geosadak-pmgsy.nic.in/OpenData (Government Open
  Data License – India, attribution required). Archived source:
  https://github.com/datameet/pmgsy-geosadak/blob/master/data/Habitation/ArunachalPradesh.zip
  (Git blob `a7639d86e0c647894d6ee1694817fce264c6635b`).
* Local Government Directory village roster, snapshot 2026-12-08:
  https://ramseraph.github.io/opendata/lgd/. Used for inhabited rural
  village spelling, code and administrative corroboration, not coordinates.
* Overture Divisions GeoJSON, same review bbox, used **only to screen
  coordinate conflicts**, not for imported coordinates, authority labels
  or name corrections. Most of its records derive from OSM. Do not import
  Chinese hierarchy labels or foreign-country records.

For each PMGSY point, require an ASCII Latin name with positive recorded
population, unique normalized PMGSY name and unique inhabited rural LGD
name in Arunachal Pradesh. Require actual containment in the stored state,
exactly one district and one circle polygon, with both names matching LGD
after normalization of administrative suffixes. Retain the official LGD name
spelling, stored boundary labels and original PMGSY coordinate. The point
must be more than 150 m from every existing settlement representative
coordinate, outside all existing settlement polygons, have no competing
PMGSY or Overture name within 150 m, no conflicting Overture position for
the same name, and no similar existing name within 3 km (similarity >= 0.85).
Names already present or approximate-label duplicates are excluded.
All exclusions are counted in the report.

This verifies cross-dataset consistency, not field-level accuracy. PMGSY
points are historical representative habitation locations; the LGD roster
does not verify a precise coordinate. A nearest-place fallback is not an
exact address. The experiment does not invent polygons or move original
coordinates. Overture-origin Bomba and Hamatong points disagree with
same-name PMGSY points (roughly 1,837 m and 1,000 m); the Gyangkhar point
has a competing PMGSY name 68 m away. All five earlier Overture leads
remain separate review evidence, not newly imported Overture points.

## Results

| Check | Result |
| --- | ---: |
| PMGSY habitation points screened | 5,205 |
| Excluded | 3,616 |
| Additional experimental settlements | 1,589 |
| Old settlement rows / new total | 2,338 / 3,927 |
| All place rows (including administrative boundaries) | 2,561 → 4,150 |
| Existing geometry rows | 380 → 380 |
| Existing settlement coordinate regressions | 2,338/2,338 |
| New representative coordinate checks | 1,589/1,589 |
| Existing rows, schema, RTree and geometry unchanged | Pass |
| Schema-v3 geographic validator | Pass |
| Existing unit tests | 44/44 |
| New points previously more than 1 km from closest existing point | 1,170 |
| New points previously more than 5 km away | 200 |

The median distance to the previous nearest settlement point for these
additions was 2,008 m. This measures representative-point coverage at the
new sample locations, not accuracy throughout the state or verified
settlement boundaries. The experimental DB SHA-256 is
`86b17a35a00ba8716e0ddfb35910bb43afc65afc5675f5cf0c724b930028d40f`.
The existing pack version metadata is deliberately unchanged; the script
does not generate a release archive or manifest. No assets were published.

Review artifacts:

* [Candidate register](reviews/IN-AR-enrichment-experiment.csv): every added
  name, coordinate, LGD/PMGSY identifier and distance to the nearest
  previous place. These are experimental, not independently field-verified.
* [Summary and provenance](reviews/IN-AR-enrichment-experiment-summary.json):
  SHA-256s, exclusion accounting, regression counts.
* [Reproducible builder](../scripts/enrich_arunachal_habitations.py).

## Reproduce locally

Use a separate work directory and virtual environment. Keep downloaded raw
sources outside Git. Set `V4_ARCHIVE` to the tested AR v4 candidate archive
from the existing name review guide, and `OVERTURE` to the retained
Overture Divisions GeoJSON. V4 logical baseline verification uses the pinned SHA-256 of its schema and
all logical rows in pack_meta, place, place_geometry and place_geometry_rtree:
`b54f22654c02ecbcc9ce382ab5edb4841861ad4df876de74687e02142bdc7d92`.
SQLite physical page layout, compression headers and RTree shadow storage are
not part of this fingerprint. SQLite integrity, foreign keys and the RTree
are also checked. A physically different archive is accepted only when its
logical fingerprint exactly matches the reference. The report records both
the actual archive checksum and the reference archive checksum. All external
datasets remain byte-checksum pinned.

```sh
WORK=$(mktemp -d)
python3 -m venv "$WORK/env"
"$WORK/env/bin/python" -m pip install pyarrow scipy

curl --fail --location --retry 2 \
  https://raw.githubusercontent.com/datameet/pmgsy-geosadak/master/data/Habitation/ArunachalPradesh.zip \
  -o "$WORK/ArunachalPradesh.zip"
curl --fail --location --retry 2 \
  https://ramseraph.github.io/opendata/lgd/data/villages.ca1bdce689c60c25.parquet \
  -o "$WORK/villages.parquet"

"$WORK/env/bin/python" scripts/enrich_arunachal_habitations.py \
  --v4-archive "$V4_ARCHIVE" \
  --pmgsy-zip "$WORK/ArunachalPradesh.zip" \
  --lgd-parquet "$WORK/villages.parquet" \
  --overture "$OVERTURE" \
  --output-dir "$WORK/experiment"

jq 'del(.additions)' "$WORK/experiment/enrichment-report.json"
```

Before production, perform independent map checks (e.g. Bhuvan, Survey of
India village data and direct local feedback), review possible near
duplicates, sample boundary and sparse-area lookups, check attribution
in the production release documentation, and explicitly stage a versioned
release against the actual latest published AR pack. Do not publish the
experimental database directly. Continue outstanding name verification
separately; the 177 placeholders and 28 approximate names are not changed
by this experiment.

## Independent WSL2 baseline check

The v4 rebuild passed 499 coordinate regressions and all 104 repository
unit tests, but the archive checksum differed from the reference. The initial
enrichment attempt correctly stopped before adding any points. The updated
builder validates the pinned logical fingerprint instead of requiring
identical archive bytes. A local test with a VACUUM-rebuilt database and
different gzip compression succeeded, while deliberately changed names,
coordinates, polygon geometry, RTree bounds and metadata were rejected.
The WSL2 enrichment must be rerun and the resulting report checked.

### WSL2 reproduction passed

The independent rebuild successfully verified the pinned v4 logical SHA-256
and all three source archives. It reproduced 1,589 additions, 4,150 total
places, 380 unchanged geometries, all 2,338 original-coordinate checks and
all 1,589 new-coordinate checks. The local experimental database SHA-256
was `b4b2a6e2a591c9884b562673961e44785543d87a10067d907764442d9ba5353b`.
The full repository suite previously passed all 104 tests. Physical archive
hashes differ by environment; the logical baseline matched exactly.
Neither a release-ready pack nor release assets were generated.

### Independent SOI polygon cross-check

Next compare the complete 1,589-record report with the committed register
and the pinned Survey of India village polygon archive used in the earlier
name review. This read-only script verifies all candidate IDs, names,
coordinates, administrative metadata and source IDs against the register,
then checks polygon containment and distance to the matching LGD village
code. It retains different-code containment, overlapping polygons,
placeholder coverage and missing-code cases separately. No record is
automatically approved, renamed, removed or published.

Set `OUT` to the WSL2 enrichment output directory and `SOI_ARCHIVE` to
the retained original Survey of India ZIP. The source is EPSG:7755 and
pinned by checksum. Use Python with Shapely 2 and pyproj.

```sh
python3 scripts/review_arunachal_enrichment_soi.py \
  --enrichment-report "$OUT/enrichment-report.json" \
  --candidate-register documentation/reviews/IN-AR-enrichment-experiment.csv \
  --soi-zip "$SOI_ARCHIVE" \
  --output "$OUT/soi-enrichment-review.json"

jq 'del(.records)' "$OUT/soi-enrichment-review.json"
```

The register comparison and synthetic status classifications passed locally,
including rejection of a modified name. The actual polygon archive and
geospatial dependencies were not available in the cloud executor, so the
real SOI matching still needs to be run in WSL2. Polygon association is
additional corroboration, not individual field verification.

### Actual SOI verification results (all 1,589 additions)

WSL2 reproduced the exact candidate register, verified the SOI archive
checksum and examined all 5,803 source features (5,799 usable polygons).
The returned report was independently checked against every committed
candidate ID, name, coordinate, district, circle and LGD code. Report
SHA-256: `494ab0033773852c907992571517382bdaa464e23ea11a518765e5be04c934fd`.

| SOI test outcome | Count |
| --- | ---: |
| Matching village code and name contains point | 1 |
| Matching village code polygon within 150 m | 42 |
| Different named village polygon contains point | 8 |
| Matching village code polygon farther than 150 m | 1,538 |

All 1,589 LGD codes exist in the SOI archive. However, 1,502 points lie
only in polygons labelled Data Partially Available, 78 lie outside the
available SOI polygons, and only 9 lie inside named polygons. This is
not an independent confirmation of the coordinates of the inconclusive
records, nor is missing polygon coverage proof of a wrong PMGSY point.
Median distance to the same-code polygon is 1,931.50 m.

Of the 43 containing/nearby records, 41 agree on normalized name, district
and circle (one contained, forty nearby). Two require review:
Batak/Batok (row 3083, 46.65 m, spelling discrepancy) and Neuliber (row
3553, 118.35 m, district Keyi Panyor versus Lower Subansiri in SOI).

The eight explicit conflicting containing polygons are:

| Row | PMGSY/LGD name | SOI containing village |
| --- | --- | --- |
| 2582 | Bemathang Gonpa | Bomba |
| 3395 | Injan I | New Lissang |
| 3467 | Sangepo | Gano |
| 3621 | Dokne Puri | Put Milli |
| 3697 | Bongkung | Sangha |
| 3699 | Bomahapa | Tungte |
| 3713 | Tagiaraha | Phoi |
| 3818 | Sanggo | Idili |

See [per-record SOI review register](reviews/IN-AR-enrichment-soi-review.csv)
for every candidate, code, distance, name/administrative agreement and
review tier. These tiers are evidence for prioritization, not a production
approval. Recommend starting with the 41 cross-source corroborated
points for a conservative release candidate, reviewing the two close
discrepancies and eight explicit conflicts individually, and seeking
independent evidence for the 1,538 inconclusive points in batches.
Do not move coordinates to a named polygon or delete original data
without identity/location evidence. No changes to any pack or release.

### Individual discrepancy review (2026-12-26)

Two of the 43 close/containing cases are now corroborated (not field
verified). Batak is the current LGD/PMGSY spelling; the Upper Subansiri
district's village directory uses Batok and the January 15, 2026 state
Gazette also uses Batak. SOI's same-code polygon is 46.65 m away.
Neuliber's same-code polygon is 118.35 m away; the February 23, 2024
state Gazette expressly transfers Pistana from Lower Subansiri to
Keyi Panyor. Retain both candidate names, coordinates and current districts.

* [District village directory](https://uppersubansiri.nic.in/village-panchayats/)
* [January 2026 Gazette](https://printing.arunachal.gov.in/uploads/pdf/69e9c24482b1f_1776927300.pdf#page=14)
* [District reorganisation Act, 2024](https://printing.arunachal.gov.in/uploads/pdf/69dc989d61038_1776064669.pdf#page=3)

Checked name/code evidence for the eight other records. Census records
confirm village identities but are not coordinate verification. A TRAI
2023 habitation table and a USOF 2021 village list give further same-code
coordinate evidence for four of these eight: Bongkung (11.0–12.9 km
from PMGSY), Bomahapa (3.7 km), Tagiaraha (251 m) and Sanggo (9.4 km).
These historical sources are not proven independent surveys; none
justifies moving a point or overriding the SOI conflict. All eight
remain held, including Tagiaraha which exceeds the 150 m criterion.

| Updated review status | Count |
| --- | ---: |
| Cross-source corroborated (including two explained differences) | 43 |
| Held due to explicit conflicting polygon | 8 |
| Inconclusive SOI polygon coverage | 1,538 |
| Total | 1,589 |

See the [ten-record follow-up ledger](reviews/IN-AR-enrichment-soi-followup.json)
for specific IDs, coordinates, competing codes, sources and decisions.
The previous SOI CSV remains an unmodified historical audit. There is
no change to the experimental database, originals, pending name review
or published data. For a conservative future release, only consider the
43 corroborated points after final release validation.

### Additional Indian coordinate source: UDISE+ school GIS

The Ministry of Education's [UDISE+](https://www.udiseplus.gov.in/)
provides Know Your School and school GIS. A public third-party
[coordinate mirror](https://github.com/DavidChristopherNelson/india-school-coordinates)
contains GPS positions and explicit LGD village codes and names in the
sample schema (lgdvillageId, lgdvillName), allowing a bulk, same-code
cross-check. The full compressed file is approximately 156 MB; the
script streams it without expanding the approximately 962 MB CSV.
The mirror's redistribution license has not been established, and
school locations are not village centers. Use only as supplementary
review evidence; do not commit the raw dataset, contact information,
or import school coordinates into a release. Prefer the official
portal for manual confirmation and verify permitted reuse before
any production data integration.

Set WORK to an existing or fresh review directory outside the repository.

```sh
mkdir -p "$WORK"
curl --fail --location --retry 2 --progress-bar \
  https://github.com/DavidChristopherNelson/india-school-coordinates/releases/latest/download/schools_india_with_coords.csv.gz \
  -o "$WORK/schools_india_with_coords.csv.gz"

python3 scripts/review_arunachal_enrichment_schools.py \
  --candidate-register documentation/reviews/IN-AR-enrichment-experiment.csv \
  --schools "$WORK/schools_india_with_coords.csv.gz" \
  --output "$WORK/arunachal-enrichment-school-review.json"

jq 'del(.records)' "$WORK/arunachal-enrichment-school-review.json"
```

The script checks all 1,589 additions, filters to operational rural
Arunachal schools, uses the explicit same LGD village code, and checks
normalized village name, district and Haversine distance. The 150 m
threshold is for corroboration only; metadata differences and farther
or missing school records remain separately recorded. It saves the
source/register checksums and only necessary village/school identifiers
and distances, not contact details. Syntax and four synthetic
classification cases passed. The actual school dataset has not been
downloaded or tested in the cloud. No database, state boundary or
release asset is modified.

### Actual UDISE+ school review results (2026-12-26)

The WSL2 report completed all 1,589 candidates. Its supplied register SHA-256
matches the committed candidate register byte-for-byte
(`b1294905e7ef36e962520a64a61b391273c9ab4429b18607e5aa66953b7c3a7a`).
Every report ID, village code, name, district, circle and candidate
coordinate was matched to the original register, every school classification
was recomputed from the returned evidence fields, and all results were
joined with the previous SOI register. The school archive itself was not
available for independent checking in the cloud. Report SHA-256:
`bc99b064ec38740c7c5c6cd49ede1c76b09cfef4a210848c979e1018fc30c271`.
The source archive SHA-256 recorded by the WSL2 script is
`2b9bf4940da8f1a376c8a01f6f3c697ee0acb386eec24af6c9a90e07bea2b6fc`.

The source reported 4,266 Arunachal school rows, of which 2,721 are
usable operational rural schools with village identities and coordinates.
The remainder were excluded: 1,507 not operational/rural, 35 missing
village identity, and three invalid/outside-bbox coordinates.

| School result | Count |
| --- | ---: |
| Same village code, name, district; school within 150 m | 122 |
| Same code, school within 150 m; metadata difference | 1 |
| Same code, school farther than 150 m | 418 |
| No same-code school | 1,048 |

Eight of the 122 strict matches were in the prior 43 corroborated records.
The other 114 are from the 1,538 previously inconclusive SOI records, all
inside SOI polygons marked Data Partially Available. Their nearest strict
same-code school distances range from 0.23 m to 147.37 m (median 66.64 m).
The eight explicit SOI conflicts have no same-code school evidence and
remain held. A lack of school evidence does not disprove any candidate.

The sole school metadata discrepancy (Deriya, row 2839, LGD 262460)
has a same-name, same-code school 99.73 m away under Capital Complex
Itanagar rather than Papum Pare. The official [Capital Complex district
website](https://itanagar.nic.in/about-district/) explains its separate
administrative jurisdiction, which includes Naharlagun, within Papum
Pare. The [2011 Census village directory](https://censusindia.gov.in/nada/index.php/catalog/180/download/370/DH_2011_1204_PART_A_DCHB_PAPUM_PARE.pdf#page=165)
confirms Deriya in Naharlagun, code 262460. Keep the candidate's current
name and Papum Pare district; count this as another corroborated locality.

Six of the 114 strict school matches have historical SOI metadata
differences. Current LGD spelling is retained for Duginalo (historical
Doginalo, code 262823), New Thamlom (historical New Thamlom(Simrang),
264088), and Sasum (historical Sasum I, 264174). These are supported
by matching codes in the older Census village directories; Sasum II
has a distinct code. Migo-Jara, Yakha and Miya retain Keyi Panyor because
the 2024 state Gazette transfers their circles from Lower Subansiri.
Do not change original candidate coordinates or names. References are
recorded in the follow-up ledger.

| Combined decision, without duplicates | Count |
| --- | ---: |
| Prior SOI corroborated candidates | 43 |
| Newly corroborated by strict school proximity | 114 |
| Deriya administrative discrepancy resolved | 1 |
| Total corroborated for candidate review | 158 |
| Pending: same-code school farther than 150 m | 406 |
| Pending: no same-code school | 1,017 |
| Held: explicit SOI polygon conflict | 8 |
| Total pending/held | 1,431 |
| Overall total | 1,589 |

Of the 406 remaining same-code school cases, 95 have a same-name/district
school between 150 and 300 m, 86 between 300 and 500 m, 84 between 500 m
and 1 km, 135 farther than 1 km, and six with no exact normalized name
and district match. Prioritize the first 95 for manual checks without
relaxing the 150 m rule automatically.

The [combined school review ledger](reviews/IN-AR-enrichment-school-followup.json)
partitions all 1,589 existing candidate IDs without duplicating or
committing raw school records/identifiers/coordinates. Schools are
not settlement centers; source independence and redistribution terms
remain unverified. This same-code-only review did not screen other-code
schools nearby. The 158 are prioritized for a future conservative
candidate, not approved for production; source rights and any remaining
coordinate conflict screens must be checked before release.
All earlier candidate, SOI and name-review ledgers are unchanged.
No database or publication was modified.


## SOI village-point snapshot review (27 December 2026)

The [separate village-point archive](https://github.com/ramSeraph/indian_admin_boundaries/releases/download/villages/SOI_VILLAGE_POINT.geojsonl.7z)
was available even though the LGD village-boundary release lacks Arunachal Pradesh
and the official catalog did not offer its village-boundary product.
The archive contains 576,430 India features, including 3,424 Arunachal
points (state code 12 or exact normalized state name). Its SHA-256 is
`e09ce17545cf0a546ca7523c44ca0e245a69b5be8592f62f9fc3fb4c40a6651e`;
the filtered GeoJSONL SHA-256 is
`b23d346138ea3733d001b851d2f6fffed97a42d44e3d122c6b9388fa90393043`.
The archive is approximately 19 MB. Source listing indicates CC0, but
underlying source redistribution terms and provenance must be confirmed
before publishing a derived pack. Do not commit raw data.

The strict review uses current LGD names, historic SOI district codes,
existing administrative polygons, prior review ledgers, PMGSY and
Overture conflict checks, and a 150 m threshold. It screens duplicates,
similar names within 3 km and conflicting nearby names. No threshold
relaxation, old-coordinate movement or wholesale source replacement.

| Result | Count |
| --- | ---: |
| PMGSY candidate points cross-checked successfully | 62 |
| Already corroborated of those 62 | 14 |
| Newly corroborated PMGSY candidates | 48 |
| Combined PMGSY candidates including the previous 158 | 206 |
| PMGSY candidates still pending or held | 1,383 |
| New SOI/LGD source candidate rows screened | 92 |
| New villages independently matched to PMGSY | 2 |
| New villages with SOI and LGD support only (hold for further evidence) | 23 |
| Other new candidate rows held | 67 |
| Original unresolved record identities with nearby SOI points | 27 |
| Existing approximate labels supported again, unchanged | 6 |
| New approximate-label proposal | 1 |
| Conflicting or insufficient original-record matches held | 20 |
| Original unresolved records without a SOI point within 150 m | 178 |

Beyong (East Kameng, Bameng ADC, LGD 262098) and Patum (Upper Subansiri,
Daporijo Hq, LGD 263144) are the two separately corroborated new villages.
Rang, Lachong, Jime, Dasi, Lebri and Tagur retain their existing approximate
labels. Daba Gamlin (record 2046, LGD 263553, 27.01 m away) is proposed only
as `Approximate nearby: Daba Gamlin`, replacing the v4 placeholder
`Locality name unavailable` in the review candidate. This does NOT establish
the original settlement identity; all 205 historical unresolved records
remain in the original ledger. The `currentDisplayName` field in the new
evidence report comes from that historical ledger and can differ from the
local v4 candidate placeholder. Examples of conflicts include Chulyu versus
Khompu Nyoli and Sime versus Aohali; do not silently overwrite these.

### Verified conservative review database

A non-release database was built with 206 existing experimental PMGSY
points plus Beyong and Patum (208 additions in total), and the one
approximate-label proposal. It passed schema-v3 validation, SQLite
integrity and RTree checks, all 2,338 old settlement coordinate regressions
(same record and method), and all 208 new coordinate lookups. It contains
2,769 places and 380 geometry rows. Existing English names, all existing
coordinates, geometry and pack metadata are unchanged; the sole old-row
change is the explicitly marked approximate label. Tests do not establish
continuous-area accuracy or field verification. No release asset was
generated, published or uploaded. The original experimental register,
school ledger and unresolved identity ledger remain intact.

Saved evidence:
- [Village-point review](reviews/IN-AR-enrichment-soi-village-points.json)
- [Conservative candidate test results and addition IDs](reviews/IN-AR-enrichment-conservative-candidate.json)
- Review script: `scripts/review_arunachal_soi_points.py`
- Candidate staging script: `scripts/stage_arunachal_soi_point_review.py`

To reproduce, use a free-space-appropriate work directory and the pinned
inputs from earlier sections. The point review accepts `--archive`,
`--points` (filtered GeoJSONL), `--baseline` (uncompressed v4 DB),
`--lgd`, `--pmgsy`, `--overture`, `--register`, `--name-ledger`,
`--school-ledger` and `--output`. To filter the archive, stream its
GeoJSONL member and retain complete original lines whose properties
have integer `lgd_state_code == 12` or whose `state` string normalized
by stripping whitespace and uppercasing equals `ARUNACHAL PRADESH`.
Verify both archive and extract hashes before proceeding.
Create the review database using:

```bash
python3 scripts/stage_arunachal_soi_point_review.py \\
  --baseline "$BASELINE_DB" \\
  --register documentation/reviews/IN-AR-enrichment-experiment.csv \\
  --school-ledger documentation/reviews/IN-AR-enrichment-school-followup.json \\
  --soi-review documentation/reviews/IN-AR-enrichment-soi-village-points.json \\
  --output-dir "$REVIEW_OUTPUT"
```

The output directory must not exist. The stage uses the pinned v4 logical
hash and hashes of the three reviewed inputs. No nationwide archive is
needed to regenerate this candidate from the committed review evidence.
Future review: the 23 SOI/LGD-only candidates first, then the 1,383 PMGSY
pending/held records and the original 205 identity records, prioritizing
the 20 conflicts and the previously documented close school cases. Before
release, verify underlying dataset permissions, source independence
(including the previously supplied school report) and any remaining
cross-source coordinate conflicts. Preserve historical evidence and keep
all uncertain names explicitly approximate or unavailable.


## TRAI and GeoNames follow-up (27 December 2026)

Downloaded in the review workspace (no local workstation paths or full source
archives committed): [TRAI, Recommendations on Improving Telecom
Infrastructure in Northeastern States of India, 22 September 2023, Annexure II](https://trai.gov.in/sites/default/files/2024-09/Recommendations_23092023.pdf)
(approximately 15 MB) and [GeoNames India archive](https://download.geonames.org/export/dump/IN.zip)
(approximately 15 MB, snapshot dated 26 December 2026).

TRAI PDF SHA-256: `e94b28999b4b52545389ea5ae216a4da96f29aaa1cf91c33e7af5f3043e31528`.
GeoNames ZIP SHA-256: `be0baa789c9179335203aa5db6e3c3050efbdbb96b3e3da94d1f9de37ce4b471`.
GeoNames attribution: [GeoNames](https://www.geonames.org/) under CC BY 4.0.
TRAI paragraph 3.5 identifies DoT LSA coverage records as the annexure's
source; they are not guaranteed individually surveyed village centroids.
[TRAI website copyright policy](https://www.trai.gov.in/website-policy)
requires permission for material reproduction. This review does not
redistribute the annexure or use any TRAI name or coordinate as a new
pack record; the report records only candidate IDs, decisions, derived
distance and page/serial references. No permission is assumed.

The TRAI extraction reproduced all 2,834 sequential Arunachal annexure
records (PDF pages 137–275). 2,015 contained parseable decimal coordinates
in the review bounding box and names; the remaining 819 were excluded
(including missing, unparsed or out-of-range coordinates). No automatic
DMS repair or coordinate guessing. Exact normalized names, matching
census village code/current LGD code and subdistrict code, current
administrative polygon agreement, one reference row per code, a 150 m
threshold and absence of competing nearby reference names were required.
The eight previous explicit SOI polygon conflicts remain held.

| TRAI decision | Count |
| --- | ---: |
| PMGSY register records reviewed | 1,589 |
| Corroborated | 25 |
| Previously corroborated among those | 8 |
| Newly corroborated | 17 |
| Held due to distance or other conflicting evidence | 353 |
| No same-code/name/circle reference | 1,211 |
| SOI-only candidates reviewed | 23 |
| SOI-only candidates corroborated | 0 |
| Original identity records with a nearby reference (context only) | 12 |

GeoNames yielded 451 populated-place points in Arunachal Pradesh, using
country IN and GeoNames admin1 code 30, within the review bounding box.
Only populated-place feature types and exact normalized ASCII names
were used for matching, with unique name, current polygon agreement,
150 m proximity and no competing reference names. Of the 1,589 PMGSY
candidate records, 8 had names but failed the other checks; 1,581 had
no matching name. None of the 23 SOI-only candidates received a match,
and no original unresolved identity record received a nearby point.
Source independence has not been established for either dataset.

### Updated conservative review candidate

Added the 17 newly corroborated *existing PMGSY register coordinates*
to the prior 2,769-place review candidate (no TRAI coordinates imported).
The resulting DB contains 2,786 places: 2,561 v4 records plus 225
additional places (223 PMGSY register points and 2 previously corroborated
SOI/PMGSY villages). The single earlier approximate label is unchanged.
All previous rows, schema, metadata and 380 geometry rows are unchanged.
Validation passed: 2,546 previous settlement coordinate lookups plus
17 new coordinate lookups, SQLite integrity, RTree and schema-v3 checks.
No release files generated or uploaded.

- [TRAI comparison decisions](reviews/IN-AR-enrichment-trai-review.json)
- [GeoNames comparison decisions](reviews/IN-AR-enrichment-geonames-review.json)
- [Expanded candidate validation](reviews/IN-AR-enrichment-trai-candidate.json)
- Scripts: `scripts/review_arunachal_trai.py`,
  `scripts/review_arunachal_geonames_enrichment.py`,
  `scripts/stage_arunachal_trai_review.py`.

The two source-review scripts require the pinned inputs from earlier
sections; use `--help` for parameters. The TRAI script requires
PyMuPDF for table extraction. The expanded candidate can be reproduced
without downloading TRAI or GeoNames again, from the previously staged
review database and the reviewed register and TRAI decision report:

```bash
python3 scripts/stage_arunachal_trai_review.py \\
  --previous-candidate "$PREVIOUS_REVIEW_DB" \\
  --register documentation/reviews/IN-AR-enrichment-experiment.csv \\
  --trai-review documentation/reviews/IN-AR-enrichment-trai-review.json \\
  --output-dir "$REVIEW_OUTPUT"
```

The destination must not exist. Reviewer checks the previous candidate's
logical SHA-256 and review/register checksums.

Further work: 1,366 PMGSY candidates remain pending/held, all 23
SOI/LGD-only candidates remain pending, and all 205 original unresolved
identities are retained. A count of records is not a count of unique
verified settlements across all source registers. The 12 new TRAI
nearby-reference leads should be considered manually, not automatically
assigned names. Source rights, independent corroboration and final
coverage/accuracy review still gate a production v5 release. The live AR v3 release, local v4 candidate and prior evidence remain intact.


## Targeted placeholder display review (27 December 2026)

The expanded 2,786-place review database contained 176
`Locality name unavailable` rows and 29 prior approximate labels.
This pass specifically reviews all 176 placeholder rows without changing
the 2,581 ordinary named records or the 29 earlier approximate labels.
Every placeholder coordinate was checked against the stored geometry:
all 176 lie inside one matching state, one matching district and one
matching level-6 administrative polygon. No existing named settlement
in the candidate with the same district and circle is within 150 m;
26 are within 1 km, 47 more are within 3 km, and 103 have none within
3 km. Do not expand the 150 m reference threshold just to add names.

### Further evidence

The UDISE+ third-party school-coordinate mirror was downloaded and
checked in the review workspace (about 156 MiB compressed). The source
is [india-school-coordinates v1.0](https://github.com/DavidChristopherNelson/india-school-coordinates/releases/download/v1.0/schools_india_with_coords.csv.gz),
archive SHA-256
`2b9bf4940da8f1a376c8a01f6f3c697ee0acb386eec24af6c9a90e07bea2b6fc`,
matching the earlier reported archive. Out of 4,266 Arunachal school
rows, 2,759 are operational/rural, 2,724 include a village code and name,
and 2,720 also have usable coordinates inside this pass's bounding box
(26.5–29.6 N, 91–97.6 E). School coordinates are not village centres.
Use only as context; source independence and redistribution permissions
are not assumed. No raw school archive, school locations or identifiers
are committed.

For the 176 targets, the overlapping 150 m lead counts were: SOI 14,
PMGSY 12, TRAI 6, school 5 and named Overture 1. Existing GeoNames review
had no nearby original-identity leads. The five school-reference cases
are records 1518, 1722, 1743, 2037 and 2042. Hold circle conflicts,
competing village names and insufficient single-source leads. In
particular, Jigaon's LGD circle differs from the stored circle (1518);
1743 and 2037 have multiple different named references, and the nearby
school for 2042 is insufficient to determine the settlement identity.
The original 205 unresolved identities remain in the original ledger.

Three placeholders have a sufficiently corroborated **approximate**
named-vicinity label (not an exact name of the original feature):

| Record | Label | Primary reference distance | Context |
| --- | --- | ---: | --- |
| 1722 | Approximate nearby: Talomriktak | 25.85 m (school) | LGD 262978, prior Bhuvan address, PMGSY same name at 448.48 m, [Arunachal state planning order confirms name and Taliha circle](https://www.arunachalplan.gov.in/wp-content/uploads/2026/03/Horticulture-Order-for-additional-allocation-of-Rs.-55.00-lakh-during-CFY-2025-26.pdf); not a settlement-centre distance |
| 1879 | Approximate nearby: Tamen | 105.97 m (SOI) | LGD 265022, Bhuvan address, PMGSY 175.80 m and school 174.17 m support name as context outside threshold |
| 2012 | Approximate nearby: Jibaying | 85.22 m (PMGSY) | LGD 262826, SOI similar spelling JIBA-AYING 216.25 m away in same circle, context only |

The primary matching reference is within 150 m and in the same current
administrative polygon; farther same-name or variant references are
context only, never treated as within the threshold. No exact original
identity is asserted. Other possible names are held where independent
coordinate confirmation, matching LGD identity, or conflicting-name
resolution is lacking. The evidence report includes the source decision
and references for every original placeholder.

### Administrative display fallback

For the remaining 173 records, use the verified unique circle name
prefixed by `Administrative area: `. Example: record 19 now displays
`Administrative area: Etalin Circle`, not a claimed settlement name.
The name field is used for backwards compatibility, while coordinates,
place type, district, circle, state, ID, all geometry, spatial indexes,
lookup priority and existing labels remain unchanged. Consequently older
clients can still show a settlement type alongside the explicitly marked
administrative area; it is an area-level fallback, not a village identity.
Avoid treating these labels as confirmed settlements in future enrichment.
A future client can render the prefix separately if desired.

| Display-name category | Before this pass | After this pass |
| --- | ---: | ---: |
| Ordinary named records (not all independently verified) | 2,581 | 2,581 |
| Approximate nearby name | 29 | 32 |
| Administrative area fallback | 0 | 173 |
| Locality name unavailable | 176 | 0 |
| Total | 2,786 | 2,786 |

The new non-release review database passed schema-v3 validation, SQLite
integrity, RTree integrity, preservation of all 380 geometry rows, and
all 2,563 settlement coordinate regressions (same returned ID and
method). All 176 target coordinates return their own new display
label. All 176 changed rows were former placeholders; no existing
named record was changed. No non-Latin-script letters remain in the
place names. The 205 original identities remain unresolved and recorded:
this pass improves the display, not exact settlement identity accuracy.

- [Per-record placeholder display mapping](reviews/IN-AR-placeholder-label-review.json)
- [Candidate verification report](reviews/IN-AR-placeholder-label-candidate.json)
- `scripts/review_arunachal_placeholder_labels.py` (pinned source review)
- `scripts/stage_arunachal_placeholder_labels.py` (pinned mapping and prior DB)

Rebuild the verified display candidate without downloading the source
archives again by using the prior staged 2,786-place candidate and
the committed mapping:

```bash
python3 scripts/stage_arunachal_placeholder_labels.py \\
  --candidate "$PREVIOUS_REVIEW_DB" \\
  --mapping documentation/reviews/IN-AR-placeholder-label-review.json \\
  --output-dir "$REVIEW_OUTPUT"
```

The output directory must not exist. This is still a review-only
database and does not produce a release asset. Before v5 publication,
check all derived-source rights and validate any client display changes.
Published v3, the local v4 candidate, all previous ledgers and the original
unresolved identity register remain intact. Continue trying to identify original settlement
names, prioritizing the held source conflicts and the area fallback rows.
Do not delete an original record, invent a village name, or silently
convert administrative area fallback to an exact settlement label.


## Independent WSL2 reproduction and v5 QA packaging (27 December 2026)

The maintainer's fresh live manifest confirmed AR is still v3, with the pinned
original AR archive SHA-256. The local v4 intermediate was rebuilt (499/499
coordinate regressions). WSL2 then independently reproduced the conservative
enrichment (2,769 records, 2,338 old and 208 new checks), the TRAI follow-up
(2,786 records, 2,546 previous and 17 new checks), and the placeholder-label
review (2,563/2,563 coordinate checks, 176/176 target rows returned). All
2,786 records and 380 geometry rows match the independently reviewed logical
SHA-256 `4857ee67400f3e9ef1b6aad544143105af6726efa858e53b1b0fe8697d0deada`.
SQLite file bytes can differ between environments; the logical digest is
identical and each local physical checksum is verified by its own report.

The maintainer requested targeting **v5 directly** (v4 remains an unpublished
intermediate). [The v5 QA packager](../scripts/package_arunachal_enriched_v5.py)
requires the pinned v3 live archive and manifest, validated review database,
review report and matching logical checksum. It copies the database and
changes only `pack_meta.pack_version` from 4 to 5. It compares the entire schema
and every table, including RTree shadow rows, audits labels, runs the geographic
validator, checks the gzip round trip and updates only the AR manifest entry
and generation timestamp. No assets are uploaded and the catalog is unchanged.

```bash
# WORK refers to the temporary directory holding the reproduced candidate.
# Obtain fresh live assets, not the intermediate v4 manifest.
LIVE=$(mktemp -d)
gh release download cell-data-v3 --repo actionanand/localtell-data \
  --pattern manifest.json --pattern AR.db.gz --dir "$LIVE"

python3 scripts/package_arunachal_enriched_v5.py \
  --release-dir "$LIVE" \
  --candidate "$WORK/final/AR-review.db" \
  --candidate-report "$WORK/final/candidate-report.json" \
  --output-dir "$WORK/ar-v5-qa"

jq . "$WORK/ar-v5-qa/package-report.json"
```

The QA package test passed with v5 metadata and logical SHA-256
`6b5ef9b859b541c924ec91a3ad969b92b91d2f02a73dd8c148419ac850414c6f`.
Negative checks rejected an incomplete review result, a mismatched candidate
file hash and a changed live pack version. Etalin Circle (28.763645,
96.2347403) returned `Administrative area: Etalin Circle`; a Guwahati sample
outside AR was rejected. No production release is claimed: the QA package
report retains `releaseReady: false` and records that source-rights/provenance
review, device update/display verification, maintainer approval and a fresh
live baseline recheck remain necessary.

All 173 administrative fallbacks are in the [coordinate register](localtell-arunachal-administrative-fallbacks.md).
There are no records with the literal `Locality name unavailable`, but the
205 original identities (173 administrative and 32 approximate) remain
unresolved as exact settlement identities. Do not confuse a display fallback
with field-verified place identity.


### WSL2 v5 QA package checkpoint

The maintainer reproduced the v5 QA package on the pinned live v3 manifest.
Its logical SHA-256 matches the package test above, all 2,786 places and 380
geometry rows match, and the package report confirms 0 unavailable-name
placeholders and unchanged non-AR manifest entries. The WSL2 archive SHA-256
is `96d0fff5b85e87483b09909424e513c89e37558a792ee43b5dddedd131f3cee6`;
DB file SHA-256 is `38e08bd8df61c744b96d24998c1ed2aa44852c3c7d8702612794baf3f653f1d9`.
Physical hashes may differ from other builds, while logical content matches.
The source manifest SHA-256 is
`a4c0a658d7c6b726615d0657b72eceaaa1c59175b717da92d55579b24169e38f`.

See [v5 data attribution and outstanding publication checks](localtell-arunachal-v5-attribution.md).
The current Android source compares installed and remote versions numerically,
so a v3 installation can detect v5 without receiving v4. This is a code
review, not an on-device smoke test. The original SOI endpoint could not be
independently accessed to confirm upstream terms; the mirror explicitly
lists the specific village point asset as CC0. Maintain the source-rights and
on-device verification gates rather than declaring production clearance from
a QA checksum. No release or configured pack version has been changed.

### Published AR v5 checkpoint

The maintainer uploaded the attribution notice, AR archive and manifest on 27 December 2026 and downloaded them again. The two live asset comparisons returned no differences. The manifest entry reports version 5, compressed bytes 407480, uncompressed bytes 1290240, archive SHA-256 `96d0fff5b85e87483b09909424e513c89e37558a792ee43b5dddedd131f3cee6`. The original v3 archive SHA-256 is `e2d5c185cf142b2459633d3692a91cf8a7f861b65ba04f4059816ba3fc42fab1`. Other pack entries were preserved from the checked source manifest. Configured AR pack version is now 5. The QA report remains a historical review report, not proof of on-device validation or legal clearance. Retain the verified live assets, remote v3 backup, and committed decisions; temporary local copies can be removed after confirming the remote backup. The 173 administrative fallbacks and 32 approximate labels are not exact verified settlement identities.
