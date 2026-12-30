# Sanskrit place names in India

Use one Sanskrit display name for each nonblank `name`, `sub_district`, `district`, and `state` field. The canonical label remains the identity of the place.

1. Use a reliable Sanskrit attestation for the exact geographical entity. Bind primary-name evidence to the base place ID, coordinates, feature type, and hierarchy. Bind district and subdistrict evidence to the relevant administrative parent. A historic attestation for a city applies to the city itself.
2. Otherwise, use the native pronunciation in Sanskrit-compatible Devanagari. Give primary weight to local spellings and exact feature matches. Write virama on every consonant without a following vowel, including medial consonants. Keep genuine final vowels. North Indian spellings can leave schwas implicit, so use corroborating pronunciation evidence to identify which vowels are actually absent.
3. Keep the proper name intact. Translate an explicit administrative role or genuine common descriptor where its context establishes the meaning. Use जनपदः for a district and उपजनपदः for a subdistrict. For example, Nagar may be a proper-name component.
4. Require evidence for म्, ः, or any other nominal ending. A common Sanskrit root supplies etymology. A native final consonant m, as in Malayalam കൊല്ലം, still requires म्.
5. Keep a single display name. Remove a second rendering only when the spellings support the same reading. Preserve directional, descriptive, administrative, and numeric qualifiers in Sanskrit display text, including qualifiers inside parentheses or beside a native label. Keep the contents of an ambiguous qualifier and flag it for manual review.

The shared implementation is in [sanskrit_name_policy.py](../scripts/sanskrit_name_policy.py) and [sanskrit_transliteration.py](../scripts/sanskrit_transliteration.py). [The evidence table](../config/india-sanskrit-names.json) records scope, source spelling, proposed display, reason and URLs. A record that claims attestation should identify the exact entity and point to the Sanskrit source. Regional names staging passes the feature and field to the shared policy. For example, `অমরকানন (Amarkanan)` in the future West Bengal pack displays as `अमर्कानन्`. [Bankura district](https://bankura.gov.in/public-utility/amarkanan-rh/), [West Bengal State Agricultural Marketing Board](https://wbagrimarketingboard.gov.in/Galary%20Images/Market_ALL%20District/M_Bankura/bankura.pdf#page=37).

The Survey of India 2025 Sanskrit political map supplies current state and
selected city and district labels. Its point markers and district index provide
the entity scope. For Karnataka the main state label is कर्णाटकम् and the district
index also uses कर्णाटकः. The candidate uses the main label. The same source
independently supports महाराष्ट्रम् for the modern state. Native phonetic
renderings remain the fallback when the map names a different entity or gives
insufficient detail. [Survey of India 2025 map](https://surveyofindia.gov.in/UserFiles/files/Polmap-sanskrit-21-03-2025%281%29.pdf#page=1).

## Review classifications

| Classification | Evidence required |
| --- | --- |
| Attested Sanskrit name | Sanskrit text or an authoritative Sanskrit label, with the geographical entity confirmed |
| Reviewed phonetic transliteration | A checked native form or pronunciation, with sources for the exact identity |
| Generated phonetic transliteration | Deterministic conversion from the available spelling, including native-script conversion without individual review |
| Requires manual review | Missing or conflicting pronunciation evidence, possible aliases or qualifiers, or a legacy spelling that cannot yet be confirmed |

An OSM `name:sa` tag can help identify a candidate. Inspect the source and compare it with an independent Sanskrit source or a reliable native spelling before assigning a class. The four legacy `verified_name` rows from the South were individually compared with their source tags and current evidence. Tamil-script evidence from the archived OpenStreetMap captures is used for Tamil Nadu and Puducherry only when the complete base identity matches and the retained source provides a single consistent native spelling. The audit reports the source and decision on each field. Coverage counts field instances, so a state attestation appears once for each row carrying that state.

Runtime schema 1 continues to use `verified_name`, `reviewed_transliteration`, and `generated_transliteration`. Manual review is tracked in the audit. An unresolved existing value can retain its prior spelling and provenance unless the audit removes a legacy verification claim or makes a supported correction. The report gives the previous and proposed values and both provenance classifications. Treat unresolved rows as pending language review even when the archive passes technical checks.

## Run an audit against the live catalog

Retrieve the latest India catalog and its current geographic manifest via the [country catalog](https://raw.githubusercontent.com/actionanand/localtell-data/master/catalog/countries.json). Save them as `IN.json` and `manifest.json` in a working directory. Download the exact sidecar and base archive referenced by each live offer whose language is `sa`. Use each URL's published filename. Preserve both catalog snapshots for verification.

```sh
python scripts/audit_india_sanskrit.py --inputs work/sanskrit-inputs \
  --release-tag localized-names-in-v7 --stage output/india-sanskrit-candidate
python scripts/audit_india_sanskrit.py --inputs work/sanskrit-inputs \
  --release-tag localized-names-in-v7 --verify output/india-sanskrit-candidate
```

Choose the release tag for the review candidate before staging. Use a fresh output directory. The command discovers the offers from the supplied snapshot, checks each base and sidecar against the manifests and writes a local review candidate. It increments a version only when the localized spelling or persisted provenance changes. Verification reopens each archive, validates its checksum, uncompressed size, SQLite integrity, exact field coverage and base compatibility, then reproduces the field reports. The verifier compares all non-Sanskrit catalog entries with the original snapshot. The candidate catalog is kept in the output directory pending review.

`review.json` contains pack totals, version and checksum information, distinct manual field-label counts and grouped correction counts. Each `*-sa-audit.tsv.gz` contains one row per covered field with its original, previous and proposed names, correction tags, both provenance values, source spelling and references. Correction tags can overlap. The distinct manual count is grouped by canonical label and field within each pack, while each TSV preserves every place ID for individual follow-up. The archive and row checks establish technical coverage and compatibility. The manual queue records the remaining language work.
