# Bhutan — reviewed production-format release preparation

**Status:** production-format local candidate only. No GitHub release, country catalog activation, alert, or Android version change is made by this preparation.

The maintainer approved the conservative policy after reproducing all 20 v2 logical databases: **Haa District – Unassigned Border Area (Disputed)**. The designation is a reference label, not an official place name or an additional downloadable pack. There is no territorial determination and this review does not claim the rest of the source footprint is free of all international disputes.

## Haa coverage policy

- Retain the OSM national-source gap under Bhutan in the separate [review-only geographic reference (GeoJSON)](reviews/bhutan-unassigned-border-area.geojson). It is the exact source national polygon minus the union of 20 source district polygons, not copied government boundary geometry.
- Bhutan's NLCS district reference covers the entire approximately 189.5 km² gap with Haa; no gap area overlaps the pinned Indian packs. This is reference administrative attribution only.
- The pinned OSM extract identifies disputed international boundary segments (ways [1585701661](https://www.openstreetmap.org/way/1585701661), [1585701662](https://www.openstreetmap.org/way/1585701662), [1585701663](https://www.openstreetmap.org/way/1585701663)) with `disputed=yes`, `claimed_by=CN`, `disputed_by=BT`. These are source tags, not independent sovereignty findings. See Bhutan's [October 2026 boundary-talks release](https://www.mfa.gov.bt/joint-press-release-6/).
- Keep all 20 v2 lookup boundaries exactly as reviewed. Haa stays BT-13 and its canonical pack name stays Haa District. The reference is not imported into a database, catalog, or additional runtime pack.
- Do not assign a guessed locality to the gap. The two unverified OSM point identities there stay excluded; the two unresolved Lhuntse rows also remain withheld. Preserve their source names in the review records.
- The current LocalTell client returns no offline Bhutan locality in this area rather than displaying the reference designation. Displaying the designation at runtime would be a separate client feature.

```mermaid
flowchart TD
    N[OSM Bhutan national reference] --> D[20 reviewed district footprints]
    N --> G[National minus district union: 189.5 km²]
    G --> H[Haa District – Unassigned Border Area — Disputed]
    R[Bhutan NLCS district reference] --> H
    H --> X[Reference only, no runtime coverage]
    D --> I[Verified India lookup extents excluded]
    I --> P[20 schema-v3 packs]
    X --> O[No guessed locality in gap]
```

## Promotion and verification

`scripts/countries/prepare_bhutan_release.py` accepts only the exact pinned v2 logical DBs and review report, verifies the original AR/AS/SK/WB manifest and archive bytes, copies the review databases via SQLite backup, and replaces only review metadata on the copies. It preserves every place row, coordinate, ID, polygon string and RTree row exactly. Both review and production metadata and complete logical content are checked. The original review directories remain unchanged. The generic Bhutan builder stays draft/disabled.

The local output contains 20 gzip DB archives and a manifest and provenance, plus the local SHA256SUMS inventory. The manifest is schema 1 (catalog format); the SQLite data is schema 3. The 20 pack IDs and canonical names match v2. All production logical hashes must match the independently generated [pinned hash inventory](reviews/bhutan-production-logical-hashes.json). Provenance includes the pinned geographic reference's designation and hash, source attribution, pinned India input hashes, build revision and both review and production logical hashes.

| Verification | Result in independent candidate |
|---|---:|
| Production-format archives | 20 |
| Settlement rows | 1,193 |
| Preserved geometry rows | 132 |
| Place/geometry/RTree content changes during promotion | 0 |
| Stored positive-area India or Bhutan district intersections | 0 |
| Bhutan lookup checks (35 cases × 20 districts) | 700 |
| Original Indian lookup witnesses | 11 |
| Bhutan-specific unit tests | 15 |
| Full Linux unit suite | 288 passed |

The pre-existing catalog test on master assumed exactly three enabled countries and just one localized-name pointer. Its test fixture now derives the enabled country list and creates an empty fixture for each referenced language catalog; production catalog logic and all live data are unchanged. Master reproduced the earlier fixture failure.

The 35 cases include the 33 v2 cases, plus explicit rejection of both gap source points. The restored Sengphu approximate point must still resolve in BT-TY, via nearest-place fallback. Every former overlapping witness must still resolve inside the corresponding pinned India pack.

### WSL2 preparation

Pull the reviewed feature branch first. Use the existing verified v2 candidate and existing downloaded India reference; no new Bhutan map download is required. Re-fetch the live India manifest before any publication; if it differs, stop and repeat the boundary review.

```bash
(
  set -euo pipefail
  cd /mnt/c/AR_Files/code/localtell-data

  ROOT="$HOME/localtell-osm-work/countries/bhutan"
  CAND="$ROOT/inspection/review-v2"
  OUT="$ROOT/release-test/country-bt-v1"
  REF=""
  for d in "$HOME"/localtell-bt-india-ref.*; do
    if [ -f "$d/manifest.json" ] &&
       [ "$(sha256sum "$d/manifest.json" | cut -d' ' -f1)" = \
         "935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173" ]; then
      REF="$d"
      break
    fi
  done
  test -z "$(git status --porcelain)"
  test -n "$REF"
  test -d "$CAND"
  test ! -e "$OUT"

  python scripts/countries/prepare_bhutan_release.py \
    --candidate "$CAND" \
    --india-manifest "$REF/manifest.json" \
    --india-assets "$REF" \
    --output "$OUT"

  (cd "$OUT" && sha256sum -c SHA256SUMS)
  ls -lh "$OUT"
)
```

If the output already exists, use `--verify-release "$OUT"` instead of `--candidate ... --output ...`, with the same India arguments. Never overwrite an existing validated release directory. On a real Git checkout the script requires a clean tree for preparation and records its HEAD.

## Source-use and runtime release gates

- [OpenStreetMap attribution and ODbL](https://www.openstreetmap.org/copyright): credit OpenStreetMap contributors; distribute the derived database and OSM-derived GeoJSON reference under ODbL 1.0. Preserve the exact Geofabrik source and the review scripts.
- [Bhutan NSDI](https://nsdi.systems.gov.bt/) government standardized and unstandardized geographic-name resources corroborate the individual names and the approximate Sengphu point. Their resource metadata cautions that some positions are imprecise; the reference is not a surveyed point. The district and gewog metadata marks those resources Common; they were used for comparison only, not incorporated. No government district polygon or bulk name database is packaged. The metadata does not provide explicit ODbL-compatible downstream redistribution terms for the name datasets. Confirm source-use authorization for the individual factual name and point decisions before distributing the combined archives; this is not formal legal clearance.
- LocalTell master version metadata is 1.0.41 (versionCode 54). Static inspection of the native client confirms the manifest parser accepts a matching arbitrary packType with flat layout, and the schema-v3 lookup checks level-4 coverage before locality polygon or nearest-place resolution. The Bhutan release introduces no Android change. A physical/emulator test of the actual candidate with catalog injection, download, offline lookup, Haa exclusion, India regression and existing installed pack preservation remains required before public activation.
- Merge, release upload (tag `country-bt-v1`), published asset byte verification, and country-catalog enablement are separate steps. Never alter an existing India manifest, India or Sri Lanka localized-name catalogs, or announcements during Bhutan activation. Tamil and Sanskrit localized sidecars are a separate later review after canonical base approval.
