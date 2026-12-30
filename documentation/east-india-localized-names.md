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

The existing Tamil spellings and reviewed Tamil source matches carry forward.
Sanskrit staging uses the [current India naming policy](india-sanskrit-naming-policy.md)
with the base feature type and administrative field supplied for each decision.

| State | Tamil | Sanskrit |
| --- | --- | --- |
| Bihar | பீகார் | बिहारः |
| Jharkhand | ஜார்க்கண்ட் | झारखण्डः |
| Odisha | ஒடிசா | ओडिशा |
| West Bengal | மேற்கு வங்காளம் | पश्चिमी-बंगालः |

The state names come from the 2025 Sanskrit political map. Sanskrit is displayed
once per field. For example, the Bangla and Roman source pair for Amarkanan
renders as अमर्कानन्. For generated results, the review retains the original
label and records whether pronunciation or the purpose of a qualifier needs
further evidence. [Survey of India political map](https://surveyofindia.gov.in/UserFiles/files/Polmap-sanskrit-21-03-2025%281%29.pdf#page=1).
[Bankura district](https://bankura.gov.in/public-utility/amarkanan-rh/).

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
