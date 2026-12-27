# India geographic name review — preparation

India remains primary. This first stage is read-only: it audits currently published schema-v3 packs, not raw OSM extracts, and does not change any production data. No automatic translation, geometry change, or publishing is performed.

## Proposed naming policy

- Keep existing Latin-script names unchanged, including English labels and established romanizations.
- Review fields containing native or mixed scripts. For a local-only settlement name, prefer a verified Latin spelling from the same object's OSM tags (name:en, int_name, name:latin, official_name:en, etc.), then a reviewed romanization if none exists.
- Use native-first `original local name (Romanized name)` for approved affected names only. Nepal's previously published Latin-first fallback remains unchanged.
- A mixed-script label may already contain a valid romanization. Review it without duplicating or dropping text. Never guess missing place identity or translate proper names into their literal meanings.
- Audit name, sub_district, district and state separately. Keep pack names, state codes, identity, geometry, coordinates, hierarchy and lookup order unchanged. Administrative label changes require separate consistency review. Do not modify unrelated Sri Lanka or Nepal data.
- Record matching source object identity and coordinate, original exact spelling, selected Latin spelling, source/method and review status. AI-assisted romanization is an approximate reading, not an official spelling.
- Script identification is not language identification. Hindi, Marathi and other languages may share Devanagari; verify source and geographic context.

## Stage 1: download published packs and run read-only audit

Use the existing local WSL environment and GitHub CLI, from the repository root.

```sh
audit_root="$HOME/localtell-osm-work/india-name-review"
mkdir -p "$audit_root/published"
gh release download cell-data-v3 --repo actionanand/localtell-data \
  --pattern 'manifest.json' --pattern '*.db.gz' --dir "$audit_root/published"

python3 scripts/audit_india_names.py \
  --release-dir "$audit_root/published" \
  --output-dir "$audit_root/audit-all"
```

The script prints pack-by-pack progress and checks every selected archive against the published manifest hash, size and pack metadata. It opens decompressed databases read-only and deletes only its own temporary copies. It never edits downloaded archives, contacts the network, downloads OSM maps or republishes data. Choose a new output directory on repeat runs.

For a small pilot, use the same manifest plus TN.db.gz and pass `--pack TN` with a separate output directory. Multiple `--pack` flags are supported. Percentages measure completed packs, not byte counts.

## Output

- `india-name-audit-summary.json`: affected records/fields, counts per pack, examples, source manifest checksum.
- `naming-review-IN-<ID>.jsonl`: affected rows only, including pack ID, original name fields, local SQLite row ID, type, administrative context, coordinates and classifications. Row IDs are specific to this exact published pack/hash, not OSM IDs.

First review the summary. Use the per-pack JSONL only for affected packs. Mixed-script rows are candidates for review, not evidence of a defect. Totals are not the number of unique settlements (administrative names repeat across rows). Do not upload or commit downloaded packs or raw map data.

## Stage 2: source matching and correction (not part of this audit)

After reviewing actual counts, use exact OSM object identities from the relevant source snapshot when available. The India builder currently stores the plain name tag, not all alternate tags or a persistent OSM ID. Match by coordinate, type, hierarchy and original name, with ambiguity routed to manual review. Never replace a locality based on spelling alone. Prefer existing source English/Latin spellings over AI romanization; preserve original script verbatim. Stage modifications with a deterministic approved mapping and report all unresolved/ambiguous names.

Before publishing a corrected pack, compare row, geometry, RTree, boundary, coordinate, hierarchy and identity inventories against the published baseline. Verify only reviewed names and expected metadata changed, no regressions in coordinate or border lookups, correct rejection by other packs, and representative polygon and nearest-place cases. Verify checksum and package size, increase only the changed pack versions, and publish with a consistent manifest after approval. Never overwrite a current release asset during preparation. Refresh the Web mirror after a release update. No client schema migration is proposed.

## Stage 3: Tamil Nadu reviewed correction pilot

The approved mapping `config/name-corrections/IN-TN-v3.json` is pinned to
the exact published India manifest and TN v3 archive audited above. It has
12 native-only settlement names (eight OSM name tags, four user-reviewed
Romanizations). Eleven OSM nodes match the stored representative coordinates;
the remaining OSM way has a reported centre about 15 m away. The correction
checks the original full row and verifies that its stored polygon contains
the stored representative point; it does not re-import or alter geometry.
Existing English/mixed-script names, including the six flagged mixed Tamil
labels, are not modified. District, state and subdistrict fields remain untouched.
The source spelling `(North) Tsunami Nagar` is retained verbatim inside the
native-first parentheses. Romanizations without source English tags are not
represented as official names.

Use the existing audited release folder, not a newly downloaded release
with a different manifest. Set AUDIT to your actual audit directory:

```sh
AUDIT="$HOME/localtell-osm-work/india-name-review/<audit-timestamp>"
python3 scripts/apply_india_name_corrections.py \
  --release-dir "$AUDIT/published" \
  --mapping config/name-corrections/IN-TN-v3.json \
  --output-dir "$AUDIT/tn-candidate-v4"
```

The command creates a new directory only after validation succeeds. It
verifies the source hash, size, schema and version, compares the exact
reviewed rows, touches only approved native-only settlement names and pack
version, compares every logical row of every table (including geometry,
RTree and shadow tables), compares the schema, runs the geographic validator,
and verifies deterministic gzip round-trip integrity. A failure discards
temporary outputs; the source archive is never changed. Output:
`TN.db`, `TN.db.gz`, candidate `manifest.json` and `name-correction-report.json`.
The candidate manifest includes all existing India entries but only TN's
version/hash/sizes change (plus the top-level generation timestamp).
It is not deployed or a complete release folder.

Expected: 22,692 records; 12 changed, 22,680 unchanged; TN v3 → v4.
The other 35 manifest entries are unchanged. A native-script audit will
still flag mixed-script names by design; use the correction report and
exact comparisons to measure the success of this pilot.

### Coordinate regression checks before release

The following command exercises the approved positions and the known
Tamil Nadu border samples from the Tamil Nadu build guide. It compares
actual lookup output before/after, permitting only the approved name
addition. The outside sample in Kerala must continue to be rejected.
Temporary baseline database is removed automatically.

```sh
python3 scripts/check_india_name_lookup.py \
  --release-dir "$AUDIT/published" \
  --mapping config/name-corrections/IN-TN-v3.json \
  --candidate-dir "$AUDIT/tn-candidate-v4"
```

Review the reported polygon or nearest-place resolution method and
outside-pack results. Do not publish if any regression occurs. Additional
coordinate fixtures and neighbouring pack checks may be added before
release. Before a production release, update the config version to match
the validated candidate, review the live manifest, preserve the 35 other
assets, and synchronize the Web mirror under the existing release procedure.
No production release, client changes or configuration version bump are
performed by these scripts. Administrative label corrections require a
separate reviewed hierarchy-consistency workflow.

### Kerala follow-up

The approved source mapping `config/name-corrections/IN-KL-v3.json` changes two
native-only villages in Kasaragod using exact OSM node coordinates and
`name:en`: Achikkanam and Thottinatt. The existing bilingual Nayathode row is
preserved. Expected 9,503 rows, 2 changed, 9,501 unchanged, KL v3 → v4.
After Tamil Nadu v4 was published, download the current India manifest and
KL archive to a **new** baseline directory before applying the mapping.
Run the same correction and lookup commands with the Kerala mapping; the
lookup check includes Kerala/Tamil Nadu interior and outside-border samples.
Never reuse the old India manifest when publishing a subsequent state.

### Karnataka follow-up

Use the approved source mapping `config/name-corrections/IN-KA-v3.json`.
All 49 original native-only names matched OSM nodes at identical stored
coordinates. Two have OSM English tags, two spellings are corroborated
by government village listings in the matching taluk, and 45 are
user-approved Romanizations (not guaranteed official spellings).
The existing local script is kept verbatim, including the hamlet Kunda,
which is not replaced by a nearby peak name. Two mixed-script rows are
unchanged. Expected: 25,632 rows, 49 changed, 25,583 unchanged,
KA v3 → v4. Use a new baseline with the current India manifest (after
Kerala v4). The lookup regression check includes all 49 reviewed coordinates,
Bengaluru, Mysuru, both sides of the Hosur border, and a Kerala outside point.

### Maharashtra follow-up

Use `config/name-corrections/IN-MH-v3.json`, pinned to the live manifest
after Karnataka v4. Expected: 34,577 rows, 15 changed, 34,562 unchanged,
MH v3 → v4. Eleven exact OSM English tags, two externally corroborated
spellings (Vanjarwadi, Shevgaon) and two proposed Romanizations
(Namdev Nagar, Shindewadi Shahunagar). Review the non-OSM spellings before
running the correction; execution is the review gate. Thirteen nodes match
exact coordinates; Vanjarwadi and Shevgaon are OSM ways whose reported
centres differ slightly from the stored representative point. The existing
polygon containment gate must pass for each before writing any candidate.
Two mixed-script names remain untouched. The regression checker tests
all 15 corrected coordinates, three Maharashtra city points, and two
Karnataka outside-state points from the validated Karnataka pack.

### Gujarat follow-up

Use `config/name-corrections/IN-GJ-v3.json`, pinned to the live India
manifest after Maharashtra v4. Expected: 4,063 rows, 1,082 changed,
2,981 unchanged, GJ v3 → v4. All names are OSM `name:en` tags,
not machine Romanizations. The 1,069 node rows match the exact stored
coordinates, name and settlement type. For 13 way rows (12 Baladiya
sectors and Antroli), the stored representative point was uniquely
contained in the corresponding OSM polygon, with the native name
and settlement type matching; the existing stored-polygon gate must
also pass at build time. Eight mixed-script names remain untouched.
The two Kharadiya nodes have different English spellings and must not
be deduplicated by name. All other values, geometry and indexes must
remain unchanged. Run the same candidate build and coordinate checks
against a fresh India manifest and GJ archive. The lookup check
includes all 1,082 changed coordinates, Ahmedabad, Bhuj, Vapi, and
outside points at Silvassa, Udaipur and Mumbai. Do not publish if any
check fails, and do not reuse a stale manifest.

### Punjab follow-up

Use `config/name-corrections/IN-PB-v3.json` with the verified Punjab v3
archive (SHA-256 pinned in the mapping). Audit result: 8,059 places,
24 affected rows, 23 native-only and one mixed-script.
Keep the existing Duhra mixed-script name unchanged. The candidate
updates 23 rows, leaving 8,036 unchanged. All 24 matched OSM by name;
18 corrected rows match exact point coordinates, and five match a unique
same-name settlement way with a nearby bounding-box centre (within 75 m).
The way rows must pass the existing stored-polygon representative-point
gate. These are name corrections, not new coordinates, boundary edits or
claims of official naming. Preserve Arabic-script names as well as
Gurmukhi names.

Nineteen rows use exact OSM English tags. Four use documented Latin
spellings: two Darul Shukr rows, Darul Sanaat and Darul Futuh. The
Qadian Diary (https://www.alislam.org/library/books/qadian-diary?page=129)
documents Darul Shukr and Darul Futooh, with Darul Futuh also supported
by the Qadian hospital history (https://www.ahmadipedia.org/content/institution/19).
Darul Sanaat is corroborated by the local vocational institution's
published spelling (https://akhbarbadr.in/Files-Bangla/2025/BBA20250626.pdf#page=10)
and historical reporting (https://www.alhakam.org/28-february-5-march);
this confirms Roman spelling, not independent neighbourhood boundaries.
The OSM node establishes the mapped locality. These source-supported
romanizations are distinguishable from OSM English tags in the mapping.

The Punjab archive is pinned independently of the rolling India
manifest. Set the template's `sourceManifestSha256` locally to the
`manifestSha256` from a freshly verified single-pack audit of the
downloaded manifest. The candidate builder checks that hash, the pinned
Punjab archive and every original row before any changes. Do not change
the pinned source archive hash. Preserve all other manifest entries,
verify all 23 affected coordinates plus six regression checks, and
compare the live release manifest byte-for-byte again before publishing.
Temporary local paths are deliberately omitted.

### Haryana follow-up

Use `config/name-corrections/IN-HR-v3.json` with the pinned published
HR v3 archive. Expected 2,684 places, 16 native-only names corrected,
2,668 unchanged. All 16 villages matched one OSM node with identical
coordinates, exact original name and place type. Fifteen use the
OSM `name:en` tag. Balana (row 642) uses the documented English
village name from the Central Ground Water Board
(https://www.cgwb.gov.in/sites/default/files/inline-files/jan_2023_data_for_website.pdf#page=136)
and GeoNames (https://www.geonames.org/1277648/balana.html).
Preserve the full original Punjabi names, including Puadh. Bind the
mapping to the verified local audit manifest SHA-256 as for Punjab.
Verify all 16 corrected coordinates and five additional inside/outside
checks. Preserve all rows, schema, geometry and indexes except the
reviewed name fields and pack version; no release until checks pass.

### West Bengal follow-up (release blocked pending geographic review)

The initial WB v3 audit found 17 native-only records among 5,269 places.
Fourteen Indian settlement rows have exact OSM node identity, coordinate
and type matches. Seven have English OSM tags (including one
`alt_name:en`), seven have documented English spellings from government
sources in the mapping. Preserve the original script. The name-only
candidate changes 14 rows, leaves 5,255 unchanged, and must pass
14 affected-coordinate and five additional checks. Bind to the local
verified audit manifest SHA-256 as for Punjab and Haryana.

Rows 850 (Dahagram), 1543 (Angorpota), 5266 (Dahagram Union boundary)
must not be treated as Indian settlements. The 1974 India-Bangladesh Land
Boundary Agreement paragraph 14 explicitly identifies Dahagram and
Angarpota as Bangladesh enclaves
(https://www.mea.gov.in/Portal/LegalTreatiesDoc/BG74B2547.pdf#page=4).
The two OSM village nodes also carry `addr:country=BD`. The generic name
review query searches place tags, not all administrative relations, so
the union's unmatched query is not evidence that it disappeared.
Keep all three in the pending geographic register, with no changes in
the name-only candidate. Inspect the stored union polygon, state
coverage, and other contained records with
`scripts/review_wb_enclave.py` before planning the correction. Do not
publish West Bengal v4 until geographic scope and lookups have been
verified; removing names alone may not fix a state polygon that
includes the enclave.

#### Targeted enclave correction and QA

The local read-only review confirmed that exactly three stored place
representative coordinates lie within the stored Dahagram Union polygon
(geometry 764, area approximately 0.001715172836555 square degrees).
Three administrative geometries fully overlap it: 120 (Cooch Behar),
126 (West Bengal), and 399 (Mekliganj). The name-only candidate passed
all 19 coordinate regressions.

Run `scripts/stage_wb_enclave_correction.py` against the verified
published WB v3 release, bound mapping, and name-only candidate, with a
new output directory. Shapely is required. The script removes the three
out-of-scope records and geometry 764 from the new candidate only,
subtracts the reviewed enclave polygon from the three identified
geometries, and splits holes into simple exterior rings compatible with
the existing schema-v3 reader. Source and intermediate data remain
unchanged; the original identities remain in the committed mapping.
Expected place count: 5,266; geometry count depends on ring splitting.

The script checks all retained representative points for unchanged state
membership, the three enclave coordinates for outside-pack results,
sample locations inside and around the enclave, and all 19 name
regressions again. It verifies unchanged non-target rows, geometry,
spatial index entries, schema, other manifest pack entries, and archive
integrity. Review `enclave-correction-report.json` before publishing.
This uses the existing OSM-derived enclave polygon, not an independently
surveyed border or a comprehensive international boundary audit. Actual
local QA and a fresh release-manifest recheck are prerequisites for
publication. No geographic candidate was published at this stage.

#### West Bengal v4 publication (2026-12-27)

Maintainer-reported local QA and published release verification passed:
5,266 places, 794 geometry rows, 14 reviewed names, three out-of-scope
records excluded; 5,266 retained representative checks, 19 name
regressions, three enclave coordinate checks, 171 enclave interior
samples and 383 nearby Indian samples passed. The geographic validator,
gzip round trip and unchanged other manifest entries passed. The release
asset and freshly downloaded manifest were verified after upload.

Published pack version: 4, compressed bytes: 1,793,516, uncompressed
bytes: 5,660,672. Archive SHA-256:
`f5d778bd939f8e73f9de5dc391bc7c7728216169fb7ec824db30f809e65d634b`.
Release tag: `cell-data-v3`. This is a targeted correction, not a full
border audit.

### Assam follow-up

The maintainer's AS v3 audit found 17 affected records out of 2,070
(15 native-only, two mixed-script). Sixteen returned exact-name OSM
candidates; one did not. Review candidate coordinates, place types and
English name evidence before preparing the bound correction mapping.

The maintainer approved the conventional English spelling "Railway Colony"
for the existing Urdu name "ریلوے کالونی" (Relve Kālonī). Preserve the
original script and use the display name "ریلوے کالونی (Railway Colony)".
Record the source row identity and candidate evidence from the fresh audit
before applying this approval. No database changes or publication at this
stage.

The uploaded review confirms all 15 native-only records have one exact
OSM node with identical coordinates, original name, and settlement
type. Thirteen use `name:en`, Beltola uses `name:as-Latn`, and Railway
Colony uses the maintainer-approved conventional spelling. Mayang uses
the primary English tag; Mayong is its recorded alternative. No
geographic changes are proposed.

Protect both existing mixed-script names: row 513 (Bagicha Ali /
Garden Street phonetic spelling) and row 1854 (Dakhin Udaipur, Hojai,
already containing English; no exact match). They are recorded in
`retainedMixedScript` in `config/name-corrections/IN-AS-v3.json`.
Expected 2,070 total, 15 changed and 2,055 unchanged records (other
fields, schema, geometry and indexes unchanged). Bind the source
manifest hash from the verified audit as above. Require 21 lookup
regressions: 15 approved names, both protected mixed-script names,
two Assam inside checks and two outside checks. Stage only; publish
after local validation and a fresh manifest recheck.

#### Assam v4 publication (2026-12-27)

Local candidate validation and all 21 lookup regressions passed:
15 changed names, 2,055 unchanged rows, 2,070 total places and 259
geometry rows. The two protected mixed-script records remained
unchanged. Schema, geometry and spatial indexes were preserved.
The maintainer uploaded the archive and manifest to `cell-data-v3`,
then verified the freshly downloaded manifest and archive checksum.

Published pack version: 4. Compressed bytes: 817,640; uncompressed
bytes: 2,531,328. Archive SHA-256:
`d0e6f641a0c12a57de37ad7f1544b4873d43cba11a5919c7573d757f5dddd0f3`.

### Bihar follow-up (geographic review required before staging)

BR v3 has 2,224 places and 11 native-only records. Eight settlement
nodes match exact OSM coordinates, names and types. The maintainer
approved Sikti, Maheshpatti, Gausurpatti, Balchand, Laukahi, Ladaniya,
Terhagachh and Darbar. Four approved spellings differ from their OSM
English tags; both spellings and full row identity are preserved in
`documentation/reviews/IN-BR-v3-geographic-pending.json`. This is a
review ledger, not a release mapping.

Three included administrative boundary records (1687 Chitwan, 1688
Sarlahi, 1689 Sunsari) are Nepal districts per the Election Commission of
Nepal provincial map:
https://election.gov.np/ecn/uploads/userfiles/maps/NEPAL_PROVINCEMAP.pdf#page=1

The original OSM builder closes incomplete chains and includes features
based on representative-point containment. A foreign polygon's existence
in the stored pack does not establish where the legal border lies. Do
not clip it out of Bihar blindly, and do not assume every border
settlement is within India just because its node matches.

Use `scripts/review_bihar_foreign_boundaries.py` with the pinned BR
archive, review ledger, a Survey of India state boundary reference
(`SOI_States.geojsonl.7z` from
https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/states),
and the ICIMOD Nepal district service, querying provinces 1–3 only:
https://geoapps.icimod.org/arcgis/rest/services/Nepal/NepalAdmin/MapServer/2

The read-only audit records provenance and checks every representative
point, compares stored state and SOI geometry, and identifies overlap of
the three foreign records with Indian and Nepal reference layers.
Diagnostic validity repairs and projected distances/areas are for
review only; discrepancies do not automatically establish legal border
errors. Do not publish or remove rows until the audit is inspected.
No personal local paths are stored.

#### Bihar geographic review decision

The completed reference comparison is preserved verbatim in
`documentation/reviews/IN-BR-v3-geographic-reviewed.json` with source
and reference hashes. All eight proposed names lie inside both the
stored state lookup and the SOI Bihar reference, and outside the
downloaded Nepal district polygons. The three Nepal administrative
records have invalid stored rings (geometry IDs 112, 113, 114).
Diagnostic repair showed their overlap with SOI Bihar approximately
88.48, 36.65 and 69.40 square kilometres respectively. Their
representative points are also inside Bihar according to both sources.
Do not subtract these polygons from Bihar; that would remove valid
Indian coverage. Remove only these three administrative records and
their own geometry/RTree entries. Preserve all other boundaries.

Five other representative points disagree with the SOI outline but
are not covered by the downloaded Nepal district reference:
Susta (982, 27.3574273, 83.8687706, 228.05 m outside);
Baijnathpur (1298, 24.8395067, 87.1016371, 106.97 m);
Barhia Kita (1301, 24.8526553, 87.1081335, 298.91 m);
Khutnahi (1302, 24.8447493, 87.1045125, 299.58 m);
Jasmatpur (1306, 24.8568848, 87.1109927, 4.27 m).
Keep every row unchanged and review separately. The Indian Ministry
of External Affairs identified alignment differences in the Narsahi–Susta
region in its 2009 parliamentary answer:
https://eparlib.sansad.in/bitstream/123456789/577271/1/71903.pdf#page=1
No new border determination is made.

Run `scripts/stage_bihar_v4.py` with the pinned source release,
approved-name review ledger, verified geographic report and fresh output
directory. Expected 2,221 places, eight name changes, three removed
administrative rows and three removed geometry/RTree entries. Every
remaining row, schema, geometry, RTree value and other pack manifest
entry must match the approved name-only candidate. All 20 lookup
regressions must pass (eight reviewed coordinates, five retained
exception coordinates, three original foreign admin representative
coordinates, two inside and two outside controls). The three former
admin representative coordinates must still resolve inside Bihar.
The geographic validator and gzip verification must pass before
considering publication. This targeted cleanup does not resolve all
border reference discrepancies.

#### Bihar v4 publication (2026-12-27)

Maintainer-reported local QA passed: eight corrected names, 2,213
unchanged place rows, three erroneous Nepal admin records and their
three own geometries removed, 2,221 total places and 674 geometry
rows. All 20 coordinate regressions passed, including all eight
corrected representative names and the three former foreign admin
representative points (Naurangia, Akhta and Babuan, Bihar). The
existing state boundary, other rows, geometry, schema and other
manifest entries were preserved. Five reference discrepancies remain
documented for separate review. Geographic validation and gzip
round-trip verification passed.

The maintainer uploaded BR.db.gz and manifest.json to release
`cell-data-v3`, then downloaded both again, compared the manifest
byte-for-byte and verified the archive SHA-256.

Published pack version: 4. Compressed bytes: 1,640,384; uncompressed
bytes: 5,406,720. Archive SHA-256:
`507dde8406fcef0793507dc0c6a2285f1120093e80ff0b8ae890c346ea7803b9`.
This is a targeted name and geographic correction, not a full border
audit. Temporary local downloads can be removed after verification;
the committed review ledgers and reproduction scripts are retained.

### India-wide follow-up quality review

The initial audit flags alphabetic non-Latin and mixed-script content
in the place name, subdistrict, district and state fields. Zero
findings is not a geographic accuracy certification or a complete
English naming audit. Thirteen packs with zero initial findings must
remain in the scope of subsequent data-quality review, without
unnecessary name changes or version bumps.

After completing the pending reviewed naming corrections, plan a
read-only geographic and data-quality audit across all 36 India
packs, including previously corrected packs. Check missing and
placeholder names, incorrect English labels, duplicate records,
coordinate and administrative membership consistency, foreign
records, invalid geometries and reference boundary disagreements.
Do not treat a reference disagreement or duplicate spelling alone as
proof of an error. Preserve current data until corrections have
specific evidence, source provenance and compatible redistribution
rights. Keep unresolved exceptions in review ledgers.

Subsequently assess settlement coverage against available LGD, PMGSY,
Survey of India, Overture and other suitable datasets. Keep source
identity and uncertainty explicit; do not assume that nearest-place
lookup proves exact identity or that a source provides complete
coverage. Stage changes, validate retained and corrected coordinates,
check archive and manifest integrity, and verify the client update
before publishing affected packs. Work one pack at a time and remove
temporary downloads only after verification and retaining the
reproducible review evidence. This is a proposed follow-up plan, not
a claim that these geographic checks have already passed.

### Uttar Pradesh initial review

Maintainer-reported UP v3 audit: 5,653 places and 11 affected rows.
Ten returned one exact-name OSM candidate each; one (बड़ा भरवांरा)
returned none. Inspect the full review report, source identities,
coordinates, place types and English name evidence before approving
any mapping. No UP changes have been staged or published.

#### Uttar Pradesh source review

The uploaded 11-row review confirms ten unique OSM nodes at identical
representative coordinates, original names and settlement types. Use
six Latin OSM tags (Gosaiganj from the primary name tag; Govindpuri,
Iteliya Baza, Chandner, Bhaina and Alamnagar from name:en). Four
source-supported spellings are Ramsanehi Ghat, Satrikh (Barabanki
district government), Viram Khand (UP Police), and Mohalla Kalkatta
(Rampur utility and UP ODOP records). Source URLs and exact source
identity are retained in `config/name-corrections/IN-UP-v3.json`.
These sources support spelling, not independent verification of every
coordinate or a change in administrative classification.

Row 820 (बड़ा भरवांरा, Lucknow, 26.8533758, 81.0345102) has no exact
current OSM place match within the 500 m search. The Census lists
Bharwara (village code 143455), and a Government of India clinical
establishment register uses Bada Bharwara. The name is corroborated
but the original feature identity is not yet recovered. Preserve
the exact original record and coordinates in the pending list;
try a tightly scoped current and historical OSM query before
approving an additional name correction. Do not infer deletion,
move the point or silently rename it to a different settlement.

The initial mapping is pinned to the original UP v3 archive
SHA-256 and binds the fresh local audit manifest hash. Expected
5,653 places, ten name changes, 5,643 unchanged. Require 15 lookup
regressions (ten changed points, one retained pending point, two
inside and two outside controls), the geographic validator, and
unchanged schema, geometry, RTree and unrelated rows. If the
pending identity is subsequently resolved, revise counts and tests
accordingly before publication. No release issued from this review.

#### Uttar Pradesh v4 publication (2026-12-27)

Maintainer local candidate validation and all 15 lookup regressions
passed: 10 changed, 5,643 unchanged, 5,653 places and 561 geometry
rows. Row 820 remained unchanged. UP v4 was uploaded to
`cell-data-v3` and the freshly downloaded manifest and archive
were verified. Compressed bytes 3,029,968; uncompressed bytes
8,859,648; archive SHA-256
`142b56e0a9ca89980d46f28338bb8430bdf32db3c7d0dd823ef82fa94c0cf72f`.

#### Bada Bharwara follow-up — UP v5 candidate

Historical OSM query failed HTTP 406; the empty combined output is
not a successful historical search. Independent evidence now
corroborates the locality: Lucknow Municipal Corporation Zone 4
Chinhat II property-layer document of 19 May 2024 identifies
Bharwara Gaon entries approximately 18.5 m and 19.8 m from the
existing point. The Ministry of Health clinical-establishment list
uses Bada Bharwara in Viraj Khand 2, Gomti Nagar, Lucknow, and
Census 2011 lists Bharwara (143455). The spelling and locality
context support appending Bada Bharwara to the existing native
label. These documents do not recover the original OSM ID, establish
an exact surveyed settlement centre or verify a village boundary.
No personal property data or coordinates from the municipal entries
are copied into the pack.

Prepare `config/name-corrections/IN-UP-v4.json` using the exact
verified UP v4 archive and a fresh manifest binding. The builder
has a narrowly pinned municipal-corroborated-romanization exception
for this one record; other OSM identity requirements remain intact.
Only the label of row 820 and pack version may change. Expected
5,653 places, 5,652 unchanged, 561 geometry rows; 15 regression
checks (corrected row, all ten v4 corrected positions, four
inside/outside controls). Verify locally before publication. No UP
v5 release has been issued at this stage.

#### Uttar Pradesh v5 publication (2026-12-27)

Maintainer local QA passed: row 820 returns बड़ा भरवांरा (Bada
Bharwara) at the unchanged point, all ten previous corrected names
remain intact, and all 15 regression checks passed. There are
5,653 places, 5,652 unchanged from UP v4, 561 geometry rows, and
one newly corrected name. Across v4 and v5 all 11 original native-only
naming findings now have reviewed Latin additions, while the original
mixed-script audit will continue to flag these bilingual labels by
design. Geographic validation and gzip integrity passed.

The maintainer published UP v5 to `cell-data-v3`, downloaded the
new manifest and archive, compared the manifest byte-for-byte and
verified the published archive SHA-256:
`c8ca0bda0e233fb031bb6a37063e7711cb676a4770a3141a53d97423eba543b4`.
Compressed bytes: 3,030,232; uncompressed bytes: 8,863,744.
No pending original naming exceptions remain. The original OSM
identity of row 820 is not recovered; municipal and government
sources corroborate its romanization, not an exact surveyed
settlement centre. Broader geographic and coverage review remains
planned. Temporary downloads may now be removed.

### Chhattisgarh follow-up

The local CG v3 audit found eight affected names among 5,210
places (seven native-only, one mixed-script). All eight have a
unique same-name and same-type OSM candidate. Five native-only
rows match exact node coordinates; two village ways (Mudpar 5007
and Ganiyari 5008) have nearby bounding-box centres (29.1 m and
23.0 m respectively). Require the stored polygon containment gate
for both way rows; do not move their representative points.

Four proposed names use the OSM English tag: Rajendra Prasad
Chowk Kohka, Banbandha (not the tentative Bambandha), Mudpar and
Ganiyari. The other three use district government roster spellings:
Ganjenar, Gumma and Udlatarai (not tentative Udalatarai), from
https://sukma.gov.in/en/village-panchayats/ . The government
roster supports the spelling in Chhindgarh, not a change in
settlement type or independent verification of exact coordinates.
Keep row 1040 (Avanti Bai Chowk, already bilingual) unchanged.

Use `config/name-corrections/IN-CG-v3.json` with the pinned
CG v3 archive and fresh verified audit manifest binding. Expected
5,210 places, seven changed names, 5,203 unchanged, no coordinate
or geometry changes. Require 12 coordinate regressions: seven
reviewed points, one protected mixed-script point, two inside
and two outside controls. Run geographic validation and archive
verification before publication. No CG candidate has been
published at this stage.

#### Chhattisgarh v4 publication (2026-12-27)

Maintainer-reported validation and all 12 lookup regressions passed:
seven changed names, 5,203 unchanged records, 5,210 places and 219
geometry rows. Both reviewed village polygon lookups passed and
the existing bilingual Avanti Bai label was preserved. Schema,
coordinates, geometries and spatial indexes were unchanged.
The maintainer published CG v4 to `cell-data-v3`, downloaded the
new manifest and archive, compared the manifest byte-for-byte and
verified the archive SHA-256:
`f2edd5888384d106cdd6e1eb77c77fd249a63f8a05aa48bceed1b14ef61d6941`.
Compressed bytes: 1,089,331; uncompressed bytes: 3,362,816.
All original naming findings were addressed or retained as already
bilingual. This is a naming-only correction, not full geographic
validation of the state. Temporary downloads may now be removed.

### Required follow-up for the 13 zero-script-finding packs

The maintainer explicitly requested that all original zero-finding
packs also be completed. These are the original audit counts, not
coverage guarantees or certificates of correct names. Each requires
a fresh pinned-release, read-only broader naming/data-quality review
and recorded disposition before it is considered complete.

| Pack | Original place rows | Broader review |
| --- | ---: | --- |
| AN (Andaman and Nicobar Islands) | 85 | Targeted review complete; v4 published (coverage follow-up pending) |
| CH (Chandigarh) | 74 | Targeted review complete; v3 retained (coverage follow-up pending) |
| DH (Dadra and Nagar Haveli and Daman and Diu) | 46 | In progress: pinned read-only quality review |
| DL (Delhi) | 1,061 | Pending |
| GA (Goa) | 1,196 | Pending |
| LD (Lakshadweep) | 23 | Pending |
| ML (Meghalaya) | 426 | Pending |
| MN (Manipur) | 1,614 | Pending |
| MP (Madhya Pradesh) | 31,575 | Pending |
| MZ (Mizoram) | 274 | Pending |
| NL (Nagaland) | 666 | Pending |
| PY (Puducherry) | 112 | Pending |
| TS (Telangana) | 15,902 | Pending |

Do not treat English-only strings as inherently correct. Screen
for malformed or contaminated labels (including address fragments,
postal codes, repeated administrative text and unrelated terms),
missing names, placeholder text, suspicious duplicates and
geographic inconsistencies. Flag candidates rather than
automatically rewriting or deleting records. Only publish changed
packs after evidence-based corrections and QA; explicitly document
a no-change outcome for packs with no confirmed defects. Keep
separate progress for initial script review, broader naming/data
quality review, and settlement coverage. All 36 packs remain in
scope for broader review, including previously published name
corrections.

### Andhra Pradesh initial review

Maintainer local audit: 37,314 places, two mixed-script findings
and no native-only findings. Padmanabhaswamy Temple Hill has one
exact-name OSM candidate. The Radhakrishna Nagar record (36422)
contains apparent address and unrelated weather text and has no
exact-name OSM candidate. Review full report, alternate source
identity and original coordinates before approving a targeted
mixed-label correction. Do not classify both records as already
clean merely because they contain Latin script. No data change
or publication yet.

#### Andhra Pradesh reviewed correction

The full uploaded report shows Padmanabhaswamy Temple Hill (36015)
matches the exact current OSM point and bilingual name; protect
it unchanged. Radhakrishna Nagar (36422) has no exact long-string
match, but a unique current nearby result is OSM node 14056063927
with the same exact latitude/longitude, neighbourhood type and
short name Radhakrishna Nagar. The address components and PIN
are corroborated by address directories linked in the mapping.
These are locality references, not independently surveyed points.

The maintainer approved the complete clean address:
Radhakrishna Nagar రాధాకృష్ణ నగర్, Andhra Pradesh Housing Board Colony, Srikakulam, Andhra Pradesh 532001
Retain the Telugu name and meaningful address components, insert
punctuation, and remove the duplicated city/state and unrelated
weather text. Do not relocate or replace the neighbourhood.
The builder has a narrowly pinned mixed-label exception for
this row only; other existing Latin/mixed labels remain protected.

Use `config/name-corrections/IN-AP-v3.json`, bound to the verified
local audit manifest hash. Expected 37,314 places, one changed
label, 37,313 unchanged, and six lookup regressions (corrected
point, retained temple hill label, two inside, two outside).
Preserve all geometry, coordinates, schema and other rows.
A new pack version is appropriate for the confirmed label defect.
No AP release issued at this stage.

#### Andhra Pradesh v4 publication (2026-12-27)

Maintainer local validation and all six coordinate regressions passed:
one corrected label, 37,313 unchanged records, 37,314 total places,
and 817 geometry rows. The approved full clean Radhakrishna Nagar
label returned at the original coordinate; the bilingual temple
hill label remained intact. Schema, geometry and spatial indexes
were unchanged. The maintainer published AP v4 to `cell-data-v3`,
downloaded the new manifest and archive, compared the manifest
byte-for-byte and verified the published archive SHA-256:
`15329dd60b1f90184f466b3c3d78688fa431036aec98fa61cb86653e23f85aa6`.
Compressed bytes: 2,972,788; uncompressed bytes: 9,539,584.
Both original findings are addressed or retained as already
bilingual. Broader naming and geographic review remains pending.
Temporary downloads may now be removed.

### Odisha follow-up

OD v3 local audit found two native-only names among 13,798
places. Both uniquely match current OSM village nodes with
identical original names, place types and representative
coordinates. Row 1103 (ବଣିଆ ସାହି, Khordha) uses the existing
name:en value Bania Sahii, including the double i. Row 13207
(ଟଭାଗୋଲରାଗଡ଼, Puri) uses the existing Latin alt_name
Tavagolaragarh. Preserve these source spellings rather than
tentative romanizations, and preserve the full native labels.
These are source-backed naming corrections, not a claim of
official spellings or independent field verification.

Use `config/name-corrections/IN-OD-v3.json` with the pinned
OD v3 archive and fresh audit manifest binding. Expected
13,798 places, two changed names, 13,796 unchanged. Require
six lookup regressions (two reviewed points, Bhubaneswar and
Puri inside, Kolkata and Visakhapatnam outside), geographic
validator and archive integrity. No coordinate, geometry,
schema or unrelated record changes. No publication yet.

#### Odisha v4 publication (2026-12-27)

Maintainer local validation and all six coordinate regressions
passed: two changed names, 13,796 unchanged records, 13,798
total places and 647 geometry rows. Both corrected representative
lookups return the reviewed OSM spellings at zero distance.
The coordinates, geometry, schema, spatial indexes and other
rows were unchanged. The maintainer uploaded OD v4 to
`cell-data-v3`, downloaded the manifest and archive again,
compared the manifest byte-for-byte and verified archive SHA-256:
`e4cc14a156d23d5abbb2c70cb2d1ab57766e0a1338641dcefb3ab4cfb064d177`.
Compressed bytes: 1,897,298; uncompressed bytes: 5,976,064.
Both original naming findings were handled; broader geographic
and data-quality review remains pending. Temporary downloads may
now be removed.


### Jharkhand follow-up

The JH v3 audit found one native-only name among 6,878 places:
row 6581, گوملا (Gumla), town in Gumla district and sub-district.
The reviewed OSM node 1630011711 has name=Gumla, name:ur=گوملا,
name:fa=گوملا, name:ks=گوملا and place=town. The unique candidate
is 266.5 metres from the stored representative coordinate, beyond
the normal 150-metre tolerance. The spelling is supported, but
identity must be corroborated before applying the correction.

The mapping `config/name-corrections/IN-JH-v3.json` pins the original
JH v3 archive and requires a fresh audit manifest binding. The
application script must confirm that the original representative
point and source node are both inside the same stored settlement
polygon belonging to row 6581. If the gate fails, stop and retain
the record for further review rather than moving the coordinate or
guessing its identity. If it passes, append Gumla to the existing
native name; expect 6,878 places, one changed name and 6,877
unchanged records, with all coordinates, geometry, schema and
spatial indexes preserved.

Require six lookup regressions: original Gumla point (must return
the corrected label), OSM source point, Ranchi and Jamshedpur
inside, Patna and Kolkata outside. Also require the geographic
validator and archive integrity checks. This is a proposed
candidate only, not a completed local validation or publication.
Broader naming and geographic review remains pending.


#### Jharkhand v4 publication (2026-12-27)

The maintainer's local QA confirmed that both the original
representative point and the OSM source node are inside the same
stored settlement polygon for row 6581. Both lookups return
گوملا (Gumla) using polygon resolution. All six coordinate
regressions and the geographic validator passed. The candidate
contains 6,878 places (one changed name, 6,877 unchanged) and
310 geometry rows. Coordinates, geometry, schema and spatial
indexes were preserved.

The maintainer published JH v4 to `cell-data-v3`, downloaded
the new manifest and archive, compared the manifest byte-for-byte
and verified the published archive SHA-256:
`84e7d78fb8752d303d73b9c954358c0b9484af2eab3bb88e617305b6f84d06ec`.
Compressed bytes: 965,305; uncompressed bytes: 3,096,576.
The original Jharkhand naming finding is addressed; the broader
geographic and data-quality review remains pending. Temporary
downloads may now be removed. Proceed with Tripura.


### Tripura follow-up

TR v3 local audit found one mixed-script name among 165 places.
Row 85 (পশ্চিম কালাজরি R.F. পার্ট), village in Karbook, Gomati district,
matches OSM node 12138120130 at exactly the original coordinate
(23.4137539, 91.8057349), with identical native label and place type.
OSM name:en is Paschim Kalajari R.F. part. Normalize Part
capitalization and retain the maintainer-approved translated
alias West Kalajari R.F. Part, not independently attested as
an official name. Keep the abbreviation R.F. unexpanded.
The complete display label is:
`পশ্চিম কালাজরি R.F. পার্ট (Paschim Kalajari R.F. Part / West Kalajari R.F. Part)`.

Use `config/name-corrections/IN-TR-v3.json` and bind both hashes
from the locally verified TR v3 audit summary. The uploaded OSM
review did not contain the source archive hash, so it is not
independently pinned in the mapping. Staging requires manifest
and archive checksum agreement, exact original row identity,
and a narrowly scoped mixed-label exception for this record.
Only the name and pack version may change. Expect 165 places,
one changed name and 164 unchanged; require five coordinate
regressions (corrected row, Agartala and Udaipur inside, Dhaka
and Silchar outside), geographic validation and gzip integrity.
No candidate validated or published yet. The unusually small
settlement count warrants separate coverage review; no claim
of complete geographic coverage.


#### Tripura v4 publication (2026-12-27)

Maintainer local QA verified the full Bengali, romanized and translated
display label at the reviewed coordinate, with zero-distance nearest
place resolution. All five coordinate regression tests passed.
The validated candidate contains 165 places (one changed, 164
unchanged) and 78 geometry rows. Schema, coordinates, geometry and
spatial indexes remained unchanged.

The maintainer published TR v4 to `cell-data-v3`, downloaded the
manifest and archive, compared the manifest byte-for-byte and verified
archive SHA-256:
`153931fe8f6bdddc68f2a74f84c86e2074b090381faeb473dda9dc160654c431`.
Compressed bytes: 247,835; uncompressed bytes: 815,104.
The original naming finding is addressed. Broader geographic review,
particularly the limited 165-place coverage, remains pending.
Temporary downloads may now be removed. Proceed with Rajasthan.


### Rajasthan follow-up

RJ v3 local audit found five naming findings among 36,808 places.
Three native-only village entries match exact-coordinate OSM nodes:
row 8778 चोलूखन (Cholookhan), node 7353828705;
row 36133 श्योराणो की ढाणियां (Sheorano Ki Dhaniya), node 12599873311;
row 36135 गोदारों की ढाणीयां (Godaron Ki Dhaniya), node 12600960564.
For row 36135 a second matching way 1382360230 has a representative
point 705.3 m away and spelling Godron Ki Dhaniya. Prefer the
exact-coordinate node spelling; no independent official-name claim.

Row 36376 पचकुई - Pachkui is already bilingual; retain it unchanged
(OSM way 1053710730, representative distance 13.8 m).
Row 36386 तेजारण नगर (Tejaran Nagar) is a stored suburb with a
same-name OSM suburb way 1361355065 (44.3 m); OSM node 12695709367
at 57.7 m provides the English spelling but is classified as a
hamlet. Require that source node and original representative point
are both within the same stored settlement polygon, using the
existing polygon gate. If this fails, stop staging for further
review. Do not change the classification, point or geometry.

Use `config/name-corrections/IN-RJ-v3.json` with source manifest
and archive hashes bound from the locally verified audit (uploaded
OSM report does not include archive checksum). Require exact row
identity, 36,808 total places, four name changes and 36,804 unchanged
records if the conditional gate passes. Require ten coordinate
regressions: four corrected labels, retained Pachkui, Tejaran node,
Jaipur/Jodhpur inside, Ahmedabad/Delhi outside. Geographic validator,
schema/geometry/index equality and gzip integrity must pass.
Candidate not yet validated or published; broader coverage review
remains pending.


#### Rajasthan polygon lookup follow-up

The first candidate passed geographic validation (four changed
names, 36,808 places); Tejaran Nagar passed its shared-polygon gate.
The stricter lookup test revealed that two separately stored village
polygons take precedence over the corrected point rows. Maintainer
read-only diagnostics confirmed the following original point and
winning polygon pairs, both in Nokha Tehsil, Bikaner:
- 36133 -> 36399 (geometry 99), Sheorano Ki Dhaniya.
- 36135 -> 36398 (geometry 98), Godron Ki Dhaniya.

Stage a fresh final v4 candidate using
`scripts/stage_rajasthan_polygon_names.py`. Pin the verified
original archive and first candidate archive hashes; compare all
logical contents. Confirm that each original village coordinate
falls within the identified winning polygon, and that its place
type and administrative fields agree. Align the point and polygon
labels for Sheorano; for Godaron, retain both source-backed Latin
spellings in the same display label:
`गोदारों की ढाणीयां (Godaron Ki Dhaniya / Godron Ki Dhaniya)`.
This preserves the existing polygon spelling as a variant, not a
claim of two separate places or official spellings. No geometry,
coordinates, classification or record count changes; no deletion
or merge. Expect six changed place rows and 36,802 unchanged, with
12 lookup regressions including both polygon representative points.
Pachkui remains unchanged. All validators and checks must pass
before publication. Retain the first candidate until final QA.


#### Rajasthan v4 publication (2026-12-27)

Maintainer local QA verified both point/polygon pair identities
and all six corrected rows, including both Godaron spelling
variants and the retained bilingual Pachkui label. All 12
coordinate regression tests passed, including both polygon
representative points and both Tejaran coordinates. The final
candidate contains 36,808 places (six changed, 36,802 unchanged)
and 543 geometry rows. Schema, coordinates, geometry and spatial
indexes remained unchanged; geographic validator and gzip
round-trip passed.

The maintainer published the final RJ v4 candidate to
`cell-data-v3`, downloaded the manifest and archive, compared
the manifest byte-for-byte and verified archive SHA-256:
`b2353c2c819de1495a77829c0322789e068ee60d4c15892a8debac0c6cfac9eb`.
Compressed bytes: 2,951,061; uncompressed bytes: 8,708,096.
All five original naming findings were addressed. Future audits
must check winning settlement polygons at corrected point locations
as well as individual row names. Broader geographic review remains
pending. Temporary downloads may now be removed. Proceed with
Himachal Pradesh.


### Himachal Pradesh follow-up

The uploaded HP audit review contains six exact-coordinate OSM
matches. Accept Morang (row 609, node 2377985058), Charang
(655, node 2831320180) and Gilding (10393, node 8624123538)
from existing English tags. Balmui (1549, node 7869490792)
has an exact native OSM match but no English tag. Government
industrial annual report 2015-16 identifies Balmui (Hadsar),
Bharmour, and a village directory pairs Balmui with बलमुई.
Use Balmui as source-supported romanization, not a new surveyed
coordinate. See the mapping for reference URLs. Preserve native
names and all existing classifications and coordinates.

Do not automatically change row 14329 度母谷: OSM English Dhumku
is supported in external references, but they identify a locality
in Uttarkashi, Uttarakhand at a nearby different coordinate.
Compare SOI HP and UK state boundaries before any reassignment.
Row 14344 巴戈克 has no independently verified local English name;
do not guess or promote Chinese phonetic romanization as an Indian
name. Both original rows and source evidence are retained in the
mapping's pendingGeographicReview section; no deletion.

Use `config/name-corrections/IN-HP-v3.json` with both hashes and
record count bound from the verified local HP v3 audit. The
uploaded OSM report does not contain pack count or archive hash.
Expect four name changes and otherwise unchanged logical contents.
Require ten lookup regressions including exact corrected labels
(winning polygon or point), unchanged pending locations, Shimla
and Manali inside, Chandigarh and Dehradun outside. If a polygon
shadows a corrected label, investigate before release. Use
`scripts/review_himachal_boundaries.py` against SOI state layers
to diagnose the six coordinates; not a legal boundary determination
or confirmation of specific locality identity. No candidate
validated or published; broader review remains pending.


#### Himachal boundary review and proposed final labels

Maintainer QA passed all ten initial coordinate regressions,
14,598 places and 231 geometry rows. The submitted SOI comparison
records all six coordinates inside the stored HP and reference HP
boundaries, none inside UK. The source archive SHA-256 is
`45778d02b5e8ddd6ef25150f4ebcc8bbb122e0bebd8502de7a792027fe33fa0b`
and SOI reference SHA-256 is
`4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`.

Row 14329, original 度母谷, coordinate 31.1085671, 78.9744441,
is 48.95 m inside HP relative to the SOI comparison, close to
UK. Keep stored location and assign Dhumku, the OSM English
name on the exact same node. External references identify a
nearby different coordinate in Uttarakhand, so this is an OSM
display label rather than independently verified official identity.
Retain border discrepancy for future review.

Row 14344, original 巴戈克, coordinate 32.2163437, 78.5121024,
is 2,603.61 m from the SOI HP boundary. Further name searches
found no credible Indian/English equivalent; the external
Mapcarta listing repeats the OSM Chinese name. Apply
`Administrative area: Spiti` only if the stored state, district
and sub-district polygons confirm that area. Preserve original
source label and coordinate in the review mapping and record
the exact locality identity as unverified. This is a user-facing
fallback consistent with the Arunachal approach, not a new
settlement name.

Use `scripts/stage_himachal_final_names.py` to reproduce the
pinned boundary review, verify both candidates and all original
rows, and confirm the administrative polygons. Expect six changed
names, 14,592 unchanged and all ten coordinate checks, unchanged
geometry, schema and indexes, archive validation. No location
moved or removed. If the administrative proof fails, stop and
review. No final candidate validated or released yet.


#### Himachal Pradesh v4 publication (2026-12-27)

Maintainer local QA independently reproduced the boundary review,
confirmed both state assignments, and verified the Spiti fallback
against stored administrative polygons: state 14480 (level 4),
district 14468 (level 5), sub-district 14512 (level 6).
All ten coordinate regression tests passed, including the six
corrected labels at their original coordinates. The final candidate
contains 14,598 places (six changed names, 14,592 unchanged) and
231 geometry rows. Schema, coordinates, geometry, spatial indexes
and all other rows were preserved; geographic and gzip checks passed.

The maintainer published HP v4 to `cell-data-v3`, downloaded the
new manifest and archive, compared the manifest byte-for-byte and
verified archive SHA-256:
`2ef28beed691288678438fc3a4d6d5c24f8dac5b27f24db9dedb626fc3168b3c`.
Compressed bytes: 854,100; uncompressed bytes: 2,637,824.
All six original display-name findings are addressed. Row 14344
(32.2163437, 78.5121024) has the verified administrative fallback
Administrative area: Spiti, not a verified exact locality name.
Row 14329 (31.1085671, 78.9744441) displays Dhumku from its exact
OSM node but remains flagged for independent near-boundary
identity corroboration. Both original source labels remain in
the mapping. Broader geographic review remains pending.
The Shapely transform deprecation warning is non-blocking and
may be addressed during script maintenance. Temporary downloads
may now be removed. Proceed with Ladakh.


### Ladakh follow-up (2026-12-27)

The maintainer's audit reported 1,291 LA v3 places and six
native-only name findings. All six have exact-coordinate OSM
node matches. Two provide English names on the same node:
- 251, تیاقشی (Tyakshi), OSM node 3174025778.
- 1233, محلہ اسمتھی (Smithi), OSM node 13591695404.

Preserve the native names and use the exact OSM English tags.
The four remaining rows, 696 琼琼, 1228 穷琼, 1229 索巴惹布徒涉场
and 1230 波尔噶巴隆, have no English aliases in the supplied
OSM evidence. They are distinct source nodes, not proven
duplicates. Retain their exact original records and source
tags in config/name-corrections/IN-LA-v3.json. Mapcarta
(https://mapcarta.com/N13173642338) repeats OSM data and
identifies Nyoma as the broader area; it is not independent
confirmation of a locality identity. Do not guess a name,
merge records, relocate points or infer foreign status from
script alone. Compare the stored administrative polygons and
SOI Ladakh reference using scripts/review_ladakh_boundaries.py.
This comparison does not establish sovereignty, effective
administration or a surveyed locality name. A verified
administrative fallback may be considered after inspecting
the report; exact identity remains a separate research task.

Bind the two source hashes from the local verified LA v3
audit; expected record count is 1,291. Run the read-only
boundary diagnostic before staging or releasing. No
candidate or release produced yet. Preserve all valid
geometry and metadata. Future broader geographic and name
quality audits remain pending.


#### Ladakh boundary QA and v4 staging (2026-12-27)

Maintainer's read-only report verified all six representative
coordinates against both the stored Ladakh extent and the
SOI reference. Source archive SHA-256:
`0751bf89bd97e103bc58c1e4e78b460697e27fcfed1e36068ce0d2d5a36757c9`.
SOI reference SHA-256:
`4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`.
The distances below are projected distances to the SOI reference
boundary, not the Line of Actual Control or a determination of
sovereignty/effective administration.

| ID | Original label | Latitude | Longitude | District | SOI boundary distance (m) |
|---|---|---:|---:|---|---:|
| 251 | تیاقشی | 34.8776044 | 76.8167354 | Nubra | 83943.91 |
| 1233 | محلہ اسمتھی | 34.5841983 | 77.4804094 | Nubra | 97181.38 |
| 696 | 琼琼 | 32.8466138 | 79.2879752 | Leh district | 15302.14 |
| 1228 | 穷琼 | 32.8379675 | 79.2569381 | Leh district | 17697.43 |
| 1229 | 索巴惹布徒涉场 | 32.8725458 | 79.3114739 | Leh district | 11718.55 |
| 1230 | 波尔噶巴隆 | 32.8211817 | 79.2658093 | Leh district | 18790.17 |

All six points are in level-4 polygon 1282 (Ladakh). The two
source-backed English name rows are also in level-5 polygon
1288 (Nubra). The four unresolved locality rows are in level-5
polygon 1286 (Leh district). No sub-district polygon or stored
sub-district name is present for these six records. Use
`Administrative area: Leh district` as the four explicit
administrative fallback display labels; do not present that
as an exact locality name. Preserve original names and OSM
node evidence in the original mapping and retain all four
IDs, coordinates and classifications. They remain unresolved
exact locality identities for future research. No geographic
reassignment, merge or deletion is supported by this comparison.

Run `scripts/stage_ladakh_final_names.py` against the pinned
source, bound mapping, existing SOI file and maintainer
boundary report. The script independently reproduces the
report, stages the two OSM-backed labels using the normal
guarded name tool, verifies four administrative fallbacks,
checks all logical rows and geometry/index contents, runs
the geographic validator and ten coordinate regressions
(six affected coordinates, Leh/Kargil inside, Shimla/Dehradun
outside), and verifies the gzip archive. Expected 1,291 places,
six changed names and 1,285 unchanged. The script stages only;
no release was published. Local candidate QA is still required.


#### Ladakh v4 publication (2026-12-27)

Maintainer local QA reproduced the six boundary comparisons
and verified both OSM-supported bilingual display names and
all four district-level fallback labels. All ten coordinate
regression tests passed (including Leh and Kargil inside,
Shimla and Dehradun outside the pack). The final candidate
contains 1,291 places (six changed names, 1,285 unchanged)
and 56 geometry rows. Schema, coordinates, geometry and
spatial indexes were unchanged; geographic validation and
gzip round-trip passed.

The maintainer published LA v4 to `cell-data-v3`, downloaded
the manifest and archive, compared the manifest byte-for-byte
and verified archive SHA-256:
`d96fd8f3b2ba492fa9082a7c2933f90198e4d6f0206c327ee7f2d7d9514f045f`.
Compressed bytes: 172,214; uncompressed bytes: 479,232.
All six original display-name findings are addressed.
Rows 696, 1228, 1229 and 1230 retain the administrative
fallback Administrative area: Leh district; their exact
locality identities remain unverified. Their original names,
coordinates and OSM source evidence remain in the mapping.
Broader geographic review is still pending. Temporary
downloads may now be removed. Proceed with Sikkim.


### Sikkim geographic follow-up (2026-12-27)

The maintainer's uploaded OSM review has 16 affected records:
13 settlements (38, 39, 40, 55, 56, 57, 58, 77, 103, 109,
111, 112, 115) and administrative boundary rows 119 (Mangan,
level 5), 123 (Shigatse, level 5) and 125 (Chungthang, level 6).
All carry the district label 日喀则市 གཞིས་ཀ་རྩེ་གྲོང་ཁྱེར།,
which identifies Shigatse (Xigazê), Tibet, China. Row 123
also uses it as its place name. Thirteen settlement names
are already in Latin script and exact OSM-coordinate matches;
do not rename or transliterate them. The Chungthang settlement
node is not equivalent to its administrative representative
coordinate.

The official Mangan district website identifies Chungthang
as one of its four subdivisions:
https://mangan.nic.in/subdivision-blocks/
https://mangan.nic.in/
Foreign name identification: https://en.wikipedia.org/wiki/Shigatse

The full source evidence is retained in
`documentation/reviews/IN-SK-v3-geographic-pending.json`.
Use `scripts/review_sikkim_foreign_boundary.py` with the
verified original SK v3 archive and SOI state reference to
inspect stored Mangan, Shigatse and Chungthang geometry
ownership, overlap, containment, all contaminated records,
and every representative coordinate. Compare lookup results.
The proposed district correction is Mangan where supported
by the stored Indian district/subdivision polygons and
reference. Investigate row 123 before modifying or removing
it or its geometry; a foreign name alone is not enough
to justify subtracting its area from the state. Keep valid
coordinates and existing correctly named boundaries. No
source rows or geometry have been changed, no new candidate
or release has been created. Await local diagnostic results.


#### Sikkim boundary diagnostic and approved targeted correction (2026-12-27)

The maintainer supplied the read-only `sikkim-boundary-review.json` (135
place records, 19 geometry rows). Every tested representative coordinate
was inside the stored Sikkim state geometry and the SOI reference.
All 16 affected rows contain the existing Mangan district (119), Sikkim
state (122) and Chungthang subdivision (125) polygons. The erroneous
foreign prefecture-level record 123 also contains their representative
points. Geometry 7, owned solely by 123, is invalid before diagnostic
repair; its repaired projected area is 3,493.295176 km², of which
3,398.774372 km² overlaps the SOI Sikkim reference, 3,410.507120 km²
overlaps stored Sikkim and 3,304.229342 km² overlaps stored Mangan.
This is a foreign administrative object erroneously included in the
Indian pack, not a new Indian district or an indication that these
settlements are foreign.

The existing stored state extent area is 7,103.681877 km² versus
7,098.365293 km² in the SOI reference (15.226306 km² stored outside
reference and 9.909722 km² reference outside stored). These measured
differences are diagnostic, not legal border determinations. Do not
clip legitimate Indian polygons by the foreign polygon or use it as
an extent mask. State geometry 6, Mangan geometry 3 and Chungthang
geometry 9 remain byte-for-byte identical; all other Indian geometries
remain unchanged. Broader boundary alignment and missing subdivisions
(Dzongu, Kabi, etc.) are separate geographic coverage work.

Pinned local inputs:
- SK v3 gzip SHA-256: `2abde7448a5fe07dbb1f7315c178e0696a254703167e5eaa1c45408835fe6db7`.
- India manifest SHA-256: `9f49fb1cc1afecee7ba5aed172db3e2dc2966f084d4983457afb81a7169aac58`.
- Extracted SOI states GeoJSONL SHA-256: `4de6e915a208e8dd04691737dc9095792298f18f37af9780d56adc67e9a0f93b`.

**Correction decision:** Only Indian geographic entities and their
established locally used names should occur in the SK pack. The foreign
district label is replaced with `Mangan` for these 15 retained records;
all existing settlement names, subdistricts, types and coordinates are
preserved. Do not retain the foreign label as an alias or bilingual
display label. Delete place 123 (the foreign level-5 administrative
object), its invalid geometry 7 and that geometry's RTree entry. Do not
rename 123 as Mangan: that would introduce a duplicate district with a
wrong footprint. Original foreign spelling, OSM evidence and deletion
decision are retained only in the historical review material, never in the
distributed database or manifest.

| Rows | Existing settlement / boundary name(s) | Action |
|---|---|---|
| 38, 39, 40 | Pegong, Chatten, Lachen | district = Mangan |
| 55, 56, 57, 58 | Katao, Lachung, Yumesamdong, Yumthang | district = Mangan |
| 77, 103, 109 | Nanga, Bamzey, Thangu | district = Mangan |
| 111, 112, 115 | Chhubakha, Dombang, Chungthang | district = Mangan |
| 119, 125 | Mangan (level 5), Chungthang (level 6) | district = Mangan |
| 123 / geometry 7 | Foreign level-5 administrative object | Remove place, geometry and index only |

##### Source register (reviewed 2026-12-27)

Source precedence: Government of Sikkim / district administration for
Indian names and hierarchy; Survey of India-derived reference for the
state containment diagnostic; exact-coordinate OSM source records for
the mapped settlement identity; additional government references for
local spellings. Sources were used to corroborate names and hierarchy,
not imported as new polygons or treated as independently surveyed
coordinates.

| Source | Information used |
|---|---|
| [Government of Sikkim Gazette no. 445](https://www.sikkim.gov.in/uploads/Gazette/445_20240809.pdf#page=1), notification dated 21 November 2023 | Refers to the 2021 district reorganization and lists the six districts: Gangtok, Pakyong, Gyalshing, Soreng, Mangan, Namchi. No foreign district belongs in Sikkim. |
| [Government of Sikkim state map](https://www.sikkim.gov.in/uploads/DeptUploads/Sikkim_Map_20230106.pdf#page=1) | The six districts and northern Mangan district; reference map only. |
| [Mangan DAC subdivisions and blocks](https://mangan.nic.in/subdivision-blocks/) and [Chungthang subdivision](https://mangan.nic.in/chungthang-sub-division/) | Chungthang is a subdivision of Mangan (North Sikkim), not a foreign district. |
| [Mangan DAC district profile](https://mangan.nic.in/district-profile/) | Corroborates Chungthang, Lachen and Lachung. |
| [Sikkim Education Department school list, p. 2](https://education.sikkim.gov.in/GeneralSection/UploadedFiles/NoticeBoard/110115.pdf#page=2) | Pegong and Chatten spellings. |
| [Sikkim Tourism advisory](https://sikkimtourism.gov.in/DownloadableFiles/Notifications/12e5c03e-9fc5-40f5-9b04-21444c814868_Notice.pdf#page=1) | Lachung, Yumthang and Yumesamdong (Zero Point). Existing OSM point retained; advisory does not independently confirm its exact coordinate. |
| [Sikkim IPR on the Finance Commission's visit to Lachung](https://www.sikkim.gov.in/media/news-announcement/news-info?name=16th+Finance+Commission+Delegation+Visits+Lachung) | Katao spelling and regional context. |
| [Mangan DAC Thangu Valley](https://mangan.nic.in/tourist-place/thangu-valley/) | Thangu is a place in northern Sikkim, near Lachen. |
| [State CAMPA Sikkim RFP, 2024, p. 42](https://sikkim.gov.in/uploads//tenders/RFP_ToR_State-CAMPA-Sikkim_29_20241116.pdf#page=42) | Thangu–Bamzey road under Lachen range; supports Indian usage of Bamzey. Does not independently verify settlement type. |
| [Sikkim Gazette no. 260, 27 June 2017](https://www.sikkim.gov.in/uploads/Gazette/260_20240902.pdf#page=1) | Dombang and Chhubakha in the Lachung area of North Sikkim. |
| [Sikkim State Disaster Management Authority, GLOF programme, Figure 2](https://www.ssdma.nic.in/Uploads/projects/NATIONAL%20GLOF%20RISK%20MITIGATION%20PROGRAMME%20%28NGRMP%29.pdf#page=5) | Map labels include Nanga, Katao, Chungthang, Lachen, Lachung and Thangu. |
| [Mapcarta Nanga](https://mapcarta.com/N4571035579) | Confirms the matching OSM node and spelling/location; OSM-derived, not independent confirmation. |
| [Gangtok DAC Changu Lake](https://gangtokdistrict.nic.in/tourist-place/changu-lake/) and [Incredible India Tsomgo Lake](https://www.incredibleindia.gov.in/en/sikkim/gangtok/tsomgo-lake) | Changu is a locally used alternative to Tsomgo. Existing Changgu spelling is not evidence of a foreign name, hence not removed or renamed in this correction. |
| [Survey of India portal](https://onlinemaps.surveyofindia.gov.in/AboutPortal.aspx) and [ramSeraph SOI state mirror](https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/states), asset `SOI_States.geojsonl.7z` | Reference origin and actual local asset used for the boundary check; the extracted file is checksum-pinned above. |
| [OSM Overpass API](https://overpass-api.de/api/interpreter), [OpenStreetMap attribution](https://www.openstreetmap.org/copyright) | Exact-name and coordinate matches from the 2026-12-27 query, source object IDs, tags and timestamps are preserved in `documentation/reviews/IN-SK-v3-geographic-pending.json`. |
| [Xigazê encyclopedia entry](https://www.encyclopedia.com/reference/encyclopedias-almanacs-transcripts-and-maps/xigaze) and [Shigatse](https://en.wikipedia.org/wiki/Shigatse) | Identifies the foreign label as Shigatse/Xigazê, not an Indian district; used solely to identify the offending record. |

All 13 mapped settlement labels already have exact-coordinate OSM
matches in the original review. The corroboration above is evidence of
Indian naming usage, not a claim that each exact OSM point or place
classification is independently official. Retain established Bhutia,
Lepcha, Nepali and other local names rather than discarding names that
merely sound non-English or look culturally related to neighbouring
regions. This does not constitute a blanket script-based deletion policy.

##### Local staging and release gate

Use the same shell variables `BASE` (verified published release folder)
and `WORK` (SOI reference and diagnostic report) from the completed
read-only review. Run:

```sh
git pull --ff-only
python3 scripts/stage_sikkim_final_names.py \
  --release-dir "$BASE" \
  --review documentation/reviews/IN-SK-v3-geographic-pending.json \
  --boundary-report "$WORK/sikkim-boundary-review.json" \
  --soi-states "$WORK/soi-states.geojsonl" \
  --output-dir "$WORK/sk-candidate-v4"
```

Expected 134 records (15 changed districts, 119 unchanged, one removed)
and 18 geometry/RTree rows, SK pack version 3 → 4, unchanged schema.
The script verifies the pinned manifest, archive and reference;
independently reproduces the entire submitted report; verifies the
reviewed row identities, geometry ownership and Indian containment;
modifies a temporary copy only; compares all retained logical rows,
geometry, RTree entries and unrelated tables; vacuums the new database
to remove old label bytes; rejects any additional CJK/known foreign
aliases requiring review; checks the six district boundary names and
all populated district values against the official list; runs the
geographic validator; compares all 135 original representative
coordinate lookups (including the removed foreign polygon's centroid)
plus four control lookups, allowing only the specific district
correction; checks gzip round-trip; creates a candidate manifest,
`name-correction-report.json` and `coordinate-regressions.json`.

Review the full retained name inventory in the report before publishing,
including Latin labels and subdistricts; automated suspect-name checks
are not complete proof of each individual locality's official name.
The coordinate-regression report contains original values for audit
only. Neither QA report is a distributed pack asset. A zero-finding
audit plus the targeted correction does not prove complete name or
boundary coverage. Sikkim has unusually few stored settlements.
A future rebuild should filter foreign administrative relations by
Indian jurisdiction/source identity *before* hierarchy assignment,
using official district boundaries and subdistrict data, and rerun
the geographic/name QA; do not rely on name/script filtering alone.

No candidate from the real archive has been validated here, and no
release, config version bump, Web mirror refresh or master merge has
been performed. The staging script passed syntax, uploaded-report
gates and a synthetic SQLite correction/negative test. Complete local
QA with the actual source archive, inspect inventory, recheck the live
manifest byte-for-byte, then publish only after that review passes.


##### Maintainer candidate QA and retained inventory review (2026-12-27)

The maintainer supplied the successful terminal run and complete
distinct name inventory. The pinned source and SOI boundary report
were independently reproduced. SK v4 candidate: 134 places, 18
geometry/RTree rows, 15 corrected district fields, one removed
foreign admin record (123) and its geometry/index (7), 119 unchanged
rows. All 139 coordinate regressions passed, including the 13
corrected settlement points, the removed record's coordinate and
Siliguri outside-pack. All retained coordinates, legitimate geometries
and the state extent were unchanged; schema/integrity, geographic
validator and deterministic gzip round-trip passed. The suspect label
scan returned zero. Candidate archive SHA-256:
`98bdba61b078ae212f3cd57a2a5292e2cfb3dcbf04861f020fa5c9ecccc2b500`.
The candidate district inventory contains exactly the six official
districts (Gangtok, Gyalshing, Mangan, Namchi, Pakyong, Soreng), and
the sole state label is Sikkim. The supplied complete list includes
no obvious foreign administrative name. This is a targeted correction
pass, not an independent official attestation of each locality.

Further manual inventory checks (2026-12-27):
- [Sikkim IPR, Chongri village](https://www.sikkim.gov.in/media/press-release/press-info?id=144571&name=Press+release+from+02-Yangthang+Constituency)
  explicitly places Chongri in Gyalshing; retain its established spelling.
- [Himalayan Mountaineering Institute training programme](https://hmidarjeeling.com/general-training-programme/)
  supports the use of Chowrikhang in Sikkim.
- [Zemathang locality](https://mapcarta.com/N11694774376) and
  [Himalayan Club journal](https://himalayanclub.org/hj/67/6/the-land-of-mythical-paradise/)
  support the Sikkim geographic context and Zemathang spelling; the
  former is OSM-derived. Do not infer a foreign origin from a shared
  name or local linguistic origin.
- [Dafeybhir / Danphebir Pass](https://indiahikes.com/dafeybhir-pass)
  supports the regional name variant associated with Danfebir;
  it does not verify the specific stored locality identity.
- [Kyangsala](https://mapcarta.com/N342098686),
  [Theagu](https://mapcarta.com/N342098716) and
  [Phedi neighbourhood context](https://mapcarta.com/N342098490)
  provide OSM-derived Sikkim context for Kyangsala, Theagu and
  Malla Deora; not independent official spelling evidence.
- [G.B. Pant National Institute regional centre](https://gbpihed.gov.in/CSED.php)
  confirms the Indian institution in Sikkim. Whether the existing
  locality record for GB Pant Institute is the best settlement label
  is separate from foreign-name contamination.
- [Kupup](https://www.sikkim.gov.in/media/press-release/press-info?id=133991&name=Press+Release+from+Sikkim+Livestock+Development+Board)
  is corroborated as an Indian locality; the OSM-derived
  [Kupup camp](https://mapcarta.com/N342098676) is a named local feature.
  This correction does not reclassify it.

The two generic labels CAMP and CAMP 2 warrant additional
naming-quality review: [Phedi](https://mapcarta.com/N342098490)
and [Yampung](https://mapcarta.com/N342098510) list these in the
western Sikkim locality context, but are OSM-derived and do not
establish a specific official settlement name. They are not
demonstrated Chinese names. Inspect their actual rows, coordinates,
types and associated geometries before any replacement or removal.
Do not guess replacements or delete valid places simply because
their names are generic. No additional candidate edits performed.

The Shapely transform deprecation warning is non-blocking.
No release, Web mirror synchronization or config version change
has yet been verified. Preserve the candidate while resolving the
generic-label review and rechecking the live manifest.


##### Generic locality labels — final staging decision (2026-12-27)

The maintainer's read-only query identified two point-only localities:

| Place ID | Original label | Latitude | Longitude | Stored district / subdistrict | Geometry count | OSM node |
|---:|---|---:|---:|---|---:|---:|
| 17 | CAMP | 27.42462 | 88.09525 | Gyalshing / Gyalshing | 0 | 342098449 |
| 18 | CAMP 2 | 27.37656 | 88.10211 | Gyalshing / Gyalshing | 0 | 342098454 |

The exact names, types and coordinates match the OSM-derived
[Camp listing](https://mapcarta.com/N342098449) and
[Camp 2 listing](https://mapcarta.com/N342098454).
Neither source establishes a distinct, independently verified
Indian proper locality name. Nearby Danfebir, Phedi, Malla Deora
and Yampung are not interchangeable with the two points.
Direct OSM node pages were unavailable in the research tool;
the local Overpass query below checks both nodes and their tags
before staging. Absence of a verified alternate name is not proof
that no local name exists.

The [Gyalshing district website](https://gyalshing.nic.in/subdivision-blocks/)
and [Sikkim Land Revenue district page](https://www.sikkimlrdm.gov.in/lrd/West/West.html)
confirm Gyalshing district and the current Gyalshing, Dentam and
Yuksom subdivisions. Mapcarta describes CAMP 2 as being in Yuksom;
this is not an independently verified subdistrict containment test.
The existing level-6 geometry coverage in the pack does not model
all current subdivisions; do not assert an exact corrected
subdistrict here. Use the verified *district-level* display fallback
`Administrative area: Gyalshing district` for both points.
This is an explicit area label, not a new settlement name, and
is contingent on containment in state 122 and Gyalshing district
121 on the preserved Indian boundary layers. Keep both distinct
IDs, coordinates and locality classifications, and retain their
original generic names in historical documentation only. Do not
merge, delete, relocate or rename a point after a nearby settlement.
The generic labels are not evidence of foreign geography.

Retain the validated first candidate until final QA. Run these
commands from the existing branch with the same BASE and WORK
variables:

```sh
git pull --ff-only

curl -fsS --retry 3 --max-time 120 \
  --data-urlencode 'data=[out:json][timeout:30];node(id:342098449,342098454);out body;' \
  https://overpass-api.de/api/interpreter \
  -o "$WORK/sk-camp-osm.json"

python3 scripts/stage_sikkim_camp_names.py \
  --release-dir "$BASE" \
  --candidate-dir "$WORK/sk-candidate-v4" \
  --boundary-report "$WORK/sikkim-boundary-review.json" \
  --osm-nodes "$WORK/sk-camp-osm.json" \
  --output-dir "$WORK/sk-final-v4"
```

The script refuses a changed OSM node identity or any non-generic
alternate name tag; in that event inspect the source rather than
automatically applying the fallback. It also verifies the pinned
first candidate and original baseline, original full row identities,
zero geometry count, containment and retained logical table contents
(including all geometry, indexes, metadata and schema). The final
pack version remains 4; no second version bump. All 139 regressions
are rerun against the original and interim candidate with precisely
allowed district and name changes. The two exact original coordinates
must resolve to the explicit district fallback at zero distance.
The full inventory must no longer contain CAMP or CAMP 2; retain
the distinct mapped label Kupup camp.

Expected final candidate: 134 places; 17 corrected records (15
district, two display names), 117 unchanged, one foreign record
removed, 18 geometry/RTree rows. Geographic validator and gzip
round-trip must pass. The report records exact source nodes, tags,
Overpass timestamp and file SHA-256, fallback evidence, final
archive checksum and the full name inventory. No production
release or config change has been performed. Local execution
against the actual pinned candidate is still required; only
syntax and synthetic positive/negative checks have passed here.


The maintainer's Overpass POST request returned HTTP 406 twice;
the Git pull succeeded, but staging did not start. For these
two known node IDs, use the official
[OpenStreetMap API v0.6 multi-fetch JSON endpoint](https://wiki.openstreetmap.org/wiki/API_v0.6#Multi_fetch:_GET_/api/0.6/[nodes%7Cways%7Crelations]%3F)
instead (read-only GET):
```sh
curl -fsSL --retry 3 --max-time 60 \
  -H 'Accept: application/json' \
  -A 'LocalTell geographic QA (https://github.com/actionanand/localtell-data)' \
  'https://api.openstreetmap.org/api/0.6/nodes.json?nodes=342098449,342098454' \
  -o "$WORK/sk-camp-osm.json" &&
python3 scripts/stage_sikkim_camp_names.py \
  --release-dir "$BASE" \
  --candidate-dir "$WORK/sk-candidate-v4" \
  --boundary-report "$WORK/sikkim-boundary-review.json" \
  --osm-nodes "$WORK/sk-camp-osm.json" \
  --output-dir "$WORK/sk-final-v4"
```
The direct API and Overpass JSON both expose node elements,
coordinates and tags. Direct API responses may not have an
Overpass snapshot timestamp, so a null `osmBaseTimestamp` is
expected; node timestamps, versions and tags are preserved in
`sourceNodes` along with the downloaded file checksum. The
direct request has not yet been verified in the maintainer's
environment.


##### Sikkim final candidate QA (2026-12-27)

The maintainer successfully fetched both exact source nodes using
the official OpenStreetMap v0.6 multi-fetch API (direct GET).
The source JSON SHA-256 is
`ece44df04f3ffa258d619060d1feacbdf30b7379347bae0c73e5218c64e550be`.
Nodes 342098449 and 342098454 are both version 1, last edited
2009-02-06T16:14:16Z, and each has only the generic name and
`place=locality` tags. Neither provides an alternative local
name. The missing Overpass base timestamp is expected for the
direct API. Both representative points were confirmed within
the stored Sikkim and Gyalshing district boundaries (IDs 122 and
121), as well as existing level-6 Gyalshing polygon 127. The
district-level fallback is intentionally not a precise settlement
identity or an assertion of updated subdivision boundaries.

Both rows 17 and 18 now return
`Administrative area: Gyalshing district` at zero distance.
All 139 coordinate regressions, schema-v3 geographic validation
and gzip integrity passed. Final candidate: 134 places, 17
corrected (15 district fields and two fallback names), 117
unchanged, one foreign administrative record removed, 18
geometry rows. No remaining known foreign or generic CAMP
labels. Indian coordinates, geometries and state extent remain
unchanged. Final SK v4 archive SHA-256:
`5eead4670f8e1f252d1b4b677acdaf856c0db3f6acc59a8f5f2738b64a82b977`.
The earlier candidate SHA-256 was
`98bdba61b078ae212f3cd57a2a5292e2cfb3dcbf04861f020fa5c9ecccc2b500`;
do not publish that intermediate candidate.

The targeted correction is locally validated. Before release,
compare the live release manifest and SK v3 asset byte-for-byte
against the pinned baseline, verify the final archive SHA-256,
candidate manifest size/hash/version and unchanged other pack
entries. Publish only the final SK.db.gz and candidate manifest.json
to cell-data-v3, then download both again to verify. The GitHub
release asset replacements are not atomic; upload the new archive
before the new manifest, and retain baseline and final candidate
until post-release verification succeeds. Record published
compressed and uncompressed sizes and archive hash after verification.
No production publication, config update or Web mirror synchronization
is asserted at this stage. Broader coverage and subdivision geometry
review remain pending.


#### Sikkim v4 publication verified (2026-12-27)

Maintainer pre-publication checks passed: fresh release manifest
and SK v3 archive matched the pinned baseline byte-for-byte;
the final archive checksum, version, sizes and unchanged other
manifest entries were verified. The maintainer uploaded SK.db.gz
and manifest.json to the existing `cell-data-v3` tag, then
downloaded both again and compared each byte-for-byte with the
validated final candidate. Both comparisons passed.

Published SK v4:
- SHA-256: `5eead4670f8e1f252d1b4b677acdaf856c0db3f6acc59a8f5f2738b64a82b977`.
- Compressed bytes: 74,673; uncompressed bytes: 253,952.
- 134 place rows, 18 geometry rows, 17 corrected records,
  117 unchanged rows and one foreign administrative record removed.
- All 139 coordinate regressions, geographic validation and
  gzip checks passed; zero known foreign or generic CAMP labels.
- GitHub release metadata independently confirms SK.db.gz
  digest and compressed size, and the manifest asset digest
  `f9a48e0b042d0cc871b56b1212facfc8e724e5fe995ad36e8fbedeecf7369f7b`.

The original Sikkim naming and foreign-administrative findings
are addressed in the published pack. Rows 17 and 18 explicitly
use an administrative district fallback rather than verified
individual locality names. Broader coverage, boundary and
subdivision geometry review remain pending. No new config version
change, master merge or Web mirror synchronization has been
performed in this publication step. Verified local temporary
downloads may now be removed when no longer needed for QA.


### Andaman and Nicobar Islands broader quality review (2026-12-27)

The original AN audit reported 85 places and zero non-Latin-script
findings. This is the first small pack in the pending 13-pack
zero-script-finding review queue. The published AN archive metadata
on release `cell-data-v3` reports 561,392 compressed bytes and
SHA-256 `e6e7bdcf79b8037ff172f5a57ac12f5ce48d5260b927e5d0d516f7fd1cfd38a6`.
Download the current manifest and archive into a fresh work folder;
do not reuse the Sikkim baseline or assume the original count is
still current. No publication or version bump has been performed.

Official naming/hierarchy references reviewed:
- [Ministry of Home Affairs, PIB, 13 September 2024](https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=2054647&lang=2&reg=3)
  records the capital's new name Sri Vijaya Puram (formerly Port Blair).
- [PIB, 23 January 2023](https://www.pib.gov.in/PressReleasePage.aspx?PRID=1892959&lang=2&reg=3)
  records the 2018 renames: Ross Island to Netaji Subhas Chandra Bose
  Dweep, Neil Island to Shaheed Dweep, and Havelock Island to Swaraj
  Dweep. Match the actual mapped feature before replacing a legacy
  name; other places, institutions or subdistricts may still use a
  historical label legitimately.
- [North and Middle Andaman district](https://northmiddle.andaman.nic.in/about-district/)
  lists Diglipur, Mayabunder and Rangat.
- [South Andaman tehsil directory](https://southandaman.nic.in/tehsil/)
  lists Port Blair, Ferrargunj and Little Andaman. Capital renaming
  does not by itself prove that the tehsil's formal administrative
  name has changed.
- [Nicobar district tehsil statistics](https://nicobars.andaman.nic.in/tehsil-statistics/)
  lists Car Nicobar, Nancowry and Great Nicobar; the district's
  [subdivision/block page](https://nicobars.andaman.nic.in/subdivision-blocks/)
  also uses Campbell Bay for its block. Treat hierarchy variants
  as review candidates, not automatic corrections.

Run the new reusable read-only quality audit with Shapely available:

```sh
WORK=$(mktemp -d "$HOME/andaman-name-review.XXXXXX")
BASE="$WORK/published"
mkdir -p "$BASE"
gh release download cell-data-v3 --repo actionanand/localtell-data \
  --pattern manifest.json --pattern AN.db.gz --dir "$BASE"
python3 scripts/review_india_pack_quality.py \
  --pack AN --release-dir "$BASE" \
  --output "$WORK/andaman-quality-review.json" --include-all-records
```

It verifies the live manifest entry, archive SHA-256 and sizes,
pack/version/schema, SQLite integrity, and opens only a temporary
decompressed copy read-only. It inventories every populated name
field, flags generic/missing/malformed/legacy labels, potential
duplicate names and coincident settlement points, reviews every
geometry owner, ring validity and RTree index, and checks
representative containment using the existing client lookup ring
test. For AN it additionally flags district/subdistrict labels
outside the reviewed source lists. Include all records for this
small pack to allow manual review even where automated checks do
not flag anything.

Upload `andaman-quality-review.json` for review. Keep the working
directory until final disposition. Flags are not proof of error;
administrative representative coordinates can lie offshore in
multipart island packs, and historical variants can be legitimate.
This diagnostic does not compare an independent SOI coastline or
district reference; obtain those only for supported geographic
follow-up, and document their provenance. No corrections, completeness
claims or archive changes at this stage.

#### AN v3 quality report and current-name evidence (2026-12-27)

Maintainer's read-only report verified the pinned archive
SHA-256 `e6e7bdcf79b8037ff172f5a57ac12f5ce48d5260b927e5d0d516f7fd1cfd38a6`
and manifest SHA-256
`f9a48e0b042d0cc871b56b1212facfc8e724e5fe995ad36e8fbedeecf7369f7b`.
All 85 place records (72 non-administrative and 13 administrative)
were inventoried. There are 754 geometry rows, no reported
geometry defects or orphan RTree IDs, no same-normalized-name/type/
district duplicates, and no coincident settlement coordinates.
These are internal consistency checks, not independent coastline
or full settlement coverage validation.

There are 20 flagged records: 17 use the old tehsil name and
three village records lack a subdistrict. The capital rename and
tehsil rename have independent Indian government evidence:

| Proposed change | IDs | Evidence |
| --- | --- | --- |
| City name Port Blair → Sri Vijaya Puram | 17 | [MHA PIB, 13 Sep 2024](https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=2054647&lang=2&reg=3) |
| Tehsil metadata Port Blair Tehsil → Sri Vijaya Puram Tehsil | 1, 4, 13, 15, 17, 18, 19, 21, 22, 26, 62, 63, 69, 70, 71, 82, 85 | [Directorate of Economics and Statistics, Basic Statistics 2024–25, Demography p. 6](https://ecostat.andamannicobar.gov.in/basicstatPDF2024_25/1.Demography.pdf#page=6) |
| Level-6 administrative boundary name Port Blair Tehsil → Sri Vijaya Puram Tehsil | 82 | Same tehsil statistics, without changing geometry |
| Missing tehsil → Sri Vijaya Puram Tehsil | 28, 29, 50 | Village directory, official gazette and health institute directory below |
| Krishna nagar village → Krishna Nagar | 50 | Official gazette and health institute directory below |

The older [South Andaman village directory](https://southandaman.nic.in/villages/)
places these villages under the former Port Blair tehsil and uses
spelling variants Govinda Nagar and Vijaya Nagar. The [Andaman
and Nicobar Extraordinary Gazette, 22 Oct 2019, p. 2](https://andamannicobar.gov.in/admin-pannel/pressupload/1-17-circle%20rates.pdf#page=2)
explicitly lists Govind Nagar, Vijay Nagar and Krishna Nagar on
Swaraj Dweep; retain the gazette-supported spelling of rows 28
and 29. The [Directorate of Health Services institute directory](https://dhs.andamannicobar.gov.in/HealthInstitute)
uses the updated Sri Vijaya Puram tehsil and places Swaraj Dweep
and Krishna Nagar in that grouping. The current statistics resolve
the older tehsil directory's historical name. These proposed
changes affect 20 distinct records, not 23. For rows 28, 29 and
50 the report identifies containment by the existing state and
South Andaman district polygons but no stored level-6 polygon;
the verified tehsil metadata correction cannot fix that coverage
gap. Do not invent or extend geometries. Validate current OSM
identity before the candidate stage.

The all-record inventory includes no explicit Chinese-script or
apparent Chinese-exonym labels. Preserve documented Indian local,
historical and Indigenous names irrespective of spelling or
language, including U-rèk-ka (Malacca) and Kwate-tu-Kwage unless
identity-specific contradictory evidence emerges. No Havelock,
Neil or Ross Island name is present in this inventory; do not
introduce those records solely because their renames are known.
The official island renames do not justify replacing unrelated
English-origin names which remain in legitimate local use.

Additional targeted source checks (not automatic edits):
- 22/63 Taylerabad / Taylorabad and 23/49 Tusonabad / Tusnabad:
  similar spellings but distinct stored coordinates and place
  types; verify source identities and official variants before
  deciding whether to normalize or retain. Do not merge points
  just because names resemble one another.
- 45 Tee Top; 48 Jirkatang Camp No. 7; 54 Uttara Jetty; 55
  Gandhighat Jetty; 58 Shoal Bay 19; 67 Dak Tayal; 68 Trinkat;
  69 Marine colony; 70 Naval coastal battery: determine whether
  each is a named locality or a descriptive/non-settlement
  label. A conditional administrative fallback needs verified
  containing administrative areas; do not guess a nearby name.
- 2, 5, 6, 7, 15, 18, 19, 24, 25, 62 and 71: compare
  official spelling variants or locally established names on a
  feature-by-feature basis, not by changing all names of
  non-Indian linguistic origin. OSM is corroboration, not proof
  of official naming or unique identity.

Run the targeted read-only OSM review using the existing WORK
folder and the full quality report. The new optional
`--http-get` avoids using the same POST method that returned 406
for the Sikkim request; success is not guaranteed. Keep the
default POST behavior unchanged for other runs. A result at a
nearby point or bounding-box centre does not by itself establish
same identity. Do not stage or publish AN v4 until the results
and any unresolved labels have been reviewed.

```sh
git pull --ff-only
python3 - "$WORK/andaman-quality-review.json" "$WORK/andaman-osm-input.jsonl" <<'PY'
import json
import sys
from pathlib import Path

report = json.loads(Path(sys.argv[1]).read_text())
assert report["packId"] == "AN" and report["sourceVersion"] == 3
assert report["sourceSha256"] == "e6e7bdcf79b8037ff172f5a57ac12f5ce48d5260b927e5d0d516f7fd1cfd38a6"
ids = {2, 5, 6, 7, 15, 17, 18, 19, 22, 23, 24, 25, 28, 29,
       45, 48, 49, 50, 54, 55, 58, 62, 63, 67, 68, 69, 70, 71}
rows = [x["record"] for x in report["allRecords"] if x["record"]["id"] in ids]
assert {x["id"] for x in rows} == ids and len(rows) == len(ids)
with Path(sys.argv[2]).open("w", encoding="utf-8") as out:
    for row in rows:
        out.write(json.dumps({"packId": "AN", **row}, ensure_ascii=False) + "\n")
print(f"Prepared {len(rows)} read-only name checks")
PY
python3 scripts/review_india_osm_names.py \
  --audit "$WORK/andaman-osm-input.jsonl" \
  --output "$WORK/andaman-osm-name-check.json" \
  --http-get
```

Keep the original v3 release files untouched. The 20 confirmed
record-level proposals are not yet applied; the OSM source
review and candidate validation remain pending. No new release
asset, manifest, version, client configuration or geometry has
been changed.

#### AN source identity verification and final candidate (2026-12-27)

The maintainer successfully ran the GET-based OSM review. All 28
targeted labels were matched on the same source objects: 26 nodes
at exactly zero distance and two ways with bounding-box centres
within 7 metres of their stored representative points. Way
centres alone are not proof of geometry equivalence. The audit
was read-only, with OSM base timestamp 2026-12-27T14:23:14Z
for all three batches. Keep both original JSON evidence files:
- Quality report SHA-256:
  `83a1b938afb586dffdc614ac409d8df247c23a88224caa25d4d3589582b3ab23`.
- OSM review SHA-256:
  `d91b366fb2aff74c038675020171be1437057a2c974456490169ae8aec4012db`.
- Source endpoint: https://overpass-api.de/api/interpreter
  (GET, 500 m review radius).

The report confirms city node 293673885 maintains an old primary
OSM name but has `official_name=Sri Vijaya Puram`, consistent
with the MHA announcement above. The three Swaraj Dweep villages
match nodes 380183744, 380192673 and 5241632627. Historical OSM
`is_in` aliases and multilingual name tags are source QA
evidence only; they are not imported into the candidate.

Additional disposition and independent source evidence:

| Record(s) | Decision | Evidence/limitation |
| --- | --- | --- |
| 45 Tee Top | Retain | [ICAR July 2026 village reference](https://icar.gov.in/index.php/hi/node/25657) explicitly identifies Tee Top in Car Nicobar. |
| 48 Jirkatang Camp No. 7 | Retain | [Census 2011 South Andaman PCA](https://censusindia.gov.in/nada/index.php/catalog/6831), village code 645498; this is a specific named place, not a generic CAMP label. |
| 58 Shoal Bay 19 | Retain | [Census 2011 District Census Handbook, Part A p. 336](https://censusindia.gov.in/nada/index.php/catalog/1434/download/4511/DH_2011_3500_PART_A_DCHB_ANDAMAN_NICOBAR_ISLANDS.pdf#page=336) lists Shoal Bay 19 (FC), village code 645496. |
| 54 Uttara Jetty, 55 Gandhighat Jetty | Retain names | [NHIDCL bridge description](https://www.nhidcl.com/index.php/en/blog/andaman-nicobar-islands) identifies Uttara and Gandhi Ghat Jetty as distinct locations. [Government harbour works tender](https://eprocure.gov.in/eprocure/app?component=view&page=WebTenderStatusLists&service=direct&sp=SPc5MWF9jn5m%2FUzvRhqWx%2BQ%3D%3D) uses Gandhighat. The classification as a settlement/town is not independently verified; separate feature-type review is pending. |
| 67 Dak Tayal, 68 Trinkat | Retain names, not a claim of verified hamlet status | OSM exact nodes support both names. [Imperial Gazetteer of India, Andaman and Nicobar Islands, p. 27](https://library.bjp.org/jspui/bitstream/123456789/1926/1/The-Imperial%20Gazetteer%20of%20India%20Andman%20and%20Nicobar%20island.pdf#page=38) documents Dak Tayal as a river name; [Botanical Survey of India, Flora of Great Nicobar, p. 5](https://bsi.gov.in/uploads/documents/Public_Information/publication/books/district_flora_latest/Flora%20of%20Great%20Nicobar%20Island.pdf#page=11) documents Trinkat Champlong. Feature-type and settlement identity validation remain pending. |
| 69 Marine colony | Retain existing named neighbourhood | Exact OSM node; [Directorate of Shipping Services tender](https://dss.andamannicobar.gov.in/ShipAndamanWebSite/docs/tenders/2025_DSS_18483_1.pdf#page=1) independently attests the residential name Marine Colony in Sri Vijaya Puram, but its Dollygunj reference is not conclusive evidence for the exact mapped point near Aberdeen Bazaar. |
| 71 Pereira Enclave | Retain named neighbourhood | Matching OSM way, no alternate name supported; no arbitrary replacement of a locally used proper name. |
| 70 facility description | Replace with `Administrative area: South Andaman district` | Matching OSM way carries only the generic facility name and place=locality, with no proper alternate locality label. Stored state/district/tehsil polygon containment supports the district-level fallback. It is an explicit area display label, not a new settlement name. Keep ID, representative coordinate, place type and stored geometry unchanged; facility/type and polygon coverage review remain separate. |
| 22/63 Taylerabad/Taylorabad, 23/49 Tusonabad/Tusnabad | Retain distinct records | Exact different OSM nodes with different coordinates and place types. The [district revenue directory](https://southandaman.nic.in/villages/) supports Taylorabad and Tusnabad, but does not identify the exact alternate locality nodes. Do not merge or relocate records without identity-specific evidence. |
| 2, 5, 6, 7, 15, 18, 19, 24, 25, 62 | Retain | All match exact current OSM nodes. Government spelling variants are not a demonstrated one-to-one feature identity correction. No speculative transliteration or renaming. |

The approved scope is 20 distinct records: 17 legacy tehsil field
updates, three missing tehsil assignments, four name-field updates
(capital 17, Krishna Nagar 50, generic facility fallback 70 and
the level-6 tehsil name 82). No row is removed and all 754
geometry/RTree rows are preserved. No known Chinese or obsolete
city/tehsil display label is introduced. The original provider
source labels can remain in provenance documentation.

Stage a separate AN v4 candidate from the same pinned v3 files:

```sh
git pull --ff-only
python3 scripts/stage_andaman_final_names.py \
  --release-dir "$BASE" \
  --quality-report "$WORK/andaman-quality-review.json" \
  --osm-report "$WORK/andaman-osm-name-check.json" \
  --output-dir "$WORK/an-final-v4"
```

The script pins both reports and the archive/manifest, checks
all 85 complete source row identities and all 28 source matches,
recomputes relevant containment against the stored polygons,
applies only reviewed field updates, compares all logical tables
(including RTree shadows) and schema, runs the existing geographic
validator, and compares 85 original representative coordinate
lookups plus four outside-pack controls. Only the intended
labels can differ in lookup output; resolution methods and
distances must stay unchanged. The five corrected locality
representatives must resolve to their intended displayed names
and updated tehsil. Version and manifest archive fields change
only in the candidate; gzip round-trip must pass.

Expected candidate: 85 places, 20 changed and 65 unchanged,
zero removed rows, 754 geometry rows, 89 coordinate regressions,
zero known suspect display labels and zero missing settlement
tehsil fields. Three existing Swaraj Dweep level-6 geometry
coverage gaps (28, 29, 50) remain. This review does not establish
full settlement coverage or independently validate coastline,
boundary extents and all feature classifications. The staging
script passed Python syntax, actual uploaded report checks,
all 85 expected lookup transformations and synthetic positive/
negative logical table comparisons. Actual archive execution
is still pending in the maintainer's WSL environment. Do not
publish before candidate review, release manifest concurrency
checks and final QA.


#### Andaman and Nicobar Islands v4 publication verified (2026-12-27)

The maintainer ran the staged candidate against the pinned AN v3
archive, with both original evidence reports verified. All 85
source rows and 28 OSM object matches were checked. Exactly 20
distinct place rows changed; 65 remained unchanged and none
were removed. All 754 geometry/RTree rows, representative
coordinates, schema and unrelated logical table contents were
preserved. The schema-v3 geographic validator, all 89 coordinate
regressions (85 stored representatives and four outside controls)
and gzip round-trip passed. The final candidate reports zero
known suspect labels and zero missing settlement tehsil fields.

The maintainer's pre-publication checks passed: fresh AN v3
archive and manifest matched the pinned baseline byte-for-byte,
candidate checksums and sizes were checked, and other manifest
entries were unchanged. Only AN.db.gz and manifest.json were
uploaded to the existing `cell-data-v3` release, in that order.
Both assets were then downloaded again and matched the validated
candidate byte-for-byte.

Published AN v4:
- Release: https://github.com/actionanand/localtell-data/releases/tag/cell-data-v3
- Archive: https://github.com/actionanand/localtell-data/releases/download/cell-data-v3/AN.db.gz
- Archive SHA-256:
  `ad99d077c4b6bf7653ea5b5fdb830e58f73899dbc2e0857d03031b88b6302d66`.
- Compressed bytes: 561,442; uncompressed bytes: 1,646,592.
- Manifest SHA-256:
  `b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346`.
- GitHub release API independently confirms the archive digest,
  compressed size and manifest digest. Asset update timestamps
  were 2026-12-27T15:28:24Z (archive) and 15:28:26Z (manifest).
- Capital, tehsil and Krishna Nagar display corrections are
  published, including the explicit district-level fallback
  for record 70. No arbitrary replacement locality names.

The targeted AN name/hierarchy review is complete. Three
Swaraj Dweep points (28, 29, 50) have verified tehsil metadata
but still lack matching stored level-6 polygons. The earlier
feature-type and alternate-spelling uncertainties remain
documented; no independent coastline or complete geographic
coverage verification has been asserted. No application version
change, master merge or web mirror synchronization has been
performed in this step. Retain the original baseline and evidence
until no longer needed for reproduction or rollback.


### Chandigarh broader quality review (2026-12-27)

Chandigarh (CH) is next in the 13-pack original zero-script-finding
queue. Its original audit counted 74 places. This is not a naming
or coverage guarantee. The current release API reports CH.db.gz
compressed size 5,330 bytes and SHA-256
`26414777abb11374454a049a20eb9864373968d0efaadbf015ee02335a002d42`.
The observed manifest asset SHA-256 after AN v4 publication is
`b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346`.
Download a new manifest and CH archive; verify the actual pack
version and entry, and do not reuse the AN baseline.

Initial official reference register (accessed 2026-12-27):
- [Chandigarh Administration](https://chandigarh.gov.in/) and
  [Statistical Abstract 2025, administrative structure](https://chandigarh.gov.in/cadmin/uploads/statabstract2025opt.pdf#page=4):
  the Union Territory comprises one district. Distinguish the UT,
  district, city, municipal wards and administrative subdivisions
  rather than treating repeated names across hierarchy levels as
  duplicates.
- [Chandigarh Administration, Sub Divisional Magistrate (Central)](https://chandigarh.gov.in/sites/default/files/updation2025/dc25-2656RR-3110.pdf#page=7):
  identifies East, South and Central administrative subdivisions.
  This does not establish that these are the pack's level-6
  geometries or revenue tehsils; verify that hierarchy separately.
- [Census 2011 Chandigarh District Census Handbook, Part A](https://censusindia.gov.in/nada/index.php/catalog/324)
  and [Part B](https://censusindia.gov.in/nada/index.php/catalog/325):
  village/town directory and population reference; useful for
  confirming historical locality names, not a present-day boundary
  or municipal status guarantee.
- [Chandigarh Administration Statistical Abstract 2018](https://chandigarh.gov.in/sites/default/files/stat18/Abstract2018/stat18-T1.pdf#page=12):
  reports thirteen villages' inclusion within municipal limits
  by the 30 November 2018 notification. Do not erase the former
  village names or equate a municipal ward with a locality solely
  because the administrative status changed.

Review every record in the small pack, including sector numbers,
village spelling variants, residential colony names, placeholders,
foreign or adjacent-state contamination, duplicate candidates and
missing hierarchy. Numbered sectors are legitimate geographic
names, not generic placeholders. Retain proper names used in India
unless identity-specific authoritative evidence supports a change.
Validate stored geometry ownership and spatial indexes; do not
infer independent UT boundary accuracy from internal validity.

Run the existing read-only diagnostic:

```sh
WORK=$(mktemp -d "$HOME/chandigarh-name-review.XXXXXX")
BASE="$WORK/published"
mkdir -p "$BASE"

gh release download cell-data-v3 \
  --repo actionanand/localtell-data \
  --pattern manifest.json --pattern CH.db.gz --dir "$BASE" && \
python3 scripts/review_india_pack_quality.py \
  --pack CH --release-dir "$BASE" \
  --output "$WORK/chandigarh-quality-review.json" \
  --include-all-records
```

Retain the report and baseline for targeted government/OSM
identity checks, if needed. No CH corrections, candidate, release
asset replacement or version bump have been performed. If no
defects are confirmed, document a no-change outcome instead of
publishing an unnecessary version.


#### Chandigarh completed: no-change disposition (2026-12-27)

The uploaded read-only quality report has SHA-256
`9f3441dd6cc04b61f182b0101d1893b7722abfcd742f17440bb3613cab084416`.
It confirms published CH v3, the exact archive and manifest digests
above, 74 place rows and three geometry rows. No flagged records,
geometry findings, orphan RTree IDs, same-normalized-name/type/
district duplicates or coincident settlement coordinates were
reported. All 74 representative coordinates are inside stored
administrative polygons 72 (level 4), 73 (level 5) and 74 (level 6).
Only those three administrative rows own geometry (IDs 1, 2, 3).

Manual review of the full inventory:
- 71 non-administrative rows: one city, 14 villages, 55 suburbs
  (54 numbered sectors plus Burail), one neighbourhood (Maloya).
  All four name fields were inspected; no apparent foreign/Chinese
  label, generic placeholder, corrupted address fragment or
  unpopulated settlement hierarchy was found.
- The [Chandigarh Master Plan 2031 village chapter, pp. 3 and 9
  of PDF](https://chandigarh.gov.in/sites/default/files/documents/villages.pdf)
  supports Kajheri, Palsora, Badheri, Buterla, Burail, and the
  recorded peripheral village names. It uses both Daria/Dariya
  and Attawa variants. The [Chandigarh Housing Board October 2025
  notice](https://chandigarh.gov.in/sites/default/files/updation2025/chb25-awarnescamp-0810.pdf)
  explicitly uses Atawa in Sector 42, so retain existing row 6;
  no automatic spelling change to Attawa. The
  [2021 municipal election report, ward table](https://chandigarh.gov.in/files/GEMCC-2021/Election-Report-2021.pdf#page=21)
  corroborates Badheri, Buterla, Kajheri, Maloya and other
  locality names.
- [Master Plan 2031 land-use table](https://chandigarh.gov.in/sites/default/files/documents/land-use.pdf#page=21)
  specifically lists Sector 26E and the area west of Sector 38.
  [Municipal election report ward table](https://chandigarh.gov.in/files/GEMCC-2021/Election-Report-2021.pdf#page=21)
  includes Sector 38 West, 55, 56 and 63: retain the existing
  numbered labels. Do not conflate sectors 26 and 26E, or
  sectors 38 and 38 West.
- [Census 2011 district highlights](https://censusindia.gov.in/nada/index.php/catalog/325/download/950/DH_2011_0401_PART_B_DCHB_CHANDIGARH.pdf#page=21)
  establishes a single district and tehsil. The
  [Integrated Government Online Directory, sourced from LGD](https://igod.gov.in/district/Zjg3tXQBW7DqAzx4Vr2t/sub_districts)
  lists one subdistrict, Chandigarh. The three SDM subdivisions
  are a different administrative layer. Retain Chandigarh in
  the district and sub_district fields and the three distinct
  level-4/5/6 administrative records; same labels and near-identical
  representative points are intentional across these levels.

Disposition: zero confirmed label or hierarchy changes. Retain
all 74 rows, three geometry/RTree rows and published v3 unchanged.
No staging script, new version, candidate, release upload or
changed-pack coordinate regression was necessary. The local
report verified archive size/hash, decompression, SQLite integrity
and internal spatial containment. It is not independent UT
boundary verification or exact source-object matching for every
point. Several settlements referenced in the master plan,
including Manimajra and Mauli Jagran, are absent from the
current name inventory; settlement coverage and classification
of formerly rural villages after municipal inclusion need a
separate coverage review. Preserve the report for provenance.
The targeted broader naming review is complete, not a full
geographic coverage certification. No master merge, application
config change or web mirror synchronization has been performed.
Proceed to DH in the original queue.


### Dadra and Nagar Haveli and Daman and Diu broader quality review (2026-12-27)

DH is next in the original 13-pack zero-script-finding queue.
The original count was 46 place rows. Release API metadata
reports DH.db.gz compressed size 18,055 bytes and SHA-256
`19896ec88bca6f530c8dcfb5781c439fc11a86e4f2a2ccc149a97c0c4d13641c`.
Download a fresh manifest and archive, independently verify
the actual pack version and contents; no assumption of
settlement or boundary completeness.

Initial official references:
- [India Code: Dadra and Nagar Haveli and Daman and Diu
  (Merger of Union territories) Act, 2019](https://www.indiacode.nic.in/indiacode/handle/123456789/13079?view_type=browse),
  effective 26 January 2020. The combined official UT name
  is Dadra and Nagar Haveli and Daman and Diu.
- [UT Administration FAQ](https://ddd.gov.in/faqs/):
  three districts (Dadra and Nagar Haveli, Daman, Diu);
  Daman is the capital.
- [UT Administration at a glance](https://ddd.gov.in/ut-at-a-glance/):
  references the three districts and their distinct municipal
  areas (Silvassa, Daman, Diu). Official local usage includes
  legitimate historical names and multiple local languages.
  Portuguese origin alone is not proof of a foreign place.
- [UT Administration district page](https://ddd.gov.in/dadra-nagar-haveli/):
  further administrative contacts; distinguish revenue units,
  SDM jurisdictions and municipal areas before changing
  any existing subdistrict field.

Inspect all three geographical components and their stored
administrative geometry, including potentially outdated
pre-merger UT labels and neighbouring Gujarat/Maharashtra
contamination. Do not assume similarly named districts and
subdistricts are duplicate rows, or infer external boundary
accuracy from internal geometry validity. Confirm source
identities and current official names before any correction.

```sh
WORK=$(mktemp -d "$HOME/dh-name-review.XXXXXX")
BASE="$WORK/published"
mkdir -p "$BASE"
gh release download cell-data-v3 --repo actionanand/localtell-data \
  --pattern manifest.json --pattern DH.db.gz --dir "$BASE" && \
python3 scripts/review_india_pack_quality.py \
  --pack DH --release-dir "$BASE" \
  --output "$WORK/dh-quality-review.json" --include-all-records
```

No correction, version bump or publication is authorized by
the read-only review. Record a no-change result if appropriate.


## Nationwide screening before targeted review (2026-12-27)

The maintainer requested a different workflow: screen **all 36
currently published Indian packs first**, and investigate only
actual candidates. This supersedes the earlier sequential
per-state detailed review queue as the immediate next step.
Do not require 36 separate manual investigations. The documented
AN v4 publication and CH v3 no-change disposition remain intact;
DH-only investigation is deferred until nationwide results.
Previously changed packs are included because a previous
script-based audit does not prove there are no other issues.

The release API observed all 36 two-letter India pack archives
(39,631,212 compressed bytes combined) under `cell-data-v3`,
with manifest SHA-256
`b1474f7cf0654bba1a4a5f967f7ae6cec4e6c89c32185803d374cf8343142346`.
Download the current manifest and every archive together into
a fresh folder. These observed digests are historical evidence,
not restrictions on later valid release snapshots. The scanner
pins the actual downloaded manifest and every corresponding
archive/size/version rather than trusting repository config
pack versions.

### Screening scope and triage

`scripts/screen_india_packs.py` is read-only and refuses a
partial manifest/catalog. It verifies all archive checksums and
compressed/uncompressed sizes, pack metadata, SQLite integrity,
geometry ownership, ring coordinates, spatial index extent,
foreign-key consistency, and every place's four name fields,
state code, type and hierarchy. It tests stored state, district
and subdistrict containment using RTree candidates and prepared
Shapely polygons when available, with client ray-casting on
polygon edges and invalid rings. If Shapely is absent the code
uses slower client ray-casting and explicitly reports that
polygon topology was not checked; use Shapely for full screening.

The outputs distinguish the following:
- `nameReview`: potential Chinese/foreign display labels, known
  previously problematic names, exact legacy-name candidates,
  placeholders, bare feature descriptions, corrupt text,
  postal-code/address-like tokens, whitespace and long labels.
- `hierarchyReview`: unexpected state names/codes, inconsistent
  district/subdistrict fields, points outside the stored state
  polygon, overlap and hierarchy/name disagreement.
- `structureReview`: abnormal place types/coordinates,
  missing admin geometry; geometry/RTree findings and foreign
  key violations are separately enumerated.
- `coverageReview`: missing lower hierarchy or missing stored
  polygons, and offshore/outside admin representative points.
  These are diagnostic coverage gaps, not automatic rename
  requests. An approved explicit district fallback is retained
  unless it conflicts with the stored district.
- Native-only and mixed-script counts are separate from name
  defects; a valid Indian native-language or bilingual label
  must not be flagged merely because it uses a non-Latin
  script. CJK/foreign-script candidates receive review, not
  automatic deletion. Same-name groups are also separate;
  distinct Indian villages may share names and must not be
  merged. Coincident settlement coordinates are highlighted
  for targeted inspection.

The summary contains every pack's administrative and hierarchy
label inventory so whole foreign/outdated districts can be
recognized even if all their settlements inherit the same
wrong label. It exposes candidate counts and examples grouped
by reason; full rows are stored in separate JSONL reports.
A zero-actionable-flag result is a screening disposition, not
a certificate of correct naming or complete settlement/territorial
coverage. Official district/tehsil lists, independent Survey of
India boundary references and exact source features should be
consulted only as warranted by actual findings. Topology
diagnostics are not legal boundary determinations.

Initial review reference register:
- [National Portal of India state/UT directory](https://www.india.gov.in/directory/contact-directory/state-uts)
  lists the 36 states and union territories, and
  [state/UT holiday index](https://www.india.gov.in/calendar/odisha)
  supports current state labels including Odisha, Uttarakhand
  and Puducherry.
- AN legacy names and BR/WB/SK known foreign-label candidates
  derive from the prior documented investigations above; the
  foreign-label checks are search triggers, never proof that a
  settlement falls outside India.
- [Maharashtra government statistical reference](https://mahades.maharashtra.gov.in/ESM1920/chapter/English/esm2122_e.pdf#page=12),
  [Osmanabad to Dharashiv notification](https://dharashiv.maharashtra.gov.in/notice/notification-of-change-in-name-of-osmanabad-to-dharashiv-date-26-02-2023/),
  and [Ahmednagar to Ahilyanagar notification](https://rdd.maharashtra.gov.in/en/document/notification-regarding-changing-the-name-of-ahmednagar-to-ahilyanagar/)
  support scoped legacy-name search candidates in MH.
- [Narmadapuram district notification](https://narmadapuram.nic.in/en/notice/regarding-changing-the-name-of-hoshangabad-city-and-district-to-narmadapuram/)
  supports Hoshangabad as an MP legacy-name candidate.
- [Prayagraj district administration](https://prayagraj.nic.in/administrative-setup/)
  and [Ayodhya district](https://ayodhya.nic.in/about-district/)
  support UP administrative-name checks. Historical division,
  city and locality names can have different valid statuses;
  never globally replace Allahabad or Faizabad without
  confirming the specific feature and hierarchy.
- The earlier DH merger Act and UT directory references are
  retained for review only if the nationwide inventory flags
  an issue.

All reference URLs are source leads for manual corroboration,
not a comprehensive nationwide gazetteer or automatic
replacement list.

### Maintainer execution

```sh
WORK=$(mktemp -d "$HOME/india-pack-screening.XXXXXX")
BASE="$WORK/published"
mkdir -p "$BASE"

gh release download cell-data-v3 \
  --repo actionanand/localtell-data \
  --pattern manifest.json --pattern '*.db.gz' --dir "$BASE" && \
python3 scripts/screen_india_packs.py \
  --release-dir "$BASE" --output-dir "$WORK/screening"
```

The single summary is `$WORK/screening/india-screening-summary.json`.
Keep the entire output and baseline locally. Per-pack directories
contain `summary.json`, `review-candidates.jsonl`,
`coverage-candidates.jsonl`, `native-only-candidates.jsonl`,
`geometry-findings.jsonl` and `duplicate-candidates.jsonl`.
The scanner records failed packs and continues across the other
archives; if any pack fails, the summary has `complete=false`
and CLI exit status 1. Do not treat incomplete scan as clean.

Upload only the summary in the first round. Select priority
records or groups after reading the nationwide inventory and
request only their existing detailed JSONL reports and, where
needed, official source/OSM/boundary checks. No automatic
edits, new versions, release uploads, configuration changes or
master merge. A pack with no confirmed defect stays at its
current version. Test coverage: two unittest cases exercise
the name classification, synthetic full 36-pack workflow, and
incomplete archive failure (plus local CH inventory checked
against the new label rules). These tests use the pure-Python
containment path in the assistant environment; the actual release
scan and Shapely accelerated branch must run in the maintainer's
environment. This is screening preparation, not a completed
all-India audit result.
