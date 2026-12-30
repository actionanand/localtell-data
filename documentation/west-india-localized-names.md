# West India and Andaman localized names (review-only)

This records the original release. The [current India Sanskrit naming policy and live audit workflow](india-sanskrit-naming-policy.md) governs later Sanskrit candidates. Reproduce the original release from its original revision.

This stage adds Tamil and Sanskrit-script names for five geographic packs. All
canonical place records, coordinates, geometries, versions and original
English labels remain untouched. The 14 existing South Indian language offers
are preserved exactly. This includes Andaman and Nicobar Islands, the last
unlocalized pack in the existing South India grouping.

| Base pack | Base version | Places | Nonblank fields per language |
|---|---:|---:|---:|
| AN | 4 | 85 | 336 |
| MH | 6 | 34,568 | 137,229 |
| GJ | 7 | 4,060 | 16,207 |
| GA | 4 | 1,195 | 4,779 |
| DH | 4 | 46 | 184 |
| Total | | 39,954 | 158,735 |

Names-only SQLite schema 1, language codes ta/sa, names version 1. No schema
change, app release, or geographic rebuild is required. Ten assets target the
future release tag `localized-names-in-v3`; staging does not publish it.

## Source and spelling policy

The exact released OSM-derived geographic archives and existing language
manifest are pinned by SHA-256. Each nonblank name, sub_district, district and
state field gets one target-script display name, bound to its original ID.
Exact reviewed administrative/common spelling decisions are labelled
`reviewed_transliteration`. Gujarati and Marathi native spellings in the
base labels guide phonetic output when present; other entries use regional
Roman transliteration rules. Both are `generated_transliteration`. No
independently certified target-language spellings are asserted. Native scripts
do not automatically establish Sanskrit language authenticity. Obscure Roman
names may be phonetically approximate; numerical source labels are preserved
with a target-language prefix rather than invented names. Original source
aliases remain in the base and in the field-level review files, even where the
local display uses a native spelling instead of duplicating its Roman alias.

## Reproduce staging and verification

Use the exact five archives and `manifest.json` from `cell-data-v3`, and the
14-offer `catalog/localized-names/IN.json` copied into the same source directory.

```bash
python3 -m unittest discover -s tests -p 'test_west_india_languages.py' -v
python3 scripts/stage_west_india_languages.py --base-dir "$WORK" --output-dir "$WORK/candidate"
python3 scripts/stage_west_india_languages.py --base-dir "$WORK" --verify-dir "$WORK/candidate"
```

The fresh candidate directory contains ten compressed sidecars, a proposed
24-offer `IN.json`, a digest-bound `review.json` and ten TSV field reviews.
Verification reopens the immutable base, checks each archive's digest/size,
performs SQLite integrity and schema validation, recomputes individual name
decisions, and independently checks every required ID/field pair. No live
catalog changes are made. Publish only after reviewing the results and
rechecking live base and names manifest identities; upload and verify the ten
assets before making the new catalog available to clients.

## Sanskrit-first spelling review

The shared `scripts/sanskrit_name_policy.py` applies only to Sanskrit names.
Examples: Gujarat → गुजरात्; Surat → सूरत्; Maharashtra → महाराष्ट्रम्;
Gandhinagar → गान्धीनगरम्. It explicitly distinguishes a retained terminal
consonant (virama) from an actual final vowel or a Sanskrit nominal ending.
The Sanskrit terms for district and subdistrict are जनपदः and उपजनपदः.
Other standalone descriptive terms use Sanskrit vocabulary, not Hindi
loan-word spellings. Regional source phonemes outside the Sanskrit inventory
are approximated; the unchanged canonical label is always retained.

For the spelling principle, see *Cambridge Introduction to Sanskrit*, chapter 1
(https://www.cambridge-sanskrit.org/wp-content/uploads/2017/03/CIS-Chapters-1-and-2.pdf)
and Unicode's Devanagari virama description
(https://unicode.org/versions/Unicode16.0.0/core-spec/chapter-12/).
The Maharashtra Sanskrit form is attested in the National Sanskrit
Institution prospectus, p. 60
(https://sanskrit.nic.in/Prospectus/Prospectus_2018_2019.pdf).
These references explain the orthographic convention and specific attested
forms; they do not certify every generated proper name.

The separate `scripts/stage_sanskrit_names_revision.py` reviews the seven
published southern Sanskrit packs against their exact v1 names assets and
base archives. It refuses reconstructed snapshots or stale manifests.
Only changed names archives get version 2; unchanged assets and all Tamil
offers retain their current versions. Existing independently verified
Sanskrit-source names are preserved. The revision is additive, auditable and
does not deploy its proposed manifest.
