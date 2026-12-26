# Arunachal Pradesh English-name review

**Published checkpoint (27 December 2026):** AR v5 is live in the existing [`cell-data-v3` release](https://github.com/actionanand/localtell-data/releases/tag/cell-data-v3). The maintainer verified the downloaded archive and manifest against the WSL2 candidate. The original AR v3 archive and pre-release manifest are retained in the [v3 backup release](https://github.com/actionanand/localtell-data/releases/tag/india-ar-baseline-v3). Version 4 was a local intermediate only. Device smoke testing and outstanding source-rights verification have not been independently confirmed. All 205 unresolved identities remain in the research ledger.

The review stages below are historical. For the live package and release verification see [geographic enrichment](localtell-arunachal-geographic-enrichment.md).

Unlike other India packs, AR is being reviewed for English-only names (not native
text plus romanization). Retain all existing English names, and never substitute
a nearby settlement as an exact identity or transliterate a Chinese exonym as a
guessed Indian name. Separately approved nearby labels must be explicit.
Use exact OSM feature identity and Indian government/locality references; older
Census references may use historical district boundaries.

The reviewed AR v3 archive has 2,562 place records. The historical fourth pass approved 38
native-only locality names and two verified mixed-script names, 240 district field repairs (157 Dibang Valley, 82
Upper Siang, 1 Upper Subansiri), and removal of one conflicting level-5 boundary
(ID 2356) and only its geometry/index entries. District assignment requires the
stored Indian state, district and matching circle polygons to contain the point.
Existing English locality names, state extent, other geometry, and pack metadata
must remain unchanged. This is not a change to the published state boundary.

## Latest v5 review checkpoint (2026-12-27)

The subsequent conservative enrichment and placeholder-display candidate has
2,786 records: 2,581 ordinary named, 32 approximate nearby labels and
**173 administrative-area fallbacks** across 21 districts (zero unavailable-name
placeholders). The original 205 exact identities remain unresolved. None of
these area labels asserts an exact village name. The review-only v5 candidate
is not published. A fresh download of the live manifest on 27 December 2026
confirmed AR remains **version 3**; the local intermediate v4 candidate
was rebuilt in WSL2 and passed all 499 coordinate regression checks. The v4
candidate has not been uploaded. All earlier evidence is unchanged.

- [Complete administrative-area coordinate register](localtell-arunachal-administrative-fallbacks.md)
- [CSV of all 173 original coordinates and boundary IDs](reviews/IN-AR-administrative-area-fallbacks.csv)
- [Sources, actual download locations, reference maps and checksums](localtell-arunachal-data-sources.md)
- [Latest geographic enrichment and validation history](localtell-arunachal-geographic-enrichment.md)

## Historical v4 preparation checkpoint (2026-12-26)

This section supersedes the historical pass counts below.

| Item | Count |
| --- | ---: |
| Original name identities requiring review | 246 |
| Exact approved English names | 41 |
| Approved explicitly approximate English labels | 28 |
| Total approved display names | 69 |
| Reviewed but unresolved | 85 |
| Bhuvan review not completed | 92 |
| Remaining non-Latin names | 177 |
| Total identities without exact verification | 205 |
| District repairs | 240 |
| Removed conflicting administrative boundary | 1 |
| Preview places / geometry rows | 2561 / 380 |

The cumulative mapping is [IN-AR-v3-review.json](../config/name-corrections/IN-AR-v3-review.json).
The repository [pending-review ledger](reviews/IN-AR-v3-pending-review.json)
contains all 205 outstanding identities, including the 28 accepted approximate
labels that still need exact verification. The ledger is research-only: the
source names and candidate observations must not be used as app display names.
The complete raw reports and screenshots are separate evidence archives; the
ledger records relevant observations, candidate distances, notes and available
screenshot fingerprints, not the screenshot images or complete raw datasets.

The latest validated preview passed 41 unit tests and the geographic validator.
The original AR v3 archive is the pinned baseline. See the v4 candidate section below for the subsequently approved placeholder
policy and validation. No release upload has been performed.

## Generate an isolated preview (no publication)

From the repository root:

```sh
AUDIT="${AUDIT:-$(mktemp -d)}" # choose a persistent review directory for later reuse
BASE="$AUDIT/arunachal-baseline-v3"
OUT="$AUDIT/arunachal-review-latest-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BASE"
gh release download cell-data-v3 --repo actionanand/localtell-data \
  --pattern manifest.json --pattern AR.db.gz --dir "$BASE" --skip-existing
python3 scripts/apply_arunachal_review.py \
  --release-dir "$BASE" \
  --mapping config/name-corrections/IN-AR-v3-review.json \
  --output-dir "$OUT"
jq '{records,districtCounts,nameChanges,pendingRecords,pendingFields,releaseReady}' \
  "$OUT/review-report.json"
```

Choose a fresh output directory for each run. The source archive hash, source
row identity, spatial containment, all remaining rows/indexes and SQLite
integrity are checked. The review produces `AR-review.db`, a report and
`unresolved-names.json`; it deliberately produces no release manifest or gzip.
At the current checkpoint expect 2,561 rows (one removed non-settlement boundary), 69
corrected display names (41 exact, 28 approximate) and 177 pending non-Latin name records. Both mixed-script
records are corrected by retaining their existing verified English suffix.
No release asset, catalog version, or client code changes are made.

## Continue review

Check exact coordinates and OSM object tags for each unresolved record. Seek
official corroboration from government village lists, Census, Survey of India
or other appropriately licensed sources. Record original row identity, coordinates,
OSM object, and evidence for each approved English name. Do not guess. The two mixed-script records have now been resolved. All remaining candidates
require identity review before changing the original name.
Use the original v3 archive as the immutable baseline for the next mapping.
Before any v4 release, satisfy the separate publication checklist below, including
complete Unicode audit and coordinate/border regression tests. Verify unchanged
English names and geographic data. Publish only after separate review and authorization.

Example preview lookup (actual coordinates from the review):

```sh
python3 scripts/test_locality_lookup.py "$OUT/AR-review.db" \
  --lat 28.1991962 --lon 94.7163471
```

Automated tests:

```sh
python3 -m unittest discover -s tests -p 'test_arunachal_review.py'
```

## Open PMGSY habitation reference (second pass)

Attribution: Ministry of Rural Development, 2022. PMGSY Rural Connectivity
Datasets, https://geosadak-pmgsy.nic.in/opendata/, Government Open Data License -
India (https://data.gov.in/government-open-data-license-india). Mirror:
https://github.com/datameet/pmgsy-geosadak. Verified archive Git blob
`a7639d86e0c647894d6ee1694817fce264c6635b`.

The reference archive contains 5,205 habitation points. In the 228-record first
preview, 82 unresolved coordinates had a reference point within 500 metres.
A nearby point is not evidence of identity by itself: some names are already
represented by a different English-named feature, and some sources disagree.
The second pass adds 12 corroborated native-only names and preserves the
existing English suffix of two mixed-script names (Pistana and Bidak).

Use the following read-only candidate report to continue verification. The
report includes nearby already-English settlement rows and any English record
with the same PMGSY name nearby, helping prevent duplicate or false renames:

```sh
curl --fail --location --retry 2 \
  https://raw.githubusercontent.com/datameet/pmgsy-geosadak/master/data/Habitation/ArunachalPradesh.zip \
  -o "$AUDIT/arunachal-pmgsy-habitation.zip"
python3 scripts/review_arunachal_pmgsy.py \
  --database "$OUT/AR-review.db" \
  --pmgsy-zip "$AUDIT/arunachal-pmgsy-habitation.zip" \
  --output "$OUT/pmgsy-candidate-review.json"
```

No new names are automatically applied by the candidate report. No source
geometry or population counts are imported into the LocalTell database.


## Third pass: corroborated names

The second preview had 214 unresolved names, with 73 PMGSY candidates within
500 metres and 126 within 2 km. Counts indicate candidate coverage, not verified
settlement identity. Five additional names were independently reviewed:

| Row | English name | Evidence |
| --- | --- | --- |
| 101 | Gapo | Exact OSM Latin alias, PMGSY 798 m, Shi Yomi village list and TRAI village table |
| 247 | Henkar | Exact OSM English tag; TRAI locality reference |
| 624 | Labukar | Exact OSM Lebukar, PMGSY Libukar 184 m, official Monigong village list and VVP census code 263367 |
| 1697 | Lish | Explicit FNVA crosswalk Licuo to Lish, PMGSY 22 m, Census Dirang village list |
| 1941 | Dukum | Exact OSM Dakum, PMGSY Dukum 36 m, Census code 265164 |

The mapping retains original row identities and references. Evidence with
different spellings requires manual review, not an automatic closest-point
replacement. The validator checks the pinned evidence source, distances,
explicit crosswalk or exact OSM alias, and rejects a nearby existing record
with the proposed name. No remaining unresolved record is deleted or guessed.


## Fourth pass: Survey of India candidate review

Reference: https://nwdp.nwic.gov.in/dataset/village-boundary/resource/e47e23ab-7f6a-432a-8218-aa7e778e170c
(Survey of India via National Water Data Portal, EPSG:7755; archive SHA-256
`1eaa54b0b4e2ec9813d569d1ef50de98dd89ed9a38d4f25a63b03b1dd32a02db`).
The user reviewed 5,803 features (5,799 valid polygons). All 205 containing
polygons were placeholders, with four points outside. The named-polygon
search found 82 records with a common nearby name in PMGSY, but only 32 had
the same nearest name in both datasets; eight of those already had nearby
English-name records. Even the remaining 24 are candidates, not exact
identity matches. No nearest village name is applied automatically.

Three additional names were reviewed with specific identity evidence:
Rachrath (exact OSM alias and IWAI/CWC reports); Lhatsa Gompa (exact OSM alias
and GeoNames same-circle reference 1.65 km away); Talung Dzong (GeoNames
78 m away, historical/ICAR map evidence and corresponding native name).
GeoNames is a corroborating gazetteer rather than an official Indian source.
The latter two use a manually reviewed gazetteer evidence method, not
nearest-point replacement. No geometry or other rows are modified.

## Fifth pass: historic OSM names

The user queried 206 pending locality records; 14 yielded Latin-script
historical candidates, 192 yielded none, and no request failed.
Ebalin (row 360) is accepted as a historic hamlet name: versions 1–5 of OSM
node 5187607459 show the same original name, and version 6 retains the English
alias. The 2006 Mathun Valley expedition map and Indian Lepidoptera catalogue
independently record the name. This is not a claim that Ebalin is the official
Census spelling (nearby Abali is Census code 265919). The validator requires
consistent history, same-object coordinates within 25 m, two external references
and no nearby existing English duplicate. Other candidates are withheld:
conflicting names, duplicate same-name objects, unverified aliases, distant
namesakes, or potentially Chinese romanization. Expected review: 41 corrected
names, 205 pending. No release assets are generated.

## Sixth pass: BharatMaps visual review (2026-12-26)

The supplied review archive recorded 33 attempted rows; one additional row
(1503, Sede) had screenshot evidence but no saved result. The 205 source
identities and geographic fields match the fifth-pass baseline. Four CSV rows
had an extra field, six had the invalid status PNO_RESULT, and one had
PMANUAL_REVIEW. These are review-file issues, not source database changes.
After normalizing the review copy and recovering the extra evidence:
28 manual reviews, 6 no-result attempts, 171 pending. No additional exact
identity is established. The 41 accepted name mappings and 240 district
corrections continue to be the only approved changes.

The following names are prioritized, not approved corrections. Distances
are approximate metres from the original row to PMGSY point and decoded
BharatMaps cursor position respectively.

| Row | Candidate | PMGSY / map distance (m) | Required follow-up |
| --- | --- | ---: | --- |
| 1845 | Tapo | 27 / 30 | Verify original hamlet identity; Census code 263679, Daring, documented in state Gazette and Census. |
| 1507 | Lelung | 37 / 50 | Verify Richukrong vs Seppa HQ and same settlement. |
| 1862 | Saku | 35 / 63 | Verify current Basar/Koyu circle and district; SOI code 263821. |
| 2011 | Lebri | 24 / 78 | Confirm original hamlet identity; TRAI table records Baririjo, code 263286. |
| 1728 | Bogne | 50 / 109 | Verify circle and river/boundary; nearby Bokjingboktemara is distinct. |
| 1503 | Sede | 63 / 116 | Recovered map evidence; verify original point, not nearby Jollang. |
| 2050 | Tagur | 32 / 133 | Verify original hamlet and actual settlement dot. |
| 1553 | Rang | 44 / 206 | Distinguish hamlet from nearby village and verify boundary. |
| 1998 | Lipusi | 43 / 316 | Search pin is not the actual settlement; verify identity. |

Official geographic references for further review (confirm name and area,
not an explicit crosswalk from original OSM name):
- Tapo: https://censusindia.gov.in/nada/index.php/catalog/6441/study-description
- Tapo, state Gazette: https://printing.arunachal.gov.in/uploads/pdf/6a21264300bff_1780557379.pdf#page=101
- Lebri, TRAI: https://www.trai.gov.in/sites/default/files/2024-09/Recommendations_23092023.pdf#page=164

Additional review blockers:
- Conflicting names: 1464 Bulu/Dulung/Pointong/Upper Malau; 1969 Aguli/Emuli/Immuli;
  2037 Talo/Tala/Upper Tallo; 2333 Rahung/Khoitam; 1964 Yuron/Ayeso.
- Distant displayed locations: 1977 Taloni, 1863 Tabi Ripo, 1780 Balapu II,
  1607 Betchiling, 2020 Lubrang, 2029 Broksarthang, 1984 Alonung.
- Locator only: 19 Chengele/Tralin, 361 Ediya, 1834 Ipilin, 2024 Chengele.
- Wrong map area or apparent layer conflict: 1458 Aliney (143 km),
  1818 Ajupu (137 km NIC), 1962 Apako (127 km NIC).
- No usable result: 1970, 849, 1701, 797, 1651, 1910. Screenshot for 1701
  uses filename prefix 1710; visible search matches 1701.

Geohash and DIGIPIN consistency checks confirm coordinate encoding, not feature
identity. The screenshot locator pin can differ from the settlement dot.
Navigate to the original coordinate first, record separate candidates with
their own codes/screenshots, verify administrative containment and obtain
same-feature evidence before applying any rename. Use a CSV parser/writer
rather than manually inserting commas. No map screenshots or map-derived
geometry are imported or distributed here. The existing release gate and
name evidence rules remain unchanged; no review candidate is promoted to
the approved mapping and no release assets are generated.

## Sixth pass: LGD corroboration and explicitly approximate nearby labels

LGD snapshot: https://ramseraph.github.io/opendata/lgd/ (observed 2026-12-08).
Attribution: Local Government Directory, Government of India; archive maintained
by ramseraph. The village roster Parquet SHA-256 is
`ca1bdce689c60c251a34f59e7a52c53098552d16ce57239a47e8a63a05dd018c`.
The roster contains 5,491 Arunachal Pradesh villages in 27 districts, but
does not contain coordinates. Of 205 remaining rows, 41 have PMGSY candidates
within 150 m; 30 have a matching LGD village name and district (including four
rows with multiple such matches). These counts are not exact identity matches.

The user approved four explicitly approximate nearby labels:

| Row | Display label | LGD code | PMGSY distance | Additional evidence |
| --- | --- | --- | --- | --- |
| 1845 | Approximate nearby: Tapo | 263679 | 27 m | Bharatmaps marker ~30 m |
| 2011 | Approximate nearby: Lebri | 263286 | 24 m | Bharatmaps marker ~77 m |
| 2050 | Approximate nearby: Tagur | 263429 | 32 m | Bharatmaps marker ~133 m |
| 1937 | Approximate nearby: Dasi | 263061 | 75 m | SOI named polygon 20 m away |

The marker distances are computed from recorded pointer geohashes; the SOI
distance is from the reviewed polygon report, not a new polygon calculation
by the apply script. LGD district and subdistrict must match the reviewed
row (case, spaces and punctuation normalized), and the script recomputes
PMGSY and Bharatmaps distances from the stored coordinates. The script
rejects an unqualified display name, conflicting source names or administrative
identities, and an existing nearby English record with the same name.
The underlying original settlement identity is still unverified for these four
records. Keep the explicit approximate wording as part of the name; it does
not imply exact settlement identity or change the coordinate, geometry or
resolution method. Lelung and Bogne remain withheld pending further review.

Expected review summary: 45 English display-name changes (41 previously
reviewed names plus four approximate labels), 201 remaining non-Latin rows,
205 outstanding exact identities including the four approximate labels,
240 previously reviewed district corrections, and releaseReady=false.
The original published AR v3 archive remains unchanged. Geographic validation
and the 28 unit tests passed. No release assets were generated.

Re-run the review with a fresh output directory:

```sh
python3 scripts/apply_arunachal_review.py \
  --release-dir "$BASE" \
  --mapping config/name-corrections/IN-AR-v3-review.json \
  --output-dir "$AUDIT/arunachal-review-lgd"
```

## Seventh pass: four explicitly approved nearby labels with administrative discrepancies

The user subsequently approved the following four additional **approximate**
labels. LGD confirms the nearby village name and code; PMGSY reference points
and Bharatmaps pointer geohashes independently place the nearby candidate
within 150 m of the original record. This does not establish the identity of
the original feature or a change of administrative jurisdiction.

| Row | Display label | LGD code | PMGSY | Bharatmaps | Administrative discrepancy |
| --- | --- | --- | --- | --- | --- |
| 1507 | Approximate nearby: Lelung | 262013 | 37 m | 50 m | Seppa HQ vs Richukrong Circle, East Kameng |
| 1728 | Approximate nearby: Bogne | 262908 | 50 m | 109 m | Segi Gusar Circle vs Taliha ADC, Upper Subansiri |
| 1862 | Approximate nearby: Saku (Lower Siang) | 263821 | 35 m | 63 m | Lepa Rada / Basar ADC vs Lower Siang / Koyu EAC |
| 1503 | Approximate nearby: Sede (Pakke Kessang) | 261974 | 63 m | 116 m | East Kameng / Seppa HQ vs Pakke Kessang / Pizirang Veo Circle |

The explicit administrative-conflict review method requires recorded user
approval, a matching record of the discrepancies, the same geographic evidence
checks and the approximate prefix. Where districts differ, the nearby village's
LGD district is included in the display label. The original district, circle,
coordinates and geometry are not modified by these four name changes. The
regular approximate-name method still rejects administrative conflicts.
Distances to map pointer geohashes are approximate and do not prove that the
source feature is the named settlement.

Latest review: 49 English display-name changes (41 reviewed names and eight
approximate labels); 197 remaining non-Latin names; 205 original settlement
identities remain unresolved, including all eight approximate labels.
The geographic validator passed for 2,561 places and 380 geometry rows;
all 32 unit tests passed. The previous 240 district corrections and one
conflicting boundary removal are retained. Existing English names remain
unchanged. This is review-only; releaseReady remains false.

Re-run from the original AR v3 release baseline with a fresh output directory:

```sh
python3 scripts/apply_arunachal_review.py \
  --release-dir "$BASE" \
  --mapping config/name-corrections/IN-AR-v3-review.json \
  --output-dir "$AUDIT/arunachal-review-lgd-2"
```

## Eighth pass: Aguli (Bhuvan contextual review)

Row 1969 is explicitly approved as `Approximate nearby: Aguli`.
The original point is (28.7733786, 95.8573956), Anini Circle, Dibang Valley
(after the previously reviewed district correction). PMGSY habitation
15852 is at (28.773333, 95.857222), 18 m away. LGD village code 265950
confirms Aguli in Anini, Dibang Valley. The district's official panchayat
roster lists Aguli under Matoli:
https://dibangvalley.nic.in/mipi-anini-alinye-panchayat/.
The official school directory is
https://dibangvalley.nic.in/public-utility-category/schools/.

The user's Bhuvan screenshots show a Matoli school label, not an exact Aguli
settlement marker. They provide administrative-area context only; no map-derived
Aguli coordinate or distance is claimed. The contextual review exception is
restricted to this explicitly approved record, checks the pinned LGD and PMGSY
identities and a 25 m PMGSY distance limit, and preserves the approximate prefix.
The normal second geographic source requirement remains unchanged for other records.

Latest review: 50 English display-name changes (41 exact-name review changes,
nine approximate labels), 196 remaining non-Latin names and 205 original
settlement identities still unresolved. All 35 tests and the geographic validator
passed (2,561 places, 380 geometry rows). The prior 240 district corrections and
one conflicting boundary removal are retained. No existing English name or
additional geometry is changed. This is review-only; releaseReady remains false.

Re-run using the original AR v3 baseline and a fresh output directory:

```sh
python3 scripts/apply_arunachal_review.py \
  --release-dir "$BASE" \
  --mapping config/name-corrections/IN-AR-v3-review.json \
  --output-dir "$AUDIT/arunachal-review-bhuvan-1"
```

## Ninth pass: Bhuvan reverse-address session, ten approved nearby labels

The user approved ten nearby labels from the first Bhuvan review session.
The supplied CSV contained 54 completed records and one partial record (1854).
The supporting screenshots show Bhuvan's reverse-address results, not independently
measured village points. We cross-checked the displayed addresses against the
pinned PMGSY point dataset and LGD village roster. Distances below are calculated
from the original point to the PMGSY point, not to a Bhuvan label or landmark.

| Row | Original name | Approximate nearby label | LGD code | PMGSY distance |
| --- | --- | --- | --- | --- |
| 1464 | 浦当 | Bulu | 261736 | 7 m |
| 1780 | 吴旁 | Balapu II | 262581 | 28 m |
| 1553 | 元吉 | Rang | 262015 | 44 m |
| 1607 | 白则林 | Betchilling | 261755 | 45 m |
| 1693 | 马尼堆 | Lachong | 261702 | 62 m |
| 1797 | 苏 | Khompu Nyoli | 264909 | 70 m |
| 1663 | 新地卡 | Tetong | 266314 | 97 m |
| 1779 | 科提普 | Gotopu I | 262610 | 104 m |
| 1458 | 阿米里 | Awali (132 Km) | 266047 | 119 m |
| 1533 | 绒囊堆错 | Mukuthing | 261790 | 146 m |

The display prefix remains `Approximate nearby: ` for every row. The official
LGD spelling is used, with normalized punctuation and Roman numeral case for
Gotopu I and Balapu II. Reviewed aliases from PMGSY and Bhuvan are recorded.
The distinct circle assignments for Bulu (Nafra EAC vs Nafra ADC) and Balapu II
(Toru Circle vs Sagalee ADC) are explicitly recorded and user-approved for
approximate display only. No administrative assignment is changed.
All ten have matching district names and no duplicate nearby English settlement
with a matching reviewed alias. Screenshot filenames and SHA-256 hashes are
recorded for traceability; the screenshots themselves are not distributed.
The review method requires explicit approval, recorded source names, same district,
explicit circle-discrepancy approval, matching search coordinates, a screenshot
fingerprint, and a recomputed PMGSY distance no greater than 150 m. It does not
assert that a Bhuvan reverse address identifies the exact original settlement.

Updated review: 60 English display-name changes (41 exact-name review changes,
19 approximate labels); 186 non-Latin names remain, and 205 original identities
remain unresolved including the approximate labels. All 41 tests and the
geographic validator passed (2,561 places, 380 geometry rows). Prior district
corrections and boundary removal are retained; no additional geometry or
existing English name changes. Review only; releaseReady remains false.

Re-run using the original AR v3 baseline and a fresh output directory:

```sh
python3 scripts/apply_arunachal_review.py \
  --release-dir "$BASE" \
  --mapping config/name-corrections/IN-AR-v3-review.json \
  --output-dir "$AUDIT/arunachal-review-bhuvan-2"
```

## Tenth pass: second Bhuvan reverse-address session

The second supplied archive contains the same 142-record input, 50 completed
CSV entries (25 context-only, 25 unresolved), one incomplete row (1970), and
50 screenshots. All completed IDs and original coordinates match the review
input. Row 1927's CSV corrects the spelling of the original subdistrict
"Tarak Lengdi Cicle" to "Tarak Lengdi Circle"; the stored original is retained.
Nine candidates are approved as approximate nearby labels, based on the
Bhuvan address screenshot, registered LGD village, and the pinned PMGSY
point no more than 150 m from the original coordinate.

| Row | Original name | Approximate nearby label | LGD code | PMGSY distance |
| --- | --- | --- | --- | --- |
| 1860 | 塔克 | Jime | 263683 | 72 m |
| 1863 | 利旁 | Tabi Ripo | 263820 | 24 m |
| 1897 | 布仁 | Dupu (Including Cheying Camp) | 263416 | 109 m |
| 1927 | 昂吉 | Lolcee | 265646 | 136 m |
| 1928 | 塔林 | Tabyer | 265621 | 126 m |
| 1939 | 康格 | New Riddi | 263239 | 119 m |
| 1940 | 来林 | Uli | 263238 | 74 m |
| 1943 | 阿布马里 | Haring Kamsar | 263003 | 87 m |
| 1964 | 柯委 | Youron | 265949 | 126 m |

The same review method and distance limit apply. All nine display names are
prefixed with `Approximate nearby: `. Four reviewed name variants are added
to the explicit alias allowlist: Jime/Zime, Tabi Ripo/Tabiripo, Dupu (Including
Cheying Camp)/Dupu, and Youron/Yuron. LGD confirms Jime in Leparada (Lepa Rada)
and Youron in Anini (original metadata says Anini Circle). Tabi Ripo is
registered under Koyu EAC whereas the original record says Kora Circle.
The latter discrepancy is retained; no jurisdiction reassignment is made.
New Riddi and Uli are listed in LGD under Segi Gusar Circle, the original
subdistrict, while Bhuvan uses Gussar. Recorded external candidate coordinates
are distant (e.g. Tabi Ripo ~11,234 m, Tabyer ~4,258 m); they are not treated
as independent matching geographic points. PMGSY proximity and Bhuvan
reverse-address context are not proof of exact settlement identity.
Screenshot fingerprints are recorded, not the images themselves.

The other 41 completed records remain pending. The following 16 have PMGSY
reference candidates, but the matching name is beyond 150 m or candidates
conflict: 1854 Bini (1500 m), 1879 Tamen (176 m), 1880 Paga Hapa (333 m),
1882 Raibalo (191 m; Ballo II and Ballo I are closer but different),
1913 Aohali (208 m), 1933 Tadin (873 m), 1938 Ngudar (786 m), 1947 Ahmali
(no matching cached point), 1948 Kronli (Kronli HQ 1547 m), 1951 Kronli
(Kronli HQ 1422 m), 1962 Apako (262 m), 1963 Akobe (1247 m), 1965 Grinli
(1319 m), 1966 Etalin (Etalin HQ 1371 m), 1967 Punli (933 m), 1968 Emiya
(703 m).

The remaining 25 lack a nearby candidate in the cached PMGSY report:
1859 Kotaria, 1887 Talomlati, 1888 Jachep, 1899 Tagur, 1910 Pinjoli,
1911 Dhaula, 1914/1915 Durgteng, 1916 Phulgang, 1918 Bongpo,
1919 Nyukmadung, 1935 Tadin, 1946 Ihinli, 1949 Imu Pani, 1950 Aoli,
1952 Yengapumbu, 1953 Pasi, 1954 Iduchuli Kata Tapat Kapang,
1955/1956/1958 Arudo, 1957 Maktin, 1959/1960 Ahokali and 1961 Apako.
Repeated reverse addresses do not establish individual settlement identities.

The new review contains 69 English display-name changes (41 exact-name review
changes, 28 approximate labels), 177 remaining non-Latin names, and 205
unresolved original identities including the approximate labels. Geographic
validation passed (2,561 places and 380 geometries), as did all 41 unit tests.
Exactly nine names differ from the previous review, with identical coordinates,
administrative metadata, geometry, and spatial indexes. The publication gate
remains closed. Of the 177 remaining, 85 are previously reviewed but unresolved
and 92 have not completed the Bhuvan review. Resume at record 1970.

Re-run using the original AR v3 baseline and a fresh output directory:

```sh
python3 scripts/apply_arunachal_review.py \
  --release-dir "$BASE" \
  --mapping config/name-corrections/IN-AR-v3-review.json \
  --output-dir "$AUDIT/arunachal-review-bhuvan-3"
```


## Repeatable map verification and continuation

### Recreate the next review input from Git

From the repository root, choose the current ledger rather than an older
export. The following produces a SkyDive-compatible array in the current
working directory without modifying the ledger:

```sh
LEDGER=documentation/reviews/IN-AR-v3-pending-review.json
jq '[.records[] | select(.reviewCategory == "pending_bhuvan") |
  {id,name,place_type,admin_level,sub_district,district,state,state_code,
   latitude,longitude,findings:{name:{kind:"native-only",scripts:["CJK"]}}}] |
  sort_by(.id)' "$LEDGER" > arunachal-bhuvan-next.json
jq 'length, .[0].id' arunachal-bhuvan-next.json
jq '[.records[] | select(.reviewCategory != "pending_bhuvan")]' "$LEDGER" > arunachal-future-review.json
```

At this checkpoint the first export has 92 rows, beginning at ID 1970
(28.9947721, 95.7460239, Mipi Circle, Dibang Valley). The future export
has 113 rows: 85 deferred unresolved plus 28 approximate labels requiring
exact identity verification. Do not discard either queue. Export to a
review workspace rather than committing the generated files. Use the ledger
directly when the additional observations are needed.

### Bhuvan visual review

1. Open the [ISRO Bhuvan 2D map](https://bhuvan-app1.nrsc.gov.in/bhuvan2d/bhuvan/bhuvan2d.php).
2. Enter the original latitude,longitude in the search bar. Confirm the red
   marker before zooming, and right-click the exact coordinate for the
   "What's here?" reverse-address result when available.
3. Record the complete address, English settlement label, district and circle.
   Inspect Map/Base Admin and Hybrid imagery where necessary. A school,
   river, road, or reverse address may be context rather than a settlement.
4. If a settlement marker can be located, record its distinct coordinate and
   calculate the distance to the original point (in metres). Never use the
   original coordinate as a substitute for an independently located candidate.
5. Capture evidence with the original record ID in the filename. Record
   incomplete tile loading, conflicting labels or administrative discrepancies.
6. Save every completed row before continuing; work in batches of 20 and report
   completed/total, percentage, status counts and the next record ID. If a
   session runs out of time or credits, resume the first incomplete record.

### BharatMaps and other corroboration

Open [BharatMaps](https://bharatmaps.gov.in/BharatMapsMVC/Home/Map).
The place search may not accept decimal coordinates. Navigate to the area,
use the state/district/subdistrict selector if useful, and compare the
coordinate to the actual settlement dot, not the search pin. Record each
marker separately. A geohash can be decoded using
[the geohash converter](https://www.movable-type.co.uk/scripts/geohash.html);
the cursor geohash and DIGIPIN represent positions, not proof of a place
identity. Do not assign a nearby label to the original point solely because
it appears in the same district.

Cross-check Bhuvan/BharatMaps observations with PMGSY habitation coordinates,
LGD village names and codes, Survey of India named village polygons and the
original OSM object/history. Census, official district or state publications
and GeoNames can supply additional identity evidence. Distinguish point
distance from distance to polygon and ensure older administrative boundaries
are not mistaken for current ones. Verify source licensing and attribution
before redistributing any data; map imagery is not redistributed in this
repository. Never copy proprietary map datasets or bulk-extract map labels
for publication; use compatible sources for the approved data.

### Classification and evidence handoff (including SkyDive)

| Status | Meaning |
| --- | --- |
| VERIFIED | Evidence establishes the same original settlement identity. |
| APPROXIMATE_NEARBY | Corroborated named nearby settlement within 150 metres, not exact identity. |
| CONTEXT_ONLY | Address or landmark is useful, but identity/distance is unconfirmed. |
| UNRESOLVED | Insufficient evidence or conflicting sources. |

The browser reviewer collects evidence only and must not edit the mapping,
database or release. Use UTF-8 CSV with a header (proper CSV quoting):

```csv
record_id,original_name,original_latitude,original_longitude,original_district,original_subdistrict,observed_english_name,candidate_latitude,candidate_longitude,distance_metres,observed_district,observed_subdistrict,nearby_landmark,status,evidence_source,screenshot_filename,review_notes
```

Keep original fields unchanged and leave unknown values blank. Return a ZIP
of the input JSON, CSV, evidence screenshots, status counts and resume ID.
Store full review archives separately, without personal browser details.
Only sanitized research notes, identifiers, public source references,
approved mappings and fingerprints belong in Git. Never commit credentials,
personal machine paths, account details, private communications, screenshots
or downloaded database/map archives as part of documentation.

For each report, validate IDs and source coordinates against the original
baseline, remove duplicate review entries, and retain incomplete rows as
pending. Verify settlement distances from source coordinates rather than
copying a landmark distance. Existing English names remain byte-for-byte
unchanged. Do not guess names or romanize Chinese exonyms. Use the literal
prefix `Approximate nearby: ` only for separately reviewed and approved
nearby labels. Same-district/circle matching, duplicate checks and documented
exceptions remain mandatory under the apply script's evidence methods.

Update the mapping only for eligible approved records. Update the ledger
in the same review cycle: move completed-but-unresolved records into
`deferred_unresolved`, retain approximate labels as
`approximate_exact_identity_pending`, and remove a row from the pending
ledger only after documented exact identity approval. Preserve all earlier
approved mappings unless better reviewed evidence supersedes them.

The reconciliation invariant is that the union of exact-approved IDs and
pending-ledger IDs covers all original review IDs without overlap. The
approximate-approved IDs must remain in the ledger until exact identity is
established. Compare the regenerated preview's non-Latin IDs with ledger
pending/deferred IDs and report progress; never silently drop records.

## Incremental v4 release checklist (not yet authorized)

An English-only v4 is not identical to the review preview: the latter still
contains 177 non-Latin records. The subsequently approved placeholder policy
retains those settlement rows and geometries while withholding unverified names
from display. Do not delete unresolved features or silently substitute unrelated
names. Do not bypass the review-only gate or publish its SQLite file directly;
use the separate validated staging script described below.

- Preserve the original v3 manifest and AR archive on a durable, immutable
  backup before replacing any asset at the existing tag. Verify the archive
  checksum against the pinned source SHA-256 in the mapping.
  This backup is a release prerequisite, not a completed operation.
- Rebuild and validate the candidate from the unchanged original baseline.
- Audit every published name, subdistrict, district and state for the
  English-only policy. Verify schema, row/geometry counts, SQLite integrity,
  spatial indexes and existing English names.
- Test approved exact and approximate coordinates, affected polygon and
  nearest-place lookups, district/circle boundaries, state borders and
  out-of-state negative cases. Confirm original unresolved names cannot leak into results and that placeholder
  lookups retain their original resolution method and distance. Record expected
  versus actual results, including any coverage changes.
- Run all unit tests and the geographic validator. If any check fails,
  stop. Do not change application lookup logic in this documentation task.
- Only after approval, build the schema-compatible compressed AR pack and
  manifest. Increment only AR's pack version to 4 in the existing
  `cell-data-v3` release; preserve other pack entries byte-for-byte where
  possible. Verify the latest manifest, checksums and asset downloads before
  and after publishing, with rollback assets available.
- Update the catalog/version configuration and document the exact release
  commit and validation evidence. Keep the pending ledger for subsequent
  research and future pack versions.


### v4 coverage-impact preflight (2026-12-26)

The proposed removal policy was evaluated against the validated 69-name
preview. All 177 unresolved rows are settlement features (52 hamlets,
96 localities, 29 villages); one has stored settlement geometry (row 2333,
geometry 152). Removing these rows would reduce the pack from 2,561 to
2,384 places and from 380 to 379 geometry rows. The state and district
boundary polygons would be retained, but the removed settlement polygon
would no longer resolve a locality by polygon.

As a coverage diagnostic, compute the great-circle distance from each
unresolved representative coordinate to the closest retained settlement
representative coordinate using the existing lookup distance function.
This is not a prediction of every device's polygon-first lookup result.

| Closest retained representative is farther than | Unresolved rows |
| --- | ---: |
| 150 m | 177 |
| 1 km | 155 |
| 5 km | 74 |
| 10 km | 29 |

Maximum observed distance: about 19.6 km. Thus simply deleting unresolved
settlements may lead to distant fallback names; the 150 m approximate-label
approval threshold is not a general nearest-place search limit.

Before releasing v4, explicitly choose between keeping original settlement
coordinates and geometry with a truthful English unknown-name placeholder
(e.g. `Locality name unavailable`), withholding unresolved settlements with
documented coverage loss, or retaining their original names temporarily
(which does not meet English-only policy). Prefer the placeholder approach
if existing application lookup and display behavior can be verified; it is
a status, not an invented settlement name. Keep the original identities
in the v3 baseline and review ledger in every case. No policy is implemented
or published solely by this preflight. Restore each verified name from the
original identity in a later pack version, without migrating the app schema
or changing lookup logic. Version 5 can collect further approved corrections.


## Approved v4 candidate: preserve all unresolved settlements

The maintainer approved the truthful English placeholder
`Locality name unavailable` for the 177 non-Latin unresolved settlements.
This is a status description, not an invented locality name. All unresolved
record IDs, coordinates, place types, administrative fields and geometry
are retained, including the stored settlement polygon for row 2333. Do not
delete any additional rows or geometry. The previous, separately reviewed
correction of the conflicting administrative boundary (2356) is unchanged.
The original v3 archive contains all 2,562 original records; retain it for
future research. The approved preview and v4 candidate both have 2,561
places and 380 geometry rows.

The new [staging script](../scripts/stage_arunachal_v4.py) applies the
existing validated review mapping, reconciles the pending ledger by ID and
original fields, and replaces only the unresolved `name` fields plus
`pack_meta.pack_version`. Existing English and approved approximate names
are protected. It compares all schema and table values against the preview
except those explicitly authorized changes, checks the English-script audit
on every name/subdistrict/district/state, runs geographic validation and
compares coordinate lookup results before/after. The ledger and mapping
are not modified. Any mismatch aborts packaging.

Validated checkpoint on the pinned original v3 archive:

| Check | Result |
| --- | --- |
| Approved names (exact / approximate) | 41 / 28 |
| Unknown-name placeholders | 177 |
| District changes | 240 |
| Additional rows or geometries removed from preview | 0 |
| Places / geometries | 2561 / 380 |
| English-script audit and geographic validator | pass |
| Unit tests | 44/44 |
| Coordinate regressions | 499/499 |
| Polygon / nearest / outside sample results | 29 / 440 / 30 |
| Candidate archive SHA-256 (tested build) | `6bea0648fa7666dc4fbeb0af8a1d6daaa11b6562b01d3d85638419d025861cac` |

The comparison exercises affected representative coordinates, existing
district repairs, known in/out-of-state coordinates and samples near the
stored state boundary. It uses the repository's Android-like Python lookup,
not an on-device UI test. The placeholder may be returned via either polygon
or nearest-place resolution; it does not identify an exact named settlement.
Verify display and upgrade behavior with a real LocalTell installation before
considering release validation complete. No client source changes are made.

### Stage against a fresh published manifest

From the repository root in an authenticated shell, use a new working
directory. Keep it until the release and rollback checks are complete.

```sh
set -e
REPO=actionanand/localtell-data
TAG=cell-data-v3
WORK=$(mktemp -d)
BASE="$WORK/baseline"
OUT="$WORK/ar-v4"
mkdir -p "$BASE"
gh release download "$TAG" --repo "$REPO" \
  --pattern manifest.json --pattern AR.db.gz --dir "$BASE"
python3 -m unittest discover -s tests
python3 scripts/stage_arunachal_v4.py \
  --release-dir "$BASE" \
  --mapping config/name-corrections/IN-AR-v3-review.json \
  --ledger documentation/reviews/IN-AR-v3-pending-review.json \
  --output-dir "$OUT"
jq 'del(.placeholderIds)' "$OUT/name-correction-report.json"
```

The script must receive the original v3 AR archive, not a previously built
v4 candidate. The fresh manifest preserves any other India pack changes
made since the earlier review. If AR has already been upgraded, stop and
obtain the archived v3 baseline and review the current release separately.

### Publication and rollback

Only after local application validation and authorization, preserve the
original v3 manifest and archive in a separate non-latest prerelease backup.
Never overwrite or delete that backup. If the backup already exists, download
it and verify the archive against the pinned SHA-256 instead of recreating it.
For a newly created backup:

```sh
BACKUP=india-ar-baseline-v3
gh release create "$BACKUP" "$BASE/AR.db.gz" "$BASE/manifest.json" \
  --repo "$REPO" --prerelease --latest=false \
  --title "Arunachal Pradesh v3 baseline (research and rollback)" \
  --notes "Original AR v3 archive and pre-v4 manifest; preserve for later reviews."
```

This backup is operationally protected by retaining its tag and assets and
checking the pinned digest; it is not necessarily enforced immutable by GitHub
repository settings. Verify the backup bytes before any live upload:

```sh
mkdir -p "$WORK/backup-check" "$WORK/live-check"
gh release download "$BACKUP" --repo "$REPO" \
  --pattern manifest.json --pattern AR.db.gz --dir "$WORK/backup-check"
cmp "$BASE/AR.db.gz" "$WORK/backup-check/AR.db.gz"
cmp "$BASE/manifest.json" "$WORK/backup-check/manifest.json"
gh release download "$TAG" --repo "$REPO" \
  --pattern manifest.json --pattern AR.db.gz --dir "$WORK/live-check"
cmp "$BASE/manifest.json" "$WORK/live-check/manifest.json"
cmp "$BASE/AR.db.gz" "$WORK/live-check/AR.db.gz"
SHA=$(jq -er '.packs[] | select(.id=="AR" and .version==4) | .sha256' "$OUT/manifest.json")
printf '%s  %s\n' "$SHA" "$OUT/AR.db.gz" | sha256sum -c -
```

The live asset and manifest uploads are not atomic. Perform these only when
ready to publish and verify immediately; a temporary mismatch is possible.
Do not overwrite a changed live manifest or archive. Keep both baseline files
available for rollback and coordinate with other pack publishers.

```sh
gh release upload "$TAG" "$OUT/AR.db.gz" --repo "$REPO" --clobber
gh release upload "$TAG" "$OUT/manifest.json" --repo "$REPO" --clobber
mkdir -p "$WORK/published-check"
gh release download "$TAG" --repo "$REPO" \
  --pattern manifest.json --pattern AR.db.gz --dir "$WORK/published-check"
cmp "$OUT/manifest.json" "$WORK/published-check/manifest.json"
printf '%s  %s\n' "$SHA" "$WORK/published-check/AR.db.gz" | sha256sum -c -
```

If an upload or verification fails, stop further publication and inspect the
live manifest/archive. Roll back the AR archive and original manifest only if
no other pack update has intervened; otherwise reconcile the latest manifest
with the original AR entry before attempting a rollback. After publication is
verified, set AR's `packVersion` in `config/india-packs.json` to 4 and commit
that catalog change separately. Do not update the config version just because
a local candidate exists.

### Resume v5

When further evidence is available, continue the 92-record Bhuvan queue and
113-record future review queue from the Git ledger. Keep original IDs and
the archived v3 source identities; do not match by the generic placeholder
string. Update reviewed mapping evidence and ledger together. The v4
staging script is deliberately version-specific; extend the release staging
and validation for v5 with explicit tests against the latest published pack,
preserving the already approved English names and all unresolved geometry.
No release asset was uploaded by the candidate validation.

## Additional open-source candidate research (NGA GNS and Overture Places)

This is a read-only next-stage research method for the 205 outstanding
identities, not a v4 release change. Use the pinned original AR v3 archive
and the current review ledger. Download source datasets to a separate
workspace, not into the repository. NGA's country file is documented at
https://geonames.nga.mil/geonames/GNSData/; the published India file URL is
https://geonames.nga.mil/geonames/GNSData/India.zip (availability may vary).
If it does not download, select India on the official data page instead.
NGA GNS is distinct from GeoNames.org, but source independence must be checked.
The NGA name standard does not establish an official Indian settlement name.

Overture's client: https://docs.overturemaps.org/getting-data/overturemaps-py/.
Use its Places theme; this supplies contextual POIs, not a guaranteed
settlement registry. Do not assume a school/business name equals a village
name. Review attribution/licensing at https://docs.overturemaps.org/attribution/.
Keep raw datasets outside Git; the research report omits contact information.
The following bbox covers the current outstanding coordinates with a ~5 km
margin; recalculate it for a different review set.

```sh
WORK=$(mktemp -d)
LEDGER=documentation/reviews/IN-AR-v3-pending-review.json
# Set BASELINE to the retained, original AR v3 AR.db.gz (not v4).
# The review script verifies its pinned checksum before use.
curl --fail --location --retry 2 --progress-bar \
  https://geonames.nga.mil/geonames/GNSData/India.zip \
  --output "$WORK/India.zip"
python3 -m venv "$WORK/overture-env"
"$WORK/overture-env/bin/python" -m pip install overturemaps
"$WORK/overture-env/bin/overturemaps" download \
  --bbox=91.56173,26.84522,97.32614,29.30298 \
  -f geojson --type=place -o "$WORK/ar-overture-places.geojson"
"$WORK/overture-env/bin/python" -m pip freeze > "$WORK/overture-versions.txt"
sha256sum "$WORK/India.zip" "$WORK/ar-overture-places.geojson"
```

The two downloads are independent. If either fails, run the matching command
with just the successful source option. Do not interpret an unavailable or
unrecognized dataset as zero candidates.

```sh
python3 scripts/review_arunachal_open_sources.py \
  --ledger "$LEDGER" --baseline "$BASELINE" \
  --gns-zip "$WORK/India.zip" \
  --overture "$WORK/ar-overture-places.geojson" \
  --output "$WORK/arunachal-open-sources-review.json"
```

The script verifies the v3 archive checksum, all ledger original names and
coordinates, and the stored AR extent. It filters GNS to populated-place
records with Latin-script labels and rejects explicit non-Indian country
codes and Chinese language codes; Overture is context-only and excludes
explicit foreign country addresses. It reports all candidates within 150 m
and up to five further candidates per source within 2 km. It includes source
IDs, coordinates, distances, name type and available administrative/source
metadata, input SHA-256 hashes and per-source coverage counts. Country
metadata may be absent, and state containment is not district/circle
verification or proof of Indian spelling. Check LGD/PMGSY/Survey of India
and the original settlement identity before authorizing any name change.
No candidate is automatically accepted, and no database, ledger or release
asset is modified.

A synthetic parser test with the actual pinned AR baseline and all 205
ledger rows passed (both format parsers, Chinese-language exclusion and no
automatic approvals). Actual downloads were unavailable in the current
execution environment, so real source coverage is not yet measured.

### Actual Overture Places review — 2026-12-26

The Overture download contained 15,761 features. After filtering, 15,233
features passed the bounding-box/name/country checks and 3,616 were within
the stored AR extent. The resulting report was verified against all 205
ledger identities (IDs, original names, coordinates, districts, subdistricts
and review categories). The NGA India archive download failed with a
connection reset; it was **not** reviewed.

- Original AR v3 compressed archive SHA-256:
  `e2d5c185cf142b2459633d3692a91cf8a7f861b65ba04f4059816ba3fc42fab1`
- Input ledger SHA-256:
  `8632491dc175069cddba287d444d1d0e7b194f8976ccdfebcfca68feee2fe09e`
- Overture Places GeoJSON SHA-256:
  `dcf27c8f18e161e810609860c8b2779a29c8bc3039b3814b9524a33d205ad692`

| Maximum distance | Outstanding records with at least one POI |
| --- | ---: |
| 25 m | 0 |
| 50 m | 0 |
| 150 m | 2 |
| 500 m | 6 |
| 1 km | 16 |
| 2 km | 35 |

Counts are cumulative; 170 records had no candidate within 2 km. Three POIs
were within 150 m across the two records:

| Original row ID | Lead | Distance | Review decision |
| --- | --- | ---: | --- |
| 1518 | Jigaon middle school | 97.36 m | Context only; not a settlement point |
| 1518 | Jigaon Monastery | 108.07 m | Context only; not a settlement point |
| 2019 | Chakzam Bridge | 62.26 m | Bridge, not a verified locality; investigate original feature type |

Row 1518 is in West Kameng, Rupa SDO. Both Overture POIs are from Meta.
Earlier Bhuvan and PMGSY research supports Jigaon as a contextual lead,
but the PMGSY habitation point is about 243 m away, beyond the agreed
150 m settlement threshold. Do not approve the village name from the
school and monastery alone. Overture IDs:
`69595eaf-0438-4eea-954e-9c038d2a5757`,
`8db481c4-05e4-429b-89e8-2d3edf58c094`.

Row 2019 is in Tawang district, Kitpi Circle. The Foursquare-derived
Overture bridge ID is `6dcf3c36-fc01-497e-a872-96e09d4b470b`.
Verify the original feature identity and type independently before using
the English bridge name; a bridge must not silently become a settlement.

**New approvals: 0.** Retain every outstanding identity in the ledger.
The v4 candidate remains at 69 corrected names (41 exact and 28
approximate), 177 unavailable-name placeholders and 240 district repairs.
The 205-identity research queue remains unchanged (92 pending Bhuvan,
85 deferred unresolved and 28 approximate identities awaiting confirmation).
No database, mapping, ledger, release asset or app logic was changed.

### Actual Overture Divisions review — 2026-12-26

Downloaded the same bounding box using `overturemaps download --type=division`
instead of `--type=place`. The GeoJSON SHA-256 is
`49e195d859648056025654fab336ff98c5fc6c36d186b9db9c320d033d6bee3a`.
All 205 original names and coordinates were checked against the pinned AR v3
archive before matching. Of 3,394 features, 2,289 had country code IN;
1,925 of those lay within the stored state extent, of which 1,896 were
locality/neighborhood-type points. All other country codes were excluded.
Explicit English labels were preferred; Latin primary labels were retained
only as leads. The Overture administrative hierarchy sometimes uses Chinese
region labels even with country code IN; these labels are not imported.
Most Indian records in this file derive from OSM, so Overture is not
independent confirmation of those OSM labels.

| Maximum distance | Outstanding identities with a Latin or English settlement lead |
| --- | ---: |
| 25 m | 1 |
| 50 m | 1 |
| 150 m | 1 |
| 500 m | 6 |
| 1 km | 22 |
| 2 km | 61 |

Cumulative counts; 144 identities had no qualifying lead within 2 km.
Six nearest leads within 500 m were added to the pending ledger, preserving
the original identities and previous evidence. All six have already-existing
English settlement records within 3 km.

| Row | Candidate | Distance | Existing English row IDs |
| --- | --- | ---: | --- |
| 2333 | Khoitam | 12.44 m | 1532 |
| 2019 | Chakzam | 196.10 m | 1465 |
| 2102 | Socktsen | 199.24 m | 1747 |
| 1824 | Amili | 301.10 m | 174 |
| 2072 | Khelengteng | 372.92 m | 1673 |
| 1588 | Kamba | 483.40 m | 677, 2220 |

Khoitam (2333) is an identity conflict, not a newly verified correction.
The Overture feature derives from OSM way 1171063881, with the exact native
primary name and English alias Khoitam; its point lies inside the original
stored hamlet polygon. Previous OSM review found the same way. The
2011 Census West Kameng village roster (code 261693) and Arunachal Pradesh
Gazette (2007 land notification) corroborate the spelling:
https://censusindia.mha.gov.in/nada/index.php/catalog/6437/study-description
and https://printing.arunachal.gov.in/uploads/pdf/6a2128670589f_1780557927.pdf#page=86.
However the separate existing English Khoitam village is 989 m away, PMGSY
identifies a Rahung habitation point 72 m away, and the nearest named SOI
Khoitam polygon is 1,653 m away. Retain the hamlet as unresolved until the
conflict can be checked against local or official settlement evidence.
Do not modify the existing English Khoitam or duplicate its name by guesswork.

Chakzam (2019) is an already-named settlement 196.10 m away, distinct from
the Overture Places bridge 62.26 m away. The five candidates beyond 150 m
are not eligible under the current distance rule. No new approvals. The
ledger retains all 205 records; v4 mapping and release remain unchanged.
