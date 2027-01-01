# LocalTell — India and neighbouring-country border evidence audit
**Date:** 2027-01-01 (IST)
**Status:** Review only; no commits, release or catalog activation.
**Suggested repository path:** `localtell-data/documentation/india-border-source-audit.md`

## 1. Decision and scope

Use Survey of India (SOI) official digital administrative boundaries for India's mapping policy; honor legally recognized foreign territory and documented border agreements. Do not equate a source overlap with a sovereign dispute. Separate legal/political reference, data coverage, and GPS uncertainty. Claim/control disputes (e.g., parts of Jammu & Kashmir and Ladakh) are distinct from the resolved Bangladesh enclaves; LocalTell's India-priority policy is a cartographic policy, not a claim of de facto administration. Do not invent settlement names or infer district jurisdiction from nearest neighbours.

The original guard is pinned to the conservative exclusion reference published in `india-territorial-preview-v1`; it was not intended as proof of sovereignty. The newer SOI dataset exposes a genuine error in that mask at Dahagram–Angarpota. It also provides a fresh independent check on the previously prepared neighbouring-country candidates. This is not a worldwide or all-36-Indian-pack reverse-topology audit.

## 2. Historical guard results

| Country | Original failed packs | Point conflicts | Positive-area ring conflicts | Revised candidate under old mask |
|---|---|---:|---:|---|
| BD | BD-B, BD-D, BD-E, BD-F, BD-G, BD-H | 2 | 38 | All except BD-F passed; subsequent enclave-aware review passed its temporary candidate mask |
| BT | BT-12, BT-14, BT-22, BT-31, BT-34, BT-41, BT-43, BT-45, BT-TY | 0 | 9 | 20/20 passed |
| NP | NP-P1, NP-P2, NP-P3, NP-P4, NP-P5, NP-P7 | 3 | 33 | 7/7 passed |
| PK | None | 0 | 0 | Published version 1 passed, 5/5 |

These are stored geometry rows, not independent territorial conflicts. For the revised BD/BT/NP archives, publication is pending. Sources: original WSL reports `report-BD.json`, `report-BT.json`, `report-NP.json` and `audit-*.log` in the user's neighbour-correction input bundle; `india-guard-pk-report.json`; revision-v2 country guard reports; enclave correction review bundle.

## 3. Fresh nationwide SOI state-reference comparison

Inputs: official SOI state layer (40 features, 1,272 polygon components; no validity repairs needed), transformed from its declared CRS to EPSG:4326 with GDAL. Test every stored place point (including administrative representatives) against the state polygons using covers; decode each schema-v3 geometry ring using the existing guard decoder, intersect separately with matching SOI components (STRtree), union intersections within each stored ring and within each pack to avoid counting nested administrative geometries twice. Compute ellipsoidal WGS84 areas using pyproj.Geod. No snapping, buffering, area tolerance, or modifications to source/candidate geometry. This stricter independent diagnostic does not replace a release checksum/integrity and canonical reference guard. Candidate input archives: latest enclave review BD (8), neighbour v2 BT (20) and NP (7), published reviewed Pakistan v1 (5).

| Country | Packs | Points | Rings | Conflicting points | Conflicting rings | Packs with conflicts | Sum of per-pack unique overlap (km²) | Invalid records |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BD | 8 | 5,961 | 378 | 0 | 13 | 4 | 0.220752394 | 0 |
| BT | 20 | 1,213 | 132 | 0 | 2 | 2 | 0.000407402 | 0 |
| NP | 7 | 19,087 | 350 | 0 | 0 | 0 | 0.000000000 | 0 |
| PK | 5 | 30,648 | 1,838 | 0 | 0 | 0 | 0.000000000 | 0 |

Total: 40 packs, 56,909 points, 2,698 rings; zero overlapping points and zero invalid records in this diagnostic; 15 overlapping geometry records across six packs. Areas are per-pack deduplicated, not a globally dissolved area or survey-level precision statement.

### All 15 affected records

| Pack | Geometry ID | Name | SOI state | Overlap (m², approximate) | Witness lat, lon |
|---|---:|---|---|---:|---|
| BD-B | 1 | Chattogram Division | TRIPURA | 82.866 | 23.86795113, 91.23857163 |
| BD-B | 3 | Brahmanbaria District | TRIPURA | 82.866 | 23.86795113, 91.23857163 |
| BD-B | 83 | Chattogram Division | TRIPURA | 82.079 | 23.05614980, 91.53228539 |
| BD-B | 85 | Feni District | TRIPURA | 82.079 | 23.05614980, 91.53228539 |
| BD-F | 1 | Rangpur Division | ASSAM | 385.160 | 25.88092677, 89.84158955 |
| BD-F | 2 | Rangpur Division | WEST BENGAL | 220054.996 | 26.28662166, 88.94258433 |
| BD-F | 5 | Kurigram District | ASSAM | 385.160 | 25.88092677, 89.84158955 |
| BD-F | 6 | Lalmonirhat District | WEST BENGAL | 220054.996 | 26.28662166, 88.94258433 |
| BD-G | 1 | Sylhet Division | ASSAM | 144.314 | 24.95566222, 92.46278262 |
| BD-G | 3 | Moulvibazar District | ASSAM | 54.179 | 24.83016284, 92.25021314 |
| BD-G | 4 | Sylhet District | ASSAM | 90.135 | 24.95566222, 92.46278262 |
| BD-H | 1 | Mymensingh Division | MEGHALAYA | 2.980 | 25.30365861, 89.96657568 |
| BD-H | 5 | Sherpur District | MEGHALAYA | 2.980 | 25.30365861, 89.96657568 |
| BT-22 | 1 | Dagana District | ASSAM | 49.011 | 26.72350924, 89.96694222 |
| BT-34 | 1 | Zhemgang District | ASSAM | 358.391 | 26.77551244, 90.78511722 |

### Unique overlap by affected pack

| Pack | Overlapping rings | Unique overlap m² |
|---|---:|---:|
| BD-B | 4 | 164.945 |
| BD-F | 4 | 220440.156 |
| BD-G | 3 | 144.314 |
| BD-H | 2 | 2.980 |
| BT-22 | 1 | 49.011 |
| BT-34 | 1 | 358.391 |

Interpretation: BD-F is the one substantive known enclave-boundary mismatch in this diagnostic (approximately 0.220055 km² overlaps West Bengal); its additional Assam overlap and the other BD/BT results are small source/serialization discrepancies, many duplicated between region and district rings. They must still be tested and reconciled against the same SOI boundary, not waived or declared territorial disputes without evidence. NP and PK have zero overlaps in this direction against the new official state reference. This does not prove the inverse absence of coverage gaps or resolve international disputes.

## 4. Dahagram–Angarpota, Tin Bigha and West Bengal

Indian MEA 1974 Land Boundary Agreement Art. 1(14) and subsequent lease documentation identify Dahagram–Angarpota as Bangladesh and provide connectivity through the Indian Tin Bigha corridor (perpetual lease; not a territorial cession). 2011 Protocol, 2015 constitutional amendment, and Supreme Court of India, Union of India v. Sukumar Sengupta (3 May 1990), provide legal context. Use the SOI published state boundary as the geometric implementation, independently corroborated by district, subdistrict and village datasets. For a device whose GPS accuracy crosses a boundary, avoid a false country recommendation; the cartographic polygons nevertheless assign every point in the reviewed strip to a country.

| Evidence / measurement | Approximate result |
|---|---:|
| SOI state-level hole | 19.004404 km² |
| SOI district/subdistrict hole | 19.004404 km² |
| SOI village union hole | 19.004442 km² |
| State vs village maximum boundary displacement | 9.55 m |
| State vs village symmetric difference | 831 m² |
| Village hole to exterior boundary minimum distance | 173.20 m |
| Agreement corridor dimensions | 178 × 85 m |
| Earlier three-outline disagreement (union minus intersection) | 2.603928 km² |
| Portion of that disagreement assigned to India by SOI state boundary | 1.334798 km² |
| Portion assigned to Bangladesh by SOI state boundary | 1.269129 km² |
| Unassigned within that disagreement, using the proposed binary mask | 0 km² |
| SOI hole area lying outside all three earlier outlines | 0.166896 km² |
| Original BD-F enclave outline | 18.944069 km² |
| Original BD-F outline outside SOI-selected enclave | 0.220085 km² |
| SOI-selected enclave omitted from original BD-F outline | 0.280421 km² |

The legal assignment reflects official Indian evidence; numerical area comparisons are local estimates (UTM zone 45N in enclave review, WGS84 geodesic in the new diagnostic). Small differences between calculations and geographic source versions are expected. The previous OSM-derived review mask was temporary and is superseded as the recommended boundary by SOI.

**Reverse conflict in both currently reviewed West Bengal V6 archives (legacy and territorial release point to identical bytes):** nine geometry rows overlap the newly selected SOI enclave (IDs 120, 399, 769, 770, 778, 783, 784, 792, 793; West Bengal, Cooch Behar, Mekliganj). Unique overlap ~0.265078 km²; no conflicting place point. Earlier tests against the temporary enclave outline passed but do not settle this new SOI-based reverse conflict. WB must be corrected alongside BD-F; do not merely remove the hole from the guard or clip Bangladesh to the old India mask. Validate that the Tin Bigha Indian corridor remains continuous according to accepted boundary source.

## 5. Source registry

### 5.1 Primary Indian sources

| Resource | Link | Role |
|---|---|---|
| Survey of India, Administrative Boundary Database (ABDB) | https://surveyofindia.gov.in/pages/administrative-boundary-data-base-abdb- | Official state/district/subdistrict digital boundary source |
| SOI ABDB archive | https://surveyofindia.gov.in/documents/State_District_Subdistrict_PAN%20INDIA.rar | Exact primary dataset used; server last-modified 30 Nov 2026; pin archive digest |
| SOI village boundary database | https://surveyofindia.gov.in/pages/village-boundary-data-base-of-entire-india | Independent administrative level corroboration |
| SOI West Bengal village archive | https://surveyofindia.gov.in/documents/WEST_BENGAL.zip | Archive member timestamps Oct 2025; server last-modified Jan 2026 |
| SOI data catalogue | https://surveyofindia.gov.in/UserFiles/files/Vector%20Data%20Catalog%202025%281%29.pdf | Layer coverage and metadata |
| SOI outline maps | https://surveyofindia.gov.in/pages/outline-maps-of-india | General visual cross-check, not fine enclave boundary |
| DST Guidelines on Geospatial Data, 15 Feb 2021 | https://surveyofindia.gov.in/UserFiles/files/document-49301-New%20Guidelines%20on%20Geospatial%20Data.pdf | Clause 8(xiii): SOI standard for Indian political maps; review current applicable publication/licensing terms before distributing derived data |
| MEA Land Boundary Agreement booklet | https://www.mea.gov.in/uploads/publicationdocs/24529_lba_mea_booklet_final.pdf | 1974 agreement Art 1(14), annex III; Tin Bigha lease and 2011 protocol, annex IV/V |
| Original 1974 LBA PDF | https://www.mea.gov.in/Portal/LegalTreatiesDoc/BG74B2547.pdf | Alternate link; direct access not confirmed on this turn, text in official MEA booklet |
| Supreme Court of India judgment | https://api.sci.gov.in/jonew/judis/7513.pdf | Union of India v. Sukumar Sengupta, 3 May 1990, 1990 AIR 1692; enclave sovereignty and corridor lease |
| Constitution of India, India Code | https://www.indiacode.nic.in/bitstream/123456789/16124/1/the_constitution_of_india.pdf | Constitution (One Hundredth Amendment) Act, 2015; LBA constitutional context |
| Census India, Cooch Behar 2011 | https://censusindia.gov.in/nada/index.php/catalog/1332/download/4342/DH_2011_1903_PART_A_DCHB_KOCH_BIHAR.pdf | Historical district evidence; predates 2015, not a final border reference |
| PIB background resource | https://www.pib.gov.in/PressReleseDetailm.aspx?PRID=2353724&lang=1&reg=48 | Additional Indian government context; not geometry evidence |

### 5.2 Bangladesh and corroborative sources

| Resource | Link | Role |
|---|---|---|
| BBS-labelled Patgram Upazila 2022 layer | https://www.arcgisbd.com/server/rest/services/ADB005/CRIIPS/MapServer/122 | Independent-of-SOI source geometry, not definitive sovereignty boundary |
| Exact ArcGIS query | https://www.arcgisbd.com/server/rest/services/ADB005/CRIIPS/MapServer/122/query?where=UPPER(Upazila)%20LIKE%20%27%25PATGRAM%25%27&outFields=Division,District,Upazila,OBJECTID&returnGeometry=true&outSR=4326&f=geojson | Extract Patgram candidates in WGS84 |
| HDX / UN OCHA Bangladesh COD administrative boundaries | https://data.humdata.org/dataset/cod-ab-bgd | BBS-derived administrative geometry, dataset dated 2010, validity checked 2025; CC BY-IGO per metadata; not independent from BBS |
| HDX exact ZIP | https://data.humdata.org/dataset/401d3fae-4262-48c9-891f-461fd776d49b/resource/c7c505f3-2090-4bb8-9820-ba512bf63981/download/bgd_admin_boundaries.geojson.zip | Previously downloaded and checksum pinned |
| Bangladesh LGED Patgram map | https://oldweb.lged.gov.bd/UploadedDocument/Map/RANGPUR/lalmonirhat/patgram/patgram.pdf | Corroborative only; internal-use map, not distributable source geometry |
| Whyte, historical enclave research (2002) | https://pahar.in/pahar/Books%20and%20Articles/Indian%20Subcontinent/2002%20Waiting%20for%20the%20Esquimo--study%20of%20Cooch%20Behar%20enclaves%20of%20India%20and%20Bangladesh%20by%20Whyte%20s.pdf#page=177 | Historical size/context only |
| OpenStreetMap | https://www.openstreetmap.org/copyright | Original locality data/outline source; attribution/ODbL as applicable; not authority on sovereignty |
| Geofabrik | https://download.geofabrik.de/asia.html | Original OSM extract distribution |

BBS-labelled outline area 18.997099 km²; HDX outline 19.073298 km². The two are BBS-derived and should not be counted as two fully independent sovereign sources. They corroborate the enclave, but their boundaries differ from SOI; legal assignment and exact authoritative cartographic choice take precedence over voting between datasets. Direct source links recorded for reproducibility; not every ancillary URL was re-downloaded in the current turn.

### 5.3 Project resources

- https://github.com/actionanand/localtell-data/releases/tag/india-territorial-preview-v1 — original India priority/exclusion and territorial references.
- https://github.com/actionanand/localtell-data/releases/tag/cell-data-v3 — legacy Indian production packs.
- https://github.com/actionanand/localtell-data/releases/tag/cell-data-v3-territorial-v1 — territorial production-format release.
- https://github.com/actionanand/localtell-data/releases/tag/country-pk-v1 — published Pakistan five-pack release.
- https://github.com/actionanand/localtell-data/releases/tag/country-bd-v1 — published Bangladesh eight-pack release; original source for candidate.
- https://github.com/actionanand/localtell-data/releases/tag/country-bt-v1 — published Bhutan 20-pack release; original source for candidate.
- Nepal seven province packs: original manifest and archives in neighbour-correction input `NP/`; use manifest URLs rather than assume a release tag.
- https://github.com/actionanand/localtell-data — guard commit 9aa6c39, `documentation/india-priority-publication-guard.md`, `scripts/countries/check_india_priority_overlap.py`, `scripts/countries/run_india_priority_guard.sh`, `tests/test_india_priority_overlap.py`.
- https://github.com/actionanand/local-tell — captured app revision 16211f1076df08bc103f971be5ec20261ac315cd; bundled boundary/priority/exclusion guard assets, world lookup tests, marine land-water mask and provenance.
- Review inputs: `localtell-neighbour-correction-input.zip`, `localtell-neighbour-border-revision-v2.zip`, `localtell-india-enclave-review.zip`, `localtell-india-enclave-correction-review.zip`; no new release activation in this audit.

### 5.4 Reproducibility checksums (SHA-256)

| Input (observed local path relative to audit workspace) | SHA-256 |
|---|---|
| `indian-source-review/SOI-admin.rar` | `1712d555e8dfcc6fc976deaecf3754a41b46171d14a2fba1368e197110ee9bf3` |
| `indian-source-review/SOI-WEST_BENGAL.zip` | `b3fd5bec4819619ade9826b5f4aad1812cccb232f2f0a31f803ca896f5175f10` |
| `indian-source-review/soi-all-states.geojson` | `7d2fbe4dbd8de33a6fe43bb4f7d5764c331a8cb4ee39153c2fca03c428a68d23` |
| `indian-source-review/soi-State.geojson` | `7928fead8de9c15b3714bacaa2816c02be1b4d26413bced36351bcc611819ce7` |
| `indian-source-review/soi-District.geojson` | `9284dba5c41ea5012f62256c50814e092ea09348b1131c0e7b764311b085a47d` |
| `indian-source-review/soi-Subdistrict.geojson` | `75188dcfb3ac3bb887d638ab093dad4516bf44a6558c165721adcaaae3f4c3b4` |
| `indian-source-review/soi-enclave-hole.geojson` | `e5c169a3ae5412ed21e36ccb69a5311d47d456d3c5ab27f5b399b9d8d2ad0755` |
| `indian-source-review/soi-state-enclave-hole.geojson` | `f7e56bfcda12dc959be21bebf67252c419595943fbe30771f7cac52c7713e242` |
| `indian-source-review/soi-villages-near-enclave.geojson` | `929c917c3f716f3bae799cdcd4e3e5c3b6aa04edf7e75b7c6f4c52cf0c9d3abc` |
| `indian-source-review/soi-conflict-diagnostic.json` | `c4d7d033e86065085e4c5a2c8ce3d148fcb9ee1ed4ef88dea42b5fe50a8c2085` |
| `enclave-independent/bbs-patgram.geojson` | `c693c25869f2b713dd55b8254956a4f0e4e40f8fac3cc478cee543a18740eb84` |
| `enclave-independent/bbs-source-meta.json` | `64a21532b27fd2c6c846a157e4055c2935e8866dac66c8cbc7f4674e8a074d81` |
| `enclave-independent/hdx-bgd.geojson.zip` | `3eb857e41ea4646020d018bb0d4d81d9200541acc672407230cdfa45f326c050` |
| `enclave-independent/hdx-patgram.geojson` | `c5f7aeed324a68213abd413e1abdcdc4f3f64a3ddeee901007f19a6cce796e90` |
| `enclave-independent/hdx-metadata.json` | `8e61a348a13f4ee2f60d7c04309e295e03fa9381f487e2290da853f72c730c41` |
| `enclave-input/reference/india-priority-exclusion.geojson.gz` | `8c78e029ea9d145f25d850cab3f0afd050ee8dc20b443ae9d471a2167fe343b3` |
| `enclave-input/reference/india-territorial-reference.geojson.gz` | `34c88f9a8d142975fff0fc0a640e85ad4851c8a26e367098fc4fed1c8ecd8a30` |
| `enclave-input/legacy/WB.db.gz` | `1e14c8b26490e3299b0c6a730625427fea2b47347beedf4aeb1e2b47ebd2c4d5` |
| `enclave-input/territorial/WB.db.gz` | `1e14c8b26490e3299b0c6a730625427fea2b47347beedf4aeb1e2b47ebd2c4d5` |
| `enclave-review-next/evidence/dahagram-angarpota-candidate.geojson` | `b9ae1b1806f4c2210f6d207ae35ee18b716d579b6fd5a240b41295688d3be167` |
| `neighbour-input/report-NP.json` | `ed063e268b0462706e4e501f41930f3188edc27ba1aa1df09b5a6bd4bec2d9ba` |
| `neighbour-input/report-BT.json` | `c6899e3c6a5e5d2dddf1d6fcc6b4ca1ca8a61a8829baf496de22a153cde199a4` |
| `neighbour-input/report-BD.json` | `7ecc454d34a0a1d06766dd16b65d29df9b64ebc5fb7bde1e0a39121cf81a86a8` |
| `india-guard-pk-report.json` | `e3125c9ecc25787e9bd94e8c8fa0c11b3b4cbead4c8e0f50a55f4a6c84370367` |

All 40 diagnostic archive checksums (same bytes as the inputs audited):

| Pack | SHA-256 |
|---|---|
| BD-A | `cce4b38779357089229324424b0e830b479d6f62653d5609c20806c8f08aa159` |
| BD-B | `4e59efbee171093c7f9980f5ded92363bd1e713ed58e19ba68254cef38f1c7b5` |
| BD-C | `18a2927b03024e2fd850acccddf52e27a17237f2c5450af74c3c0636a43bb038` |
| BD-D | `fefd14180482c911c41eeec23f8432b4dab1be65df29a5308b8cab8b6e11b54e` |
| BD-E | `83a22bcd29200fe88e5580325466fb5f2003ac40134a138b3e9b37636a2f4e70` |
| BD-F | `547cc52888dbdb48b8a8f551380af630f122c125772387ec95ab66cca2093d35` |
| BD-G | `dafe045e9c4010f5c03b0ff387c2c68104667dca5bcf016693e95488bd579ae7` |
| BD-H | `f22929532e87c28a1faeaaf63e06256685d55d2944227bcce9823331eccc8570` |
| BT-11 | `decb37e64c713203d0e3198d7dfd454dc577fb23a1ca783b583ed112d2386927` |
| BT-12 | `4b143c6638650b6c9161af6ffad1fcfafa858c798b5252ce6b734f9879e21d10` |
| BT-13 | `73013e48f638a4f72faebe50a4fe28529000f79e6f30840a61fd8f3cc2e79bd8` |
| BT-14 | `3611e8a15d23c1389cf3950fe7f6c1fb76c7c3a658884af6cbaedf91e26e3def` |
| BT-15 | `a9d7340781d29a1992f71ae4f493751a7878e73b055e3db0b89a1a81e134302e` |
| BT-21 | `5e2626f88d36e8e9ac92e1cee834efbbf5262dabf6435d0ea31e34267c6db999` |
| BT-22 | `a19a3bbddb53d33301c32e31c76d98b0f72e15ba86285fa032e1bf3caab73ac7` |
| BT-23 | `4e552c701b068cc934fd3b71d8bb2fc178ecc6a2ef44253d1113927012d1d7e3` |
| BT-24 | `ddb763c16d31fdab5edbee7ade206c44a2664643b669805b8edd5e397528cbb6` |
| BT-31 | `73765ec047581570759ece9573feaec1fbe13d03f361c95003c9b5412552095e` |
| BT-32 | `e2564f2580601505beb94eed465df950aa62e7648dbdb837bd80043f65c2c0d7` |
| BT-33 | `f5c17e9239869fe893ee615caa446c2b749ee5629048ed5a247fedc7e581cd2b` |
| BT-34 | `24a778e0acd2db707d5f6c8e131cfd211fe591191a1fcd577fc5fb392c14f353` |
| BT-41 | `0638437c409cf545569e48f2ed1cc845e40aa7786e87ea4162f7a3c92cb64f52` |
| BT-42 | `b2488e65129b977a7943ec24fd289b49bdb7f10985fa62be7aa58a0f1f295408` |
| BT-43 | `31f36116295ff68ef8df357e136811a673faedfc5314f43c94bba1b3611eca80` |
| BT-44 | `21d7dfa078101de9a6a80d0fb8958b4927e3eb203552b2d487db5b3e8b8b7642` |
| BT-45 | `79e6bee6da8176beee74e9238cd4a4a09a54e04a5cb8dd359466b7adebbf30bd` |
| BT-GA | `1bbd8c3cce63d39cb97d2c0d874b07ca7344b2bf0cb4932cbd0a4842b5bbaea2` |
| BT-TY | `290026a45f81411396d7cfba3f3fe35a79b4c790c79ddc18f0c765263e2a959a` |
| NP-P1 | `09a5b7c148b39bdc4b6cef8551fe6b1d68803c4b4bf1f65e1dd58c3a56c7b74f` |
| NP-P2 | `6cfadee9d1b70ed3212babd05cc7b3a291fd00c9d448f8e05957f7f630314bf9` |
| NP-P3 | `b2e65742c018f5992d145dd13cc54927c959269f90e7d33e7daafaea53f6869e` |
| NP-P4 | `b481efecfeb4cae037fb6aea556e2baa73c6a6117e510e2ee052f137aa7e7a75` |
| NP-P5 | `a08f1753dcccb1a872635081e31709d3118739ff3d26dd845d901b7e59978a18` |
| NP-P6 | `533a63e17b1c9313c8942c5ab2b174df2a562231e8155bd7d3123eac7a9736b8` |
| NP-P7 | `7471f84c3114ad666372b59a5751255e1545a763f0a0df6f9fa771ff1eef5036` |
| PK-BA | `2e813daf7832b4b90931d2d202ea18038c3d7144c09491c505b012eaabbf17ea` |
| PK-IS | `e16f06ade878034d5f3ca38451b9b165734c98a131a9baf112244bba08320d60` |
| PK-KP | `5ab28f3340c652ab3148dfa68729fb17369d4221dcaf93b5640e39e62a699fec` |
| PK-PB | `45bab431f37579fbb8dbf7a221dda86e32241e01c93a5c9c4a5b2e29ac33e347` |
| PK-SD | `891f98b3ac281d2eeac80cecc60d78b7e675ed4f5d5447998e6f0dc3bd248c0d` |

## 6. Required implementation / publication gates

1. Pin the official SOI archive, extract and validate state/district/subdistrict data and the enclave hole, record transformation and source licensing. Use source version/digest rather than fetching mutable latest data silently.
2. Prepare one shared, versioned India reference plus separately documented disputed-territory policy. Guard both directions: foreign points/rings cannot intersect Indian reference, and Indian points/rings cannot cover recognized foreign territory. Do not silently classify from overlap alone.
3. Correct BD-F and WB together; review BD-B, BD-G, BD-H, BT-22 and BT-34 slivers against official geometry, not an arbitrary tolerance. Verify the corridors, rivers, topology and coordinate witnesses. Quantify residual rounding and assert zero positive overlap after serialization; test boundary-only contact and accuracy-straddling GPS separately.
4. Stable place IDs, names, canonical rows, SQLite integrity, RTree bounds, schema-v3 and archive/manifest checks. Tamil/Sanskrit WB sidecars must be republished for the corrected base version with exact field and ID coverage; preserve existing verified localized names. Do not add fabricated names.
5. Regenerate the Android in-app boundary recommendations, India priority/exclusion guard and world fallback where needed from the same pinned reference. Preserve marine detector behaviour. Include corridor and enclave points, all 15 overlap witnesses, adjacent states, previously corrected territorial coordinates, offline locations with no known locality, and GPS accuracy crossings.
6. Validate all 36 Indian canonical packs in reverse against authoritative relevant foreign boundaries and check state/district gaps; check all active foreign packs against pinned India mask; all country releases to be enabled only after guards and exact asset checksum verification. Bhutan's Haa disputed/source-gap reference needs separate disposition, not silent reassignment. China, Myanmar and Afghanistan require dedicated source/boundary reviews before any release. Maritime delimitation is outside this land-only test.
7. Require Android unit tests, instrumentation/CI on exact release fixtures, compatible English/Tamil/Sanskrit packs, and staged catalog activation gated on compatible app version. Older app versions must not receive incompatible map references.

## 7. Residual risk and limits

- Official state reference is suitable for the selected Indian cartographic policy, but does not certify sub-meter ground accuracy, all localities, or mutually accepted international sovereignty in disputed areas.
- The latest diagnostic is one-way for 40 neighbouring-country packs; reverse review was limited to the two matching WB archives. No nationwide reverse check of all Indian packs, full sovereign-boundary verification for all countries, or new Android build/instrumentation completed.
- The proposed SOI-based correction is not yet generated, merged or activated. Past passing candidate tests do not certify the new geometry. The candidate sets and reference bytes are identified above.
- Preserve legal and source uncertainty transparently; no claim that the whole map is conflict-free yet.
