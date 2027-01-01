# Myanmar offline locality data — discovery

Status: review only. No enabled packs, releases, live catalog or Android changes.

This starts Myanmar (MM) after the Nepal/Maldives release. The source is the
public [Geofabrik Myanmar extract](https://download.geofabrik.de/asia/myanmar/).
The initial config uses a provisional level-4 state/region pack and level-6
district hierarchy, not a finalized inventory. Confirm real source identities,
district completeness, missing member ways and inner rings before any build.

The existing strict collector flags incomplete geometries and unreviewed
holes rather than filling them. Export administrative and geographic evidence
from one locally verified PBF. The SHA-256 must be supplied to the exporter
and recorded in both reports. Native labels and available source-name
alternatives are retained in the review, including unresolved names. The
initial collection is limited to the existing builder's selected
administrative and settlement features; it is not a complete raw OSM dump.

## WSL2

Run from clean checkout of the feature branch with the existing osmium
dependency. The existing downloader checks the source MD5; it reuses a valid
existing file.

    python scripts/countries/download_country_source.py --config config/countries/myanmar.json
    ROOT="$HOME/localtell-osm-work/countries/myanmar"
    DIGEST=$(sha256sum "$ROOT/source/myanmar-latest.osm.pbf" | cut -d' ' -f1)
    python scripts/countries/export_myanmar_review.py --source-sha256 "$DIGEST" --output "$ROOT/inspection/review-v1"

Archive and share the two compressed review JSONs, not the PBF. If an export
fails, use a fresh output path for the next attempt; do not overwrite existing
review evidence.

## Gates before publication

- Check all state/region and district identities, administrative levels and
  valid polygons; inspect missing/duplicate and unresolved objects.
- Preserve native Burmese labels when English/Latin names are unavailable;
  use source-backed Latin or explicitly reviewed generated romanization.
- Compare Myanmar boundary evidence against the current pinned SOI exclusion,
  and independently audit Indian packs against genuine Myanmar areas.
  Document unresolved border disagreements; avoid assuming every source
  geometry or administrative label is accurate. The existing forward guard
  must pass the final serialized archives, not just source polygons.
- Check state/district assignments, coastal handling, schema-v3 integrity,
  RTree, coordinate lookups, and Android download recommendations.
- Publish verified assets and activate only the new SOI catalog. Do not
  alter the legacy Play Store catalog or any existing pack.
- Initial release English/Latin only; local-language sidecars can follow
  after the base IDs and exact checksums are frozen.

China and Tibet are explicitly out of scope. No other country changes.
