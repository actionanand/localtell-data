# Pakistan geographic release candidate v1

Five schema-v3 packs (30,498 settlements, 145 districts); 78 source-backed Latin decisions, 413 approximate generated romanizations with original labels preserved, 13 doubtful labels withheld, 42 settlement geometry exceptions preserved as points. No Tamil or Sanskrit sidecars in this release. Source policy excludes PK-GB and PK-JK and clips other footprints against the pinned India-priority reference. This is an app lookup policy, not a sovereignty determination. No existing India or other-country release is changed. The builder checked district/region alignment, serialized zero positive-area India overlap, SQLite integrity and RTree. The independent standard-library verifier checks exact release database bytes, counts and ten reference coordinates with the repository's host lookup algorithm. No Android on-device test was performed; country recommendations still need validation before activation. The source geometry is derived from OpenStreetMap contributors (ODbL); see provenance and https://www.openstreetmap.org/copyright.

## WSL validation

Run `sha256sum -c SHA256SUMS` at the bundle root, then `python3 scripts/verify_pakistan_release.py release`. The release folder contains the seven intended assets, plus the local SHA256SUMS.
To reproduce (requires GDAL with OGR SetPrecision and GEOS constrained triangulation; tested with GEOS 3.13.1), extract the original review-v1 zip and run:

```bash
python3 scripts/prepare_pakistan_release.py \
  --input /path/to/pakistan-review.json.gz \
  --mask /path/to/india-priority-exclusion.geojson.gz \
  --review review --output /path/to/new-output
```

Generated manifest timestamps and tool versions can differ; use the exact reviewed archive bytes to publish, not a regenerated manifest. Keep source data and review archive for reproducibility.
Publication script requires that the reviewed checksums and provenance have been committed on master at documentation/reviews/pakistan-release-v1. It creates a draft, verifies every asset, asks for approval to make the release public, and rechecks public asset bytes. It does not activate the country catalog or alter announcements.
