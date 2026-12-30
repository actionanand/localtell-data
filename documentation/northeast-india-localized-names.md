# North-East India Tamil and Sanskrit name candidates

Review-only continuation of the 56-offer India names catalog at
`cfa0c339b1ccbccd5b5e1b7554656ec7f6156381`. The eight remaining Indian
packs use the **existing** northeast region, not a new country or a
boundary dataset. No Sri Lanka packs are included.

| Pack | Places | Nonblank fields per language | Geographic version |
|---|---:|---:|---:|
| AS | 2,069 | 8,276 | 6 |
| AR | 2,779 | 11,111 | 7 |
| MN | 1,607 | 6,358 | 5 |
| ML | 424 | 1,696 | 5 |
| MZ | 274 | 1,085 | 3 |
| NL | 666 | 2,664 | 3 |
| SK | 134 | 536 | 4 |
| TR | 165 | 660 | 5 |
| **Total** | **8,118** | **32,386** | |

## Naming policy and evidence

Follow the [Tamil policy](india-tamil-naming-policy.md) and the
[Sanskrit policy](india-sanskrit-naming-policy.md). State labels and the
specific Sanskrit point labels for Dispur, Itanagar and Kohima were
visually checked against the Survey of India [Sanskrit political map,
8th edition 2025](https://surveyofindia.gov.in/UserFiles/files/Polmap-sanskrit-21-03-2025%281%29.pdf)
(SHA-256 `738af17ea97d47f8e6fa0f2899e0909c20a9d8faee87ae34c13d9ec8f89b5fa6`)
and [Tamil political map, 2nd edition 2026](https://surveyofindia.gov.in/UserFiles/files/POL_MAP_4M_TAMIL.pdf)
(SHA-256 `485ba6169aaf8016cd56f69352129c2502686cf5f8809ed179ffef8402f60e73`).
These are verified modern entity labels, not blanket attestations for
other places sharing their spelling. City point evidence is bound to
pack, ID, type, district, canonical name and coordinates.

Tamil and Sanskrit are generated directly from the same canonical
fields, never from one another. No grammatical Sanskrit ending is
appended to a generated regional proper name. A final consonant has
an explicit halant where required, e.g. `ऐजोल्`. Regional orthography
differs from Hindi; the transliterator does not use the Northern India
Hindi-oriented suffix rules. For example Mizo `aw` approximates a
back vowel and `ng` approximates the velar nasal based on
[Writings in Mizo Manuscripts, pp. 62–63](https://namami.gov.in/sites/default/files/book_pdf/Writing%20in%20Mizo%20Manuscripts.pdf#page=70).
That source also documents regional variation; the default is a
provisional approximation, not proof of a locality's actual phonemes.
Khasi `ng`, `ñ` and `ï` are treated as regional spelling tokens;
see the [Khasi phonology study](https://www.cukerala.ac.in/cukpdfs/IQAC/3.4.5/3.4.5.LIN.013.pdf#page=14).
Neither script fully represents tone, all regional vowels, glottal
stops or aspirated contrasts (especially Tamil). These limitations
are why generated rows remain pending manual language review.

All 18 exact unusual native/IPA/Roman source labels have explicit
provisional readings rather than generic script deletion. The Assam
label containing Dakhin Udaipur and Hojai preserves both the south
qualifier and Hojai; the Tripura Paschim Kalajari pair retains West,
R.F. and Part. Sohra (Cherrapunji) is reduced to a single provisional
native reading only for exact Meghalaya town ID 5, based on the
[Government of Meghalaya's investment listing](https://invest.meghalaya.gov.in/InvestibleProject.aspx).
Unconfirmed distinct aliases such as Lohry (Laty) are retained in
one localized field, pending equivalence review. No foreign alphabet
letters appear in either display script.

Census Pt/Part (Assam), Roman numeral suffixes, number/ordinal and
distance labels, known direction pairs, and initials are preserved.
English administrative and proximity descriptors are translated
(e.g. Arunachal Pradesh's “Approximate nearby:” does not become
an unqualified place name). Acronyms are rendered as localized
letter names, not guessed expansions. Mizo No-aotlah is not
misinterpreted as a number marker. A number qualifier is only
recognized when followed by digits.

The geographic data, English names, IDs, hierarchy, geometry and
canonical evidence in these already published bases are not edited.
The sidecars do not independently certify geography or all individual
native pronunciations. Every non-attested display field is marked
`generated_transliteration` and included in a row-level review TSV.

## Stage, verify and publication gate

The exact geographic manifest and exact 56-offer parent catalog are
checksum-pinned. Staging checks archives, base metadata, SQLite
integrity, nonblank name/subdistrict/district/state fields, numeric
identifiers, target scripts, and existing offers. Verification reopens
the candidate archives, reproduces every display and review TSV, and
checks all 56 existing offers are unchanged. All 16 sidecars use names
schema 1, version 1 and proposed release tag `localized-names-in-v10`.
The candidate catalog contains 72 offers (36 packs in each language).

```bash
python3 -m unittest discover -s tests -p test_northeast_india_languages.py -v
python3 scripts/stage_northeast_india_languages.py --base-dir "$WORK" \
  --prior-catalog "$WORK/IN.json" --output-dir "$NORTHEAST"
python3 scripts/stage_northeast_india_languages.py --base-dir "$WORK" \
  --prior-catalog "$WORK/IN.json" --verify-dir "$NORTHEAST"
```

Before publication, fetch fresh master catalog and geographic manifest
bytes and repeat verification. Refuse changed parents or an existing
release-tag conflict; never overwrite historical release assets.
Upload and verify all 16 public archives before activating the
catalog. The staging command does not merge, publish or modify the
live catalog. Review the remaining manual-language queue before
choosing to publish.
