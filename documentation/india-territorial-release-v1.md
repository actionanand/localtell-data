# India territorial v1 — isolated production-format archive release

## Publication and activation are distinct

The reviewed India territorial candidates for AR, GJ, HP, HR, JK, LA, PB,
RJ, SK and UK are converted to production-format schema-v3 archives. The
only base-database metadata edit is territorial_boundary_review_only from
true to false. Both language archives are rebound to the new exact base
archive SHA-256. No original place record, district hierarchy, geometry,
RTree, locality gate or localized name row is changed by this conversion.
The release includes a full 36-offer base manifest and 72-offer language
catalog with 26 and 52 unaffected offers retained exactly. The 30 changed
archives are the only new map assets. The qualified source-area registry
remains identical to that embedded in the compatible Android app.

Publish as a separate prerelease, `cell-data-v3-territorial-v1`, with
no change to the existing live release or catalog. The release contains
`manifest.json` and `IN-territorial-v1.json` plus the translation pairs,
review registry, provenance and exact SHA256SUMS.

The Android feature revision 90f18d872f212f91d5bd0ceefe493450c106db82
passed full Android validation in Actions run 52950655933, including
lint, JVM tests, instrumented tests, R8 and geography asset verification.
That validation did not install the exact newly generated compressed
production-format files. Run such a compatibility/upgrade check before
activation. Existing legacy apps must never receive the expanded
territorial boundary packs.

## Reproduce and independently verify

From the data branch, supply the base/locale snapshots and reviewed
archives (the v3 reconciliation and JK/LA preview directories).
Both commands are read-only with respect to the live release.

```bash
python scripts/countries/prepare_india_territorial_release.py \
  --base-manifest /path/to/legacy/manifest.json \
  --names-catalog /path/to/legacy/IN.json \
  --v3 /path/to/reconciliation-v3/release \
  --jkla /path/to/territorial-preview/release \
  --output /path/to/new-release

python scripts/countries/verify_india_territorial_release.py \
  --base-manifest /path/to/legacy/manifest.json \
  --names-catalog /path/to/legacy/IN.json \
  --release /path/to/new-release
```

The prepare verifier compares every non-metadata table row, schema and
integrity after the database conversion and gzip round trip. An independent
catalog/archive verifier checks the serialized files, version advancement,
exact field coverage and base/name binding. The archived checksum inventory
is authoritative for the specific generated assets; other SQLite/zlib
versions may create different compression bytes and must not replace them.

- [Published-candidate asset checksum inventory](reviews/india-territorial-release-v1-SHA256SUMS)
- [Provenance and release offer inventory](reviews/india-territorial-release-v1-provenance.json)

## Activation gates (not performed by this release)

1. Review the existing Nepal and Bhutan overlap with the claimed reference
   and original India footprints. Resolve compatible neighboring coverage.
2. Verify actual production-format files with the compatible Android app,
   including upgrade from existing English, Tamil and Sanskrit packs.
3. Place the verified alternate language catalog at
   `catalog/localized-names/IN-territorial-v1.json` first, without changing
   the legacy catalog. The compatible app recognizes the paired optional
   India properties in the country catalog. Activate the base and names
   pointers together only after validation and approval:
   `indiaTerritorialManifestUrl` to the new release manifest,
   `indiaTerritorialLocalizedNamesManifestUrl` to the alternate raw
   catalog. Preserve `manifestUrl`, `localizedNamesManifestUrl` and every
   other country entry for legacy clients. Never overwrite the existing
   cell-data-v3 assets.
4. Continue to distinguish the India claimed territorial reference from
   effective administration and do not report unconfirmed locality names
   as verified.

No Pakistan map is included. The process changes no live catalog, app
version, announcement or deployment.
