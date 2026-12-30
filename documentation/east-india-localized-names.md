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

The existing Tamil spellings and reviewed Tamil source matches carry forward,
except for 107 audited Tamil qualifier corrections (see the
[India Tamil naming policy](india-tamil-naming-policy.md)).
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

Use the verified 32-offer Tamil revision candidate (which preserves the
Sanskrit revisions) as the parent. Eight
new language archives use schema 1, names version 1 and the existing
proposed Eastern tag `localized-names-in-v6`. Staging and verification
check exact place and field coverage, archive integrity, source binding,
each parent offer and review digests.

```bash
python3 -m unittest discover -s tests -p 'test_east_india_languages.py' -v
python3 scripts/stage_east_india_languages.py --base-dir "$WORK" \
  --prior-catalog "$TAMIL/IN.json" --output-dir "$EAST"
python3 scripts/stage_east_india_languages.py --base-dir "$WORK" \
  --prior-catalog "$TAMIL/IN.json" --verify-dir "$EAST"
```

## Publication order after approval

Follow the three-stage [India publication sequence](india-tamil-naming-policy.md#publication-order):
Sanskrit-only revisions, Tamil-only revisions, then Eastern additions. A
fresh live catalog must be fetched and matched to each verified predecessor
before its successor is activated. The Eastern preflight requires the
reviewed Tamil candidate as its exact parent, and checks the eight new
archives and all unchanged prior offers.

```bash
python3 scripts/check_india_names_publication.py --base-manifest "$WORK/manifest.json" \
  --live-catalog "$LIVE" --candidate "$EAST" --after-revisions "$TAMIL"
```

Apply each catalog update on the exact checked master revision through a
fast-forward update or equivalent conditional write. If master advances
before activation, stop and repeat the checks against the new live state.

The release tag identifies the asset location. Each offer has its own sidecar
version. Both staging commands and the handoff checker operate on local files.
