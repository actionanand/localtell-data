# East India Tamil and Sanskrit locality names (review-only)

The four packs below follow the existing LocalTell East India catalog grouping.
The source is the SHA-256-pinned nationwide geographic manifest and its exact
base archives. Existing geographic records, IDs, boundaries, coordinates and
versions remain unchanged.

| Pack | Geographic version | Places | Nonblank fields per language |
|---|---:|---:|---:|
| BR | 5 | 2,220 | 8,872 |
| JH | 5 | 6,878 | 27,512 |
| OD | 6 | 13,797 | 55,188 |
| WB | 6 | 5,264 | 20,935 |
| Total | | 28,159 | 112,507 |

All 115 district labels have reviewed display spellings. The 25 distinct
mixed/native-script labels in the source (Devanagari, Bengali, Odia and Urdu)
have individually reviewed display forms based on the source script and
its supplied Roman alias. The canonical source remains untouched.

State display decisions:

| State | Tamil | Sanskrit |
|---|---|---|
| Bihar | பீகார் | बिहारप्रदेशः (बिहार्) |
| Jharkhand | ஜார்க்கண்ட் | झारखण्डः |
| Odisha | ஒடிசா | ओडिशाराज्यम् |
| West Bengal | மேற்கு வங்காளம் | पश्चिमवङ्गः |

These are editorial Sanskrit-informed display choices, not claims of official
or independently attested Sanskrit state names. Do not substitute historic
regions for modern geographic identities. Use Sanskrit lexical forms where
appropriate, for example वैशाली, भुवनेश्वरः, जगत्सिंहपुरम् and जनपदः. Other
local names use script transliteration, with explicit virama for consonants
without an inherent vowel. The shared central and western phonetic rules
and Sanskrit orthographic policy remain unchanged. Generated names are not
certified translations; local pronunciation may require future review.
Missing or unsupported source script data fails staging rather than being
silently omitted.

## Reproduce

Use the original 24-offer source bundle and the actual verified 32-offer
catalog published after Central India. The candidate must preserve all 32
entries exactly, including the actual Central India SHA-256 digests.

```bash
python3 -m unittest discover -s tests -p 'test_east_india_languages.py' -v
python3 scripts/stage_east_india_languages.py --base-dir "$WORK" \
  --prior-catalog "$PRIOR" --output-dir "$FINAL"
python3 scripts/stage_east_india_languages.py --base-dir "$WORK" \
  --prior-catalog "$PRIOR" --verify-dir "$FINAL"
```

Eight new language archives use schema 1, names version 1 and proposed
release tag `localized-names-in-v6`. Staging and verification check exact
place/field coverage, archive integrity, source binding, previous offers,
and review digests. The resulting 40-offer candidate is never published
by the staging script. Publish only after a fresh live-catalog and archive
verification.
