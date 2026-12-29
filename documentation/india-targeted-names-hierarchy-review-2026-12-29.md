# Targeted place-name and hierarchy review — 29 December 2026

The final nationwide screening manifest is
`c3cfc98f038ff4a02ac316f72e2403c7f0bfb426a19afbe0bf93e66381d73a7a`.
The supplied targeted export SHA-256 is
`8440d7ee13fe827d19d0934193ffb0f8296c697ba99a21f64927d891bcacbb1b`.
It contains 735 priority rows, five outside-state administrative representative
exceptions, and eight coincident settlement groups. Their union contains 755
distinct identities (including the coincident records). No invalid polygon
findings remain in the source nationwide rescan.

## Name formatting — confirmed, staged separately

52 rows in 11 packs have doubled spaces, trailing whitespace, non-breaking
space or a newline. Only the whitespace is changed; no actual letters,
numbers, punctuation, place types, hierarchy, coordinates or geometry may
change. The exact source rows are bound to the export above and rechecked
against the archive. Examples: `Pedda  Ruppapeta` -> `Pedda Ruppapeta`,
`Umiya nagar\nSociety` -> `Umiya nagar Society`. All logical tables,
including RTree shadows, are compared; targeted lookup identity and display
are checked. The cumulative staging bundle includes the previous 19 geometry
pack changes plus OD and UP (21 packs). Existing unpublished pack versions
are retained; newly changed packs increment once relative to the published
predecessor. No places are deleted in this formatting step.

Four AP names also have six-character suffixes that look like opaque
identifiers (IDs 6942, 35793, 35883, 35984); whitespace may be fixed, but
the suffixes must not be removed until source identity is corroborated.

## Semantic naming and hierarchy, evidence only

* 26 foreign-label regex matches start with China, a legitimate spelling
  in Indian place records in numerous cases. Preserve, unless contradicted
  by exact local evidence. China Ravipadu and China Dornala are listed by
  the Indian government (see the preceding rescan document).
* 49 generic-looking labels include real named localities. Camp Belagavi
  is used on the Ministry of Defence Cantonment Board website:
  https://belgaum.cantt.gov.in/contact-us/ .
  The Central Tibetan Relief Committee identifies Doeguling in Mundgod as
  a settlement within Karnataka with ten camp/village units:
  https://centraltibetanreliefcommittee.net/index.php/7975-2/ .
  Do not delete numbered camps based merely on their names. Conversely,
  ten Telangana labels consisting solely of three hyphens are placeholders;
  identify their real name or verified administrative fallback, not a
  fabricated settlement.
* Nine address/PIN-code rows need exact locality extraction corroboration;
  one overlaps the long-label flag. Prior AP bilingual cleanup must be
  preserved unless a further exact identity supports modification.
* Ahmednagar (MH 14260, Katol, Nagpur) has a legitimate village identity,
  corroborated by the Government of India's land-record directory:
  https://dilrmp.gov.in/dilrmpold/PhyscialComponent/CLR/village-level/4061 .
  It is not the renamed city/district Ahilyanagar. Avoid global replacement.
* UP: 63 dated subdistrict labels, including the two boundary owners.
  Official district tehsil listings use Sadar in both Ayodhya and
  Prayagraj (https://ayodhya.nic.in/tehsil/ and
  https://prayagraj.nic.in/tehsil/). However, the December 2025 statutory
  towns government list still uses Faizabad as tehsil label
  (https://localbodies.up.nic.in/DLBGO/1311%20%2004-12-2025.pdf).
  Verify matching LGD subdistrict IDs and boundaries before any update.
  The historical Faizabad locality/city should not be blindly renamed.
* WB 4138 Dahagram is in Birbhum/Dubrajpur, quite distinct from the earlier
  reviewed Bangladesh enclave in Cooch Behar. Confirm the exact local
  object/roster rather than treating its name as deletion authority.
* 133 dual-role settlement records with admin_level and 148 level-7/8
  administrative boundary rows are format/metadata review triggers, not
  invalid topology. The generator explicitly accepts administrative
  levels 4–8 and preserves settlement admin_level tags. The client
  selects settlement polygons by place_type and uses level 4 for state
  admission, not the settlement admin_level. See
  https://wiki.openstreetmap.org/wiki/India/Administrative_Boundaries .
  Do not erase valid metadata to make an audit count zero.
* 256 spatial hierarchy candidates are the union of district/subdistrict
  overlaps and disagreements. Three also have level flags. All 19 AR
  disagreements are previously reviewed Tawang cases; retain their
  earlier evidence-backed assignments unless new evidence contradicts them.
  A geometric disagreement may reflect dated boundaries or actual nested
  areas; only a mutually corroborated membership correction is eligible.
* Five administrative representatives outside their home gate need an
  owner/reference check; a representative point can be outside a multipart
  or concave shape. Eight coincident groups need exact identity/geometry
  evidence, not coordinate-based deduplication.

`review_india_targeted_names_hierarchy.py` checks each of the 755 exact
records against the same pinned candidate archive. It retrieves independent
subdistrict point containment and state-wide LGD exact/explicit variant
name matches (including alternate district memberships and untruncated
match counts), using the pinned reference snapshots previously downloaded
for Tawang. 128 selected source queries also collect OSM name/nearby
evidence. It neither edits nor authorizes any removal. Reference geometry
validity, ambiguous/absent matches and network errors are explicit.
Official district/land records, LGD/Census, OSM and boundary evidence should
be reconciled before semantic correction; an OSM bounding-box centre is
not a source representative point.

Tests cover exact formatting, scope and a synthetic SQLite/RTree stage with
unchanged geometry and lookup identity. Full real-pack and external source
verification must run in the user's WSL environment. No publication in
this step.
