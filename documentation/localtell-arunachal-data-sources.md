# Arunachal Pradesh — data sources, downloads and verification

Checkpoint: **27 December 2026**. The live AR manifest was verified at version 5 following publication; version 4 was a tested local intermediate only. See the [published checkpoint](localtell-arunachal-geographic-enrichment.md) and [v3 backup release](https://github.com/actionanand/localtell-data/releases/tag/india-ar-baseline-v3). This inventory records the resources used in the LocalTell Arunachal Pradesh English-name correction (v3 → v4) and the subsequent v5 geographic enrichment and fallback review. It lists historical download locations and recorded snapshot checksums, not a guarantee that external downloads will remain available. No personal workstation paths, credentials or raw third-party data are included.

See the [complete administrative-area coordinate register](localtell-arunachal-administrative-fallbacks.md), the [name correction guide](localtell-arunachal-name-review.md) and the [geographic enrichment guide](localtell-arunachal-geographic-enrichment.md) for the decisions, thresholds and detailed results.

## 1. Sources successfully obtained and used

| Source | Where to obtain data | What we used it for |
| --- | --- | --- |
| LocalTell published AR pack (original OSM-derived baseline) | [Release](https://github.com/actionanand/localtell-data/releases/tag/cell-data-v3), [AR.db.gz](https://github.com/actionanand/localtell-data/releases/download/cell-data-v3/AR.db.gz), [manifest](https://github.com/actionanand/localtell-data/releases/download/cell-data-v3/manifest.json) | Preserve original IDs, English names, coordinates and geometry. Match existing rows and use stored administrative polygons. The release tag stays the same across per-pack versions; check the manifest for the actual version. |
| OpenStreetMap | [Map](https://www.openstreetmap.org/), [Overpass API](https://overpass-api.de/api/interpreter), [OSM object/history API](https://api.openstreetmap.org/api/0.6/) | Check original place objects, name tags, English aliases, feature types and object history, rather than guessing names. OSM-derived sources are not independent corroboration of one another. |
| PMGSY / GeoSadak, Ministry of Rural Development | [Official rural connectivity data](https://geosadak-pmgsy.nic.in/OpenData), [DataMeet mirror](https://github.com/datameet/pmgsy-geosadak/blob/master/data/Habitation/ArunachalPradesh.zip), [Download ArunachalPradesh.zip](https://raw.githubusercontent.com/datameet/pmgsy-geosadak/master/data/Habitation/ArunachalPradesh.zip) | 5,205 habitation points (2022). Main source of candidate settlement coordinates, supported by LGD and other references. |
| Local Government Directory (LGD) | [Government LGD](https://lgdirectory.gov.in/), [Snapshot mirror](https://ramseraph.github.io/opendata/lgd/), [Download pinned village Parquet](https://ramseraph.github.io/opendata/lgd/data/villages.ca1bdce689c60c25.parquet) | Registered village names, codes, administrative membership and inhabited-village screening. December 8, 2026 snapshot. A roster is not a coordinate source. |
| Survey of India (SOI) village polygons | [National Water Data Portal archive resource](https://nwdp.nwic.gov.in/dataset/village-boundary/resource/e47e23ab-7f6a-432a-8218-aa7e778e170c) | Previously obtained Arunachal archive, 5,803 features (5,799 usable polygons), 5,615 named polygons. Cross-check village-code containment, proximity and conflicting polygons. Source CRS EPSG:7755 transformed for comparison. Many containing polygons lacked usable names; containment alone was not treated as identity. |
| SOI village-point snapshot (separate from polygons) | [Mirror release](https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/villages), [Download SOI_VILLAGE_POINT.geojsonl.7z](https://github.com/ramSeraph/indian_admin_boundaries/releases/download/villages/SOI_VILLAGE_POINT.geojsonl.7z) | 576,430 India records including 3,424 Arunachal points. Cross-check name, code, proximity and administration, and screen new candidates. This point archive contains Arunachal even though the LGD polygon product does not. |
| Overture Maps — Places and Divisions | [Python download CLI](https://docs.overturemaps.org/getting-data/overturemaps-py/), [division schema](https://docs.overturemaps.org/schema/reference/divisions/division/) | Downloaded 15,761 Places and 3,394 Divisions for the review bounding box. Check point leads, conflicts and duplicate names; no wholesale import of Overture coordinates or hierarchy. Filter non-Indian records; many Indian division records derive from OSM. |
| GeoNames.org | [Gazetteer](https://www.geonames.org/), [Download India IN.zip](https://download.geonames.org/export/dump/IN.zip) | Additional name and coordinate corroboration. Latest India snapshot contained 451 filtered Arunachal populated-place points; no new eligible matches in the December 27 follow-up. Do not confuse this with NGA GNS. |
| UDISE+ school GIS (Ministry of Education) | [UDISE+ portal](https://www.udiseplus.gov.in/), [third-party mirror](https://github.com/DavidChristopherNelson/india-school-coordinates), [Download v1.0 schools_india_with_coords.csv.gz](https://github.com/DavidChristopherNelson/india-school-coordinates/releases/download/v1.0/schools_india_with_coords.csv.gz) | School-name and village-code context; 4,266 Arunachal records, 2,720 usable coordinates in the targeted pass. A school coordinate is not a village centre. No raw school data or school point coordinates imported into the final labels. |
| TRAI / DoT telecom village coverage list | [22 September 2023 recommendations, PDF](https://trai.gov.in/sites/default/files/2024-09/Recommendations_23092023.pdf), Annexure II, PDF pages 137–275 | 2,834 Arunachal entries; 2,015 with usable names and coordinates. Corroborated 17 additional previously registered PMGSY points, not new TRAI coordinates. Use references and derived distances only; do not redistribute the annexure. |

### Recorded source fingerprints (SHA-256)

These checksums identify the historical inputs, not whatever version a mutable download URL may serve later. In particular, the GitHub release asset URL currently points to a per-pack version governed by its manifest; it cannot be used to retrieve v3 once that asset is replaced. Retain pinned historical evidence separately if needed.

| Snapshot/artifact | SHA-256 |
| --- | --- |
| Original AR v3 archive (historical) | `e2d5c185cf142b2459633d3692a91cf8a7f861b65ba04f4059816ba3fc42fab1` |
| AR v4 logical contents used for enrichment | `b54f22654c02ecbcc9ce382ab5edb4841861ad4df876de74687e02142bdc7d92` |
| PMGSY ArunachalPradesh.zip | `c5dddd6ae35f7d46647576b58d332ecff92a9a4bec87eeef6da08231b738f792` |
| LGD village Parquet | `ca1bdce689c60c251a34f59e7a52c53098552d16ce57239a47e8a63a05dd018c` |
| SOI village polygon ZIP (original reviewed download) | `1eaa54b0b4e2ec9813d569d1ef50de98dd89ed9a38d4f25a63b03b1dd32a02db` |
| SOI village-point archive | `e09ce17545cf0a546ca7523c44ca0e245a69b5be8592f62f9fc3fb4c40a6651e` |
| SOI filtered Arunachal point GeoJSONL | `b23d346138ea3733d001b851d2f6fffed97a42d44e3d122c6b9388fa90393043` |
| Overture Places GeoJSON | `dcf27c8f18e161e810609860c8b2779a29c8bc3039b3814b9524a33d205ad692` |
| Overture Divisions GeoJSON | `49e195d859648056025654fab336ff98c5fc6c36d186b9db9c320d033d6bee3a` |
| GeoNames India ZIP (26 December 2026 snapshot) | `be0baa789c9179335203aa5db6e3c3050efbdbb96b3e3da94d1f9de37ce4b471` |
| UDISE+ school mirror archive | `2b9bf4940da8f1a376c8a01f6f3c697ee0acb386eec24af6c9a90e07bea2b6fc` |
| TRAI PDF | `e94b28999b4b52545389ea5ae216a4da96f29aaa1cf91c33e7af5f3043e31528` |

The originally reviewed Survey of India polygon archive is identified by its recorded checksum. A later supplied ZIP has a different archive checksum; do not substitute it as the pinned input just because its title is similar. Verify the extracted feature contents separately if the original archive is unavailable.

### Download and storage procedure

Use one temporary review directory with sufficient free disk space. Download only the sources needed for the next review; do not download all of India again if a pinned subset is already available. Use the direct asset links in the table and verify SHA-256 before using a source. For SOI polygons, use the National Water Data Portal resource page rather than guessing a download endpoint.

For Overture, the same scoped CLI download was used for both layers (bounding box in longitude, latitude order):

```bash
overturemaps download --bbox=91.56173,26.84522,97.32614,29.30298 \
  -f geojson --type=place -o ar-overture-places.geojson
overturemaps download --bbox=91.56173,26.84522,97.32614,29.30298 \
  -f geojson --type=division -o ar-overture-divisions.geojson
```

The bounding box includes areas outside Arunachal Pradesh; apply actual state-polygon containment, feature types, name and country filters. The CLI output can change with Overture releases, so compare the snapshot hash. See the historical guides for pinned reviewer/staging commands and the ordered dependencies. Keep reviewed JSON/CSV decision registers and verification reports in the repository; keep bulky original archives, virtual environments and generated databases outside it. Never remove pending records from the committed ledger when cleaning temporary downloads.

## 2. Interactive maps and manual verification

These were visual or reverse-address investigations, not bulk geographic datasets for importing into LocalTell.

| Resource | URL | Use and limitation |
| --- | --- | --- |
| BharatMaps (NIC, Government of India) | [Open BharatMaps](https://bharatmaps.gov.in/BharatMapsMVC/Home/Map) | Search known place names and compare map labels in the vicinity of the original point. Record candidate name, administrative context, reference position/scale and evidence. The map's own disclaimer describes village/LGD names as informational. |
| Bhuvan 2D (ISRO/NRSC) | [Open Bhuvan](https://bhuvan-app1.nrsc.gov.in/bhuvan2d/bhuvan/bhuvan2d.php) | Search original latitude,longitude, zoom, compare map and hybrid view and inspect reverse-address results. School or road labels indicate possible context, not proof of village identity. SkyDive and manual screenshot sessions supplied the observations recorded in the review ledger. |
| Movable Type geohash tool | [Geohash converter](https://www.movable-type.co.uk/scripts/geohash.html) | Decode BharatMaps cursor geohashes to approximate coordinate bounds and compare distance. It provides coordinates for a code, not an independent name source. |

Google Maps was discussed as an additional potential reference. No Google Maps bulk download or independently verified Google dataset is recorded as an input for this candidate.

### Additional government and individual-name references

- [Census of India / NADA](https://censusindia.gov.in/nada/), including the [Papum Pare 2011 District Census Handbook](https://censusindia.gov.in/nada/index.php/catalog/180/download/370/DH_2011_1204_PART_A_DCHB_PAPUM_PARE.pdf#page=165) and [2011 village roster](https://censusindia.gov.in/nada/index.php/catalog/6441/study-description): official/historical village spellings, census codes and village lists. Historical districts may differ from current LGD.
- [Upper Subansiri village directory](https://uppersubansiri.nic.in/village-panchayats/), [Dibang Valley village/panchayat directory](https://dibangvalley.nic.in/mipi-anini-alinye-panchayat/), [Dibang Valley school directory](https://dibangvalley.nic.in/public-utility-category/schools/), [Itanagar district context](https://itanagar.nic.in/about-district/): local names and administrative context.
- Arunachal Pradesh government [January 2026 Gazette](https://printing.arunachal.gov.in/uploads/pdf/69e9c24482b1f_1776927300.pdf#page=14), [district reorganisation Act](https://printing.arunachal.gov.in/uploads/pdf/69dc989d61038_1776064669.pdf#page=3), [Gazette reference for Tapo](https://printing.arunachal.gov.in/uploads/pdf/6a21264300bff_1780557379.pdf#page=101), and [state planning order supporting Talomriktak](https://www.arunachalplan.gov.in/wp-content/uploads/2026/03/Horticulture-Order-for-additional-allocation-of-Rs.-55.00-lakh-during-CFY-2025-26.pdf): corroboration of particular names or reorganised administrative areas.
- Individual historic OSM names were also checked against the specific historical/official references described in the [name-review guide](localtell-arunachal-name-review.md), including IWAI/CWC, FNVA, historical expedition and ICAR evidence when applicable. These are not a complete state-wide coordinate dataset.

## 3. Attempted sources — unavailable or incomplete

| Resource | URL | Outcome |
| --- | --- | --- |
| SOI online Village Boundary Database | [Product catalog](https://onlinemaps.surveyofindia.gov.in/Digital_Product_Show.aspx) | Product OVSF/-/10 (shapefile/geodatabase), selected Arunachal Pradesh / All Districts; portal reported product unavailable. This was not the source of the earlier NWDP polygon archive. |
| LGD/BharatMaps village polygon mirror | [Indian administrative boundaries village release](https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/villages) | Release explicitly lists Arunachal Pradesh as missing from the LGD village polygon layer. The separate SOI point archive in section 1 was successfully used instead. |
| NGA Geographic Names Server (GNS) | [Country archives](https://geonames.nga.mil/geonames/GNSData/), [India.zip](https://geonames.nga.mil/geonames/GNSData/India.zip) | Download failed with connection reset. No GNS dataset was reviewed or imported. GeoNames.org was downloaded separately. |

## 4. How we improved the map

1. Audit original AR names; retain existing English names verbatim and original IDs and coordinates. Repair 240 district assignments using matching administrative geometry, and document the separately reviewed conflicting district boundary removal.
2. For exact name corrections, verify original OSM feature identity and Indian/local official references. Use government village names in English, not guessed romanisations of Chinese names.
3. For additional habitation points, first match PMGSY coordinates with unique inhabited LGD village names and codes; require current administrative containment, screening for duplicate names/coordinates, and other corroboration. Do not use nearest points alone to rename a record.
4. Further screen the 1,589 experimental additions against SOI polygons, SOI points, school contexts, TRAI, GeoNames and Overture. Only 225 additional places are in the latest conservative review: 223 PMGSY register points and 2 separately corroborated SOI/PMGSY villages. The original 1,589-point experiment is not the release candidate.
5. For unresolved identities, an explicitly approximate nearby name can be shown after corroboration, primary-reference distance within 150 m and matching administration, without claiming an exact identity. A distant, conflicting or type-mismatched source is held. Where no sufficiently corroborated named settlement is identified, show the unique stored administrative circle using the explicit `Administrative area: ` prefix.
6. Verify all old rows, coordinate lookup results, geometry, SQLite integrity, spatial indexes and schema. Keep all unresolved original identities and source decisions in the review ledgers. Check attribution, source permissions and release readiness before packaging or changing a published manifest.

Latest review: **2,786 records** (2,581 ordinary named, 32 approximate, 173 administrative fallback). There are zero unavailable-name placeholders, but all 205 original unresolved settlement identities still need exact verification. All 2,563 settlement-coordinate checks passed and 176 newly relabeled records return their own row. The [full coordinate register](localtell-arunachal-administrative-fallbacks.md) documents every administrative fallback.

## 5. Attribution and publication considerations

- OSM attribution and [ODbL information](https://www.openstreetmap.org/copyright); track provenance rather than assuming Overture-derived OSM names are independent.
- PMGSY Rural Connectivity Datasets (2022), Ministry of Rural Development, [Government Open Data License – India](https://data.gov.in/government-open-data-license-india), as recorded in the prior source review. Credit DataMeet for the mirror.
- GeoNames: [source and attribution](https://www.geonames.org/), CC BY 4.0 as recorded in the review.
- Overture: [attribution and licensing](https://docs.overturemaps.org/attribution/) vary by upstream source. Retain source IDs where available.
- SOI point mirror listing states CC0, but verify underlying source provenance and redistribution terms. Review SOI/NWDP archive terms and applicable conditions before redistribution.
- LGD is administrative roster corroboration; retain source/version and check terms for the chosen mirror. The UDISE+ coordinate mirror is contextual; its redistribution permissions are not assumed.
- [TRAI website policy](https://www.trai.gov.in/website-policy) is recorded for reproduction restrictions; the reviewed candidate uses existing permitted reference coordinates and derived comparison evidence instead of reproducing the annexure. Bhuvan/BharatMaps map observations are contextual evidence only; no raw map imagery or bulk data is included.

This is a documentation checkpoint, not a license grant, field survey or release authorization. Source rights and source independence still require confirmation where noted, and no independent on-device test is recorded. AR v5 was published and the archive and manifest were re-downloaded and compared by the maintainer. The v3 backup and other packs are preserved.
