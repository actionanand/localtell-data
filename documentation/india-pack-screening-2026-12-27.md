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
