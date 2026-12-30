# Central India Tamil and Sanskrit names (review-only)

This records the original release. The [current India Sanskrit naming policy and live audit workflow](india-sanskrit-naming-policy.md) governs later Sanskrit candidates. Reproduce the original release from its original revision.

This batch covers Madhya Pradesh, Chhattisgarh, Uttar Pradesh and Uttarakhand,
using the existing LocalTell Central India region. Every nonblank name,
sub_district, district and state field gets a localized sidecar entry.

| Pack | Geographic version | Places | Required fields per language |
|---|---:|---:|---:|
| MP | 4 | 31,575 | 126,300 |
| CG | 6 | 5,208 | 20,832 |
| UP | 6 | 5,653 | 22,601 |
| UK | 4 | 14,508 | 58,032 |
| Total | | 56,944 | 227,765 |

All eight sidecars use names schema 1 and names version 1; the proposed
release tag is `localized-names-in-v5`. The existing 24 Tamil/Sanskrit
offers are preserved exactly. The geographic archives, versions, IDs,
canonical names and coordinates are never modified.

## Spelling policy

Use Tamil display forms and Sanskrit-first orthography. All district
labels have reviewed display spellings. Familiar Sanskrit equivalents
(e.g. उज्जयिनी, वाराणसी, प्रयागराजः, ऋषिकेशः) and Sanskrit administrative
terms (जनपदः, उपजनपदः) are deliberately distinguished from phonetic
transliterations. In a no-vowel consonant sequence the Sanskrit virama is
explicit; do not blindly copy the Hindi convention of implicit schwa deletion.
Use familiar Sanskrit nominal forms for recognizable names/compounds,
not indiscriminate changes to the underlying locality identity.

The Chhattisgarh SCERT Class 7 Sanskrit textbook, lesson 10,
[छत्तीसगढ़राज्यस्य लोकभाषाः](https://scert.cg.gov.in/pdf/textbook-2021-22/Class7%20-%20Sanskrit-reduced.pdf#page=29),
uses the spelling छत्तीसगढप्रदेशः. The approved display spelling is
**छत्तीसगढप्रदेशः (छत्तीस्गढ्)**: the attested state name followed by the
phonetic alias with explicit स् before ग and terminal ढ्. Tamil is
சத்தீஸ்கர். The alias is a project spelling decision, not a claim of
independent official Sanskrit attestation.

The exact source labels, including native Devanagari/Roman aliases and
the one Urdu/Roman source label, remain in the base and audit TSVs.
Reviewed native labels use their supplied spelling or Roman alias as
phonetic evidence. Other obscure names are generated transliterations,
not independently certified Tamil/Sanskrit names. Numerals are retained;
punctuation/markup separators are normalized solely for display. If a
source contains an unrecognized letter or cannot be represented in the
target script, staging fails rather than silently omitting the name.

## Reproduce and verify

The source directory contains the exact current India base manifest,
the released MP/CG/UP/UK archives and the existing 24-offer IN.json.
The sibling regions in the source bundle are not touched.

```bash
python3 -m unittest discover -s tests -p 'test_central_india_languages.py' -v
python3 scripts/stage_central_india_languages.py --base-dir "$WORK" --output-dir "$FINAL"
python3 scripts/stage_central_india_languages.py --base-dir "$WORK" --verify-dir "$FINAL"
```

Verification checks the pinned base and prior names manifests, compressed
and uncompressed archive identity, SQLite integrity, exact required
ID/field coverage, naming-rule identity, prior offers, and all eight
field-review digests. The resulting 32-offer IN.json is a candidate only.
Do not publish the catalog until all eight new assets have been uploaded
and downloaded back with matching checksums. No app changes are needed.
