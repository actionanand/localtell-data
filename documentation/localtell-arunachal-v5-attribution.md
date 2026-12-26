# Arunachal Pradesh v5 — data attribution and publication checks

**Published checkpoint (27 December 2026):** AR v5 is live in the existing [`cell-data-v3` release](https://github.com/actionanand/localtell-data/releases/tag/cell-data-v3). The maintainer verified the downloaded archive and manifest against the WSL2 candidate. The original AR v3 archive and pre-release manifest are retained in the [v3 backup release](https://github.com/actionanand/localtell-data/releases/tag/india-ar-baseline-v3). Version 4 was a local intermediate only. Device smoke testing and outstanding source-rights verification have not been independently confirmed. All 205 unresolved identities remain in the research ledger.

The release asset attribution notice was uploaded with the archive and manifest. The pre-release QA record below is retained for traceability.

The AR v5 QA package contains a derived geographic database built on the
existing OpenStreetMap-derived LocalTell pack. This notice applies to the
geographic data, not to the application or repository source code. It records
source attribution and unresolved publication checks; it is not a legal
clearance or a statement that the pack has been published.

## Data attribution

- **© OpenStreetMap contributors** — [OpenStreetMap copyright and attribution](https://www.openstreetmap.org/copyright);
  the OSM-derived database is subject to the [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
  When distributing the derived database, retain the ODbL notice and the
  ability to obtain the database, and provide applicable attribution in the app.
- Ministry of Rural Development, 2022, PMGSY Rural Connectivity Datasets,
  [GeoSadak](https://geosadak-pmgsy.nic.in/opendata/), published under the
  [Government Open Data License – India](https://www.data.gov.in/government-open-data-license-india).
  The [DataMeet PMGSY mirror](https://github.com/datameet/pmgsy-geosadak)
  identifies its terms as allowing reuse and redistribution with attribution
  and compatibility with ODbL. Source of 223 newly included habitation
  coordinates. The separate original habitation archive is not distributed.
- Survey of India (SOI), Indian Village Point data, [original service](https://indiamaps.gov.in/server/rest/services/SOI/SOI_Public_Portal/MapServer/185);
  [DataMeet / ramSeraph Indian Villages mirror](https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/villages),
  specifically SOI_VILLAGE_POINT.geojsonl.7z. The mirror explicitly labels
  the asset CC0 1.0 and requests original government-source and DataMeet
  attribution. Two new points, Beyong and Patum, retain the SOI point
  coordinates corroborated by PMGSY and LGD. The original SOI source service
  did not expose its terms to the review client; upstream redistribution
  permission remains to be confirmed. The mirror's notice alone does not
  establish upstream permission.
- Ministry of Panchayati Raj, [Local Government Directory](https://lgdirectory.gov.in/),
  [LGD snapshot mirror](https://ramseraph.github.io/opendata/lgd/):
  village names, codes, and administrative corroboration. The mirror describes
  its source as public Indian government data; a specific upstream license for
  the exact village roster snapshot was not independently confirmed. No bulk
  LGD roster is included.
- Additional reference-only evidence: SOI polygons, Overture Maps, GeoNames,
  UDISE+ school context, TRAI telecom coverage references, BharatMaps, Bhuvan,
  Census and government publications. See the [source inventory and downloads](localtell-arunachal-data-sources.md)
  for exact sources, snapshots, and limitations. No raw map images, school
  datasets, TRAI annexure or bulk reference archives are distributed with the
  pack.

## Review of government geospatial guidelines

The [15 February 2021 DST geospatial data guidelines](https://surveyofindia.gov.in/UserFiles/files/New%20Guidelines%20on%20Geospatial%20Data.pdf)
provide a framework for use and publication of geospatial data and publicly
funded geospatial sources, subject to applicable conditions, negative-list
attributes and spatial-accuracy/storage thresholds. The guidelines are not
a blanket grant of copyright or a blanket permission for every mirror or
specific product. Confirm the relevant upstream rights and conditions for
the final data and hosting arrangements before public distribution. The
precision of coordinate decimals is not evidence of ground-survey accuracy.

Official terms references: [GODL-India Gazette notification](https://www.meity.gov.in/static/uploads/2024/02/Gazette-Notification_OpenDataLicense_13.02.2017.pdf),
[OSM copyright](https://www.openstreetmap.org/copyright),
[PMGSY source/mirror terms](https://github.com/datameet/pmgsy-geosadak/blob/master/README.md),
[SOI point mirror's specific release listing](https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/villages).

## Independently verified package

The maintainer's WSL2 build reproduced the v5 QA logical SHA-256
`6b5ef9b859b541c924ec91a3ad969b92b91d2f02a73dd8c148419ac850414c6f`,
2,786 place records, 380 geometries, 2,563 prior settlement coordinate
checks, 176 target rows returned, zero unavailable-name placeholders,
and all non-AR manifest entries unchanged. The 173 administrative-area
fallbacks (see [coordinates](localtell-arunachal-administrative-fallbacks.md))
and 32 approximate labels are not exact village identities.
The Android source uses installed-version comparisons rather than requiring
consecutive pack versions. Schema-v3 and the existing manifest schema are
unchanged, but a production on-device upgrade has not yet been tested.

Before publication:
1. Confirm source rights/conditions and applicable attribution, including the
   SOI point source and LGD snapshot; retain the ODbL data attribution notice.
2. Test the QA package with a device where possible, verify the app displays
   administrative and approximate labels, and verify a v3 to v5 upgrade.
3. Obtain maintainer approval, preserve the pinned v3 archive and manifest
   in a dedicated non-latest backup release, recheck that the live manifest
   and AR archive still match the package's source hashes, and verify the
   live assets immediately after publication. Do not overwrite assets if
   a concurrent update is detected. Only after release verification update
   AR's configured pack version to 5.
4. Preserve all research ledgers for future exact identity verification.

The package report is deliberately QA-only until these checks are completed.
