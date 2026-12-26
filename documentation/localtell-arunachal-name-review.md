# Arunachal Pradesh English-name review

Unlike other India packs, AR is being reviewed for English-only names (not native
text plus romanization). Retain all existing English names, and never substitute
a nearby settlement or transliterate a Chinese exonym as a guessed Indian name.
Use exact OSM feature identity and Indian government/locality references; older
Census references may use historical district boundaries.

The reviewed AR v3 archive has 2,562 place records. This cumulative fourth pass approves 38
native-only locality names and two verified mixed-script names, 240 district field repairs (157 Dibang Valley, 82
Upper Siang, 1 Upper Subansiri), and removal of one conflicting level-5 boundary
(ID 2356) and only its geometry/index entries. District assignment requires the
stored Indian state, district and matching circle polygons to contain the point.
Existing English locality names, state extent, other geometry, and pack metadata
must remain unchanged. This is not a change to the published state boundary.

## Generate an isolated preview (no publication)

From the repository root:

```sh
AUDIT="$HOME/localtell-osm-work/india-name-review/20261225-200827"
BASE="$AUDIT/arunachal-baseline-v3"
OUT="$AUDIT/arunachal-review-4"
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
On this fourth pass expect 2,561 rows (one removed non-settlement boundary), 40
corrected names and 206 pending native-only name records. Both mixed-script
records are corrected by retaining their existing verified English suffix.
No release asset, catalog version, or client code changes are made.

## Continue review

Check exact coordinates and OSM object tags for each unresolved record. Seek
official corroboration from government village lists, Census, Survey of India
or other appropriately licensed sources. Record original row identity, coordinates,
OSM object, and evidence for each approved English name. Do not guess. The two mixed-script records have now been resolved. All remaining candidates
require identity review before changing the original name.
Use the original v3 archive as the immutable baseline for the next mapping.
Before any v4 release, resolve the remaining records, perform complete Unicode
audit and coordinate/border regression tests, and verify unchanged English names
and geographic data. Publish only after separate review and authorization.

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
