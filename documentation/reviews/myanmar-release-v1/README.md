# Myanmar geographic data V1 — final release candidate

The 15 English-readable state/region packs contain 59,248 reviewed settlement records and 122 district entities. The original v4 source identifiers, coordinates, geometries, and RTree contents are preserved exactly. 1,993 settlements have no independently supported district assignment; 1,861 of those have a source-supported township label shown at the exact source point only. 17 withheld source names remain excluded as named locality records and produce region-only guidance near their coordinates. Generated romanizations are not all independently attested. No Tamil or Sanskrit Myanmar sidecars are proposed.

The app accepts this new pack contract only after checking its metadata. It uses the existing India exclusion decision first, then the reviewed Myanmar national land shape, then the reviewed state/region index. In uncertain areas it does not invent a district or substitute a distant locality. A nearest settlement is capped at 500 metres, and district mismatch or a withheld point within 100 metres yields the region only. The Myeik witness at 200 m accuracy remains intentionally uncertain. No India, China, Tibet, marine or existing country assets were modified.

## Sources and reproducibility

See review/source-audit.md, review/coastal-review.md, review/review-report-MM.json, review/district-report-v4.json, review/name-decisions-v4.json and review/gap-townships-v4.json. OSM/Geofabrik data (ODbL), OSM land polygons, GeoNames (CC BY 4.0), Unicode/ICU and documented MIMU/HDX comparison evidence were reviewed. The original downloaded MIMU workbook is not redistributed. These are geographic guidance datasets, not legal boundary determinations.

From the original verified localtell-myanmar-pack-review-v4 directory, scripts/prepare_myanmar_release.py prepares the final content; scripts/verify_myanmar_release.py verifies exact field-level changes. The regional overlay is produced by scripts/build_myanmar_region_index.py from the reviewed regions.geojson; its exact bytes are pinned by the app packaging check.

## Release gates

1. Run stage-and-push.sh from WSL. It verifies both input bundles, checks the exact feature/master revisions, runs the live SOI India exclusion guard against all 15 final packs and all applicable host tests, then commits and pushes both feature branches. It stops on any failure.
2. Wait for the Android Feature Validation workflow on the newly pushed app commit, not the previous 2910854 checkpoint.
3. Run publish-and-merge.sh with that successful workflow run ID. It verifies the exact CI head, rechecks pack hashes and India exclusion, fast-forwards the data master, creates and verifies a draft release, publishes and redownloads it, enables only the new catalog and fast-forwards the app master. It does not advance main-android or deploy an app.

The old SOI catalog and prior catalogs remain unchanged. The new catalog starts disabled; only an app with the new compatibility code reads it. VersionName is unchanged from the SOI feature. Manual verification on an updated device is recommended.

Current local validation: all 15 databases passed exact field and geometry comparison, 45 regional route witnesses passed, 15 host packaging tests passed; combined host audit passed 216 border/India, 54 Myanmar, 45 regional and 9 offshore checks with the documented Myeik uncertainty. Final Android validation and the publication guard in WSL are required before publishing.
