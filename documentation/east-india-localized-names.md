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

Use the verified 32-offer Sanskrit revision candidate as the parent. Eight
new language archives use schema 1, names version 1 and the existing
proposed Eastern tag `localized-names-in-v6`. Staging and verification
check exact place and field coverage, archive integrity, source binding,
each parent offer and review digests.

```bash
python3 -m unittest discover -s tests -p 'test_east_india_languages.py' -v
python3 scripts/stage_east_india_languages.py --base-dir "$WORK" \
  --prior-catalog "$REVISIONS/IN.json" --output-dir "$EAST"
python3 scripts/stage_east_india_languages.py --base-dir "$WORK" \
  --prior-catalog "$REVISIONS/IN.json" --verify-dir "$EAST"
```

## Publication order after approval

1. Take a fresh live `IN.json` snapshot from the same master revision that will
   receive the catalog update. Run
   `check_india_names_publication.py --base-manifest "$WORK/manifest.json" --live-catalog "$LIVE" --candidate "$REVISIONS"`.
   Verify the approved Sanskrit assets, publish the 16 Sanskrit revisions
   under the reviewed revision tag, and activate their 32-offer catalog.
2. Retrieve the newly live 32-offer catalog and run
   `check_india_names_publication.py --base-manifest "$WORK/manifest.json" --live-catalog "$LIVE" --candidate "$EAST" --after-revisions "$REVISIONS"`.
   The checker requires the exact revision catalog as the live parent, checks
   staged archive hashes, and permits only the eight new Eastern offers.
3. Publish the verified Eastern assets and activate the 40-offer catalog.
   Apply each catalog update on the exact checked master revision through a
   fast-forward update or equivalent conditional write. If the reference
   advances before activation, stop and repeat the checks against the new
   live state. A stale or incompatible parent requires a fresh candidate.

The release tag identifies the asset location. Each offer has its own sidecar
version. Both staging commands and the handoff checker operate on local files.
