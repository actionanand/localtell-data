# Nationwide India pack screening — 27 December 2026

## Reviewed release snapshot

This is a read-only screening of all 36 India state/UT packs, not a
confirmation that every flagged row is defective. The maintainer ran
`scripts/screen_india_packs.py` locally on the published `cell-data-v3`
release and supplied its summary.

- Manifest SHA-256: `b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346`.
- Screening summary SHA-256: `c179d8490d290b015ae3cb2e06571cdc3b5950d7371d400e47a64ccc0076e719`.
- 36/36 packs scanned, zero failures; topology checks enabled.
- 313,792 places, 13,426 geometry rows.
- 1,150 distinct targeted row candidates, including 286 name-review
  rows (20 packs) and 891 hierarchy-review rows (categories overlap).
- 119 invalid-polygon findings, 3,628 coverage-review rows, 56
  coincident-coordinate groups and 15,325 repeated-name groups.
  These are not automatically naming errors.
- CH, NL and SK have no actionable automated flags; AN has only three
  previously documented coverage gaps. No immediate name action for
  these four packs. LA's newly created districts are not inherently errors.

## Priorities

1. **UK:** The district label `阿里地区 མངའ་རིས་ས་ཁུལ་` is associated
   with Ngari/Ali (external administrative prefecture), not one of the
   13 Uttarakhand districts. 27 records use this district value; 12
   records have possible foreign name flags (overlap possible); the
   31 native-only records are evidence for review. Check actual places,
   geometry and independent Indian administrative sources before
   correcting or removing anything.
2. **JK:** 129 records use district label `مظفرآباد ڈویژن`
   (Muzaffarabad Division), which does not match the current Indian
   UT's district inventory. 137 native-only rows and 39 generic-name
   candidates merit targeted inspection. Being in Urdu is not a
   defect. Establish whether a row is an imported administrative
   object, a legitimate local settlement, or a hierarchy assignment
   requiring repair. Do not infer jurisdiction solely from OSM
   containment, names or language; avoid altering India's territorial
   representation based on foreign administrative datasets.
3. **TN/KL:** multiple noncanonical level-4 administrative objects
   warrant checking their effect on state containment and lookup.
   Identify canonical state boundaries and legitimate enclaves;
   do not delete geometry merely because its label differs.
4. **Cross-state district assignments:** CG/Kalahandi, GJ/Jhabua,
   MH/Seoni, OD/Srikakulam (52 rows carrying that district value),
   RJ/Rewari and Shivpuri (52 carrying Shivpuri), TN/Puducherry (25).
   They may be legitimate neighboring administrative geometries
   accidentally retained, not necessarily foreign settlement records.
   Review containment and actual assignment before deciding.
5. **Other high-impact administrative candidates:** AS's unexpected
   `peterpanenkoek` district label and legacy Karimganj label
   (113 rows carrying Karimganj); descriptor-only district/circle
   boundaries; duplicate and variant district objects; possible
   wards/panchayats erroneously present in KL revenue hierarchy;
   selected non-revenue features. Do not remove valid lower-level
   administrative divisions simply because the scanner expects
   level 5/6. Review DH, DL, GA, TR and other flagged packs only
   where evidence indicates an actual naming/hierarchy defect.
6. **Remaining name-review rows:** verify exact official/local names,
   generic placeholders, spacing and suspicious strings. Reserve broad
   coverage and geometry cleanup for separate work; investigate a
   particular geometry now only when implicated in a naming or
   lookup defect.

The collector selects 169 explicitly nominated administrative
records from the inventory, all 286 name-review candidates, direct
hierarchy disagreements, and 168 JK/UK native-only rows for context.
These categories overlap and are not a count of confirmed defects.

## Sources consulted and decisions

Use official Indian lists to establish the *current* administrative
names; these lists do not by themselves establish individual village
identity or polygon accuracy. For each resulting edit record the
exact source and access date, scope of evidence, row IDs, old/new
values, coordinates, geometry changes (if any) and regression checks.
OSM is useful for exact source object identity and tags, not an
independent legal boundary authority. For international boundaries
use authoritative Indian jurisdiction evidence, e.g. Survey of India
(https://surveyofindia.gov.in/) and relevant official records.

| Source / reference | Finding and limitation |
| --- | --- |
| Uttarakhand Board of Revenue: https://bor.uk.gov.in/districts/ | Indian district list; Ngari/Ali is not in it. |
| Uttarakhand Biodiversity Board: https://sbb.uk.gov.in/about-department/about-uttarakhand/ | Corroborating state district inventory. |
| J&K official district list: https://jakeda.jk.gov.in/adminpanel/files/2025/11/1211202545423158.pdf | Current Indian UT district inventory. |
| Assam General Administration Department: https://gad.assam.gov.in/home.php/document-details/notification-issued-regarding-renaming-district-sribhumi | Official renaming of Karimganj district to Sribhumi; distinguish settlement names from district names. |
| Ladakh administration: https://ladakh.gov.in/historic-milestone-for-ladakh-five-new-districts-notified-in-ladakh-taking-total-districts-to-seven/ | Seven districts; retain legitimate Sham, Nubra, Changthang, Zanskar and Drass names. |
| Goa district administration: https://kushavati.goa.gov.in/about-district/ | Kushavati is legitimate. |
| Delhi district administration: https://dmcentralnorth.delhi.gov.in/about-district/ | Current district reorganization; avoid stale 11-district assumptions. |
| Andhra Pradesh district administration: https://allurisitharamaraju.ap.gov.in/history/ and https://markapuram.ap.gov.in/ | Polavaram/Markapuram changes; do not force old district catalog. |
| Karnataka district administration: https://bengalurusouth.nic.in/en/history/ | Bengaluru South/Ramanagara naming; verify Bengaluru North/Rural separately. |
| DILRMP, Government of India: https://dilrmp.gov.in/dilrmpold/PhyscialComponent/CLR/village-level/5194 | China Kraka is an official village spelling; a token such as China is not by itself foreign contamination. |

Cross-state district jurisdiction can also be checked against
the official district portals: https://kalahandi.odisha.gov.in/,
https://jhabua.nic.in/, https://seoni.nic.in/,
https://srikakulam.ap.gov.in/, https://rewari.gov.in/,
https://shivpuri.nic.in/ and https://py.gov.in/. Verify current
districts and geography rather than global text replacement.
Secondary references on the foreign administrative divisions are
identification aids only, not evidence of Indian sovereignty or of
individual settlement jurisdiction.

Preserve legitimate Indian names, including native scripts, local
romanizations and officially retained historical-origin names.
Research AP/TS/OD China-token candidates individually; do not
malform or remove authentic names. Same-name settlements can be
legitimate (e.g. verify WB Dahagram and MH Ahmednagar by their
coordinates and hierarchy). No edits or new pack versions based on
this screening alone.

## Next read-only step

From the screening branch and the same local `$WORK` and `$BASE`:

```bash
git pull --ff-only && \
python3 scripts/collect_india_priority_evidence.py \
  --release-dir "$BASE" \
  --screening-dir "$WORK/screening" \
  --output "$WORK/india-priority-evidence.json"

cp "$WORK/india-priority-evidence.json" \
  /mnt/c/AR_Files/india-priority-evidence.json
```

Provide only the combined evidence file. The collector checks input
hashes, archive sizes, pack metadata, row identities and expected
candidate counts. It decompresses into temporary files, opens SQLite
read-only, and reports geometry identifiers, containing stored
polygons, affected hierarchy rows and candidate records. It does not
download additional sources, change databases or upload releases.
Stored geometry is not independent jurisdiction evidence. The
collector passed Python compilation and a synthetic administrative
containment test in the assistant environment; the complete run on
the maintainer's actual release snapshot is pending.

Stage corrections only following the actual evidence review, verify
unrelated data unchanged and coordinate regressions, and publish only
approved packs with confirmed changes. Retain the original scan and
review reports alongside each staged candidate.


## Submitted combined priority evidence and narrowed follow-up

The maintainer supplied `india-priority-evidence.json`. Its SHA-256
is `ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46`.
It matches the nationwide manifest and screening summary recorded
above, has topology checks enabled, and reports no database writes.
It contains 25 packs, 286 name candidates, 21 direct hierarchy
disagreements, 169 nominated administrative objects and 168
native-field candidates (overlapping sets).

### Verified from the report, not yet a release decision

- UK v3, 14,510 places, 211 geometry rows. Ngari/Ali administrative
  record 14424 owns geometry 121 (invalid ring). 27 rows contain
  the external district label: 26 settlements and the administrative
  record itself. All 26 settlements have both a stored UK state
  polygon and one non-foreign district polygon: 13 Pithoragarh
  district (7 Dharchula, 6 Munsiari), 7 Chamoli (Joshimath), and
  6 Uttarkashi (Bhatwari). These are proposed assignment groups,
  not verified legal boundaries. Eleven non-administrative Han-script
  names need source identification, one outside the 27-row
  district-label set; two generic Hamlet names also require name
  review. Do not replace the genuine Indian names (including Hindi)
  or infer an official name by transliterating Chinese. Another
  UK boundary row, 14425, is labelled Dadeldhura in Devanagari;
  Nepal's official district administration confirms Dadeldhura is
  a Nepal district. Inspect its owned geometry and impact separately.
- JK v3, 4,826 places, 313 geometry rows. Muzaffarabad Division
  boundary record 4825 owns geometry 312 (invalid ring). Of
  129 contaminated rows, 123 are settlements, 122 contained in
  the stored Kupwara district (65 Handwara, 48 Kupwara, 9 Karnah),
  and 1 in the stored Bandipore district (Gurez). Six
  administrative rows include the suspect object itself. Retain
  existing local names including Urdu; review the 39 generic Hamlet
  names independently. The concern is an imported administrative
  label, not the script or a determination of territorial sovereignty.

The immediate investigation is only UK and JK (31 and 168 reviewed
rows respectively, 199 total). Re-use the pinned SOI-derived state
reference used previously for SK/HP/LA. Report the three suspect
administrative objects, geometry ownership, reference vs stored state
containment, representative-point disagreements across these two packs
and overlapping administrative boundaries. Collect exact-name OSM
evidence for the 13 UK and 39 JK name candidates requiring it.
No nearby-name substitution merely because it is the nearest result.
If no credible name exists after review, a clearly labelled verified
administrative fallback is preferable to inventing a name or deleting
an otherwise valid coordinate; if membership is unverified, defer.

### Additional sources consulted on 27 December 2026

| Reference | Use and limitation |
| --- | --- |
| https://bor.uk.gov.in/districts/ | Official list of 13 UK districts, no Ngari or Dadeldhura. |
| https://pithoragarh.nic.in/tehsil/ | Pithoragarh tehsil names Dharchula and Munsyari. |
| https://uttarkashi.nic.in/tehsil-2/ and https://uttarkashi.nic.in/std-pin-codes/ | Official Bhatwadi/Bhatwari tehsil usage in Uttarkashi. |
| https://chamoli.gov.in/tehsil/ | Joshimath in Chamoli; use existing stored district spelling when assignments are verified. |
| https://kupwara.nic.in/tehsils/ | Kupwara, Handwara and Karnah officially within Kupwara district. |
| https://bandipore.nic.in/tehsil/ | Gurez tehsil in Bandipora district; existing stored spelling Bandipore. |
| https://places.kmaps.virginia.edu/features/3862 | Ngari/Ali prefecture label identification (University of Virginia); not legal jurisdiction evidence. |
| https://ajkhighcourt.gok.pk/Userside/About | Identifies Muzaffarabad as a division in the other administrative system; not authority on Indian sovereignty or borders. |
| https://daodadeldhura.moha.gov.np/en/page/district-information | Dadeldhura is a district in Nepal's Sudurpashchim Province; identifies the suspect object, not its stored geometry extent. |
| https://onlinemaps.surveyofindia.gov.in/AboutPortal.aspx and https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/states | Previously reviewed SOI-derived state reference, exact extracted checksum required: `4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`. |
| https://ayodhya.nic.in/tehsil/, https://ayodhya.nic.in/std-pin-codes/, https://prayagraj.nic.in/tehsil/ | UP legacy tehsil labels merit separate narrow review; Faizabad is also still an official postal locality name. Do not blindly rename Faizabad city to Ayodhya or globally replace Allahabad. |

### Remaining nationwide findings: do not automatically edit

The name evidence contains 92 generic-name flags, 53 whitespace flags,
one control-character flag, 22 postal-code flags, 63 legacy sub-district
flags, 4 legacy name flags, 38 possible foreign name flags, 27 foreign
district flags, one long-label and one previous-foreign-name flag
(overlap counts). A numeric camp/ward can be a genuine local name;
postal codes and trailing strings need source-specific review. AP/TS/OD
"China" tokens include Indian usage, e.g. China Kraka officially
listed by DILRMP. Do not treat them as Chinese geographic claims.
The 43 noncanonical state objects in TN/KL did not contain any
settlement representative lying outside the canonical stored state
in this report. They may still affect non-settlement coordinate
lookups; review only when supported by independent boundary evidence.
The 42 ward/panchayat objects may represent real administrative
divisions; no blanket deletion. Duplicate, descriptive and
neighbouring-state polygons require targeted verification if they
affect naming/hierarchy; geometry quality and coverage are separate.
Preserve state pack versions until a real confirmed fix passes QA.

### UK/JK read-only local run

From the existing `feature/india-pack-screening` branch use the same
`WORK` and `BASE`. Set `SOI` to the previously downloaded
`soi-states.geojsonl` with the checksum above (or obtain the same
asset again). No database or release operations are required.

```bash
git pull --ff-only
python3 scripts/review_uk_jk_priority_boundaries.py \
  --release-dir "$BASE" \
  --priority-evidence "$WORK/india-priority-evidence.json" \
  --soi-states "$SOI" \
  --output-dir "$WORK/uk-jk-review"

python3 scripts/review_india_osm_names.py \
  --audit "$WORK/uk-jk-review/uk-osm-input.jsonl" \
  --output "$WORK/uk-jk-review/uk-osm-review.json" --http-get

python3 scripts/review_india_osm_names.py \
  --audit "$WORK/uk-jk-review/jk-osm-input.jsonl" \
  --output "$WORK/uk-jk-review/jk-osm-review.json" --http-get
```

Return the combined boundary review and two OSM reports. The
boundary script uses Shapely, pyproj and existing repository
utilities, the same dependencies as previous SOI diagnostics.
Compilation and candidate-count/identity checks against the supplied
report passed in the assistant workspace. Actual DB and SOI
execution is pending on WSL. No correction script, new release
version or publication has been approved or performed yet.


### Submitted UK/JK boundary audit and UK OSM decisions

The maintainer's boundary diagnostic executed successfully using the
pinned SOI reference and original nationwide archives. The submitted
`uk-jk-boundary-review.json` SHA-256 is
`2292ea8f31c0dc479ee76ea5880977844b6f67f48e744829597297b25b583728`.
`uk-osm-review.json` SHA-256 is
`b07315dfedfde05f6c34f53c3ea00fdddc2539ae1807cecd9311b474affc0669`;
OSM base timestamps 2026-12-27T16:42:38Z, GET Overpass
`https://overpass-api.de/api/interpreter`. All 13 requested UK
name rows returned candidates; do not mistake batch-wide same-name
matches for precise coordinate identity.

UK: all 31 targeted rows lie inside both the stored state and
the SOI-derived reference. Two *unrelated* representative points
are outside that reference but inside the stored state: Neelang
(ID 766, 69.65 m from reference border) and Phadej (ID 1034,
206.42 m). Preserve them unchanged; these are discrepancies
between reference layers, not demonstrated invalid villages.
Diagnostic repaired area comparison: stored UK 53,425.723823
km²; SOI UK 53,416.725687 km². Their differences do not
authorize clipping or redrawing the state.

- Foreign prefecture ID 14424 geometry 121: invalid ring,
  diagnostic area 3,125.260387 km² with 2,849.686151 km²
  overlapping the SOI reference; contains 26 settlement
  representative points. Remove just this imported non-Indian
  administrative object and its geometry/RTree row; correct the
  26 district assignments using the verified Indian district
  and sub-district memberships described above.
- Dadeldhura ID 14425 geometry 122: invalid ring, diagnostic
  area 51.611649 km², 39.510186 km² overlapping the SOI
  reference; no contained settlement representatives. Remove
  only that imported administrative object and its geometry/RTree.
  Retain Champawat/Purnagiri/state boundaries unchanged.
- All 26 district-correction points have one Indian district
  and one matching Indian sub-district polygon; preserve the
  existing spelling `Pithoragarh district` as used in this pack.

UK name mapping (all replacement coordinates and place types
unchanged). Exact OSM node identities match at 0 m unless stated.

| Row ID | Source OSM object | New display name | Evidence |
| --- | --- | --- | --- |
| 13748 | node 9025672708 | Tinktia Changdum | Existing OSM English tag, not independently verified official name. |
| 13749 | node 9143602784 | Administrative area: Munsiari tehsil | No verified Indian name on exact node; administrative fallback. |
| 13761 | node 9416805230 | Topidunga | OSM English tag, supported by an Indian botanical observation. |
| 13762 | node 9470376886 | Chota Hoti | OSM English tag; OSM cites SOI mapsheet 62-B (sheet not independently inspected). |
| 13765 | node 9830507064 | Administrative area: Puraula | Generic Hamlet only. |
| 13818 | node 9870024600 | Administrative area: Tharali | Generic Hamlet only. |
| 14248 | node 13159636833 | Administrative area: Bhatwari | No verified alternative name. |
| 14249 | node 13159642510 | Administrative area: Bhatwari | No verified alternative name; already had correct district. |
| 14250 | node 13173449446 | Administrative area: Joshimath Tehsil | No verified alternative name. |
| 14251 | node 13173449447 | Barahoti | OSM English tag, confirmed Indian local usage by WII. |
| 14252 | node 13173460763 | Pulam Sumda | Exact OSM English tag, corroborated regional usage. |
| 14253 | node 13173463728 | Lapthal | OSM English tag, confirmed Indian local usage by WII. |
| 14314 | way 229592080 | Pulam Sumda | Way bounding-box centre 11.8 m from stored representative, same label and type; corroborating paired node. Not an exact-coordinate point identity. Preserve both source features and any owned geometry. |

Fallbacks are a display decision, not fabricated Indian settlement
names. Untagged nearby objects and uncertain phonetic romanizations
are not substituted. Preserve Hindi and other legitimate regional
names. Tinktia Changdum is supported only by the existing OSM
English tag and the OSM-derived external listing; candidate display
label, not an assertion of official identity. Do not infer a legal
boundary from any OSM-derived listing or source's country label.

Additional sources checked on 27 December 2026:

- https://mapcarta.com/N9025672708 — OSM-derived corroboration of
  Tinktia Changdum source identity; not independent naming or
  boundary evidence.
- https://efloraofindia.com/efi/thylacospermum-caespitosum/ —
  Topidunga usage in Pithoragarh, not a surveyed exact point.
- https://mapcarta.com/14899912 — OSM-derived Barahoti/Chota Hoti
  local usage.
- https://herbarium.wii.gov.in/herbarium-detail%26txtrecordid%3DMjAxNzE%3D
  — Wildlife Institute of India herbarium, Barahoti, Chamoli.
- https://herbarium.wii.gov.in/herbarium-detail%26txtrecordid%3DMjY1NTk%3D
  — WII herbarium, Lapthal, Pithoragarh.
- https://indiandefencereview.com/the-last-indian-villages-on-tibet-border/
  — corroborates the Indian usage of Pulam Sumda and Nilang/Nelang;
  not an exact-coordinate or legal boundary authority.
- https://www.openstreetmap.org/copyright — OSM attribution.
- The previous government tehsil sources remain applicable.

Stage a *separate review-only UK v4 candidate*, no release upload:

```bash
git pull --ff-only && \
python3 scripts/stage_uttarakhand_final_names.py \
  --release-dir "$BASE" \
  --boundary-report "$WORK/uk-jk-review/uk-jk-boundary-review.json" \
  --osm-report "$WORK/uk-jk-review/uk-osm-review.json" \
  --output-dir "$WORK/uk-final-v4"
```

Expected UK: 14,510 → 14,508 places; 29 changed records,
14,479 unchanged, 2 removed administrative records; 26 district
fields, 13 name fields (10 overlap); 211 → 209 geometry/RTree
rows; 38 targeted coordinate regressions, including removed
administrative representative points, the two preserved boundary
discrepancies and five controls. State gate and every retained
geometry remain unchanged. Compare complete logical tables and
lookup winner IDs with the baseline, verify schema, integrity,
no residual reviewed foreign or generic labels, manifest delta
and gzip round trip. Preserve the exact original labels in the
audit evidence; secure_delete/VACUUM remove obsolete SQLite free
pages in the candidate. The script passed Python compilation,
pinned report validation and a synthetic lookup identity test;
actual UK source database staging remains pending local execution.

JK: all 4,826 representative points lie in both references, and
all 168 reviewed targets agree. Geometry 312 of foreign division
4825 is invalid, with diagnostic overlap with the SOI reference
2,685.731476 km². Proposed district assignments are now supported
by both the stored Indian hierarchy and boundary reference; retain
all legitimate settlements and Indian names. Stored and SOI state
areas differ materially: 42,165.917218 vs 54,611.542294 km².
That boundary coverage question is explicitly deferred; no
alteration to the state polygon or interpretation of sovereignty.
The terminal reports 39 JK OSM checks completed but the actual
`jk-osm-review.json` was not supplied in this turn. Do not stage
or publish JK until the exact generic-name evidence is inspected.

### West Bengal enclave report — separate geographic defect

The additional submitted `wb-enclave-review.json` (SHA-256
`75adcd7762eb06150480ab30bb27731195cdb3aed4dd360a723fd5f05dbd141a`)
reports WB v4 read-only analysis. Dahagram, Angarpota and Dahagram
Union rows 850, 1543, 5266 fall within stored enclave geometry 764.
The enclave is entirely covered by stored state geometry 126,
district geometry 120 and sub-district geometry 399. This is not
a script or transliteration problem: India's MEA Land Boundary
Agreement booklet identifies Dahagram and Angarpota as Bangladesh
enclaves with Tin Bigha access; see
https://www.mea.gov.in/uploads/publicationdocs/24529_lba_mea_booklet_final.pdf#page=7
and Indian Supreme Court case document
https://api.sci.gov.in/jonew/judis/7513.pdf#page=10.
The separate row 4138 Dahagram in Birbhum is not one of these
enclave records; do not assume it is the same geographic entity.
The report lacks a release archive/manifest checksum, and the
stored enclave ring alone is not an independent jurisdiction
reference. Removing the three labels/rows by itself would not
fix the false Indian state gate. A separate pinned SOI/official
boundary comparison, correct handling of enclave exclusions in
the schema's simple rings, and inside/outside/corridor regression
tests are necessary. Preserve the Tin Bigha Corridor and all
legitimate Indian locations unless verified otherwise. No WB
edits or release changes are proposed yet.


### UK completed staging and JK OSM decisions

The maintainer's UK run passed schema-v3 validation, all 38
coordinate regressions, full logical-table checks and gzip round
trip. Reported candidate archive SHA-256:
`201bd5fb1aeb321ad49998f41060999c5745569ba3cf9131363e6b6bc25a7190`.
14,508 places, 209 geometry/RTree rows; 29 changed, 14,479
unchanged and two removed administrative objects. The staging
report has zero remaining reviewed suspect/generic labels and
`reviewOnly=true`, `releasePublished=false`. No publication
was performed.

The subsequently supplied JK OSM report SHA-256 is
`b6ec5ec47695833297e39158cfc620075906f8b023944beaa3ca4af9ff598ee8`.
It uses the Overpass GET source (all four base timestamps
2026-12-27T16:42:38Z). Each of the 39 rows has exactly one
matching node at its original coordinates with only
`name=Hamlet` and `place=hamlet`. Other batch-wide exact-name
matches at different coordinates are not identity proof.
Nearby named features do not establish the identity of these
points; no invented settlement names or proximity substitutions.
Preserve all 39 coordinates, place types and original hierarchy
fields; display verified administrative-area fallbacks instead.

| Original hierarchy | Number | New name |
| --- | ---: | --- |
| Udhampur district / Ramnagar | 31 | Administrative area: Ramnagar |
| Shopian / Shopian | 3 | Administrative area: Shopian |
| Budgam / Khag tehsil | 1 | Administrative area: Khag tehsil |
| Doda / Doda | 1 | Administrative area: Doda |
| Kathua district / Bani | 1 | Administrative area: Bani |
| Anantnag / Kokernag Tehsil | 1 | Administrative area: Kokernag Tehsil |
| Srinagar / no stored sub-district | 1 | Administrative area: Srinagar district |

Official district references accessed 27 December 2026:
https://udhampur.nic.in/tehsil/,
https://shopian.nic.in/administrative-setup/,
https://budgam.nic.in/tehsil/,
https://doda.nic.in/tehsil/,
https://kathua.nic.in/tehsil/,
https://anantnag.nic.in/no-of-tehsils/,
https://srinagar.nic.in/tehsil/.
The government lists corroborate the Indian administrative names,
not individual unidentified hamlets. Row 3820 has district
containment but no verified tehsil containment; leave its
`sub_district` null and use district-level display fallback.
No additional settlement name is invented or inferred.

For the 129 records containing the imported Muzaffarabad
Division label, remove only administrative object 4825 and
its invalid geometry/RTree row 312. Correct 128 district values:
127 to Kupwara (122 settlements and five retained administrative
objects), one to the existing stored spelling Bandipore
(row 505, Gurez). Use the official Kupwara and Bandipora tehsil
references documented above and the two matching geometric
references. All genuine Urdu names remain intact. The foreign
administrative label, not the language, is the reviewed defect.
The broader state-boundary coverage difference is deferred;
retain the state geometry, all other administrative geometries
and every original settlement coordinate and geometry.

Expected JK v4: 4,826 → 4,825 places; 167 changed (128
district assignments + 39 display names, disjoint), 4,658
unchanged, one removed administrative object; 313 → 312
geometry/RTree records, 173 targeted/control coordinate
regressions. Verify the full logical table contents, schema,
state gate and lookup winner IDs, remove obsolete SQLite free
pages, and verify the deterministic compressed candidate.
The JK staging script passed compilation and actual supplied
report validation (all 168 source row identities within the
reports, 128 district mappings, 39 unique OSM node matches).
Execution on the real source DB is pending on WSL.

### Stage JK and prepare a combined local release bundle

Use the same pinned baseline `BASE` and `WORK` as UK.
Do not publish either individual generated manifest: both
were derived from the same baseline, so uploading them
sequentially would overwrite the other pack's manifest entry.

```bash
git pull --ff-only && \
python3 scripts/stage_jammu_kashmir_final_names.py \
  --release-dir "$BASE" \
  --boundary-report "$WORK/uk-jk-review/uk-jk-boundary-review.json" \
  --osm-report "$WORK/uk-jk-review/jk-osm-review.json" \
  --output-dir "$WORK/jk-final-v4" && \
python3 scripts/prepare_uk_jk_release_bundle.py \
  --release-dir "$BASE" \
  --uk-candidate-dir "$WORK/uk-final-v4" \
  --jk-candidate-dir "$WORK/jk-final-v4" \
  --output-dir "$WORK/uk-jk-release-v4"
```

The bundle checks both baseline hashes, the individual manifest
deltas, UK candidate pinned to the successful run, each candidate
archive checksum and round trip, QA report counts and flags,
regression report counts, metadata and database integrity.
It assembles one manifest changing **only** UK/JK to pack version
4 and preserves the other 34 entries. The output contains
`UK.db.gz`, `JK.db.gz`, `manifest.json` and
`publication-review.json`. The assembly script passed Python
compilation and a synthetic manifest overlap-protection test;
actual assembly pending the maintainer's WSL staging.
Review the printed summary before any release operation.
Re-download the live manifest and the two old archives and
compare with the pinned original baseline immediately before
upload; if anything changed, stop and review. Upload both
candidate archives and the single combined manifest only
after approval, then re-download and compare exact bytes.
No release modification occurs in these scripts.


### Validated UK/JK combined bundle (publication pending)

Maintainer WSL execution completed successfully: the JK candidate
passed all 173 coordinate regressions and schema-v3 validation;
UK passed all 38. The combined prepublication bundle passed both
candidate archive and QA checks. Exactly 34 remaining Indian pack
entries are unchanged.

| Asset | SHA-256 | Compressed bytes |
| --- | --- | ---: |
| UK.db.gz v4 | `201bd5fb1aeb321ad49998f41060999c5745569ba3cf9131363e6b6bc25a7190` | 886308 |
| JK.db.gz v4 | `9bec211cb026a214e8a1e29c2751141689d28c038ed3a23176df579f0fb02bf0` | 548270 |
| Combined manifest.json | `946fde1df293655d96596ad60965f9bbad8726fde2699b583e8ef982920bd910` | — |

Baseline manifest SHA-256:
`b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346`.

QA report SHA-256:
UK `1af3fa220eda60e4dd05fb84e424ec894e5e3cfccfcd2abeaf92351fa145237b`;
JK `c9afcfc795c5e62677fc070d34c51184fd41535c70375b45bcd6bcb6ec6941cd`.
Coordinate report SHA-256:
UK `d3a1a81d6cbedc1a09f16169919ee00e1ea5194c41b4797f67b164e4aab58af6`;
JK `1cb3ed75b13adb32ecd6a9a228a4fe302fc7f4716faa199ae705fbfa8a80b6ad`.

Together: 19,336 → 19,333 places; 196 changed, 19,137 unchanged,
three imported administrative objects removed, 524 → 521 geometry
rows, 211 coordinate regressions passed. 154 district fields and
52 display-name fields changed (10 UK overlap). No settlement
coordinate, retained geometry, state boundary, or schema changes.
Both reports show zero remaining identified suspect/generic labels.

Publication gate: verify the submitted bundle checksums and compare
a fresh download of the live manifest and UK/JK archives byte-for-byte
to the pinned baseline. Stop on any mismatch. Upload UK and JK
archives first and the combined manifest last; GitHub release asset
replacement is not atomic, so retain the original archives and
manifest for recovery and do not proceed if an upload fails.
Re-download all three assets and compare with the staged bundle,
then verify both manifest entries. This records local QA only;
publication is not yet confirmed.


### UK and JK publication verified

Maintainer terminal output confirms the live manifest and both previous
archives matched the pinned baseline, then UK.db.gz, JK.db.gz and
the combined manifest were uploaded to `cell-data-v3`. The live
assets were re-downloaded and compared byte-for-byte with the staged
bundle. Both version-4 manifest entries and compressed SHA-256 values
match the validated candidates above. The combined manifest
SHA-256 `946fde1df293655d96596ad60965f9bbad8726fde2699b583e8ef982920bd910`
is now the new reviewed publication baseline; retain the earlier
workspace snapshot for provenance and recovery. Do not reuse the
old manifest for additional releases.

### WB targeted enclave reference check (superseded)

**Correction to the initial interpretation:** the supplied enclave report was
from the name-only intermediate v4 candidate, prior to the already-published
geographic correction. See the following verification section. The reference
sources remain useful; the proposed new clipping work is not required.

The WB enclave issue requires a local geographic fix, not a
blanket change to West Bengal's geography. The nationwide
screened WB v4 archive SHA-256 is
`f5d778bd939f8e73f9de5dc391bc7c7728216169fb7ec824db30f809e65d634b`
(5,266 places, 794 geometries). Its entry was unchanged by the
UK/JK combined update. Download a fresh manifest and only WB
archive from the current release; verify both pinned hashes.

The earlier uploaded enclave report is not manifest-pinned.
It gives 92 canonical state geometry rows, while the nationwide
screening reported 106. Reconcile the actual published source
rather than assuming previous geometry IDs still match.
Match the three enclave records by exact displayed name, type
and representative coordinate; compare the prior stored enclave
ring SHA-256 `4833801dc42a89ee4027b7d158b500075ed28c4112a03463b73d95196d56b08b`
and geometry ID 764, reporting any differences. Do not confuse
the separate Dahagram record in Birbhum with this enclave.
Inspect the *local* source state, district, sub-district and
other geometries that intersect the imported enclave; check every
nearby representative row and the Tin Bigha control.

Independent sources consulted 27 December 2026:

- Indian MEA LBA booklet, 1974 agreement and 1992 exchange of
  letters, Annexures III–IV:
  https://www.mea.gov.in/uploads/publicationdocs/24529_lba_mea_booklet_final.pdf
  confirms Bangladesh retains Dahagram/Angarpota and the Tin Bigha
  lease preserves Indian sovereignty (Annexure IV clause 1).
  This is the legal-status source; it is not a digital surveyed
  enclave polygon.
- Bangladesh Population and Housing Census 2022, Lalmonirhat
  community report, geocode list:
  https://file-rangpur.portal.gov.bd/uploads/2337d3e3-3c1f-4999-a723-f83c93e0304d/687/34d/c73/68734dc738bba803757917.pdf#page=25
  identifies Dahagram Union under Patgram Upazila, Lalmonirhat.
- Bangladesh DGHS government ArcGIS All_Union layer:
  https://gis.dghs.gov.bd/server/rest/services/Hosted/All_Union/FeatureServer/0
  public ADM4 polygons (query the local envelope only). Alternative
  publicly documented union layer if the government endpoint is
  inaccessible:
  https://services.arcgis.com/5T5nSi527N4F7luB/ArcGIS/rest/services/bgd_adm4_union/FeatureServer/0 .
  Its metadata identifies union polygons but the alternate publisher
  is not asserted to be the legal boundary authority. Preserve the
  exact returned source, checksum and properties; compare rather
  than substitute its polygons.
- Pinned SOI-derived state layer from the previous diagnostics:
  https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/states
  (same extracted checksum as above).
- https://mapcarta.com/N6127940028/Map provides an OSM-derived
  Tin Bigha locality representative point, used as a diagnostic
  control only, not a survey or corridor polygon.

Use `scripts/review_wb_enclave_references.py` with the fresh
release snapshot, pinned SOI reference, and a locally downloaded
GeoJSON union query. The small analysis envelope is
88.90,26.26,89.01,26.36 (longitude/latitude). The script verifies
source hashes and schema/row counts, diagnoses overlap of the
stored enclave with stored WB, SOI WB and the independently
identified Bangladesh union geometry, reports the actual
intersecting source geometry IDs, all local representative
records and corridor membership. Diagnostic repairs are
in-memory only. If union reference access is unavailable,
run without the Bangladesh options and explicitly note that
independent comparison is incomplete. The pinned SOI state
reference may itself be generalized; compare discrepancies
before selecting an exact exclusion. Do not subtract a guessed
polygon or convert leased Indian territory to foreign land.
The schema stores simple rings, so any future exclusion must
be represented with equivalent hole-free geometry parts,
preserving lookup behaviour outside the affected area.
No database edits or version changes at this stage.
Python compilation passed; actual Shapely/pyproj and WB
source review must run in the maintainer's environment.


### WB already corrected — verify rather than repeat

The maintainer successfully downloaded the current pinned manifest and WB
archive; the archive matched the nationwide baseline. The Bangladesh DGHS
endpoint failed TLS certificate validation (expired certificate). No TLS
verification bypass was used; the alternate ArcGIS union layer returned a
nonempty GeoJSON FeatureCollection. The first review stopped at missing
historical row 850, before producing a report or modifying a database.

Rechecking the existing guide
`documentation/localtell-india-name-correction-guide.md`, section
"West Bengal v4 publication (2026-12-27)", and
`scripts/stage_wb_enclave_correction.py` explains the failure.
WB v4 with archive SHA-256
`f5d778bd939f8e73f9de5dc391bc7c7728216169fb7ec824db30f809e65d634b`
was **already published with the enclave correction**. Its name-only
intermediate also carried version 4, hence the older report could not
be identified by version alone. The original 5,269 places/767
geometries became 5,266 places/794 geometries after the three
foreign records were removed and the three overlapping
administrative polygons were split into hole-free parts. The
earlier successful publication verified 5,266 retained points,
19 name regressions, three enclave controls, 171 enclave
interior samples and 383 nearby samples. The original report's
92 state geometries versus the published nationwide 106 are
consistent with that earlier geographic modification.
Do not stage another WB version for the same issue.

The new read-only script now uses a checksum-pinned historical
witness copied from the submitted pre-correction report:
`documentation/reviews/IN-WB-v3-dahagram-enclave-ring.json`
(SHA-256 `35dbc30b9a8358d537e3fdecdde6ee9a981c4c9219175dbf4dc6161e9df4279a`).
It verifies the three prior IDs and matching source rows are
absent, the three original coordinates fail the published WB
state gate, the old ring is absent, and no current geometry
overlaps the historical enclave beyond the same square-degree
tolerance used by the original staging script. It reports
SOI and optional Bangladesh union overlap and an approximate
corridor control separately. Reference disagreements are not
automatic grounds for another correction; the exact surveyed
boundary was not independently established by these datasets.

Run the same previous review invocation after pulling the
fixed script. It now produces a `previousCorrectionVerified`
result. If it passes, WB needs no further action for this
specific enclave. The assistant verified the source-document
history, historical ring checksum and Python compilation;
actual postpublication reference comparison remains pending.
No WB release change, new version or second clipping is needed.


### WB v4 postpublication verification passed — no action

Maintainer WSL output after commit `460e7a3` confirmed the
current published WB v4 (5,266 places and 794 geometry rows):
`previousCorrectionVerified=true`, `priorRingStillPresent=false`,
no actual enclave geometry IDs, and zero current meaningful
enclave overlaps. The historical ring area is 18.978985797 km²;
its intersection with stored WB is only 0.000000033 km²
(about 0.033 m², negligible numerical residual). The current
state geometry count is 106, not the intermediate candidate's 92.
The pinned SOI-derived state reference includes all of the old
enclave, whereas the alternative ArcGIS Bangladesh union has
area 19.023455465 km² and overlaps the historical ring over
18.687524538 km². These are distinct generalized reference
representations, not mutually exact surveyed borders. Do not
replace the published state geometry with either reference.
The approximate Tin Bigha control (26.30089, 88.98396) passes:
inside stored WB and SOI, outside both the historic enclave and
the supplied Bangladesh union; Cooch Behar and Mekliganj
contain it. The report is read-only and the DB was not modified.
See the preceding source URLs, TLS fallback and historical
checksum for provenance. No WB v5 or repeat clipping is required
for this particular issue. Keep the local review report
`$WORK/wb-enclave-reference-review.json` as supporting evidence.

### Next targeted district review — seven unchanged v4 packs

The 36-pack screening has already been completed. Only ten
previously identified administrative objects, with meaningful
potential district-level effects, are selected for the next
pass. All seven selected packs are already version 4; a label
in a screened inventory is a candidate, not grounds for
deleting a legitimate locality or altering an entire pack.

| Pack | Administrative object (source ID) | Exact district field assignments (all row types) | Contained settlement representatives |
| --- | --- | ---: | ---: |
| AS | peterpanenkoek (1846) | 0 | 0 |
| AS | Karimganj (1870) | 113 | 107 |
| CG | Kalahandi (5041) | 0 | 0 |
| GJ | Jhabua (3773) | 1 | 0 |
| MH | Karnataka - Maharashtra border (33834) | 2 | 1 |
| MH | Seoni (34161) | 0 | 10 |
| OD | Srikakulam (13318) | 52 | 48 |
| RJ | Rewari (36428) | 0 | 1 |
| RJ | Shivpuri (36455) | 52 | 51 |
| TN | Puducherry (22395) | 25 | 15 |

Exact equality counts are from the pinned nationwide priority
evidence. Counts of assigned rows and geometrically contained
settlements are different measures; do not add them as total
corrections. Tamil Nadu also has other level-4 objects;
the canonical Tamil Nadu state gate and any-level-4 gate must
be reported separately. Puducherry is a legitimate Indian UT
with noncontiguous territory, not a foreign name to remove
from its own pack. Do not assume every boundary-adjacent row
belongs to the state whose archive currently contains it.

Sources and scope (consulted 27 December 2026):
- Assam General Administration Department, official renaming
  notification:
  https://gad.assam.gov.in/home.php/document-details/notification-issued-regarding-renaming-district-sribhumi
  and Governor's 2025 address:
  https://parliamentaryaffairs.assam.gov.in/sites/default/files/public_utility/honorable_governors_address_2025_english.pdf#page=45 .
  The district and town renaming to Sribhumi is separate from
  revenue circle nomenclature. The district contact page
  https://sribhumi.assam.gov.in/contact-us still uses Karimganj
  Revenue Circle. Capture exact old/new name, district and
  sub-district fields before deciding what to change. Never
  perform a blanket replacement of Karimganj.
- Official district portals for the other-state labels:
  https://kalahandi.odisha.gov.in/,
  https://jhabua.nic.in/,
  https://seoni.nic.in/,
  https://srikakulam.ap.gov.in/,
  https://rewari.gov.in/,
  https://shivpuri.nic.in/ and https://py.gov.in/.
  These attest the administrative entities, not the exact
  position or identity of each affected settlement.
- Official district context for the possible local alternatives:
  https://gajapati.odisha.gov.in/en/about-district/about-us
  and https://viluppuram.nic.in/about-district/ .
  Puducherry Glance 2024 village list:
  https://statistics.py.gov.in/sites/default/files/puducherry-glance-2024.pdf#page=64 .
  Villianur is a genuine Puducherry taluk; do not arbitrarily
  reassign its label to a Tamil Nadu locality without evidence.
- Independent diagnostic state layer: the same pinned SOI-derived
  layer from https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/states
  (SHA-256 `4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`).
  As the WB comparison demonstrated, this is not an exact
  surveyed local boundary and gaps/overlaps require additional
  official evidence rather than automatic geometric clipping.

`scripts/review_india_cross_state_districts.py` checks the
previous nationwide baseline and the post-UK/JK manifest,
confirming only those two manifest entries changed. The seven
archives are reused from the verified earlier snapshot only
because their entries are identical in both manifests. It
verifies their archive hashes, sizes, version, SQLite integrity,
record and geometry counts, prior target identities, geometry
ownership, exact district assignments and contained settlement
IDs. It compares the selected polygons and affected representative
points with stored administrative coverage, canonical state gate,
and pinned home/other-state references. Area calculations repair
invalid polygons in memory only; lookup evidence uses the source
ring convention and original RTree. Point distances and area
figures are diagnostic, not authority for moving settlement
coordinates or determining jurisdiction.

Run with the existing workspace variables (no new statewide
download or full nationwide pass needed):

```bash
git pull --ff-only && \
python3 scripts/review_india_cross_state_districts.py \
  --release-dir "$BASE" \
  --current-manifest "$WBBASE/manifest.json" \
  --priority-evidence "$WORK/india-priority-evidence.json" \
  --soi-states "$SOI" \
  --output "$WORK/india-cross-state-district-review.json"
```

Compare the actual output before proposing any changes. All ten
target identities, archive version, record/geometry counts,
canonical state object counts and prior assignment/containment
counts were checked against the submitted reports; Python
compilation passed. Full source DB and Shapely/pyproj execution
remain pending on the maintainer's WSL. No source records,
geometries, manifest entries or released assets are changed.
Defer all unrelated flags, optional spelling variants, coverage
gaps, and lower-priority geometry-only issues until warranted.


### 28 December 2026 — verified review, four clear correction candidates

The maintainer completed all ten targeted geographic comparisons. The
submitted read-only report `india-cross-state-district-review.json` has
SHA-256 `fc391bfaf07210a06032b7521d3f74b9235a8c938cd00182b6c8a455fc9c5b9b`.
Its source and current manifest, priority report and SOI hashes match
the pinned sources above. The Shapely deprecation warning did not
prevent successful execution. The first attempt failed because an
unset shell variable supplied an empty release directory; no data
changed. The subsequent run restored the documented workspace variables.

Four packs can now be staged without moving any settlement or changing
state boundaries. Retain the legitimate administrative entities in their
proper packs, and never replace strings globally.

| Pack | Decision and source ID | Retained row changes | Removed administrative objects / geometry IDs |
| --- | --- | ---: | --- |
| AS | Rename district 1870 and town 12 to Sribhumi; rename circle 2019 to Sribhumi Sadar; correct all affected district/circle fields. Remove bogus district object 1846. | 113 | 1846 / 28 |
| CG | Remove imported level-5 Kalahandi object 5041; existing Gariaband (5044) and Deobhog Tahsil cover its representative; no settlement assigned or contained. | 0 | 5041 / 43 |
| GJ | Remove imported level-5 Jhabua object 3773; existing Dahod (3760) and Dahod Taluka cover its point; only the removed object's own district field uses the label. | 0 | 3773 / 350 |
| OD | Correct 51 retained district assignments from Srikakulam to Gajapati (13316); remove imported level-5 Srikakulam object 13318. | 51 | 13318 / 117 |

Review evidence and decisions:
- AS: the incorrect level-5 label `peterpanenkoek` is absent
  from the official state district inventory; its representative
  is in Nagaon/Kampur, its invalid ring covers 143.298586026 km²
  entirely within both state references, and it has no named
  settlement assignments or contained settlement points. Remove
  only that administrative object, not any settlement or valid
  Nagaon/Kampur boundary. The state portal district list is
  https://www.assam.gov.in/districts-page.html ; ASDMA's 2 June 2025
  flood report identifies Kampur under Nagaon:
  https://www.asdma.gov.in/pdf/flood_report/2025/Daily_Flood_Report_02.06.2025.pdf#page=17 .
- AS: the GAD notification of 21 November 2024 and the
  Governor's 2025 address (linked above) establish the district
  and town rename. **Updated revenue circle evidence:** despite
  the older name still appearing on the district contact page,
  the Assam Revenue & Disaster Management department's official
  circular index records notification No. LA&A/590169/2 dated
  5 March 2025, renaming Sribhumi Sadar Circle:
  https://landrevenue.assam.gov.in/sites/default/files/public_utility/E-BOOK%20OF%20GOVERMENT%20CIRCULARS.pdf#page=24 .
  The district administration's 2025–26 disaster management
  plan explicitly uses Sribhumi Sadar Circle:
  https://asdma.assam.gov.in/sites/default/files/swf_utility_folder/departments/asdma_revenue_uneecopscloud_com_oid_70/menu/document/sribhumi_2025_26.pdf .
  The source review shows that the exact old circle label
  occurs in 14 sub-district fields, all within circle 2019 and
  district 1870. Rename these to Sribhumi Sadar; this is the
  specific circle name, not an arbitrary extension of the
  district rename. Three display names and 113 district fields
  change; 14 sub-district fields change within the same 113 rows.
  The distinct hamlet record 1342, also named Karimganj, is in
  Cachar/Sonai, not the renamed town. Preserve it pending any
  separate identity evidence. The 2.3866 km² district-area
  reference discrepancy does not justify changing geometry.
- CG: official Kalahandi district jurisdiction is Odisha:
  https://kalahandi.odisha.gov.in/en/about-district/about-us .
  The official Gariaband tehsil list names Deobhog:
  https://gariaband.gov.in/en/about-district/administrative-setup/tehsil/ .
  The imported invalid ring crosses the state border, but there
  are no associated settlement records and its representative
  is in Chhattisgarh in both references.
- GJ: https://jhabua.nic.in/en/about-district/ identifies Jhabua
  as Madhya Pradesh and Dahod as an adjoining Gujarat district;
  https://dahod.nic.in/about-district/administrative-setup/tehsil/
  confirms Dahod Taluka. The imported invalid ring has zero
  contained settlement representatives; no other row carries
  Jhabua as its district.
- OD: https://srikakulam.ap.gov.in/ identifies the Andhra Pradesh
  district. Gajapati's official tehsil list
  https://gajapati.odisha.gov.in/en/about-district/administrative-setup/tahasil-list
  confirms Paralakhemundi and Kashinagar tehsils and Gurandi and
  Garabandha revenue inspector circles within Paralakhemundi.
  All 48 affected settlements and three retained level-6
  objects match Gajapati and their stored local sub-district
  polygons, and are within Odisha in both state references.
  Preserve the existing level-6 local subdivisions (do not
  assert that RI circles are separate tehsils). Only the
  district value changes. The invalid cross-border object is
  removed from OD, not from AP.

All additional government sources above were consulted on
28 December 2026. The supplied report is the geometric and row
identity evidence; official administrative sources corroborate
the district/circle names, not arbitrary polygon coordinates.

**Defer MH, RJ and TN until a neighbour-pack and state-gate
review.** This prevents multiple version bumps for the same pack.
MH Seoni (34161) overlaps ten settlements already correctly
labelled Nagpur/Ramtek; an imported Kurai Tahsil polygon also
contains them. MH village 2084 Chondi Mukheda and object 33834
are in the stored MH gate but in Karnataka in the SOI reference.
RJ Shivpuri (36455) has 51 correctable retained Baran/Shahbad
settlements, but RJ Cheeta Dungra (3916) and Rewari (36428) are
in the stored RJ gate and Haryana in SOI. TN Puducherry (22395)
has 25 assignments, including 21 representatives outside SOI
Tamil Nadu (14 settlements and seven administrative objects);
TN has 21 noncanonical level-4 objects overall. Four affected
representatives are in SOI Tamil Nadu. A district-only rename
would wrongly change genuine neighbouring-state settlements.
Check the exact points against KA, HR and PY packs and district
sources, examine all implicated level-4 gates and actual lookup
results, and resolve boundary disputes or reference mismatches
before proposing removal or transfer. No MH, RJ or TN data
changes in this batch.

### Local four-pack v5 staging

Run the new script from `feature/india-pack-screening`:

```bash
export WORK="$HOME/india-pack-screening.bmWFK9"
export BASE="$WORK/published"
export WBBASE="$WORK/wb-published-after-uk-jk"

git pull --ff-only && \
python3 scripts/stage_india_district_corrections.py \
  --release-dir "$BASE" \
  --current-manifest "$WBBASE/manifest.json" \
  --boundary-report "$WORK/india-cross-state-district-review.json" \
  --output-dir "$WORK/india-district-v5"
```

Expected 25,141 → 25,137 retained places across the four packs,
164 changed and 24,973 unchanged retained places; four removed
administrative objects (one per pack); 1,864 → 1,860 geometry
and RTree rows; 164 district, 14 sub-district and three display
fields changed (overlapping row sets), 177 targeted/control
coordinate checks. No settlement is deleted. The script pins the
report and original archive checksums and current post-UK/JK
manifest; checks exact source row and ring ownership and field
scopes; compares complete logical tables after only approved
edits and pack version increment; validates each candidate
schema, gzip round trip, state gate and lookup winner/display
regression. State geometry, retained coordinates and retained
geometry rows remain unchanged. The combined manifest changes
only AS, CG, GJ and OD from v4 to v5, preserving all other 32
entries including the previously published UK and JK versions.
Output is a local bundle with candidate archives, manifest,
per-pack change and coordinate reports, and publication-review
JSON. No release upload occurs. Python compilation, supplied
report plan validation for all four packs, and a small synthetic
CG source-to-candidate deletion/lookup/gzip test passed. Actual
WSL staging and release verification remain pending. Review QA
before any publication.


### Four-pack v5 staging verified (28 December 2026)

The maintainer's WSL execution at commit `40f2cb8` completed all
four packs successfully. All schema-v3 geographic validation,
logical-table comparisons, source checks, gzip round trips, and
177 lookup regressions passed. The local bundle is
`$WORK/india-district-v5`, with `prepublicationChecksPassed=true`,
`reviewOnly=true`, `releasePublished=false`.

| Pack | Source → candidate places | Changed retained rows | Removed administrative rows | Geometry rows before → after | Regressions |
| --- | ---: | ---: | ---: | ---: | ---: |
| AS | 2070 → 2069 | 113 | 1 | 259 → 258 | 117 |
| CG | 5210 → 5209 | 0 | 1 | 219 → 218 | 3 |
| GJ | 4063 → 4062 | 0 | 1 | 739 → 738 | 3 |
| OD | 13798 → 13797 | 51 | 1 | 647 → 646 | 54 |
| Total | 25141 → 25137 | 164 | 4 | 1864 → 1860 | 177 |

All 24,973 unchanged retained rows, all settlement coordinates and
geometries, state boundaries, schemas and unrelated logical data
are preserved. Four exact administrative objects and their owned
geometry/RTree rows were removed. The manifest preserves the
other 32 entries including UK and JK at v4.

| Validated candidate asset | SHA-256 | Compressed bytes |
| --- | --- | ---: |
| AS.db.gz | `9eb29ccd9f86111fdc99fa8a208cd8781cf0b59ccde0e0128998cf9fbd7be94a` | 815721 |
| CG.db.gz | `a2de2f696b0894d7de729dd729c5e9f64ff192dca4ec29698e7699fe39279de3` | 1087596 |
| GJ.db.gz | `7698c13368da7415d328744722f5e8a027c88c74d96a0d854d1d6d232ee71863` | 1571319 |
| OD.db.gz | `0d7b6db8561b2c908fb9bcc2ba16d22f605b9142413fbe3854ccfa43003daa18` | 1886376 |
| manifest.json | `0ff096d4cca51d7993339cb5dd21891ca2efc8a6f3684ecd352f7b205a6f27f1` | — |

Coordinate-report SHA-256 values:
AS `78df37a9341c969b13f6a7b03f6d6adc7d320ab93b010c5fa9c33df2450b650a`;
CG `0a1e784406b6cb754369e6884a1d9e666ff659782221574b19ea81092a5f2284`;
GJ `5898030d63e70181f58b22584d97b9d4c4e8e55250b89d484cdb80b713c8aa09`;
OD `0dac332e3b71ba92fc30f4378513a32e9030088b6db5bca4715a4b257fb73130`.

Immediately before publishing, validate all five staged asset
checksums and download the currently published manifest and four
original archives from `cell-data-v3`. Compare the live manifest
byte-for-byte to `$WBBASE/manifest.json` (post-UK/JK hash
`946fde1df293655d96596ad60965f9bbad8726fde2699b583e8ef982920bd910`),
and compare the four live archives to `$BASE` (each pack entry
was unchanged by the UK/JK update). Abort on any difference.
Only after these checks and authorization, replace the four
archives and upload the combined manifest last. GitHub release
asset replacement is not atomic: stop on any error, retain
the old archives and post-UK/JK manifest for recovery, and
do not blindly resume an incomplete upload. Re-download all
five assets and compare exact bytes with the staged candidate;
verify the four version-5 manifest entries. These documented
results are staging evidence, not yet publication evidence.
MH/RJ/TN remain intentionally unchanged.


### Four-pack v5 publication verified (28 December 2026)

The maintainer confirmed all five asset checksum checks, the live
prepublication comparison, the four archive uploads followed by
the combined manifest, and byte-for-byte verification after
re-downloading. All four version-5 manifest entries and SHA-256
values match the validated candidates above. The new published
manifest is the checksum-pinned staged bundle manifest:
`0ff096d4cca51d7993339cb5dd21891ca2efc8a6f3684ecd352f7b205a6f27f1`.
Keep the old baseline and the v5 bundle. Do not reuse the old
post-UK/JK manifest for the next publication. AS, CG, GJ and
OD no longer require work for the reviewed district defects.

### Next focused comparison: MH, RJ and TN with neighbouring packs

The existing boundary review confirms 25 selected representatives
outside their home SOI reference but inside the stored canonical
state gate: 2 in MH (one settlement, one administrative object),
2 in RJ (one settlement, one administrative object), 21 in TN
(14 settlements and seven administrative objects).
This is not an instruction to delete the represented places.
These are Indian cross-state jurisdiction and lookup issues.
Check neighbouring archive placement and state gate before
deciding whether to preserve, transfer or remove any row.

Additional official sources consulted 28 December 2026:
- Karnataka's Chondi Mukhed exclave: Census of India 2011
  Bidar town/village abstract
  https://censusindia.mha.gov.in/nada/index.php/catalog/6749/study-description
  lists Muthkhed (Chondi Mukhed), village code 599974,
  under the then Aurad sub-district of Bidar. The 2022
  account https://www.newindianexpress.com/states/karnataka/2022/Nov/07/heart-of-this-border-village-beats-for-kannada-2516038.html
  places it in the subsequently formed Kamalnagar taluk,
  surrounded by Maharashtra. A separate Chondi in Mukhed,
  Nanded must not be confused with this village. The MH
  point 2084 is 662 m outside the pinned Maharashtra SOI
  reference and inside Karnataka. Check KA's corresponding
  boundary descriptor 25228 and exact settlement records.
  The census verifies jurisdiction, not a precise surveyed ring.
- Seoni's official tehsil list
  https://seoni.nic.in/en/tehsil/ confirms Kurai in Madhya Pradesh.
  Nagpur's official list https://nagpur.gov.in/tahsil/ confirms
  Ramtek in Maharashtra. MH object 34207 Kurai Tahsil
  overlaps the same ten correctly labelled Nagpur/Ramtek
  settlements as MH Seoni object 34161; include its actual
  scope rather than removing a district while leaving an
  imported sub-district behind.
- Haryana's Cheeta Dungra: Census 2011 Rewari primary
  census abstract https://censusindia.mha.gov.in/nada/index.php/catalog/40766
  gives village code 062501; Rewari district's official
  directory https://rewari.gov.in/std-pin-codes/ lists
  Chita Dungra, PIN 123102. The RJ representative 3916
  is 369 m outside the pinned Rajasthan SOI reference. Test
  the actual HR settlement and gate, and the RJ imported
  Rewari sub-district 36712. Do not assume this is an
  enclave or infer a surveyed border from these listings.
- MP Shivpuri district portal
  https://shivpuri.nic.in/en/about-district/ and Rajasthan
  Baran district industrial profile
  https://environment.rajasthan.gov.in/content/dam/industries/CI/pdf/2020-21/IPS_2019-20/IPS%20BARAN_19-20.pdf#page=2
  corroborate Shahbad under Baran. 51 retained RJ settlements
  previously assigned Shivpuri already match Baran/Shahbad
  and both home-state references; defer the simultaneous
  district change until the other RJ issue is reviewed.
- Puducherry government revenue-village list, Puducherry
  Glance 2024, page 57 (PDF page 64):
  https://statistics.py.gov.in/sites/default/files/puducherry-glance-2024.pdf#page=64 .
  This list corroborates multiple implicated names,
  including Alankuppam, Manalipet, Mannadipet,
  Kalitheerthalkuppam, Madagadipet, Thirubuvanai, Maducarai,
  Kariamanickam, Nettapakkam, Kaduvanur and Manamedu.
  District disaster plan
  https://revenue.py.gov.in/downloads/dm/DDMP%20Vol-I%202024.pdf
  provides additional firka/revenue-village context.
  **Do not automatically reassign Kalmandapam (TN 17215)
  to Viluppuram merely because its point is in SOI TN:**
  the Puducherry Chief Electoral Officer's 2026 polling
  station list https://ceopuducherry.py.gov.in/electrol_rolls2026.php?c=22
  identifies government facilities and localities in
  Kalmandapam, Nettapakkam, Puducherry. Resolve the exact
  representative-point identity and local boundary
  disagreement with further evidence.
  TN Villianur Taluk object 22445 and 21 noncanonical
  level-4 objects need attention because the schema-v3
  lookup accepts any containing level-4 polygon. Include
  the two related Srivilliputtur constituency level-5
  descriptors (21921 and 22153). No blanket Salem
  deduplication or unrelated TN/KL name review.

A focused script `scripts/review_india_neighbor_pack_boundaries.py`
reuses nine existing archives from the nationwide snapshot
because their entries are identical in the latest published
manifest. The only changed entries since the original snapshot
are UK, JK, AS, CG, GJ and OD. Verify both manifests, all
selected archive hashes/sizes, metadata, integrity, source
counts, the previous geographic and priority evidence hashes
and the SOI reference hash. Groups: MH/KA/MP, RJ/HR/MP,
TN/PY/KL/AP. All other packs are excluded.

For each selected object, verify the source ID/name/level
and owned rings, previously recorded containment and field
assignment sets where available. Capture all affected or
contained representative rows, actual state gate membership
and lookup winner, and exact-coordinate, normalized-name and
nearby settlement candidates in the neighbouring pack.
Names and proximity are not proof of identity. Review all
21 TN noncanonical level-4 objects, not just the ones
mentioning Puducherry. Compare target area to the canonical
home state, neighbouring canonical/independent reference
states, and the portion outside the home canonical gate;
test interior control points and diagnostic representative
points of relevant overlap/extension areas. The comparison
of polygon areas uses in-memory repairs; actual lookup
retains the app's stored ring and RTree convention. Only
specific related targets and points are analysed, not the
full neighbour pack inventories or all settlement names.
KL's own noncanonical objects are shown as context in the
TN comparison, not automatically removed. Geometry reference
differences are not a basis to clip all state boundaries.

Run:

```bash
export WORK="$HOME/india-pack-screening.bmWFK9"
export BASE="$WORK/published"
export SOI="$HOME/sikkim-name-review.IS2c4c/soi-states.geojsonl"
git pull --ff-only && \
python3 scripts/review_india_neighbor_pack_boundaries.py \
  --release-dir "$BASE" \
  --current-manifest "$WORK/india-district-v5/manifest.json" \
  --boundary-report "$WORK/india-cross-state-district-review.json" \
  --priority-evidence "$WORK/india-priority-evidence.json" \
  --soi-states "$SOI" \
  --output "$WORK/india-neighbor-pack-review.json"
```

The review is local and read-only. Python compilation and
checks of the nine source fingerprints, counts, known target
identities, canonical state inventory and 21 TN noncanonical
level-4 IDs against the supplied reports passed. Actual
database/geometry execution remains pending on WSL. No release
changes, settlement deletions, cross-state transfers, or
boundary modifications have been approved in this step.


### Repeated lookup cursor fix (28 December 2026)

The first neighbour comparison completed MH (three objects, 14
records, two outside-home SOI representatives/state-gate
disagreements) and KA (one object, two records, no state-gate
disagreement). The RJ diagnostic sample then stopped in
`winning_id` with `sqlite3.OperationalError: Error creating function`.
No final report was written; the input packs are read-only and
no release assets were changed.

A local SQLite/RTree fixture with two overlapping level-4 rings
and a nearest-place candidate reproduced the same failure on
the second lookup. The shared helper was replacing the
`haversine` SQL function while an earlier SELECT cursor was
still active: `any()` short-circuited at the first matching
state ring. Explicitly close state, polygon candidate and
nearest-place cursors on every path, preserving all original
queries, polygon ordering, tie-breaking, state gate and
distance calculation. This is a diagnostic helper fix, not
an Android app change, pack schema change or release update.

The regression `scripts/test_repeated_geographic_lookup.py`
passes ten cycles of repeated nearest lookups, overlapping
settlement polygon priority and outside-pack rejection.
Python compilation passed. Pull the fix, run that regression,
and retry the unchanged neighbour-review command above.
The full geographic review remains pending on WSL.


### Neighbour-pack review completed (28 December 2026)

The fixed repeated-lookup regression and all three WSL groups
completed successfully. The uploaded report
`india-neighbor-pack-review.json` is pinned by SHA-256
`45f0d7ef992b1703ae1c05f23a5fb08ad60dd7d9db60a15661fdec900134046a`.
It refers to the original nationwide archive manifest, current
post-AS/CG/GJ/OD manifest, prior cross-state evidence, and SOI
hashes documented above.

| Reviewed source pack | Selected administrative objects | Reviewed representatives | Outside home SOI | State-gate disagreements |
| --- | ---: | ---: | ---: | ---: |
| MH | 3 | 14 | 2 | 2 |
| KA | 1 | 2 | 0 | 0 |
| RJ | 3 | 55 | 3 | 3 |
| TN | 25 | 56 | 22 | 22 |

Every reviewed representative exists; two TN administrative
points depend solely on noncanonical level-4 gates.

**Exact duplicate settlement identities** (same name, type and
coordinate, not just nearest-place candidates):
- MH 2084 Chondi Mukheda = KA 6626; KA already has its
  Bidar/Aurad hierarchy and resolves the exact coordinate.
  Preserve the Karnataka settlement. The current stored
  Maharashtra canonical gate incorrectly accepts it; both packs
  presently claim it. The border descriptor in MH 33834
  (geometry 61) is duplicated in KA 25228 (geometry 32).
- RJ 3916 Cheeta Dungra = HR 1736; HR already stores and
  resolves it under Rewari. The corresponding RJ Rewari
  district 36428 (geometries 130, 131) and sub-district
  36712 (446, 447) are imported administrative objects.
  Remove the duplicate from Rajasthan only after the
  local gate is corrected. HR remains unchanged.
- All 15 TN settlement representatives assigned Puducherry
  have exact PY counterparts:

| TN ID | PY ID | Name |
| ---: | ---: | --- |
| 958 | 3 | Sanjeevi Nagar |
| 959 | 4 | Alankuppam |
| 960 | 5 | Rayapettai |
| 1669 | 9 | Annainagar |
| 1741 | 10 | Madhagadipet |
| 7239 | 43 | Nettapakkam (village) |
| 9704 | 46 | Manalipet |
| 17092 | 50 | Thirubuvanai |
| 17093 | 51 | Kalitheerthalkuppam |
| 17094 | 52 | Thirukkanur |
| 17213 | 57 | Maducarai |
| 17214 | 58 | Kariamanikkam |
| 17215 | 59 | Kalmandapam |
| 17230 | 65 | Mannadipet |
| 22234 | 99 | Nettapakkam (town) |

Fourteen of these are in SOI Puducherry, while Kalmandapam
is in SOI Tamil Nadu but is independently listed by the
Puducherry electoral authority (previously documented).
All 15 are already covered by the stored PY canonical gate.
The two distinct Nettapakkam settlement types and coordinates
must not be merged. Preserve both PY records.

### Local MH / KA / RJ candidate staging (review only)

MH Seoni 34161 (ring 432) and Kurai Tahsil 34207 (ring 525)
have zero exact district/subdistrict assignments; their ten
contained settlements all retain Nagpur/Ramtek. The reviewed
official sources above corroborate the distinction. Remove
only those two imported objects. The KA duplicate descriptor
25228 has no assigned district fields; remove it while
preserving its settlement, state and correct local hierarchy.
RJ Shivpuri 36455 (geometry 163) has 51 retained settlement
assignments corrected to Baran (Shahbad Tehsil preserved),
plus its own row to remove. All 51 match both RJ state
references and the stored Baran/Shahbad hierarchy.

The remaining two confirmed duplicate villages require a
local state-gate correction, not a name substitution.
The report shows MH 33834's 6.891603108 km² footprint is
covered by the stored MH gate, while 5.96504237 km² is in
SOI Karnataka. RJ 36428 has 3.799186144 km² of overlap
with the stored RJ gate; the intersection of that overlap
and SOI Haryana is about 3.725 km². These reference
datasets disagree in small adjacent portions. Do not simply
subtract the entire stored neighbouring district or replace
a state's boundaries wholesale.

The proposed conservative mask is the selected footprint
intersected with both stored canonical state gates and the
SOI neighbour reference, excluding SOI home territory.
Use only the connected polygon component containing the
confirmed duplicate point, with upper area limits 5.966 km²
(MH), 3.726 km² (RJ); all reported outside-home representatives
must be inside that component, and **no retained representative
may be inside it**. The exact selected size and ring owners
must be verified against source geometry at staging. It is a
locally corroborated exclusion proposal, not a surveyed
legal boundary. Residual reference disagreements outside
this component remain beyond this correction's scope.

Stage only MH, KA and RJ v5, preserving the other 33
manifest entries. Source archive and report hashes are
pinned. Exact duplicate settlement geometry must already
exist byte-for-byte in the proper neighbour if the duplicate
owns a ring; otherwise stop. Only previously identified
retained home administrative owners may be clipped
(MH canonical 34160, Latur 34185, Udgir 34455; RJ
canonical 36427, Kotputli-Behror 36792, Neemrana 36707).
Any unexpected overlapping geometry, settlement polygon,
retained point, or fully excluded retained ring aborts
the candidate. Do not alter HR or the KA state gate.
KA's reciprocal small overlap in SOI MH and other
non-reviewed borders are deferred, not asserted fixed.

RJ state ring 128 is flagged invalid in the original screening.
Rather than applying a generic statewide MakeValid replacement,
the staging script nodes invalid ring linework, polygonizes
the faces and retains faces with original app even-odd
containment (sample representative point of each face).
Only rings intersecting the approved mask are re-encoded;
all retained other rings remain byte-for-byte identical.
Reuse the earlier WB hole-free splitting procedure, index
each resulting ring, and verify symmetric difference to the
expected parity-model geometry with the same fixed tolerance.
Check all retained representative points using that parity
model and the app's boundary convention, actual raw-ring
state gates for the excluded point and local interior/exterior
grid, and actual targeted/control coordinate lookup displays.
Raw-ring comparisons at all local samples and 83 selected
record/control lookups must pass. This is a local diagnostic
equivalence proof with numerical tolerance, not a surveyed
boundary or an exhaustive all-coordinate lookup test.

Expected place counts: MH 34,577 → 34,573; KA 25,632 → 25,631;
RJ 36,808 → 36,804. 51 changed retained district rows,
seven removed invalid/imported administrative objects,
two duplicate settlement rows removed only from wrong
packs (same identities retained in KA/HR). Actual clipping
and geometry/RTree counts depend on the verified ring splits.
All other retained logical place values and coordinates are
preserved. One combined v5 candidate manifest is produced
only if every gate passes.

Run in WSL:

```bash
export WORK="$HOME/india-pack-screening.bmWFK9"
export BASE="$WORK/published"
export SOI="$HOME/sikkim-name-review.IS2c4c/soi-states.geojsonl"
git pull --ff-only && \
python3 scripts/stage_india_local_border_corrections.py \
  --release-dir "$BASE" \
  --current-manifest "$WORK/india-district-v5/manifest.json" \
  --neighbor-report "$WORK/india-neighbor-pack-review.json" \
  --soi-states "$SOI" \
  --output-dir "$WORK/india-local-border-v5"
```

Python compilation and exact report-derived identity,
hierarchy and removal-plan validation passed. Actual Shapely
geometry and full source SQLite staging remain pending on WSL.
The output includes per-pack changes, coordinate checks,
local exclusion GeoJSON and hashes, candidate archives and
combined manifest. The script fails closed and never changes
the inputs, live release, or Android app; do not publish
until the resulting QA is reviewed.

### TN / PY / KL deferred for a separate precise local review

The issue is not limited to the 15 duplicate settlement rows.
TN's imported Puducherry district object 22395 includes
341.040451908 km² of target area, with 84.5828 km² of its
stored TN canonical overlap in SOI Puducherry, and several
distinct enclaves. PY also accepts some SOI TN points.
TN's canonical state must therefore be evaluated by local
component, rather than subtracting the whole PY state
or replacing all TN boundaries. Preserve legitimate
Cuddalore/Viluppuram territory; TN 22598 Cuddalore sub-district
currently has incorrect Puducherry district assignment.
PY 112 Cuddalore level-6 object shares the TN representative
coordinate and must also be examined.

Crucially, the KL comparison shows that inherited level-4
Puducherry object 9408 accepts Puducherry town-region
representatives far from Kerala, giving an unrelated Kerala
fallback (Chinnar, Idukki). Earlier priority evidence
records zero contained KL settlement representatives, but
the lookup gate still falsely accepts arbitrary coordinates.
Review KL's other noncanonical state objects including Mahe,
the PY and KL canonical gates near Mahe, and the PY/AP
interaction at Yanam where implicated. No TN, PY, KL or AP
asset is changed by this batch. Resolve these exact
geographic defects separately; do not remove genuine Indian
settlement names or make a global boundary replacement.


### 28 December — local-border staging stopped by unreviewed geometry

The first MH/KA/RJ staging run at commit `30554bf` stopped at
`MH: unreviewed overlapping geometry 452, owner 34178`. This was the
intended fail-closed guard, not an authorization to clip the extra ring.
The pinned neighbour report identifies place 34178 as **Nanded**, level 5,
at the existing Nanded control (19.1383 N, 77.3210 E); Nanded is a legitimate
retained district, and that control is inside the Maharashtra reference.
The report did not enumerate every positive-area ring overlap with the
subsequently constructed local mask. The exact extent of geometry 452's
overlap and other potentially intersecting retained rings still require
inspection from the pinned archives. No releases were uploaded.

Added `--overlap-report` mode to
`scripts/stage_india_local_border_corrections.py`:
- Uses the same pinned nationwide source, current manifest, neighbour evidence,
  SOI reference, duplicate identities and local mask construction as staging.
- Lists **all** retained rings with positive-area intersection in both MH and RJ,
  including owner row, original ring SHA-256, original/intersection/remaining
  area, owner representative checks, current allowlist status and whether the
  owner is administrative or a settlement.
- Previews the existing hole-free clipping and encoding checks in memory;
  reports errors for individual rings without granting approval. Both
  preflight and staging share the exact overlap and encoding functions.
- The existing clip allowlists, exclusions, representative safeguards,
  geometry tolerances and publication checks are unchanged.
- Writes only a read-only JSON evidence report; no candidate SQLite writes,
  release changes, reference updates, or new source downloads. Temporary
  decompressed source copies are opened read-only and discarded.
- Syntax checked locally; full geographic execution requires the user's
  pinned archives and installed Shapely/pyproj environment.

```bash
python3 scripts/stage_india_local_border_corrections.py \
  --release-dir "$BASE" \
  --current-manifest "$WORK/india-district-v5/manifest.json" \
  --neighbor-report "$WORK/india-neighbor-pack-review.json" \
  --soi-states "$SOI" \
  --overlap-report "$WORK/india-local-border-overlaps.json"
```

Review this report before authorizing any additional geometry IDs. Do not
remove Nanded or broaden the local mask. Keep the published packs and latest
verified manifest unchanged during this review.


### 28 December — exact overlap review completed; local v5 candidate authorized for staging

The WSL read-only preflight finished for both MH and RJ using the pinned
neighbour report and the existing source archives and SOI-derived reference.
Its complete evidence is preserved in
[`reviews/IN-MH-RJ-v4-local-border-overlaps.json`](reviews/IN-MH-RJ-v4-local-border-overlaps.json).
SHA-256: `6c2733a79c572cbaf165a86118ee8960aee5a69f1ccf7ed19e2191937cba5e8e`.

| Pack | Original geometry ID | Retained place ID / name | Intersection (km²) | Replacement rings |
| --- | ---: | --- | ---: | ---: |
| MH | 400 | 34160 Maharashtra | 5.941420723 | 5 |
| MH | 452 | 34178 Nanded | 0.001791934 | 1 |
| MH | 709 | 34376 Mukhed | 0.001791934 | 1 |
| RJ | 129 | 36427 Rajasthan | 3.724994380 | 6 |
| RJ | 441 | 36707 Neemrana Tehsil | 3.724994380 | 2 |
| RJ | 527 | 36792 Kotputli-Behror | 3.724994380 | 2 |

All six encoding previews passed, all retained owner representatives are
outside their exclusion mask, and all lower-level retained owners have
representatives inside the home SOI reference and their original ring.
No retained settlement geometry intersects either mask. Nanded and Mukhed
are legitimate Indian administrative objects; preserve their entire place
rows and all coverage outside the reviewed ~1,792 m² intersection in each
ring. These two intersections are overlapping administrative layers, not
separate areas to be summed. The masks remain local corroborated areas, not
survey-grade boundaries. The large MH state ring 400 is invalid in its source
representation; its reviewed even-odd polygonization and five-ring encoding
passed the preview. Other pre-existing geometry issues are not silently fixed.

The stage now requires the exact SHA-pinned `--reviewed-overlaps` input.
It replaces the previous owner-level permissive authorization with six
specific geometry IDs and owner IDs, verifies the complete overlapping-ring
set, source ring hashes, full owner records, mask equivalence, reviewed areas,
replacement ring counts, and the exact deleted geometry sets before writing a
candidate database. The four retained lower-level owners are also explicit
coordinate regression controls. All earlier invariants and release safeguards
remain in force.

Expected staged counts (not publication results):

| Pack | Before places | After places | Retained place rows edited | Removed places | Before geometry | After geometry |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| MH | 34577 | 34573 | 0 | 4 | 948 | 949 |
| KA | 25632 | 25631 | 0 | 1 | 602 | 601 |
| RJ | 36808 | 36804 | 51 | 4 | 543 | 545 |

Geometry row counts reflect deleted foreign/duplicate objects and the
replacement of polygons with holes by simple rings. Only the approved
local mask is excluded; no new name/source research was necessary. This
step reused the pinned archives, neighbour evidence and SOI-derived reference.
Python syntax and the pinned report parser have been validated locally.
The full candidate geographic and lookup checks must pass in WSL before
publication.

```bash
python3 scripts/stage_india_local_border_corrections.py \
  --release-dir "$BASE" \
  --current-manifest "$WORK/india-district-v5/manifest.json" \
  --neighbor-report "$WORK/india-neighbor-pack-review.json" \
  --soi-states "$SOI" \
  --reviewed-overlaps "$WORK/india-local-border-overlaps.json" \
  --output-dir "$WORK/india-local-border-v5"
```

No published data modified during the overlap review or script preparation.


### 28 December — MH/KA/RJ v5 staging passed

The user's WSL run at commit `f6ff75d` completed successfully.
The candidate is local and has not been published.

| Pack | Source/version | Candidate/version | Places retained | Changed retained rows | Removed places | Geometry rows | Coordinate regressions | Retained representative checks |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| MH | 4 | 5 | 34573 | 0 | 4 | 949 | 20 | 34573 |
| KA | 4 | 5 | 25631 | 0 | 1 | 601 | 6 | 25631 |
| RJ | 4 | 5 | 36804 | 51 | 4 | 545 | 61 | 36804 |

Totals: 51 retained place rows corrected, 9 removed places, 87 targeted/control
coordinate regressions, 97008 retained representative state-gate checks.
MH mask grid: 284 interior / 292 exterior samples; RJ: 239 interior / 337
exterior samples (1152 total). All geographic validators, state-gate difference,
unchanged logical data and gzip round-trip checks passed. Six exact original
retained rings clipped; no additional geometry scope or source research.
Nanded and Mukhed's place records remain intact.

Pinned candidate checksums from the user's successful staging output:

| Asset | SHA-256 |
| --- | --- |
| MH.db.gz | `358f0f62ea6953a84b06a88fcd0002691c28668e2f30516b6d9a97fd796cd557` |
| KA.db.gz | `49acd6be2c12e2a974196fdb4bf4c5e9b4b3eff8d5df9bcaa68f08ce423ff798` |
| RJ.db.gz | `f1cb50fa1a517f12cf6599a9fcd9d242efb3d9ee9b623524c4866d2eca472672` |
| manifest.json | `41a51c3dd91a30444393c022cc2d1ea29963a82f69a82011d6715ac31d708b54` |

The expected live manifest before publication remains
`0ff096d4cca51d7993339cb5dd21891ca2efc8a6f3684ecd352f7b205a6f27f1`.
The local bundle is `$WORK/india-local-border-v5`; the previous verified
manifest is `$WORK/india-district-v5/manifest.json`. Original MH, KA and RJ
archives are in `$BASE`. Before publishing: checksum all staged assets,
verify the live manifest and all three live source archives against these
baselines, confirm only MH/KA/RJ manifest entries differ, and check the QA
report's success flags. Upload the three archives before the new manifest;
re-download all four assets and compare exact bytes. Release asset replacement
is not atomic: if an upload fails, inspect the live assets before retrying
or restoring pinned originals. Until publication verification is reported,
the candidate must not be represented as the live release.

Separate scope still pending: TN/PY/KL neighbour-gate and hierarchy review.
No broad rescreening of other packs is called for by this staging result.


### 28 December — MH/KA/RJ v5 release verified

The user uploaded all three candidate archives and the manifest to the existing
`cell-data-v3` release, after comparing the live assets to their pinned
baseline. A fresh download compared byte-for-byte with the staged bundle.
The terminal output confirmed all three published entries are version 5 and
all archive SHA-256 values match the preceding staging table. The new verified
live manifest is
`41a51c3dd91a30444393c022cc2d1ea29963a82f69a82011d6715ac31d708b54`
(`$WORK/india-local-border-v5/manifest.json`). Keep the original nationwide
archives in `$BASE` for subsequent unchanged-pack checks. No republishing
of these three packs is required.

### 28 December — targeted Puducherry-neighbour review (TN/PY/KL/AP)

Remaining known southern evidence includes 15 exact TN-to-PY settlement
identities (including Kalmandapam, whose point does not agree with the
SOI-derived state reference), TN imported Puducherry/Villianur administrative
objects, PY Cuddalore level 6, and KL noncanonical Mahe/Puducherry gates.
The prior neighbour review demonstrated that the KL Puducherry gate accepts
points near Puducherry and Karaikal far from canonical Kerala, giving unrelated
nearest-settlement fallbacks. The imported or noncanonical descriptor flags
do not by themselves authorize deleting a record or geometry. A gate which
provides unique legitimate coverage must not be removed without checking it.

New read-only script: `scripts/review_india_puducherry_neighbors.py`.

- Uses the original nationwide archives for only TN, PY, KL and AP, checking
  each against the current verified manifest (these four entries were not
  changed by the nine-pack publication sequence since the nationwide scan).
- Pins the previously reviewed neighbour report
  `45f0d7ef992b1703ae1c05f23a5fb08ad60dd7d9db60a15661fdec900134046a`,
  priority report
  `ad3ef8dbe423a7965ee6b24fb3b17f5fed20c7c335e09c5d77ef43afb4a1cc46`,
  and state reference
  `4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`.
- Revalidates the 56 previously reviewed TN record identities and the 15
  exact settlement candidates; checks for other exact PY settlement matches
  in the surrounding packs and compares their owned settlement ring hashes.
  Nearby names alone are not considered duplicate proof.
- Reviews the 25 previously flagged TN administrative objects; uses the
  retained TN Cuddalore object as a hierarchy comparison; checks PY Cuddalore
  and the 22 already-flagged KL noncanonical level-4 objects. KA is used only
  as a reference for the KL/Karnataka descriptor inventory; its archives are
  not reanalysed. AP is a Yanam comparison, not a statewide review.
- Uses broad disjoint diagnostic windows for Puducherry, Karaikal, Mahe and
  Yanam; separately reports any PY stored/reference coverage or
  representatives outside the windows. Windows are not legal boundaries.
- Compares actual source even-odd state-gate geometry, canonical state
  geometry and the existing SOI-derived reference. Both directions of
  candidate canonical overlap are diagnostic only. Lists representative IDs,
  exact intersecting ring IDs, ring SHA-256 and original/intersection/remaining
  areas, with errors for any unmodelled geometry. Reports both genuinely
  unique coverage and remote noncanonical-gate acceptance. All affected
  administrative and settlement identities are kept distinguishable.
- Runs actual raw lookup checks only for selected affected/representative rows
  and probed controls across the four packs. All PY rows are small enough
  (112) to retain as controls. The 22 already-flagged KL descriptors are
  included so potential unique gate coverage is not lost. No new nationwide
  scan, clipping, hierarchy edits, transfers, or publication.

Existing source provenance: archived LocalTell OSM-derived packs; the pinned
SOI-derived state reference from
https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/states
(diagnostic, not a replacement surveyed boundary); official Puducherry
village/electoral and disaster-management material already reviewed in the
previous section, including
https://statistics.py.gov.in/sites/default/files/puducherry-glance-2024.pdf,
https://revenue.py.gov.in/downloads/dm/DDMP%20Vol-I%202024.pdf and
https://ceopuducherry.py.gov.in/electrol_rolls2026.php?c=22.
No new external dataset is downloaded in this step. Do not assign Kalmandapam
to TN merely on the state reference; the official PY listing and exact
duplicate evidence warrant explicit review of the conflict.

```bash
python3 scripts/review_india_puducherry_neighbors.py \
  --release-dir "$BASE" \
  --current-manifest "$WORK/india-local-border-v5/manifest.json" \
  --neighbor-report "$WORK/india-neighbor-pack-review.json" \
  --priority-evidence "$WORK/india-priority-evidence.json" \
  --soi-states "$SOI" \
  --output "$WORK/india-puducherry-neighbor-review.json"
```

Local syntax check and prior report scope/duplicate identity parser passed;
full geographic execution requires WSL and the user's source archives.
Review the JSON evidence before any further changes. The proof of a
settlement's correct jurisdiction and preservation of genuine coverage take
priority over indiscriminate removal of suspect labels. The report is not a
publication plan.


### 28 December — Puducherry targeted review completed; conservative correction plan

The WSL review at `e73bd09` completed successfully. Pinned evidence:
`$WORK/india-puducherry-neighbor-review.json`, SHA-256
`00bfa8b777aa396d291d0b2cb5c9b865d040c72e44aa61268dfff8760229522c`.
The source manifest remains the published
`41a51c3dd91a30444393c022cc2d1ea29963a82f69a82011d6715ac31d708b54`;
the original archives and pinned SOI reference are reused. The diagnostic
windows covered all PY source/reference geometry and 112 place records.

| Region | Canonical overlap (km²) | Host-side diagnostic consensus (km²) | Approved record-anchored local mask (km²) |
| --- | ---: | ---: | ---: |
| Puducherry / TN | 100.586190807 | 84.582772018 | 58.453562549 (5 components) |
| Karaikal / TN | 0.007015336 | 0.003253861 | 0 (unanchored) |
| Mahe / KL | 7.439822416 | 6.614066106 | 6.614066106 (1 component) |
| Yanam / AP | 27.920475475 | 24.022717427 | 24.022717427 (1 component) |

The masks are only intersections of stored host and PY canonical polygons,
PY state reference and outside the host state reference, restricted to
connected polygons containing proven wrong-pack representatives. They are
not full surveyed jurisdiction boundaries. Do not clip the unanchored
components, the reverse PY candidate, or the entire state from the reference.
The source/official evidence explicitly disagrees with the SOI-derived
point assignment of Kalmandapam; retain PY 59 and remove the proven
wrong-pack TN copy 17215, but do not expand the geometric mask on that
basis. It can still be accepted by TN's canonical gate until the disputed
boundary is separately resolved. Also retain unique TN records 1677
(Martuvam Healing Forest) and 15369 (Kothamangalam): only the SOI-derived
reference says PY, the stored PY state gate excludes the points and there
is no exact PY duplicate. Do not delete or transfer those settlements.

The official sources accessed on 28 December:
- https://yanam.gov.in/about-district/ — Yanam's UT jurisdiction.
- https://yanam.gov.in/village-panchayats/ — wards including Savithri Nagar
  and Guiriampeta (local spelling variant of the stored Gerempeta).
- https://yanam.gov.in/tehsil/ — distinguishes revenue villages from wards;
  do not relabel the four stored settlement types as official revenue villages.
- https://mahe.gov.in/ and https://mahe.gov.in/department-of-revenue-and-disaster-management/
  — Mahe belongs to PY, administered as Mahe sub-taluk.
- https://cuddalore.nic.in/revenue/ — Cuddalore taluk in Cuddalore district,
  Tamil Nadu.
- https://ceopuducherry.py.gov.in/admin/serviceelectors/AC_22.pdf#page=4
  and previously documented Nettapakkam electoral polling-station list
  — corroborate Kalmandapam in PY. Retain the exact stored settlement
  name; no reconstruction of a village boundary from an electoral address.

Exact correction scope:
- TN: remove 15 duplicate settlements (IDs 958, 959, 960, 1669, 1741,
  7239, 9704, 17092, 17093, 17094, 17213, 17214, 17215, 17230, 22234);
  each exact PY counterpart survives. The Nettapakkam town polygon 383
  is byte-identical to PY geometry 4. Remove the seven redundant imported
  noncanonical PY-related state/descriptor objects 21925, 21926, 21927,
  21928, 22150, 22157, 22158, and the imported district 22395 and taluk
  22445. All seven level-4 objects have no measured extension beyond the
  canonical gate. Retain TN Cuddalore taluk 22598, fix its district from
  Puducherry to Cuddalore (actual TN level-5 owner 22382). This covers all
  25 TN rows assigned district Puducherry. No broad name rewriting.
- PY: remove only imported Cuddalore taluk 112 and rings 58, 59;
  no settlement uses that subdistrict. Its area/coordinates corroborate the
  retained TN Cuddalore object. Keep all 100 PY settlement rows and all
  canonical state geometry. No reverse-mask clipping; residual false
  gate overlap remains explicitly unaddressed.
- KL: remove imported level-4 Mahe 9170 and Puducherry 9408 and level-6
  Mahe Taluk 9425 (rings 23, 261–276, 303). The 9408 object contains
  no KL settlement representative and is responsible for roughly
  494.227753 km² of gate extension beyond canonical KL, including remote
  PY, Karaikal and Yanam. Its removal is not a claim that every part of
  its footprint is outside legal Kerala: 0.078450661 km² of its extension
  intersects the KL state reference. This uncertain sliver is not
  independently corroborated canonical KL coverage and is deferred,
  rather than silently transferred or invented. All retained KL
  representative gate outcomes must be unchanged.
- AP: remove exact duplicates 31860 Yanam, 33563 Savithri Nagar, 33564
  Gerempeta, 33565 Sariyallippa (PY 66, 92, 93, 94 respectively) and
  imported Yanam Taluk 36628 (geometry 110). All four settlement points
  are inside both PY gate and PY reference; none owns unique geometry.
  The official material confirms regional jurisdiction and two ward
  spellings, but did not independently verify the exact stored spelling
  Sariyallippa. Its exact source counterpart and location corroborate
  the pack assignment, not a name-spelling correction.
- Do not touch unrelated TN/KL border/constituency descriptors in this
  batch. The review found genuine reference slivers outside canonical
  boundaries; indiscriminate deletion of all such gate objects could
  remove valid coverage. They remain a separate decision if needed.

Expected place changes before staging:

| Pack | Version | Source places | Candidate places | Edited retained rows | Removed |
| --- | --- | ---: | ---: | ---: | ---: |
| TN | 4 → 5 | 22692 | 22668 | 1 | 24 |
| PY | 3 → 4 | 112 | 111 | 0 | 1 |
| KL | 4 → 5 | 9503 | 9500 | 0 | 3 |
| AP | 4 → 5 | 37314 | 37309 | 0 | 5 |

Total 19 duplicate settlements + 14 imported/redundant administrative
objects removed; 1 hierarchy field corrected. The new
`scripts/stage_india_puducherry_corrections.py` checks the exact reviewed
report SHA, source archives, original rows, deleted geometry IDs and hashes,
duplicate geometry identity, and the anchored mask scope. For all four
packs, preview retained-ring encodings before writing any candidate DB.
Any unexpected overlap, failed encoding, unique settlement geometry, or
retained representative in an exclusion mask blocks staging. After encoding,
compare full logical rows, RTree, metadata/schema, actual state-gate unions
and retained representative outcomes, independent raw lookup controls and
local grid samples; verify all anchored points are excluded from wrong
host gates and KL remote controls previously accepted solely by object
9408 no longer resolve there. Only the four pack entries may change.
The output is local and never publishes. Other 32 pack entries unchanged.

Python syntax and report plan parser tested against the supplied evidence.
Full geographic topology/encoding and lookup tests are pending WSL execution.
Do not claim publication or full boundary resolution until the QA completes.

```bash
python3 scripts/stage_india_puducherry_corrections.py \
  --release-dir "$BASE" \
  --current-manifest "$WORK/india-local-border-v5/manifest.json" \
  --review-report "$WORK/india-puducherry-neighbor-review.json" \
  --soi-states "$SOI" \
  --output-dir "$WORK/india-puducherry-candidate"
```


### 28 December — Mahe Taluk complete-ring preflight guard

The first staging attempt at `31fcbd9` passed the TN and PY ring
preflights. It stopped before writing any candidate DB because the
complete KL deletion inventory contained an additional ring, 304.
The original KL Mahe Taluk review was a positive-area host-mask overlap
inventory, not a full ownership inventory: it reported ring 303, and did
not list 304. Keep the previous logged evidence and masks unchanged.

The reviewed KL place 9425 and retained PY place 111 are both level-6
Mahe Taluk administrative boundaries, have identical representative
coordinates, and match the PY state reference. The source archive
SHA-256 pins both actual databases. The corrected staging preflight
allows ring 304 only if all of these checks pass:

- KL 9425 owns exactly rings 303 and 304; the two place rows match the
  previous report, the counterpart remains in the PY pack, and the
  previously documented hierarchy-assignment restriction still holds.
- KL ring 275 (a separately reviewed southern Mahe component of the
  imported Puducherry gate) still matches its recorded geometry hash
  and bounding box.
- Ring 304 has a nonempty valid modeled polygon and its entire area is
  covered by the retained PY 111 geometry, within the existing numerical
  polygon tolerance. At least one PY counterpart ring must intersect it.
  No retained KL settlement representative may be contained in it.
- Print and record the actual ring hash, bounding box, PY counterpart
  ring IDs and hashes, uncovered area, PY canonical coverage comparison
  and comparison to ring 275. The evidence is included as
  `additionalGeometryEvidence` in the candidate QA. Do not infer the
  actual ring shape or its PY coverage from the error message alone.

The additional ring does not change the 33 proposed place removals,
the one hierarchy field correction, or any approved state mask. All
other geometry and lookup safety guards remain unchanged. If the
additional proof fails, no candidate DB is written. Syntax validation,
the actual pinned report plan parser and simulated acceptance/rejection
checks for the new guard passed. Actual ring geometry and full geographic
QA must still be tested against the WSL source archives. Re-run the same
staging command; publication is not yet authorized.


### 28 December — Puducherry-related four-pack staging passed

WSL output supplied after staging at commit `105eced` confirms all four
preflights and full candidate validations completed. The as-reported
candidate QA JSON is preserved at `documentation/reviews/IN-TN-PY-KL-AP-puducherry-candidate-qa.json`.
Source and candidate manifest SHA-256, respectively:

- `41a51c3dd91a30444393c022cc2d1ea29963a82f69a82011d6715ac31d708b54`
- `5362340767db470eb725f977629cef12fd9d92b13ebd7f901df46ed829cb9980`

| Pack | Version | Places before → after | Geometry before → after | Retained representative checks | Coordinate regressions | Candidate archive SHA-256 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| TN | 4 → 5 | 22692 → 22668 | 990 → 992 | 22668 | 198 | `03cfa550b9bf1e7bb3968ae0fd637ba3c9d732ab2fe5bb07c9496acdb37a2beb` |
| PY | 3 → 4 | 112 → 111 | 59 → 57 | 111 | 140 | `2b79f8c43a2cdd23b8e0725dae643ae0f5b531bea4ed3e3462f93b491886823b` |
| KL | 4 → 5 | 9503 → 9500 | 387 → 371 | 9500 | 176 | `eb56c6c85e86f3ca03fbfbf59bed9b7d53f78459619115e140f9141c68d58969` |
| AP | 4 → 5 | 37314 → 37309 | 817 → 818 | 37309 | 145 | `ffe0796971c47374331780aec2519e558b99dab4507d8f68af19d32c76565568` |

The additional KL ring 304 (place 9425) has byte-identical geometry to
retained PY ring 57 (place 111), SHA-256
`1d51d317e5f4ca605ea8d2316e250fac3fee18b6393382f6e1df024e98bfc9e8`.
Its area is 1.680499733 km²; zero area lies outside the retained taluk
counterpart, and no retained KL settlement representative lies within
it. There is a 0.001455579 km² discrepancy relative to the PY canonical
gate, explicitly logged as a source/reference geometry difference;
the PY gate was not modified to resolve it.

All 69,588 retained representatives, 659 coordinate lookup regressions,
250 mask-interior points, 450 nearby exterior points, and 110 remote
KL false-gate controls passed. These are separate QA categories, not
necessarily distinct coordinates. All four geographic validators, exact
state gate difference checks, schema/unrelated-row checks, and gzip
round trips passed. The total 33 place removals and one retained
hierarchy edit match the approved scope. Source archives and the other
32 manifest pack entries are unchanged. Deferred boundary disagreements
are not represented as resolved.

Candidate directory: `$WORK/india-puducherry-candidate`. Before
publication, verify the exact five candidate asset checksums and
re-download the live manifest and four source archives; all must match
the pinned pre-staging baseline. Upload the four archives before the
manifest, then re-download and compare all five published assets
byte-for-byte. The release assets are replaced sequentially, not
atomically; interruption may require restoring the pinned originals.
This record is staging evidence only. The release is not yet published
as of this entry.


### 28 December — TN/PY/KL/AP release publication verified

The maintainer's WSL publication output shows all five pinned candidate
asset checksums and the previous live manifest/source comparisons passed.
All five uploads (four archives followed by manifest) to the existing
`cell-data-v3` release succeeded. The subsequent download/byte
comparison passed for all five assets. The published manifest is now
`5362340767db470eb725f977629cef12fd9d92b13ebd7f901df46ed829cb9980`.
Published packs: TN v5, PY v4, KL v5 and AP v5, with the exact archive
hashes in the preceding candidate QA table. The other 32 pack entries
are preserved. The candidate directory and its reports remain the
local evidence archive; the committed candidate QA intentionally
represents the earlier staging event and is not rewritten as live QA.
No claim is made that remaining diagnostic boundary slivers are fixed.

## Next narrowed name review — Arunachal Pradesh Census identifiers

Do not run the 36-pack screening again. The original priority evidence
already identifies 14 AR v5 name candidates, 13 of which contain a six-digit
Census village code. The current AR entry is unchanged from the pinned
nationwide archive (SHA-256
`96d0fff5b85e87483b09909424e513c89e37558a792ee43b5dddedd131f3cee6`).
Do not reopen the prior Arunachal Pradesh foreign-label correction or
assume that boundary descriptors, indigenous names or name variants
are defects.

The following official Government of India ORGI Census 2011 sources were
consulted on 28 December 2026 via indexed tables:
- https://censusindia.mha.gov.in/nada/index.php/catalog/40939
  (Anjaw Primary Census Abstract, CD-block-wise village codes);
  the censusindia.gov.in mirror also provided indexed records.
- https://censusindia.gov.in/nada/index.php/catalog/6451/study-description
  (Anjaw village-level PCA and subdistrict-code cross-check).
- https://censusindia.gov.in/nada/index.php/catalog/162/download/298/DH_2011_1216_PART_A_DCHB_ANJAW.pdf
  (Anjaw District Census Handbook, village-location codes; notably PDF
  pages 87, 134 and 168).
These sources establish the matching Census identities, not current
legal boundaries or independent surveyed coordinates. The MHA catalog
identifies Geningko as 266835, Upper Taflagaon as 266829, and the village
record for Khupa as distinct from Khupa Township (266672).
The code/name mappings are specified in
`scripts/prepare_ar_census_name_review.py`. Keep local romanizations
Upper Traflagam and Khupa Village if source evidence is consistent; do
not mandate a spelling variant merely because a 2011 directory differs.
For ID 2233 (name only 266835), Geningko is a proposed name pending
source-object identity and any contradictory evidence. ID 245
("place") is separately reviewed; no guessed nearest-place name.

The script verifies the original and current manifest, exact archive
and priority-report checksums, metadata, and 14 actual SQLite rows.
It inventories any existing proposed-name records, exact-coordinate
records and geometry counts. It prepares 14 OSM evidence queries using
the existing read-only reviewer; review exact identities and all tags,
not a nearest-name heuristic. This is a narrow name-only investigation,
not re-analysis of the AR state boundary or all Indian packs.

```bash
python3 scripts/prepare_ar_census_name_review.py \
  --release-dir "$BASE" \
  --current-manifest "$WORK/india-puducherry-candidate/manifest.json" \
  --priority-evidence "$WORK/india-priority-evidence.json" \
  --output-dir "$WORK/ar-census-review"

python3 scripts/review_india_osm_names.py \
  --audit "$WORK/ar-census-review/ar-osm-input.jsonl" \
  --output "$WORK/ar-census-review/ar-osm-review.json" \
  --http-get
```

The parser and Python syntax were checked against the actual pinned
priority evidence. The WSL source archive review and OSM request remain
pending. No additional database modifications or publication yet.

Other name and administrative candidates remain in the existing priority
report. The legitimate Telugu/Odia local name candidates containing
"China" require individual geographic/name evidence; do not equate a
romanized Indian name token with Chinese jurisdiction. Avoid speculative
renaming of real camps/wards, former district names used as valid localities,
and unresolved boundaries. Address only corroborated defects.


### 28 December — 14 AR name candidates corroborated; names-only v6 staging

The maintainer's WSL source review succeeded at `4d5eb2a`. Both exact
reports are retained in `documentation/reviews/` and pinned:

- `IN-AR-v5-census-name-review.json`: SHA-256
  `b7352ba8c0451ca537ecb2aef82e839387f7900f543e10efe3d1dc31189c7c6a`.
- `IN-AR-v5-osm-name-review.json`: SHA-256
  `d340a56d1f51795a5aadc2a15fcc1cb50741c4399eb7848f389ab6a9e2c525bc`.

OSM contributors, Overpass GET source https://overpass-api.de/api/interpreter,
snapshot 2026-12-28T03:59:47Z. The reports show one exact old-label
match for each of the 14 rows, 12 zero-offset nodes and two ways whose
bounding-box centers are 8.8 m and 7.2 m from stored representatives.
The two ways own one stored geometry each. No edit is made to OSM.

| ID | Old display | Proposed display | Census code | OSM source |
| ---: | --- | --- | --- | --- |
| 245 | place | Administrative area: Limeking Circle | — | node 4476189887 |
| 653 | Thamptong 266699 | Thamptong | 266699 | node 8910386476 |
| 657 | Khuiliang 266751 | Khuiliang | 266751 | node 8910562111 |
| 678 | Khupa Village 266673 | Khupa Village | 266673 | node 8912362835 |
| 698 | Hoiliang 266714 | Hoiliang | 266714 | node 8917805847 |
| 701 | Chingraliang 266703 | Chingraliang | 266703 | node 8918183280 |
| 705 | Upper Traflagam 266829 | Upper Traflagam | 266829 | node 8919007722 |
| 709 | Matiliang 266674 | Matiliang | 266674 | node 8921179486 |
| 710 | Chirang 266667 | Chirang | 266667 | node 8921179488 |
| 718 | Machinla 266715 | Machinla | 266715 | node 8923715929 |
| 721 | Chiphugam 266713 | Chiphugam | 266713 | node 8924617551 |
| 730 | Mele 266697 | Mele | 266697 | node 8925204054 |
| 2216 | Pangung 266741 | Pangung | 266741 | way 963440412 |
| 2233 | 266835 | Geningko | 266835 | way 964239518 |

The prior Government of India Census sources support all 13 numbered
village identities. 12 existing names retain the source local spelling
minus the numeric suffix, including Upper Traflagam (official Census
spelling Upper Taflagaon) and Khupa Village (distinct from Khupa
Township). The OSM note on ID 705 incorrectly says 277829; the suffix
266829, source name and Census name/identity corroborate one another.
Do not perpetuate the erroneous note or treat the source as evidence
of a different village. ID 2233 has only the numeric label 266835
and the same code in the OSM note, matching Geningko in the Census,
with corroborating Anjaw/Chaglagam hierarchy. It does not gain a new
coordinate or revised settlement type.

OSM node 4476189887 for ID 245 has only name "place" and type locality,
no alternative label and no other nearby place candidates in the
500 m query. The official Upper Subansiri district administration
(https://uppersubansiri.nic.in/circles/ and
https://uppersubansiri.nic.in/administrative-setup/, accessed
28 December 2026) confirms Limeking Circle as an administrative
unit. The stored state/district/circle containment is AR 2344, Upper
Subansiri 2348, Limeking Circle 2455. Use the labelled administrative
fallback, not an invented settlement or the circle headquarters name.

Four clean-name peer records already exist: Hoiliang 2227,
Chingraliang 2229, Chirang 2234 and Pangung 676. Preserve both
representations (points/polygons and place types); no coordinate
merges, no automatic duplicate removal. OSM also has a Chinese-language
alias on Pangung, not the name stored here; it is documented only
in source evidence, not imported into a user-facing name.

The staging script pins both reports, the old archive manifest, latest
published manifest and AR archive. It verifies full source rows,
geometry ownership, representative containment for the two ways, and
stored administrative containment for the 14 affected rows. It updates
only the 14 name fields and pack version 5 to 6, compares complete
logical table contents and schema including the RTree, checks lookup
winner IDs at all available stored representative coordinates, and
runs 22 independent raw targeted/control lookups. Existing topology
findings (geometry 9 and 10) remain outside this name-only scope.
The schema-v3 validator is structural, not a claim that those existing
topology issues are fixed. No changes to the other 35 pack entries.
Expected: 2,786 places (2,772 unchanged, 14 changed, zero deleted),
380 geometries preserved. Only a temporary local candidate is produced.

```bash
python3 scripts/stage_ar_census_final_names.py \
  --release-dir "$BASE" \
  --current-manifest "$WORK/india-puducherry-candidate/manifest.json" \
  --census-report "$WORK/ar-census-review/ar-census-name-review.json" \
  --osm-report "$WORK/ar-census-review/ar-osm-review.json" \
  --output-dir "$WORK/ar-census-final-v6"
```

Syntax and both actual reviewed evidence parsers passed in the assistant
environment. The source DB and full lookup QA must still run in WSL.
Do not publish before the candidate checks pass.


### 28 December — AR v6 name-only staging passed

The maintainer's WSL output at commit `3345bbc` confirms the
source-report, SQLite, row-identity and lookup checks completed.
The as-reported candidate QA is preserved in `documentation/reviews/IN-AR-v6-census-candidate-qa.json`.
Candidate directory: `$WORK/ar-census-final-v6`.

- Source manifest: `5362340767db470eb725f977629cef12fd9d92b13ebd7f901df46ed829cb9980`.
- Candidate manifest: `b65b263f4c655a97a458f30630b13f0b57a3640f19f650a90ee73a4014e4a251`.
- Candidate AR archive: `1a317c966d682fc221ba5e7877394c2bf0b11fb9144242ed023e12a7ed843426` (407,461 bytes).
- 2,786 places, 14 name-only changes, 2,772 unchanged, zero removed.
- All 380 geometry rows and RTree entries, schema and unrelated
  logical contents preserved. All 35 other pack entries unchanged.
- 2,786 representative lookup identity checks and 22 independent
  targeted/control coordinate regressions passed.
- All 14 reviewed old labels no longer present; 13 Census code
  corrections and one labelled administrative fallback. All four
  same-name peers retained.
- Structural geographic validator and gzip round trip passed.
  Existing invalid-polygon findings and unresolved hierarchy or
  boundary issues are outside this names-only change.

Before publication, compare the live manifest byte-for-byte with
`$WORK/india-puducherry-candidate/manifest.json` and the live AR
archive with `$BASE/AR.db.gz`; verify both candidate SHA-256 values.
Replace AR.db.gz first, manifest.json last, then re-download and
compare both published assets. Sequential uploads are not atomic.
This is staged candidate evidence only, not published verification.


### 28 December — remaining AR geometry/hierarchy issues explicitly reopened

The maintainer requests completion of remaining confirmed AR problems
rather than leaving them outside the name-only v6 scope. The original
nationwide screening identifies exactly two invalid polygon findings,
seven overlapping subdistrict-polygon settlement flags, and one
coincident-coordinate settlement pair. The 14 reviewed name flags
were already corrected in the v6 candidate; they do not need re-review.
The 182 same-name/type/district groups are not automatically defects.

| Place ID | Geometry ID | Imported descriptor | Screening validity |
| ---: | ---: | --- | --- |
| 2190 | 9 | Lhou-Kitpi circle boundary | invalid |
| 2191 | 10 | Lumla-Bongkha Circle Boundary | invalid |
| 2192 | 11 | Lumla-Zemithang Circle Boundary | valid |
| 2193 | 12 | Lumla-Dudunghar Circle Boundary | valid |
| 2194 | 13 | Lhou-Tawang circle boundary | valid |
| 2195 | 14 | Kitpi-Tawang Circle Boundary | valid |

These are suspicious *descriptor objects* in the level-6 area
inventory, not confirmed standalone administrative circles. The
previous priority review found no hierarchy fields explicitly assigned
to any of their descriptor names, and identified seven affected
settlement representatives: Gispu ID 43; IDs 1676, 1677, 1678,
1986, 1987 and 1687. A closing segment applied to an open OSM boundary
way may have created false area coverage; source way closure and
vertex identity must be checked, not assumed. Even a structurally
valid polygon may be a false area if created from an open boundary
line. The official Tawang circle inventory contains the actual
individual administrative units, not combined descriptor names:

- https://tawang.nic.in/about-district/
- https://tawang.nic.in/directory/
- https://tawang.nic.in/subdivision-blocks/
- https://tawang.nic.in/tawang-district-map/

Accessed 28 December 2026; names include Tawang, Kitpi, Lhou,
Jang, Mukto, Thingbu, Bongkhar, Dudunghar, Lungla/Lumla and
Zemithang. The official lists establish administrative identities,
not digital boundary coordinates. Preserve the stored genuine
circle polygons and state/district gate; do not substitute guessed
boundaries or indiscriminately repair invalid rings.

The coincident pair is Old Dongrong, IDs 2136 and 2137, same name,
type, hierarchy and coordinate. Exact logical-row equality and
geometry ownership must be checked. If identical and neither owns
unique coverage, retain a stable representative and remove only the
redundant copy; otherwise defer rather than lose geometry.

The read-only script `scripts/review_ar_remaining_geometry.py`
reuses the exact **AR v6 local candidate** and old screening/priority
evidence. It rechecks the two invalid rings and all seven overlap
flags, reports actual remaining circle membership with the six
descriptors excluded only hypothetically, inventories genuine circles,
and compares source way sequences to stored ring sequences. A single
tight, exact-name Overpass GET fetch also checks the coincident pair.
Reports contain source ring hashes, raw OSM response, geometry owners,
all affected settlement records and residual hierarchy disagreements.
No pack is modified or published. Python syntax, actual scope parser,
and synthetic open-line sequence tests passed; WSL source geometry
and live OSM verification are pending.

```bash
python3 scripts/review_ar_remaining_geometry.py \
  --candidate-dir "$WORK/ar-census-final-v6" \
  --priority-evidence "$WORK/india-priority-evidence.json" \
  --screening-summary "$WORK/screening/india-screening-summary.json" \
  --output-dir "$WORK/ar-remaining-review"
```

If AR v6 is not yet published, hold that publication pending resolution
and keep v6 as the final consolidated target. If already published,
verify the live manifest and use a new version for any additional
changes. This review is the same in either case. Do not assume the
publication happened just because the candidate exists.

### 28 December — AR v6 published; AR v7 false polygons and duplicate staging

The maintainer's WSL output verifies the live `cell-data-v3` AR v6
asset and manifest against the staged candidate (archive SHA-256
`1a317c966d682fc221ba5e7877394c2bf0b11fb9144242ed023e12a7ed843426`,
manifest SHA-256
`b65b263f4c655a97a458f30630b13f0b57a3640f19f650a90ee73a4014e4a251`).
The later read-only review completed successfully. The raw supplied
evidence is archived unchanged in:

- `documentation/reviews/IN-AR-v6-remaining-geometry-review.json`
  (SHA-256 `aaf7c288dd4d0f1a37e15d7b87102ac35faa848742c5af86cf04bc23ff93465a`).
- `documentation/reviews/IN-AR-v6-remaining-osm.json`
  (SHA-256 `c9f2434fd87db25c8b86ffece0df64d71c03d9685fc9323dd2318b7a2bc9e4fa`).
  Overpass GET; OSM base timestamp 2026-12-28T04:18:05Z;
  report retrieved 2026-12-28T04:19:33.913800Z.

All six reviewed descriptor ways are explicitly **open** and have
matching name, administrative boundary and level-6 tags. Their stored
area rings are artificially closed. Every stored vertex (excluding
the artificial closing vertex) occurs in order in the corresponding
complete OSM line, with the same two endpoints. Three source lines have
additional intermediate vertices, so exact vertex count equality is
not needed and would reject valid source identity evidence.

| Place ID | Geometry ID | OSM way ID | Source vertices | Stored open vertices |
| ---: | ---: | ---: | ---: | ---: |
| 2190 | 9 | 727077467 | 16 | 13 |
| 2191 | 10 | 727077475 | 9 | 8 |
| 2192 | 11 | 727077476 | 10 | 10 |
| 2193 | 12 | 727077480 | 11 | 8 |
| 2194 | 13 | 727464319 | 3 | 3 |
| 2195 | 14 | 727464320 | 8 | 8 |

Geometry 9 and 10 are invalid. The other four are structurally valid
but semantically false areas. None is named as the district or
subdistrict of any other place. All four valid forced rings have
zero area outside the union of genuine stored Tawang circles. Remove
these six descriptor place/geometry/RTree rows only; do not repair
them into invented polygons. This resolves all seven **stored**
subdistrict-overlap flags. Preserve all ten genuine circle rows and
every retained geometry, including the state and district gate.

Old Dongrong, Tirap: IDs 2136 and 2137 are identical in every logical
place field other than ID. Neither owns geometry. The raw OSM response
also contains two distinct nodes with identical tags and location
(13851579829 and 13851609675). Preserve lower ID 2136 and remove
redundant ID 2137 locally only. Never deduplicate names alone.

#### Newly identified external hierarchy discrepancies — not a polygon fix

The above removes false overlap flags, but a stored-polygon agreement
does not establish official current jurisdiction. Independent review
of the official Tawang 2011 village directory and PCA TV (not CD
block assignments) shows the following historical discrepancies:

| ID | Local name | Stored circle after excluding false rings | 2011 official village name and code | 2011 circle |
| ---: | --- | --- | --- | --- |
| 43 | Gispu | Zemithang | Gispu 261415 | Lumla (01557) |
| 1676 | Muktur | Lumla | Muktur 261443 | Dudunghar (01558) |
| 1677 | Chelengdung | Lumla | Chellengdung 261428 | Dudunghar (01558) |
| 1678 | Pamdung | Lumla | Pamdung 261432 | Dudunghar (01558) |
| 1687 | Tseretse | Kitpi | Surbu/Tseretse 261580 | Lhou (01562) |
| 1986 | User | Lumla | Yuser 261423 | Dudunghar (01558) |
| 1987 | Marmey | Lumla | Marmay 261422 | Dudunghar (01558) |

Sources accessed 28 December 2026:

- Office of Registrar General & Census Commissioner, India: Tawang
  PCA TV, 2011, https://censusindia.gov.in/nada/index.php/catalog/6436
  (village/subdistrict codes). Circle code mapping:
  https://censusindia.gov.in/nada/index.php/catalog/42091 .
- Tawang District Census Handbook Part A:
  https://censusindia.gov.in/nada/index.php/catalog/182/download/378/DH_2011_1201_PART_A_DCHB_TAWANG.pdf
  (Dudunghar map and village list PDF pages 97–99; Lumla list page 121;
  Lhou list page 137). Older Census cross-check only, not a substitute
  for current surveyed boundaries.
- Tawang district disaster management plan,
  https://sdma-arunachal.in/storage/2020/10/DDMP-TAWANG.pdf
  (printed pp.162–163, village lists under Lumla and Dudunghar) provides
  corroboration for Gispu, Muktur, Chellengdung, Yuser and Marmey.
- Arunachal Pradesh Planning Department VVP 2024 list,
  https://www.arunachalplan.gov.in/wp-content/uploads/2024/06/list-of-identified-villagescovered-under-VVP.pdf
  (PDF p.7, Pamdung code 261432, combined Zemithang-Dudunghar **block**).
  This is not evidence of a precise circle boundary.
- Current district directory https://tawang.nic.in/directory/ confirms
  distinct circle identities; current village/panchayat lists
  https://tawang.nic.in/village-panchayats/ group villages and may
  aggregate circles, so do not treat the latter as a precise circle
  boundary file.

'User' is a legitimate local place name (Yuser in the 2011 Census),
not a placeholder. Retain it; spelling variants alone are not corrupt
names. Current official membership and geometry need reconciliation;
these seven are a targeted evidence queue and not proof that exact
present-day boundaries are known. The candidate exports all stored
Tawang settlement rows and their surviving circle matches to
`tawang-circle-reference-review.json` for this limited review. Do not
redraw circle polygons from named village points or blindly relabel
only the seven records while leaving their polygons inconsistent.

#### Stage AR v7 (local only)

```bash
export WORK="$HOME/india-pack-screening.bmWFK9"
python3 scripts/stage_ar_remaining_geometry.py \
  --candidate-dir "$WORK/ar-census-final-v6" \
  --review-report "$WORK/ar-remaining-review/ar-remaining-geometry-review.json" \
  --osm-response "$WORK/ar-remaining-review/ar-remaining-osm.json" \
  --output-dir "$WORK/ar-final-v7"
```

The stager pins the v6 manifest/archive and both exact reports.
It verifies the ordered open source way match, actual full place
rows, exact stored geometry and ownership, prior 14 names, and the
duplicate identities. It deletes only the seven reviewed place rows
and six geometry/RTree rows; increments pack version to 7. It
compares every retained logical row and geometry and RTree entry.
The RTree's internal shadow storage may change due to deletion, but
its logical entries must be identical apart from the six removals.
It validates geometry topology of every retained ring and reruns
all settlement containment checks, requiring exactly the seven
old overlap flags to disappear with no new overlaps or coincident
settlement groups. It compares lookup winners at all 2,786 original
representative coordinates, and 19 raw target/control lookups, including
outside-pack controls. Schema validator and gzip roundtrip must pass.
Only AR's manifest entry and generation timestamp change.

Expected: 2,779 places (all retained rows identical); 374 geometries
and 374 RTree entries; 0 invalid polygon rows, 0 stored subdistrict
overlaps, 0 coincident settlement groups; all fourteen previous name
corrections retained. No change to the other 35 packs. Separate
historical hierarchy discrepancy review remains open; this does not
claim full current official-circle conformance. Do not publish the
candidate solely on this evidence.

Python syntax and the exact evidence-only verifier (including all
six ordered source sequences and rejection of mismatched/closed
sequences) passed locally. Full SQLite/geometry and lookup checks
must be run in WSL against the pinned source.

### 28 December — AR v7 topology candidate validated; Tawang reconciliation

Maintainer WSL QA on commit `9cd7b70` passed. The local v7 candidate
has 2,779 places, 374 geometries and RTree entries; six false
administrative areas and one exact duplicate removed. All retained
logical rows, original state boundary, schema and 14 prior name
corrections preserved. Zero invalid retained polygons, zero stored
settlement overlap flags and zero coincident settlement groups.
2,562 settlement containment checks, 2,786 original representative
winner checks and 19 coordinate regressions passed, together with
schema validation and gzip roundtrip. These results are not proof
of Indian official circle membership.

- Candidate AR archive: `6322c5e367ca50f98e1ddb980e59a0c166e0159fba607ae992863654a561e413`.
- Candidate manifest: `3864554fe3279b6511475b2d317271e1e1627e538d1791d1e561b4b8edf7507f`.
- Raw maintainer QA: `documentation/reviews/IN-AR-v7-geometry-candidate-qa.json`
  SHA-256 `0cd32f93167c6edbc9c27d354a80dc036b7dd86a013aa8dfa2e8fc1e83312661`.
- Raw 154-settlement inventory:
  `documentation/reviews/IN-AR-v7-tawang-circle-reference-review.json`
  SHA-256 `c51dafaa6047097371227a198c041cb67a4205f4af6339170b064310005b041e`.
- AR v6 remains published; v7 is not authorized for release during this
  targeted reconciliation.

#### Reference investigation

Sources consulted 28 December 2026:

1. Survey of India Vector Data Catalog 2025, p. 22:
   https://surveyofindia.gov.in/UserFiles/files/Vector%20Data%20Catalog%202025%281%29.pdf
   lists Arunachal Pradesh district boundaries and village points,
   but subdistrict and village polygons as NA. Its state boundary
   remains the earlier pinned reference; do not infer circle
   coordinates from the state outline.
2. National Water Data Portal:
   https://nwdp.nwic.gov.in/dataset/sub-district-boundary
   offers national subdistrict data (updated May 2025), but Tawang
   coverage has not been established. No need to download the
   entire dataset just to test Tawang if a regional service succeeds.
3. BharatMaps/NIC government layer:
   https://mapservice.gov.in/gismapservice/rest/services/BharatMapService/Admin_Boundary_Village/MapServer/2 .
   Query only the stored Tawang district envelope with explicit
   WGS84 output. If direct service fails or has no usable Tawang
   features, the documented LGD-derived mirror provides
   `LGD_Subdistricts.geojsonl.7z`:
   https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/subdistricts .
   Mirror credits original LGD/BharatMaps, datameet; CC0 as stated
   by publisher. Compare it as a diagnostic reference, not as a
   guarantee of current official survey geometry. Capture exact
   bytes/hash, source circle properties and matching/unmatched
   records. Do not modify state or district geometry.
4. Current official Local Government Directory (Ministry of
   Panchayati Raj): https://lgdirectory.gov.in/downloadDirectory.do
   and its OGD catalog
   https://data.gov.in/catalog/local-government-directory-lgd .
   Select Village directory for Arunachal Pradesh; a CSV export
   with state, district, subdistrict, village name and LGD code
   is preferred (not Panchayat or CD block data). No CAPTCHA
   bypass. Compare the district roster with exact name and four
   previously reviewed Census aliases; shared or fuzzy names
   are not identity proof. Capture source CSV hash and only
   relevant Tawang records.
5. State GIS agency APSAC:
   https://www.srsac.arunachal.gov.in/admin/geospatial.html lists
   circle polygon and settlement point layers. Access may
   require a data request; not acquired. The official district
   directory, census and disaster plan cited above remain useful
   membership/name evidence, not substitute polygon geometry.

The v7 inventory also contains two generic/abbreviated candidates
(56 BR1, 59 Trailhead), plus rows 2105–2118, 2164–2165 with
romanized names that warrant source verification. They are
**candidates**, not a finding that every such name is foreign:
for example Yabab is in the current district village list
(https://tawang.nic.in/village-panchayats/). We must not remove
an Indian local name because it is unfamiliar. Query only those
18 exact representative coordinates via OSM to inspect original
tags, including any genuinely Indian/local counterpart. If a
foreign-only source label is established and no verified Indian
settlement name exists, consider the previously documented
administrative fallback after jurisdiction verification rather
than inventing a village name. The selection is limited to the
already-needed Tawang review, not a new nationwide name scan.

#### Read-only comparison

`scripts/review_ar_tawang_reconciliation.py` pins all four
v7 assets/reports, verifies complete stored Tawang identities,
and compares retained circle polygons with independent
BharatMaps-derived geometry, including area differences,
reference overlaps and extent outside the preserved state and
district. Each stored settlement receives an independent
point-in-polygon result and (if supplied) LGD exact/previously
reviewed alias membership. Mismatches are explicit even when
government references disagree. Geometry or source errors are
reported, not silently treated as success. No row, boundary,
archive, manifest, release or OSM source is edited.

Download the current official LGD Arunachal village CSV to
`/mnt/c/AR_Files/ar-lgd-villages.csv` if the portal allows
export. It is optional for the immediate geometry diagnostic,
but without current membership the hierarchy review remains open.

```bash
export WORK="$HOME/india-pack-screening.bmWFK9"
LGD=/mnt/c/AR_Files/ar-lgd-villages.csv
args=()
[[ -s "$LGD" ]] && args+=(--lgd-villages "$LGD")
python3 scripts/review_ar_tawang_reconciliation.py \
  --candidate-dir "$WORK/ar-final-v7" \
  --output-dir "$WORK/ar-tawang-reconciliation" \
  "${args[@]}"
```

If the government boundary service is unavailable, use the above
mirror only as a fallback. The same command accepts
`--boundary-reference /path/to/LGD_Subdistricts.geojsonl` and
`--skip-osm` to avoid refetching source tags already captured.
Use a fresh output directory each run. Return
`tawang-reconciliation-review.json` and
`tawang-name-source-review.json` if created, plus the filtered
reference GeoJSON if present. Report partial or absent coverage
as a blocker rather than using arbitrary replacement polygons.
Source scope, CSV/GeoJSON/JSONL parser fixtures and Python compile
passed locally; actual geometry, remote downloads and current
membership need WSL verification.


### Tawang follow-up: source-name evidence and unavailable jurisdiction references (28 December 2026)

The first reconciliation run returned **zero** independent circle
polygons and zero LGD village rows. This is absent reference coverage,
not proof of correct hierarchy. The government service failed TLS
certificate verification (unable to get local issuer certificate);
the optional LGD CSV did not exist. Never bypass TLS with `curl -k`.
The seven Census 2011 disagreements remain open: Gispu, Muktur,
Chelengdung, Pamdung, User, Marmey and Tseretse. Do not infer their
current circle or redraw a boundary from the historical list.

The OSM query succeeded: all 18 exact stored representative coordinates
matched distinct source nodes, including exact display name and place type.
Archive these three unmodified evidence files:

- `documentation/reviews/IN-AR-v7-tawang-name-source-review.json`,
  SHA-256 `b39348af0e0bb422f2324f82bf6da375c01c7e6934d6e27eb0e31f029bfba1a3`
- `documentation/reviews/IN-AR-v7-tawang-osm-source-nodes.json`,
  SHA-256 `022ddc0fc65b5a421ccfb77e0cfa4fd5c6d6a7541ec5a66a33b456b73a365917`,
  OSM timestamp 2026-12-28T04:38:21Z.
- `documentation/reviews/IN-AR-v7-tawang-reconciliation-review.json`,
  SHA-256 `b67082d35ed7c59eb0f7d514c4c8744f1d22a6eec7dee4f1f105ba99b8318c96`.

#### Display-name decisions

Source tags alone do not establish the official settlement name.
The following 13 Latin-script display names are consistent with
Chinese-script source transcriptions; no independently corroborated
Indian settlement spelling at the exact point was established.
Replace the display name with the explicit, non-settlement administrative
fallback `Administrative area: Tawang district`, only if the stored
Tawang district, stored AR state and pinned SOI AR state all cover the
point. Keep the original point, type, district, circle and ID. Do
not transliterate the Chinese source or guess an Indian counterpart.

| Record ID | Old display name | Exact OSM node |
|---|---|---|
| 2105 | Redeng | 13363738087 |
| 2106 | Kangmujuece | 13363738088 |
| 2107 | Bulaisen | 13417214332 |
| 2108 | Jieluduisong | 13417214333 |
| 2109 | Saierdinggong | 13417214334 |
| 2110 | Dangleng | 13417214335 |
| 2111 | Duola | 13417214336 |
| 2113 | Bangde | 13449278990 |
| 2114 | Geibi | 13449278992 |
| 2115 | Aodong | 13449278993 |
| 2117 | Sazhe | 13449278995 |
| 2164 | Ajidong | 14161801594 |
| 2165 | Xiongbaze | 14161801595 |

IDs 56 (BR1, node 342098244) and 59 (Trailhead, node 342098286)
are generic locality descriptors; apply the same fallback. The 13
transcriptions are not proof that a place is foreign or nonexistent.
Aodong/Audung and Bangde/Bathung are not proven exact-coordinate
identities; do not use these guesses.

Retain 2112 Beghar (node 13449278989, Census village 261541),
2116 Khrimu (node 13449278994, Census village 261547) and 2118
Yabab (node 13449278996), independently listed Indian place names.
Their OSM Chinese-language tags are not the stored display label.
The government village list and the Census handbook support these
names, not exact current circle membership. No OSM source is edited.

References accessed 28 December 2026:
- Tawang district Villages & Panchayats: https://tawang.nic.in/village-panchayats/
- Census of India Tawang District Census Handbook catalog:
  https://censusindia.gov.in/nada/index.php/catalog/6436
- Census 2011 Tawang village directory (Part A):
  https://censusindia.gov.in/nada/index.php/catalog/182/download/378/DH_2011_1201_PART_A_DCHB_TAWANG.pdf
- Overpass: https://overpass-api.de/api/interpreter
- Previously pinned Survey of India state reference (SHA-256
  `4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`).

`scripts/stage_ar_tawang_name_fallbacks.py` pins the v7 geometry
candidate and all three new evidence files; verifies all 18 identities,
then changes exactly 15 names. The proposed release remains v7, since
v6 is the published predecessor. Preserve 2,779 places, 374 geometry
rows and RTree, all other logical rows, the state boundary and all
14 earlier v6 name corrections. Retain the seven prior v7 removals.
Require all representative identity checks, 22 targeted/control
lookups, schema validator and gzip round trip. A fresh archive and
manifest are staged only; no release is published. The actual
coordinate and database validation must run against the WSL assets.
Local evidence verification and Python compile passed. No claim that
all AR hierarchy has been resolved.

#### Boundary and LGD fallback references

The BharatMaps-derived LGD subdistrict archive published by
ramSeraph/datameet is listed at
https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/subdistricts
(`LGD_Subdistricts.geojsonl.7z`, CC0 according to the publisher,
attribute datameet and Government of India / BharatMaps).
It is a third-party mirror, not a new official survey. The review
script accepts a local archive extract and records its SHA-256.

For LGD, prefer the official export:
https://lgdirectory.gov.in/downloadDirectory.do and
https://data.gov.in/catalog/local-government-directory-lgd .
If unavailable, a dated mirror of that roster is
https://github.com/vanga/india-local-government-directory/tree/d43ab199f27e472f64f88d291a7cf9511aa899ed/data
(`lgd_villages.parquet` and `lgd_villages.metadata.json`).
Metadata lists 676,743 rows, generated 2026-05-25T10:12:47.864334+00:00,
upstream official allVillagesofIndia CSV SHA-256
`28586da9670009423972b063452c2d38907c9769857850f2d2c081c4edbe3547`.
This May snapshot cannot alone establish December membership. Record
the date, source URL, checksums, and extract only Tawang.
The review script now accepts standard official CSV header aliases
and optional LGD source URL/metadata; tested using a synthetic
101-row CSV in the official header format. Review original v7
geometry for hierarchy resolution, not the partially modified
display-label candidate. No broad nationwide reanalysis is needed.


### India map display-script policy and verified Tawang name candidate (28 December 2026)

The India display policy is to ship verified Indian official/local
place names, in established Indian-language scripts or verified
romanisation, without Han ideographs or Bopomofo in the displayed
map data. A Chinese-script tag is not evidence that the underlying
place or local name is foreign: retain verified Indian place names
such as Beghar, Khrimu and Yabab. If the precise settlement name
cannot be verified, use an explicitly marked administrative fallback
within corroborated jurisdiction, not a fabricated translation.
Native Tibetan, Urdu, Indic and other local scripts are not Chinese
script and are not grounds for deletion. Preserve original source
tags in documentation/reviews only for traceability; never import
them as map labels. This is a product display policy, not a
determination of language, ethnicity or legal status.

The user successfully staged the Tawang changes on WSL:
- Final unpublished name candidate `AR.db.gz` SHA-256
  `401c248d380e8a94a6a9589ea8df3a8716d9fff476ce70bf9c9c1719fe7cf376`;
  candidate manifest SHA-256
  `353280459e3badf965d9e27b78ab7cb7e6f94c9b57aea085b6add937afd114a9`.
- 2,779 places and 374 geometry rows, 15 changed names (13
  unverified transcriptions and two generic descriptors), zero
  reviewed old labels remaining. All 2,779 representative identity
  checks and 22 coordinate regressions passed, schema/other rows
  unchanged, geometry/RTree unchanged, gzip round trip passed.
- 14 v6 names and seven v7 removals preserved. Actual live version
  remains v6. Seven historical circle discrepancies remain open;
  both independent circle and roster coverage were absent.
  Do not publish until review is complete.

`scripts/check_india_display_scripts.py` is a lightweight read-only
release gate. It matches all 36 manifest entries by compressed
size and SHA-256 against archives already cached under the supplied
workspace. It decompresses to a temporary directory, checks
uncompressed size and pack metadata, and scans all schema-v3
place text fields and manifest pack names for Han ideographs
(including supplementary ranges, compatibility forms, radicals
and strokes) and Bopomofo. It records exact rows and code points
only for affected records, and returns nonzero if there are
findings or any missing/mismatched archive. Other scripts remain
unmodified. The Han script is shared across languages, so we
describe this as a script-display constraint, not a language
classifier. Latin-script transcriptions require separate
source-backed review as before. Unit tests cover supplementary
characters, mixed labels, native scripts, checksum resolution
and hierarchy-field detection. No edits, geometry scan, or
publication occur. Run on the candidate manifest before publishing:

```bash
export WORK="$HOME/india-pack-screening.bmWFK9"
python3 scripts/test_india_display_scripts.py
python3 scripts/check_india_display_scripts.py \\
  --manifest "$WORK/ar-tawang-name-final-v7/manifest.json" \\
  --archive-root "$WORK" \\
  --output "$WORK/india-display-script-review.json"
```

Review only the resulting flagged pack IDs, if any. Reports
must distinguish a complete zero-finding pass from missing
archives. Repeat the gate on the final hierarchy-resolved
candidate manifest before release upload.


#### Nationwide display-script gate: WSL pass (28 December 2026)

The user supplied the completed gate output at
2026-12-28T04:49:53.256530+00:00. The pinned candidate manifest was
`353280459e3badf965d9e27b78ab7cb7e6f94c9b57aea085b6add937afd114a9`.
All 36 manifest-matching archives were scanned; 313,736 records,
0 affected records, 0 affected manifest names, 0 failed packs,
no flagged pack IDs, pass=true. Both script unit tests passed.
No files were modified and no release published by the scanner.
This is the recorded terminal-summary evidence; full row-level
report remains in the user's WSL workspace. The gate does not
certify the origin of every Latin-script name or current hierarchy.

#### Targeted Tawang corroboration via LGD Census identifiers

To avoid relying on village spelling, the comparison now retains
`census_2011_code` from the LGD roster and reports separate unique
exact historical Census village-code matches for all seven
previously identified disagreements. The Census code is a
cross-reference, not proof of current circle or location. The
original name/alias comparison remains separate; disagreement
between geographic coverage, name evidence and code evidence
is recorded for review, not silently reconciled.

Pinned roster from the May 2026 LGD mirror:
https://github.com/vanga/india-local-government-directory/tree/d43ab199f27e472f64f88d291a7cf9511aa899ed/data

- Snapshot date 2026-05-25T10:12:47.864334+00:00.
- Parquet SHA-256:
  `3e67b5528351a49b50a4c7e2d9e54005b4be4d679c60e2d5d4156dc20bc51e1b`
- Upstream CSV SHA-256:
  `28586da9670009423972b063452c2d38907c9769857850f2d2c081c4edbe3547`
- Source: Local Government Directory, Government of India,
  https://lgdirectory.gov.in/downloadDirectory.do

`scripts/extract_tawang_lgd_snapshot.py` checks the archive and
upstream metadata against these pins and extracts Tawang only,
retaining the Census cross-reference and village status. DuckDB
is needed just for this Parquet extraction; use an isolated
virtual environment. The read-only comparison can use the
BharatMaps-derived LGD subdistrict asset previously documented
at https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/subdistricts .
Record release asset metadata and checksums. Only Tawang features
are examined. Preserve the original v7 geometry candidate for
the spatial comparison and the validated v7 name candidate for
any subsequent staging. No unsafe TLS bypass, guessed
boundaries or bulk changes. Python compilation and synthetic
LGD CSV Census-code parsing passed locally; actual Parquet
extraction and Shapely/pyproj geometry comparisons require the
user's WSL environment. The LGD roster is a dated snapshot and
cannot establish changes after May 2026.


### Tawang LGD and spatial evidence (28 December 2026)

WSL extraction passed against the pinned May 2026 Parquet.
233 district roster rows; CSV SHA-256
`a7278f5c276e913aba80f60d4369ec6631315c14eb3d19d6c5f1fd9e69d0cbd9`.
Metadata SHA-256
`50e7a59cde7aa1eff46c85d05342bd55969f8889dadddfa0dd1652a86bd530aa`.
BharatMaps-derived LGD subdistrict JSONL SHA-256
`342fd020fd0fb3a0195c7b04112b84cbc81023e32b60cc39223a7f19abc7d09f`.
The 04:54:52 UTC review examined 154 stored settlements; 9 normalized
circle polygons, 50 exact/alias LGD matches, 133 unambiguous reference
point memberships, 14 stored vs spatial differences, 20 stored vs
LGD-name differences and 9 spatial vs LGD-name differences.
All seven historical Census village codes matched uniquely to the
May 2026 LGD roster, with the same historical circle assignments.
All seven conflict with the mapped representative locations. No
source errors. The unrecognized tenth feature is TAWANG HQ, LGD
subdistrict 1559, Census 01559, OBJECTID 3106. The roster has 74
Tawang Hq rows. Normalize the explicit alias to Tawang before
interpreting counts (do not treat this as a rename).

Archived exact source files:
- IN-AR-v7-tawang-lgd-reconciliation-review.json, SHA-256
  `e06160824312dddda815f60fd8f3529292e60a82883b20d43723cb80b1efc8fe`
- IN-AR-v7-tawang-lgd-villages.json, SHA-256
  `6c185a3d3e9d8cc0fb3588bdf16e5660fac2f28b1eec96dac611b9d233cc0dc7`
- IN-AR-v7-tawang-lgd-circle-boundaries.geojson, SHA-256
  `80e935db6236ceeba7aadcb4dd5fdc7b10e5a4f544b2953814daf4f9f2ee3dc1`
  (nine features before HQ normalization, not a complete district).

#### Ten corroborated village membership corrections

| ID | Name | Old circle | Verified LGD circle | Census code | Evidence |
|---|---|---|---|---|---|
| 43 | Gispu | Zemithang | Lumla | 261415 | Census plus unique LGD code |
| 1676 | Muktur | Lumla | Dudunghar | 261443 | Census plus unique LGD code |
| 1677 | Chelengdung | Lumla | Dudunghar | 261428 | Census plus unique LGD code; Challengdung |
| 1678 | Pamdung | Lumla | Dudunghar | 261432 | Census plus unique LGD code |
| 1687 | Tseretse | Kitpi | Lhou | 261580 | Census plus unique LGD code; Surbu |
| 1986 | User | Lumla | Dudunghar | 261423 | Census plus unique LGD code; Yuser |
| 1987 | Marmey | Lumla | Dudunghar | 261422 | Census plus unique LGD code; Mramey |
| 32 | Bomdir | Tawang | Kitpi | 261528 | Unique LGD name plus reference geometry |
| 2112 | Beghar | Tawang | Kitpi | 261541 | Unique LGD name plus reference geometry |
| 2116 | Khrimu | Tawang | Kitpi | 261547 | Unique LGD name plus reference geometry |

For the seven code-backed cases, official village administrative membership
is distinct from physical representative point containment. The existing
and independent polygons disagree with the official roster, with
reference distances to the LGD circle from roughly 41 m to 1.24 km.
Do not move representative points, redraw an estimated dividing line,
or replace all circle polygons: the reference itself also extends beyond
the stored state/district, notably Zemithang (66.67 square km) and Thingbu
(14.54 square km). These are differences between datasets, not established
survey errors. A numeric village-code match does not prove exact coordinates.
For the three unique-name cases require the full ten-circle comparison
still has exactly one independent covering circle matching LGD.

`scripts/stage_ar_tawang_hierarchy.py` requires the exact original
report and a normalized rerun with identical reference input checksums,
233 LGD rows and all ten circles. It verifies all 154 stored Tawang
source identities against the validated v7 name candidate, and corrects
only ten `place.sub_district` fields. Names (including 15 new fallbacks),
representative points, state/district and circle geometries, RTree,
schema and all other logical rows must be unchanged. Check all 2779
representative lookup winners plus targeted/control display regressions,
validator and gzip round-trip. Retain version 7, published predecessor
v6. The residual reference conflicts are explicitly reported after the
changes, not labelled resolved. No publication by the staging script.
Local Python compile, original report evidence assertions and Tawang HQ
normalization passed; full ten-circle rerun, SQLite validation and
coordinate checks remain WSL work.


### Tawang ten-circle reconciliation: WSL validation and final evidence decision (2026-12-28)

The WSL rerun recognized all ten circles, including TAWANG HQ, and 233 LGD
villages. Of 154 selected settlements, 150 had unambiguous spatial reference
matches and 50 exact/alias roster matches. The ten initial membership changes
passed schema-v3, all 2779 representative identity checks, 29 targeted/control
coordinate regressions and gzip round trip. No points or polygons changed.
The v7 hierarchy candidate is not published; the official roster is evidence
of administrative membership, not survey-grade point location.

Pinned WSL results (exact files, archived under documentation/reviews):

| File (prefix IN-AR-v7-tawang-) | SHA-256 |
|---|---|
| complete-review.json | fd76000102f6c63408ab244f9638e2e38f61392a322a635fcb80805f0f3833d5 |
| hierarchy-candidate-qa.json | 9493caba8918b22e8e3ed284a9f9a60a548c799076be63e1ee3365200ae886f0 |
| hierarchy-changes.json | fd80eb7da9759782e4c8c4c630929b3a443f8cb158ac9684737b55ae5819d090 |
| hierarchy-coordinate-regressions.json | 32b52c73ba88bd2139c62cb8b57e4a1e0fe1544168c3e855ece21c614c76f24f |
| hierarchy-remaining-reference-disagreements.json | 3e1210a0367f06b2fc41e65cd8af595a22a65a9336031045df8237c15a25178f |

Hierarchy candidate archive SHA-256:
`1e0599de8b2d1ca4eb108f64532e41e08f3cd2d455bb1b8a1d3f987312977a06`.
Candidate manifest SHA-256:
`6e4405b632147c30fa4c4898575cc0ef2aa08d5ab6ef7a580170f2b7c52f74ee`.
The live predecessor remains v6
(`1a317c966d682fc221ba5e7877394c2bf0b11fb9144242ed023e12a7ed843426`).
Retain v7 for all unpublished candidate iterations.

#### Remaining 28 records: evidence-backed dispositions

The original 28 are not 28 demonstrated errors. Two additional cases can
be reconciled with both official and spatial evidence; seven more village
membership fields can be corroborated by the historical Census and the
unique LGD roster names; five unnamed points lack evidence for a circle.
One independently corroborated spelling is also corrected.

| ID | Place | Existing circle | Planned membership |
|---|---|---|---|
| 33 | Lhou | Kitpi | Lhou (gazetted headquarters + polygon) |
| 61 | Sakyur | Tawang | Lumla (261402) |
| 375 | Jangda | Thingbu | Lhou (261584) |
| 1685 | Jamkhar | Tawang | Kitpi (261538, Jamkhar/Shemghar) |
| 1686 | Singsore Ani Gompa | Tawang | Lhou (261571) |
| 1689 | Bomja | Jang ADC | Bongkhar (261605) |
| 2069 | Sanghar | Lumla | Dudunghar (261434) |
| 2162 | Tsewkhar | Kitpi | Lhou (261562, Tsewkhar/DHPD Colony + polygon) |
| 2163 | Mirba | Jang ADC | Mukto (261591) |

The seven named roster matches have unique village codes and the cited
administrative records agree on membership, but the polygons disagree.
For Bomja especially (about 17 km from the named reference circle),
the roster and Ministry of Panchayati Raj SVAMITVA record support the
membership field, not an independently established identity of the
representative point. Do not move that point or present the apparent
coordinate conflict as resolved. The gazette identifies Lhou as an
administrative headquarters; Tsewkhar/DHPD Colony is a documented alias.
For ID 1986, change the stored label User to Yuser (Census 261423, LGD
and district sources), retaining its already corrected Dudunghar membership.

For IDs 2019, 2074, 2113, 2114 and 2115, retain their coordinates and
verified Tawang district; set the display name to
`Administrative area: Tawang district` and `sub_district=NULL`.
Neither a boundary match alone nor an unsupported transliteration can
establish which village these unnamed points represent. The nullable
field explicitly represents uncertainty, not a newly named locality.
This also removes two older circle-level fallback labels. Client UI
handling of the nullable field is not separately tested here.

Remaining disposition records (26):
- 14 village membership/spatial conflicts: the seven prior code-backed
  rows (43, 1676, 1677, 1678, 1687, 1986, 1987) plus the seven additional
  named roster rows (61, 375, 1685, 1686, 1689, 2069, 2163).
- Three spatial-only differences without sufficient roster/identity
  corroboration (201 Nehru Market, 380 Old Market, 1465 Chakzam).
  Keep the existing assignments pending stronger evidence.
- Four independent-reference coverage gaps (356 Chumi Gyatse (N),
  1460 Yangtse sector, 1462 Chumi Gyatse (S), 1468 Lap). Do not remove
  Indian places merely because the second reference lacks coverage.
- Five uncertain circle fields withheld as described above.

Thus 21 actual geographic/reference limitations remain; five uncertain
fields are withheld and two records are corroborated against both
references. This is a targeted evidence review, not a comprehensive
resurvey. The differing reference geometries and representative point
identities do not justify redrawing the jurisdiction. Preserve the
previous six open-way polygon removals, duplicate removal, state
boundary, all remaining coordinates, and previous name corrections.
No claims that every geographic discrepancy is fixed.

References consulted (in addition to the archived LGD snapshot and
independent circle geometry provenance above):
- Census of India, Tawang district 2011 village directory/PCA:
  https://censusindia.gov.in/nada/index.php/catalog/6436/study-description
- District Census Handbook, Tawang, village and town directory:
  https://censusindia.gov.in/nada/index.php/catalog/182/download/378/DH_2011_1201_PART_A_DCHB_TAWANG.pdf
- State gazette, Lhou circle headquarters (page 22):
  https://printing.arunachal.gov.in/uploads/pdf/6a2126d8371ce_1780557528.pdf#page=22
- District directory: https://tawang.nic.in/directory/
- District village/panchayat directory: https://tawang.nic.in/village-panchayats/
- SVAMITVA village record, Tawang/Bongkhar, Bomja Census 261605:
  https://svamitva.nic.in/svamitva_audit/manageORIDataTransferhome.html?districtCode=238&stateCode=12&tehsilCode=6557&type=3

`scripts/stage_ar_tawang_final_review.py` pins the complete review,
remaining report and the original 233-row LGD extract (SHA-256
`6c185a3d3e9d8cc0fb3588bdf16e5660fac2f28b1eec96dac611b9d233cc0dc7`,
from ar-tawang-reference-review, not the normalized v2 extract), and pins
the hierarchy candidate and its QA. It verifies all 154 reviewed identities,
then changes 15 distinct records (14 subdistrict values, three labels;
two records change both), including nine additional corroborated circle
memberships, five withheld circle fields and one verified spelling.
Check all 2779 representative winners, 40 targeted/control lookups,
schema and all other logical rows, geometry/RTree, validator and gzip.
Retain 2779 records and 374 geometry rows and 35 unchanged pack entries.
Produce explicit reference-disposition.json and final QA. Local Python
compile and the actual attached evidence assertion test passed (154
records, 28 residuals, 15 plans). Binary staging and coordinate regression
tests still require the user's WSL candidate archive; do not claim passed
until those checks run. Repeat the all-36-pack Han/Bopomofo display scan
against the exact final v7 manifest. No automatic upload and no publication
until results are reviewed and the remaining geographic limitations
accepted.


### Final v7 staging and nationwide display gate passed (2026-12-29)

User's WSL run of `stage_ar_tawang_final_review.py` after commit
`990cb1d` passed all required checks: 2779 places, 374 geometry rows,
15 final changed records, 2764 unchanged, zero additional deletions,
nine additional circle membership corrections (19 across the two
hierarchy passes), five district-only fallbacks, three display label
changes including one verified spelling, 2779 representative identity
checks and 40 targeted/control coordinate regressions. Geometry, RTree,
schema and all other logical rows are unchanged at this final stage;
the geographic validator and gzip round trip passed.

Final candidate `ar-reviewed-final-v7`:
- AR.db.gz SHA-256: `e56b67271c65e7db0d8b8274d5265f56705980d685f88758c10b9c3148dcd1b6`
- manifest.json SHA-256: `be947bfb642e56ee4f4d893d14a928a564703828c7d00bcec36f3432a6c72e72`
- compressed bytes: 406670; uncompressed bytes: 1290240
- changes.json SHA-256: `acc271b0054a083c5b64fca41c9eb782f989fc9b02be1788144a413d5b7cd6ba`
- reference-disposition.json SHA-256: `15be4daf5a05a15aab2b72327613cb500bc47211f726818435ea897de1f63cf1`
- coordinate-regressions.json SHA-256: `cc29cb63d4502f53b592bda9f614cc6f5c06db99dfe2d26c0defa6d6de41dca8`

The exact final manifest was then scanned at
2026-12-29T02:14:55.568493+00:00: 36/36 packs, 313736 place rows,
zero failures, zero flagged records and zero flagged manifest names,
`pass=true`. This verifies Han/Bopomofo absence from the scanned
display text, not language or every transliterated name's origin.
The prior reference limitations remain explicitly categorized:
14 roster membership versus spatial conflicts, three uncorroborated
spatial disagreements, four coverage gaps and five withheld circle
assignments. No coordinate changes or further inferred boundaries.

Android client source review (actionanand/local-tell, master, 2026-12-29):
`app/src/main/java/com/actionanand/localtell/app/model/LocalityMatch.kt`
declares `subDistrict: String?`; `data/OfflineLocalityResolver.kt`
reads SQLite subdistrict via `getString(...).takeIf { !it.isNullOrBlank() }`;
`MainActivity.kt` builds the hierarchy with `listOfNotNull`.
`data/LocalityCache.kt` stores nullable fields and reads missing values
as null; `saved/SavedPlace.kt` permits null subdistrict fields. Source
review supports the five intentionally null circle values without
a client code change. No on-device Android regression test was run.

These values are transcribed from the supplied WSL console report;
the final raw reports remain in the user's staging directory.
Publication remains pending, with live predecessor v6 pinned as above.
Before replacing the two release assets, verify the exact predecessor
manifest/archive and final candidate checksums; check that only AR's
manifest entry changes, and require the successful 36-pack scan matching
the candidate hash. Upload AR.db.gz then manifest.json last and
redownload/compare both. This replacement is not atomic; if an upload
fails, stop, inspect the live release and restore consistency before
continuing. Do not report release success without the post-upload
verification.


### Arunachal Pradesh v7 publication verified (29 December 2026)

The maintainer's WSL publication output confirms all five final candidate
checksum checks passed, gzip and nationwide display-script gate passed,
the live v6 predecessor archive and manifest matched their pinned hashes,
and all other 35 pack entries were unchanged. Both assets were replaced
in `cell-data-v3` and downloaded again; the redownloaded archive and
manifest compared byte-for-byte with the final candidate. AR v7 published
archive SHA-256:
`e56b67271c65e7db0d8b8274d5265f56705980d685f88758c10b9c3148dcd1b6`.
Published manifest SHA-256:
`be947bfb642e56ee4f4d893d14a928a564703828c7d00bcec36f3432a6c72e72`.
Publication verified in the supplied console output. No further AR
geometry or hierarchy changes are proposed from the already reviewed
Tawang reference conflicts.

## Remaining targeted administrative source-way review (29 December 2026)

Keep the pinned original nationwide evidence, not a blanket rerun of
every candidate or manual analysis of all 36 packs. Of the original
169 administrative candidates, select 67 records in five reason
categories: boundary descriptors, non-district features, non-revenue
features, duplicate district objects and variant/duplicate district
objects. The original grouping (counts, not confirmed errors):

| Pack | Previous candidates |
| --- | ---: |
| AP | 6 |
| AR | 6 |
| GJ | 3 |
| HP | 12 |
| KA | 2 |
| KL | 15 |
| LA | 6 |
| MH | 1 |
| ML | 3 |
| MN | 3 |
| OD | 1 |
| PB | 1 |
| TN | 5 |
| UP | 1 |
| WB | 2 |

Eight of these have already been removed in reviewed publications:
AR 2190–2195, KA 25228, MH 33834. Check their absence rather than
requesting source data or reconsidering those decisions. Only thirteen
packs potentially require new source-way requests. The valid canonical
district records among duplicate groups are comparison controls,
not deletion candidates. Several removed/clipped rows may also no longer
exist or have the same rings; check current archive identity.

Code inspection of `scripts/build_geographic_pack.py` reveals the
underlying risk: the collector retains standalone administrative
ways without requiring closed geometry; `prepare_feature` uses
`close_ring`, which appends the first vertex even to an open line.
The relation assembler can also close a disconnected chain. This explains
why a stored polygon may be mathematically valid yet not represent an
area. Generator changes and validation of incomplete relation rings
should be tested separately before rebuilding any existing packs.

New read-only script `scripts/review_india_admin_source_ways.py`:
- Pin the latest published manifest and original priority evidence hashes.
  Resolve cached archives by exact size and SHA-256, including updated
  packs; do not download all archives again.
- Visit only the 67 specific original administrative record IDs, checking
  current identity and geometry ownership. Record absent objects and
  reject source identity drift.
- Inspect every owned ring, validity, checksum, bounding box, settlement
  containment and stored hierarchy assignments. Use current SQLite RTree
  and the same containment convention as lookup for impacted points.
- Retrieve current exact-name OSM ways and relation tags using geographically
  bounded GET queries to https://overpass-api.de/api/interpreter .
  Save exact query and raw response with checksum and source timestamp.
- Compare the stored ring to the complete source sequence in either
  direction, using the builder's exact closure, 7-decimal formatting
  and default 0.00015-degree simplification. A name or nearby geometry
  is not sufficient; ambiguous matches and incomplete responses do not
  establish source identity. A matching open source way is a correction
  candidate, not permission to delete. Relation tags alone cannot verify
  complete relation geometry, and current OSM is not necessarily the
  historical source snapshot.
- Report all impacted settlement rows, their stored hierarchy/containment,
  and remaining administrative polygons when the exact open-source
  candidates are ignored in analysis only.
- Report each unavailable OSM source; do not interpret missing results
  or partial requests as absence. No database writes or release changes.

The source-matching test module verifies exact full/simplified open-way
matching, closed/ambiguous/incomplete negative controls, and a synthetic
read-only containment/impact fixture. Three local tests and compilation
passed. Actual current archives and source responses still require the
maintainer's WSL run.

Run after the published AR v7 verification:

```bash
export WORK="$HOME/india-pack-screening.bmWFK9"

git pull --ff-only && \
python3 scripts/test_india_admin_source_review.py && \
python3 scripts/review_india_admin_source_ways.py \
  --manifest "$WORK/ar-reviewed-final-v7/manifest.json" \
  --archive-root "$WORK" \
  --priority-evidence "$WORK/india-priority-evidence.json" \
  --output-dir "$WORK/india-admin-source-review"

cp "$WORK/india-admin-source-review/india-admin-source-review.json" \
  /mnt/c/AR_Files/
```

Review this combined report first. Retain all raw source files in the
review directory; archive exact evidence used for subsequent changes.
Other remaining name, hierarchy, duplicate coordinates, noncanonical
admin layers and invalid rings outside this scope require separate
triage. Do not equate the all-36 display-script pass with a full
nationwide geometry pass. No other pack version is changed.


### 29 December 2026 — exact source-way review completed

The supplied combined report `india-admin-source-review.json` has
SHA-256 `edaa14f8a9cc07223f78e4812c5f2d9281b2d66e7e12f706f6381814f57ac3d4`.
The current published AR v7 manifest was pinned, all 15 scoped packs
reviewed, 67 previous candidates checked, eight earlier removals
confirmed absent, and 45 owners uniquely matched to complete open OSM
ways. No OSM request failed. The report and its raw per-pack OSM
responses are retained in the maintainer's WSL review directory.
The compact reviewed extract archived in
`documentation/reviews/IN-admin-open-way-source-decisions.json`
(SHA-256 `c606763f91c8b90fbf3bdde40ad5516b66091a0ede8aaf9f73199071e0cd0329`)
records target identities, ring checksums, matching source IDs,
retained comparison objects, source response checksums/timestamps,
all 61 changed containment IDs, and the AP exception; it is not a
replacement for the full pinned report/raw source files.

The correction is to remove independently stored false polygon
representations only, not to discard genuine district boundary
relations or their source OSM ways. OSM source identities are evidence
of the original feature type, not a legal boundary determination.
All 45 have exactly one owned ring matched to a complete open source
way with corresponding administrative level. Twenty-eight of the
rings are mathematically invalid; the other seventeen are also false
area representations despite polygon validity.

| Pack | Version change | Removed objects | Invalid rings removed | Assignment/containment evidence rows | Actual containing-label changes |
| --- | --- | ---: | ---: | ---: | ---: |
| AP | 5 -> 6 | 5 | 3 | 655 | 6 |
| GJ | 5 -> 6 | 2 | 2 | 1 | 1 |
| HP | 4 -> 5 | 12 | 10 | 16 | 16 |
| KA | 5 -> 6 | 1 | 0 | 11 | 11 |
| KL | 5 -> 6 | 13 | 6 | 760 | 1 |
| ML | 3 -> 4 | 2 | 1 | 9 | 0 |
| MN | 3 -> 4 | 3 | 3 | 6 | 6 |
| PB | 4 -> 5 | 1 | 0 | 11 | 11 |
| TN | 5 -> 6 | 4 | 2 | 1521 | 9 |
| WB | 4 -> 5 | 2 | 1 | 0 | 0 |
| Total | 10 changed packs | 45 | 28 | 2990 | 61 |

All 2990 reviewed affected rows retain their previously corroborated
state/district/subdistrict containment after ignoring the false area
owners. 47 normalized district overlap findings and 11 subdistrict
overlap findings are resolved; three other TN rows lose only duplicate
same-name district objects (case-normalized identical labels). The
single pre-existing AP East Peddivaripalem record 18701 has stored
subdistrict Yeddana Pudi, while both before and after contain Parchur.
This discrepancy was not caused by the proposed removals and is left
for separate official membership/source-point reconciliation.
Keep all settlement rows, coordinates, settlement geometries, state
gates, complete district geometries and all other logical data.

Five canonical district comparison objects are expressly retained:
AP 37300 Bapatla, GJ 3778 Devbhumi Dwaraka, KL 9413 Kollam, ML 372
East Garo Hills, TN 22378 Salem. No evidence justifies removing them.
Nine other retained candidate objects need separate evidence:
- LA 1251, 1252, 1253, 1254, 1280, 1281: six invalid boundary
  descriptors for which the current exact-name source lookup cannot
  establish a stored-ring match (one current Drass-Kargil open way is
  present but not an exact geometry match).
- KL 9364 Alamkode Grama Panchayath, Malappuram District: exact
  closed way 1338782423 tagged level 5; administrative role requires
  independent corroboration, not the open-way rule.
- OD 13491 Bhusan Steel Limited: a level-6 relation carrying LGD
  subdistrict code 2995; unusual name alone does not justify deletion.
- UP 5135 Security Men Path Way: exact closed way 288480127 tagged
  level 5 with a source fixme for possible mistagging. Verify role
  independently before applying any correction.

#### Stage one ten-pack deletion-only bundle

`scripts/stage_india_admin_open_ways.py` uses explicit place/geometry/
OSM IDs and validates the pinned complete review and all ten source
archives. Re-read the exact raw OSM responses by checksum, re-run
source-ring identity and current containment checks before writes,
then stage atomic local output in a temporary directory. Remove only
those 45 single-owned rings, associated RTree entries and administrative
place rows; increase only the ten pack versions. Validate all retained
logical tables and RTree rows, unchanged all settlement and state-gate
lookup inputs, exact invalid-ring reduction (other invalid rings are
preserved for later investigation), and all 2990 post-deletion
containment rows. Assert zero losses of existing named membership or
level coverage. Check each removed object, 61 actually affected
settlements, five canonical district controls, and two coordinate
controls per pack (131 coordinate regressions expected). Run geographic
validator and gzip round trip on each DB. One combined manifest changes
only the ten intended entries; 26 remain unchanged. No auto upload.
Python compilation, the actual attached report plan/aggregate checks,
and four synthetic staging tests passed; real DB and raw source
verification remain pending in WSL. No nationwide topology pass is
claimed. Expected total place rows after these 45 administrative-only
removals: 313691; require the nationwide display gate to pass before
publication.

```bash
export WORK="$HOME/india-pack-screening.bmWFK9"
git pull --ff-only && \
python3 scripts/test_india_admin_open_ways.py && \
python3 scripts/stage_india_admin_open_ways.py \
  --manifest "$WORK/ar-reviewed-final-v7/manifest.json" \
  --archive-root "$WORK" \
  --review-dir "$WORK/india-admin-source-review" \
  --output-dir "$WORK/india-admin-open-way-candidate" && \
python3 scripts/check_india_display_scripts.py \
  --manifest "$WORK/india-admin-open-way-candidate/manifest.json" \
  --archive-root "$WORK" \
  --output "$WORK/india-admin-open-way-candidate/india-display-script-review.json"
```

The generator's forced-closure issue is a separate prevention task;
do not rebuild existing packs or change unrelated relations solely
to apply this small confirmed correction.

### Actual ten-pack staging results — 2026-12-29

The user's WSL run at staging commit `2876c5b` passed all four
unit tests and verified the pinned source report, ten source
archives and raw OSM responses. All ten geographic validators and
gzip round trips passed. Source manifest SHA-256:
`be947bfb642e56ee4f4d893d14a928a564703828c7d00bcec36f3432a6c72e72`.
Candidate manifest SHA-256:
`95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.

| Pack | Candidate version | Places | Geometry rows | Remaining invalid rings | Candidate archive SHA-256 |
| --- | ---: | ---: | ---: | ---: | --- |
| AP | 6 | 37304 | 813 | 0 | `76ed85acf1de4c5e2e4a43f56e54eb8d9a540a34f992d441fec1428a90dcdc8c` |
| GJ | 6 | 4060 | 736 | 7 | `d696814e162bfbe2743e16d6f4ff0e26066b88c8e5f27578530f0be74c0fcab1` |
| HP | 5 | 14586 | 219 | 0 | `1496248a79850d46d0ad39c974eabb8ba05fc81b31f1f70707494ab91bb381d5` |
| KA | 6 | 25630 | 600 | 0 | `69d3745dfb93d559f3e1fea7c51cf0b36b0844cbe6ae639d1fdd772d7eddcef9` |
| KL | 6 | 9487 | 358 | 12 | `e5ebf0330b9b8a2e37ba3a4ac610cf5677c1f4b379d2ce5127f42805433b65fe` |
| ML | 4 | 424 | 63 | 0 | `99d6e3cc682b341f79c23632ba9426d799e3aebc700e6447e9c0160ae8639380` |
| MN | 4 | 1611 | 68 | 0 | `996020692475d44db4585619d21aa7635c4e9385a0194eb24ead2d868e8716a2` |
| PB | 5 | 8058 | 381 | 3 | `8bc9bd5f6e618ec70b34a7829b46d8dd1b2f08e7f775c114985144923660b21c` |
| TN | 6 | 22664 | 988 | 11 | `a49c5193f408af1b8dcb7cd24fbbc4252b3b5ed5b7a0fc28f278b14320520efe` |
| WB | 5 | 5264 | 792 | 0 | `33fa8167c423d5ddc3cac520c5b604019a659115f5c55a547d01f78616bdd913` |

Actual aggregate: 45 administrative places and 45 geometry rows
removed, including 28 invalid rings; 2990 affected settlement checks,
61 changed containment rows, 47 district and 11 subdistrict overlap
findings resolved, 131 coordinate regressions passed. All settlement
rows/geometries and state boundary gates preserved, all retained logical
rows/RTree unchanged, 26 pack entries unchanged. One existing AP
hierarchy exception remains. Of the ten changed packs, 33 invalid rings
remain across GJ (7), KL (12), PB (3) and TN (11); these counts are
not a nationwide invalid-ring inventory. The nine residual source-role
candidates and other pending nationwide findings described above remain
outside this correction. No automatic deletion of invalid polygons
without source/role evidence.

The nationwide display-script gate at 2026-12-29 03:26:04 UTC passed
for the exact candidate manifest: 36/36 packs, 313691 place rows,
zero affected records, zero affected manifest names, zero failed packs.
This gate is restricted to Han/Bopomofo; it does not establish name
origin or the absence of all spelling/hierarchy/topology issues.

Results above are transcribed from the user's successful WSL run:
`$WORK/india-admin-open-way-candidate/publication-review.json` and
`india-display-script-review.json`. Candidate only, not published
as of this record. Before publication, compare the live manifest and
all ten live archives against the pinned predecessor, verify all
candidate checksums and manifest scope, keep a complete backup of
replaced assets, upload the ten archives then the manifest, and
re-download/compare all eleven assets. Multi-asset GitHub release
replacement is not atomic; stop on any failure and preserve the
predecessor and candidate for recovery. Do not claim a completed
nationwide geometry audit.

### Publication confirmed — 2026-12-29

The user's WSL publication transcript confirms the previous manifest
and ten live archives matched the pinned predecessor; all candidate
checksums, gzip tests, per-batch QA and nationwide display-script
gate passed, and only the ten intended manifest pack entries changed.
Uploaded AP, GJ, HP, KA, KL, ML, MN, PB, TN, WB, followed by the
manifest, to the existing `cell-data-v3` release. All eleven assets
were re-downloaded and compared byte-for-byte with the staged files.
Published manifest SHA-256:
`95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.
The local WSL predecessor backup is
`$WORK/admin-open-before.FahZsO`; verified publication copies are
`$WORK/admin-open-after.wcJpBj`. Publication finished with
`PASS: All ten published Indian packs verified`. This is the new
published baseline, not a complete nationwide topology correction.

### Prevent the source-closure defect in new builds

Generator fix commit `38ad04c`, tests commit `7acb95f`.
`scripts/build_geographic_pack.py` previously filtered missing
vertices out of ways and forced open ways and disconnected relation
chains into closed rings. The resulting artificial closing segments
could create fictitious administrative areas and alter hierarchy
assignment. Independently valid closed ways remain eligible; named
open/incomplete standalone ways are not emitted as area features.
Complete open member ways are still retained for relation assembly.
Actual OSM node IDs are used to verify standalone closure and to
join relation members, rather than merely matching coordinates.
The relation assembler joins reversed member ways and accepts
multiple complete outer rings; it rejects missing members,
duplicate references, unmatched endpoints, ambiguous open-member
junctions, invalid/missing vertex locations and unsupported nested
outer relations. A failed outer assembly rejects the entire
relation, instead of publishing partial coverage. A target state
without an eligible level-4 boundary still fails the existing
state filter. Feature preparation/interior point derivation and
database geometry writing require already closed rings. Legacy
closure and simplification functions remain available for exact
historical source-ring replay; the generator calls simplification
only after verifying closure. Collection reports rejected standalone
way areas and rejected relation assemblies (the second return value
retains the existing interface, but now counts rejected relation
assemblies instead of the former approximate skipped-rings metric).

This is a prospective generator safeguard, not a new pack release.
Locally tested eight new source-closure cases plus eight existing
geographic-pack tests (16 passed); the three historical source
matching tests and four administrative deletion tests also passed.
Synthetic collector fixtures and schema-v3 SQLite output tested;
no actual country/state PBF rebuild or native pyosmium integration
run in the assistant environment because pyosmium is not installed.
The strict assembly may reject legitimately complex relations
with ambiguous shared endpoints or unsupported nested outer
members; those require explicit topology support, not forced
closure. Closed but self-intersecting rings, inner-ring/hole
representation, administrative role/level correctness, improper
names and official boundary completeness still require separate
review. The already published 36 packs are unchanged by this code
fix; no rebuild or publication is implied.

WSL regression check (no database release changes):
```bash
git pull --ff-only && \
python3 tests/test_geographic_pack.py && \
python3 scripts/test_india_admin_source_review.py && \
python3 scripts/test_india_admin_open_ways.py
```

Next: targeted residual topology/role review against the exact
published manifest, including the 33 remaining invalid rings in
GJ/KL/PB/TN, the nine unresolved source-role candidates and the
unrelated AP hierarchy discrepancy. Inventory any remaining invalid
rings in other packs before selecting evidence-backed fixes.

### Refreshed nationwide screening — 2026-12-29

The user's WSL run after generator commit `2772c49` passed all
23 regression tests and used Shapely 2.2.0. Downloaded the exact
published release manifest SHA-256
`95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.
Read-only screening completed 36/36 packs, 313691 records and
13355 geometry rows, zero failed packs.
The submitted residual summary SHA-256 is
`7daa52106101b70bc0b10771134034081e86cecb389ba57661fb1add183b08c3`;
the submitted evidence tar.gz SHA-256 is
`26271727672c3d0c3cb137de3a626e5281b7eacc7ed7b1d5757d5b02c9af6c5b`.
The summary inside the archive equals the separate uploaded summary
byte-for-byte; all targeted JSONL and geometry finding counts were
checked against the summary. Original screening versus latest:
1150 -> 771 targeted rows, 286 -> 201 name-review rows,
891 -> 570 hierarchy-review rows, 119 -> 75 geometry findings,
56 -> 55 coincident settlement groups. These are candidates, not
confirmed errors; the 3628 coverage-review rows are unchanged.

All 75 current geometry findings are invalid polygon flags:
BR 3, CG 1, GA 3, GJ 7, HR 2, KL 12, LA 6, LD 2, MH 5,
MP 9, PB 3, PY 3, RJ 5, TN 11, TS 3. Of 55 coincident settlement
groups, 47 have identical place fields except the database row ID;
polygon and RTree identity has not yet been established. Repeated
names alone and different places at the same coordinates are not
grounds for deletion. Further name review includes 52 formatting
flags (51 whitespace, 1 control character), 49 generic name flags,
9 postal/address strings, 1 long name (may overlap another finding),
67 legacy-name field flags, 26 possible-foreign-label flags for
romanized names containing the token China (AP 21, TS 4, OD 1)
and one WB previously foreign-name candidate. The token in an
Indian settlement name is not evidence of foreign provenance;
independent local/official name evidence is required. Hierarchy
findings include 148 unexpected admin-level flags, 133 settlement
with admin-level flags, 145 overlapping subdistrict and 137
overlapping district polygon flags, 40 subdistrict and 4 district
polygon disagreements. Flags can overlap on a row. Recognize legal
local administrative roles, legitimate linguistic spellings and
historical names; do not blanket-delete or null these fields.

#### Targeted residual geometry/role/duplicate evidence

`scripts/review_india_residual_geometry.py` (commit `6a761d1`)
pins the manifest, exact summary and selected JSONL SHA-256 hashes
from the uploaded evidence. Only 22 database packs require opening:
15 invalid-ring packs, 10 coincident-group packs and four prior
role candidate packs (overlapping sets). The review covers 75
invalid rings, nine residual administrative-role objects (six
already among invalid ring owners), hence 78 distinct source-review
owners, and 55 coincident groups. Check current archive and
SQLite metadata/ownership/RTree identities and re-evaluate
selected ring validity. Record Shapely validity explanation,
representative containment using client ray casting, all owned
ring identities and non-writing make-valid previews including
polygon parts, holes, nonpolygonal remnants, seven-decimal exterior
quantization validity. These previews are not evidence of the
correct legal boundary. Check equivalent place fields, geometry
bytes and RTree bounds as multisets for each coincident group;
record the lowest ID only as a possible retention choice. No
duplicate deletion is authorized yet.

Collect current exact-name OSM ways and relation tags/centers
with the existing reviewed Overpass query/fetch and historical
ring-matching logic (source response SHA-256 and base timestamp
retained). No source match or partial query is not proof of
absence. State-level owners, geometries with other components,
closed source polygons, incomplete source responses, different
coincident settlements and other roles still need separate
evidence. No database changes, no publication. Make-valid previews
do not implement the schema's missing hole support or guarantee
settlement assignment preservation. Retain all raw source
responses for subsequent review and staging verification.

The actual attached scope verification and four synthetic non-topology
tests passed locally; the fifth Shapely 2.x test was skipped locally
because the assistant environment lacks Shapely. The user's WSL
environment has the required version; run the five tests there
before the actual review. The source queries and database inspection
have not yet been run against the user's current archives.

```bash
export WORK="$HOME/india-pack-screening.bmWFK9"
RUN="$WORK/residual-review.mRYiYp"
git pull --ff-only && \
python3 scripts/test_india_residual_geometry_review.py && \
python3 scripts/review_india_residual_geometry.py \
  --release-dir "$RUN/published" \
  --screening-dir "$RUN/screening" \
  --output-dir "$RUN/geometry-role-duplicate-review"
```

Share the resulting `india-residual-geometry-review.json`.
Keep all source response/query files and source archives locally.
Review source errors individually; do not treat partial source
evidence as a successful correction. Next continue evidence-backed
geometry and duplicate decisions, then the remaining name and
hierarchy candidates. Do not republish otherwise unchanged packs.
