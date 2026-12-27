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
