# Nepal and Maldives localized names (review-only)

The release is for LocalTell's versioned SOI catalog, intended for 1.0.43
and later compatible clients. Do not update catalog/countries.json, India
legacy/territorial/SOI names, or Sri Lanka names. No app code is changed.

| Country | Base release | Language | Packs | Place rows | Localized fields |
| --- | --- | --- | ---: | ---: | ---: |
| Nepal | country-np-v2 | Tamil | 7 | 19,087 | 57,261 |
| Nepal | country-np-v2 | Sanskrit | 7 | 19,087 | 57,261 |
| Maldives | country-mv-v1 | Tamil | 21 | 726 | 1,469 |

Nepal release v2 includes NP-P6 at geographic V1; the exact individual
manifest versions and SHA-256 hashes, not the enclosing tag number, bind
each sidecar. All Maldives bases are unchanged. Each nonempty canonical
name, district, sub-district and state field has exactly one localized
row. Empty fields remain empty. No place, geometry, RTree, country
ownership, or source label is edited.

## Linguistic scope

Existing canonical Roman labels are the pronunciation source. Nepal's
terminal Devanagari alternative labels remain in the base; the Roman
reading is rendered once, preserving digits and earlier Roman qualifiers.
Two alternate-script duplicates (Hidden Valley and Hillary Step) use their
Roman reading. Distinct place IDs are never merged, even when script
limitations cause identical display labels.

Conventional editorial readings are included for major names, such as
Kathmandu, Lumbini, Janakpur, Malé, and Fuvahmulah. These are not claims of
official translated names. The Sanskrit renderer uses explicit final
halants for consonant-ending Roman readings and avoids automatic
grammatical endings. Historical Kapilavastu is documented in Sanskrit,
but the spelling is only a provisional reading for the modern district;
do not conflate the ancient city and modern administrative feature.

References used for phonetic rules:
- [UNGEGN Nepali romanization report](https://arhiiv.eki.ee/wgrs/v3_0/rom1_ne.pdf).
  Canonical Latin labels may not consistently follow any one transliteration system.
- [BGN/PCGN Maldivian romanization (1988, 2009 update, checked 2022)](https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/1057654/ROMANIZATION_MALDIVIAN_Jan22_92_.pdf).
  Distinguish dental dh/th, retroflex d/t/lh, palatal gn and doubled vowels.
- [PCGN Maldives toponymic factsheet](https://assets.publishing.service.gov.uk/media/654cffda5d60950011bec8b5/Maldives_Toponymic_Factfile.pdf).
- [Kapilavastu Sanskrit dictionary entry](https://www.wisdomlib.org/definition/kapilavastu).

Every output is explicitly marked generated_transliteration. We verified
all fields mechanically for target script, Unicode, numeric identifiers,
schema, ID coverage, integrity, archive length and base binding. Review
TSVs enumerate every distinct canonical/display pair with occurrence counts.
This is not a claim that every village/island has been verified by a native
speaker, nor that every phonetic approximation is exact. Native-speaking
review and corrections remain desirable; do not claim official names.

## Compatibility

The Android CountrySourceCatalog uses a country-scoped localized manifest
pointer. LocalizedNamesCatalog accepts localized-names-<country>-vN with
the schema-1 sidecar and matches country, ID, geographic version and hash.
The proposed SOI country catalog changes exactly two pointers. The old
catalog is untouched. NP has ta/sa, MV ta only. English is the existing
mandatory geographic database. Android emulator / on-device UI and
installation testing have not run in this review environment.

## Validation and publication

The [review inventory](reviews/nepal-maldives-v1/review.json) and
[archive checksum inventory](reviews/nepal-maldives-v1/SHA256SUMS)
pin the produced bytes. No release or live pointer is created by this
branch. The downloadable review bundle contains the candidate files.

From a clean checkout of this branch:

    python -m unittest discover -s tests -p test_nepal_maldives_languages.py -v
    python scripts/stage_nepal_maldives_languages.py --base-dir INPUT --prior-catalog INPUT/countries-soi-v1.json --verify-dir CANDIDATE

The input directory uses NP/manifest-NP.json and MV/manifest-MV.json plus
the exact compressed bases. The prior catalog is hash-pinned. Re-run
scripts/countries/run_india_priority_guard.sh on both countries before
publication. Nepal's prior passing guard report matches all seven exact
published archive hashes; Maldives' 726 points and 686 rings were checked
for disjoint bounding boxes against every component of the pinned India
exclusion. This bounding-box test is not an independent full polygon
validity check. Run the full guard in WSL as well.

Merge the review branch without live catalog changes, then publish
localized-names-np-v1 and localized-names-mv-v1 as distinct releases,
verifying draft and published archive checksums. Only then add NP.json,
MV.json and the two pointers in countries-soi-v1.json, together in one
commit. Preserve all other files and old catalogs.
