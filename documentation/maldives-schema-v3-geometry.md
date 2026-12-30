# Maldives: complex administrative boundaries in schema-v3

**Status:** Pinned production-builder candidate implemented and locally verified. Full native-name review, Android device validation and publication are pending.

## Executive summary

Maldives is not incompatible with LocalTell's SQLite schema-v3. The current data preparation pipeline deliberately rejects administrative multipolygons with inner rings because the installed client encodes each geometry row as a single closed ring. This protects users against incorrect administrative membership.

The reviewed Malé Atoll relation contains four holes matching Malé City's four exterior rings. An exact, hole-preserving decomposition can represent the same atoll as 980 simple polygons in existing geometry rows. The independently rerun proof confirmed geometrical equality, zero symmetric-difference area and zero area overlap with the capital. The follow-up implementation (section below) preserves the database schema, existing country packs, catalog and Android application.

![Conceptual comparison of a solid boundary, boundary with a hole, and equivalent simple polygons](images/schema-v3-hole-concept.svg)

## 1. What schema-v3 stores

Schema-v3 is LocalTell's offline geographic SQLite contract. It is independent of the Android API version and OpenStreetMap's format. GNSS coordinates can be resolved using locally installed packs without a network connection.

| Table | Role |
| --- | --- |
| `pack_meta` | Schema version, pack identity, country/region, source and other metadata |
| `place` | A named settlement or administrative region, its representative coordinates and hierarchy |
| `place_geometry` | Closed exterior polygon rings, linked by `place_id` to a single place |
| `place_geometry_rtree` | Bounding box for each geometry ID, allowing spatial candidate filtering |

A place may have no polygon (a point-only settlement), one ring or several exterior rings. Each ring is serialized as semicolon-separated latitude/longitude pairs; the stored form does not distinguish a hole from a filled polygon. Merely inserting an inner ring as another geometry row would therefore be incorrect.

```mermaid
erDiagram
    PACK_META {
        TEXT key PK
        TEXT value
    }
    PLACE {
        INTEGER id PK
        TEXT name
        TEXT place_type
        TEXT admin_level
        REAL latitude
        REAL longitude
    }
    PLACE_GEOMETRY {
        INTEGER id PK
        INTEGER place_id FK
        TEXT geometry
    }
    PLACE_GEOMETRY_RTREE {
        INTEGER id
        REAL min_lat
        REAL max_lat
        REAL min_lng
        REAL max_lng
    }
    PLACE ||--o{ PLACE_GEOMETRY : has
    PLACE_GEOMETRY ||--|| PLACE_GEOMETRY_RTREE : indexed_by_id
```

The RTree relationship is an ID correspondence, not an additional SQLite foreign-key constraint. The diagram lists the principal fields, not every column. Country-specific hierarchy fields and pack metadata remain unchanged.

### Offline lookup

```mermaid
flowchart TD
    A["Current GNSS coordinate"] --> B["RTree: find candidate administrative rings"]
    B --> C{"Inside the installed pack extent?"}
    C -->|No| D["Outside pack: no match"]
    C -->|Yes| E["Find candidate settlement geometries"]
    E --> F{"Point inside a settlement polygon?"}
    F -->|Yes| G["Choose by existing locality priority"]
    F -->|No| H["Nearest eligible settlement fallback"]
    G --> I["Return name and hierarchy"]
    H --> I
```

The index narrows candidates by bounding box; point-in-polygon checks decide membership. The administrative extent is a gate, not itself a displayed settlement. A fallback must not incorrectly turn water into a nearby island or treat a capital-city coordinate as belonging to the surrounding atoll. This is especially important for Maldives' island geography.

## 2. Discovery and root cause

The WSL2 discovery report identified 21 ISO-coded administrative pack candidates (20 passed ring assembly and one was rejected). It also identified seven level-8 lower-level candidates with geometry and representative-point parent assignments. Those seven candidates are not proof of full island or district coverage.

| Identity | OSM relation | Level | Observation |
| --- | --- | --- | --- |
| Malé Atoll (`MV-26`, also called Kaafu) | [6599423](https://www.openstreetmap.org/relation/6599423) | 4 | One exterior ring and four inner rings |
| Malé City (`MV-MLE`) | [6599336](https://www.openstreetmap.org/relation/6599336) | 4 | Four exterior rings, exactly the four excluded city areas |

The two source relations use the same **14 OSM member ways** for the atoll holes and capital exteriors. Keeping those exclusions is essential.

The existing strict collector in [build_country_geographic_pack.py](../scripts/countries/build_country_geographic_pack.py) deliberately rejects a relation with an inner-ring member:

```text
inner rings unsupported by schema-v3
```

This is a conservative guard, not a corrupt map download or an Android incompatibility. A source geometry hole represents territory that belongs outside that polygon. It must never be filled, stored as a separate filled ring, or removed from the input merely to make the builder succeed.

```mermaid
flowchart TD
    A["OSM Malé Atoll relation"] --> B["Outer ways"]
    A --> C["Inner ways: four excluded areas"]
    D["OSM Malé City relation"] --> E["Four exterior rings"]
    C <-->|"14 identical ways"| E
    B --> F["Original atoll polygon with holes"]
    C --> F
    F --> G{"Current strict builder supports inner rings?"}
    G -->|No| H["Reject and report geometry issue"]
    H --> I["Hold this pack for review"]
```

![Actual Malé Atoll and capital geometry from the pinned extract, with triangulation and capital exclusions](images/maldives-male-atoll-geometry.svg)

The source-derived diagram uses longitude/latitude coordinates, not a distance-preserving projection. The orange areas are the capital's excluded areas, not 980 different regions. The figure is not intended for navigation.

## 3. Experimental resolution: constrained triangulation

The experiment assembles complete source ways into closed rings and creates a polygon with its actual holes. A constrained Delaunay triangulation produces hole-free polygons whose union equals the original shape. Every resulting ring can be represented using the current schema-v3 geometry format.

**Why constrained rather than unconstrained triangulation?** The source exterior and hole edges must remain constraints. Filling an outer envelope or triangulating vertices without respecting those edges can cover an excluded area. The experiment does neither.

```mermaid
flowchart TD
    A["Reviewed PBF and pinned SHA-256"] --> B["Match relation IDs and collect all member ways"]
    B --> C{"Complete, unambiguous closed rings?"}
    C -->|No| X["Fail closed: review source"]
    C -->|Yes| D["Validate outer polygon and four holes"]
    D --> E["Constrained triangulation"]
    E --> F{"All pieces valid; no holes?"}
    F -->|No| X
    F -->|Yes| G{"Union equals source; no area overlap with city?"}
    G -->|No| X
    G -->|Yes| H["Proven equivalent hole-free rings"]
    H --> I["Proposed production: same place ID, separate geometry rows"]
    I --> J["Existing RTree indexing and offline lookup"]
```

The last two nodes describe the proposed production integration, not an already published implementation.

### Geometry proof results

The read-only verification was rerun against the exact user-discovered snapshot:

| Check | Result |
| --- | --- |
| Source size | 3,724,823 bytes |
| Source SHA-256 | `36f8145e4cd02d30493a35c84a37eb3971b1a1a3751f913582a2fb5cd83c12d9` |
| Atoll exterior / inner rings | 1 / 4 |
| Capital exterior rings | 4 |
| Shared member way IDs | 14; exact set equality |
| Hole-free pieces | 980 |
| Geometric union equals source | True (topological equality) |
| Symmetric-difference area | 0.0 square degrees |
| Area overlap with Malé City | 0.0 square degrees |
| Proof tools | Shapely 2.2.0 / GEOS 3.14.1 |

The zero-area results use the source's planar longitude/latitude geometry, not a square-kilometre area calculation. Shared boundary lines may still touch; a zero-area intersection does not establish how the client treats every point exactly on a shared edge. Numerical precision and boundary semantics need runtime regression tests.

The experimental collector also completed assembly for all 21 coded Maldives pack candidates when the reviewed relation was opted into hole decomposition. This was an experimental source-level scan, not a complete build, publication, or Android benchmark.

### Reproduce the geometry proof in WSL2

The [read-only verification example](examples/verify-maldives-inner-rings.py) is separate from the production build. It fails if the map has changed, the relation identities differ, a source ring is incomplete, or the resulting pieces do not cover the original region exactly. It does not write databases, modify the downloaded PBF, update catalogs or publish anything.

Run from the repository root, using the already downloaded, pinned Maldives source:

```bash
conda activate wsl2
python -m pip install 'shapely>=2.1,<3'
python documentation/examples/verify-maldives-inner-rings.py \
  "$HOME/localtell-osm-work/countries/maldives/source/maldives-latest.osm.pbf"
```

The existing country-pipeline dependency `osmium` must also be installed. Shapely is needed for this diagnostic example; no new Android dependency is required. The tested piece count derives from the pinned snapshot and tool versions; a different triangulation library version may choose a different equivalent triangulation. Exact topological equality and no area overlap are the important checks.

## 4. Production integration and backward compatibility

The proposed production change should:

1. Be strict and opt-in for individually reviewed relation identities, bound to a verified source snapshot.
2. Collect both outer and inner ways only as needed and fail when rings are incomplete, invalid, or ambiguously owned.
3. Verify the union of hole-free pieces and reject invalid, overlapping or incomplete output.
4. Encode each piece as a single `place_geometry` row linked to the **same** administrative `place.id`, and create the corresponding RTree entries.
5. Preserve the ISO identity, administrator name, hierarchy, representative coordinate and existing geometry precision; verify again after serialization.
6. Leave other relations, the India pipeline and existing country packs unchanged by default.

```mermaid
flowchart LR
    A["One place: MV-26"] --> B["Ring 1"]
    A --> C["Ring 2"]
    A --> D["..."]
    A --> E["Ring 980"]
    B --> F["RTree entry 1"]
    C --> G["RTree entry 2"]
    E --> H["RTree entry 980"]
    F --> I["Existing client lookup"]
    G --> I
    H --> I
```

### Impact assessment

| Component | Expected impact and verification |
| --- | --- |
| SQLite database schema | No new columns or tables proposed; schema-v3 remains |
| Android application | No client migration expected, but verify the installed client against the final pack and new country/catalog metadata |
| India, Sri Lanka, Nepal | Their published artifacts remain unchanged; test shared builder regressions before deploying any production change |
| Offline lookup | Existing spatial index should limit candidate polygons; validate point-in-ring behavior across shared triangulation edges and city/atoll borders |
| Maldives DB size | More geometry and index rows; actual compressed/uncompressed sizes and load times must be measured |
| Build process | Extra triangulation dependency and CPU time for opted-in geometry; not an operation performed each time the Android app runs |

There is **no measured Android performance result yet**. It would be inaccurate to guarantee zero performance impact before benchmarking. Test cold/warm lookup latency, memory, installation time and file sizes on representative Android devices; compare with the existing country packs. Check the union of serialized geometry and ensure interior city, atoll, shared edges, island and outside-country coordinates behave correctly.

## 5. Native names and Maldives coverage

The initial strict source scan selected only **42 eligible settlement records** across the 21 coded pack candidates (not 42 complete islands or 42 verified unique destinations). The source also includes **89 named `place=island` objects** and **603 named `place=islet` objects**. These counts are OSM objects, not unique or necessarily usable places. Nodes/ways/relations may describe the same island; names and geometry must be audited before inclusion. Unnamed objects, generic labels, duplicates, foreign features and irrelevant points should not be blindly imported.

Recommended policy:

- Prefer source-backed authentic Latin-script spellings for the canonical display when available; record native Dhivehi labels for future localized-name support.
- Review legitimate named inhabited, resort and uninhabited islands as geographic localities, not automatically villages or towns. Preserve their identity and source tagging in review records.
- Do not turn an unrelated nearest settlement or an arbitrary offshore coordinate into an island label. Check water/fallback behavior, including islands missing from the current extract.
- Keep a province/atoll mapping distinct from the locality name, and do not confuse Malé city with Malé Atoll.
- Provide Dhivehi, Tamil and Sanskrit localization only through appropriate reviewed name assets and client support. This geometry experiment does not itself add those languages.

Examples of source place names: Malé, Hulhumalé, Thulusdhoo, Dhidhdhoo and Fuvahmulah. These are local geographical names in Latin script; showing an authentic Dhivehi-script name is a separate localization requirement.

## 6. Findings from other country discovery reports

The user-provided discovery ZIP contains summaries for four countries. The following counts refer only to country-coded top-level administrative candidates, not a complete verified administrative census.

| Country | Coded candidates | Assembled in original discovery | Blocking top-level issue |
| --- | ---: | ---: | --- |
| Maldives | 21 | 20 | Malé Atoll, inner rings |
| Bhutan | 20 | 19 | Chukha, missing or open outer rings |
| Pakistan | 7 | 6 | Sindh, inner rings |
| Bangladesh | 8 | 8 | None at top level |
| Total | 56 | 53 | Three |

Sindh may benefit from the same reviewed, hole-preserving approach, but needs independent evidence and tests. Chukha needs inspection of missing or ambiguous source members; triangulation cannot repair an incomplete boundary. The discovery reports also include lower-level and foreign-country candidate errors, which are not automatically defects in the target country's data. In particular, country extracts can include partial neighbouring boundaries.

Do not force-close incomplete geometry, change disputed boundaries or alter existing Indian pack coverage from discovery alone. Final country configuration, hierarchy and source identity review must precede individual candidate builds.

## 7. Release gates

- [x] Source download verified and pinned by SHA-256.
- [x] Malé Atoll and Malé City source identity and shared ways confirmed.
- [x] Read-only decomposed geometry equivalence and city exclusion proved.
- [ ] Complete production builder integration with opt-in safeguards and regression tests.
- [ ] Validate serialized pieces, RTree integrity, membership and shared-edge behavior.
- [ ] Audit island data coverage, canonical names and lower-level hierarchy.
- [ ] Build and validate all approved geographic packs; run curated coordinate smoke tests.
- [ ] Benchmark Android lookup, installation and resource use; verify new pack/catalog compatibility.
- [ ] Prepare reviewed language sidecars as applicable; verify independent download checksums.
- [ ] Publish only after review and update the country catalog separately.

**Publication status:** No Maldives pack or catalog has been published by this documentation update. Existing India, Sri Lanka and Nepal packs are unaffected.

## Source attribution and related documentation

- [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0.
- [Geofabrik public Maldives extract](https://download.geofabrik.de/asia/maldives.html); the verified PBF snapshot identity is recorded above. The moving latest download may subsequently differ.
- [Malé Atoll OSM relation](https://www.openstreetmap.org/relation/6599423) and [Malé City OSM relation](https://www.openstreetmap.org/relation/6599336). Live OSM relations may change; the geometry verification and illustration use the pinned source.
- [Current LocalTell geographic pack contract](../README.md).
- [Country boundary builder](../scripts/countries/build_country_geographic_pack.py) and [schema-v3 lookup test utility](../scripts/test_locality_lookup.py).
- WSL2 discovery reports supplied by the maintainer in `localtell-country-discovery.zip`. The full raw PBF and private working output are intentionally not committed here.

## Production-builder follow-up

The reviewed source is SHA-256 `36f8145e4cd02d30493a35c84a37eb3971b1a1a3751f913582a2fb5cd83c12d9`.
Only relation 6599423 / MV-26 is opted in by the pinned Maldives config.
Other relations still follow the existing strict validation, including rejection of unreviewed holes.

The original 980-triangle proof had 11 misses at 2,949 sampled internal triangle seams under the current ray-casting predicate. The production candidate merges adjacent triangles where the union remains a simple polygon and adds same-place seam guards across remaining partition edges. Five partition rings and eight guards are stored (13 rings total). This intentional overlap is within one logical administrative place, not between the atoll and capital. The serialized ring union is exactly equal to the original source polygon and its intersection with the capital has zero area. The RTree plus Python implementation of the existing lookup predicate passed all 2,949 interior seam samples; four capital polygon interior samples were correctly excluded from MV-26. This is not an Android performance benchmark or a mathematical proof of floating-point behavior at every possible boundary coordinate.

```mermaid
flowchart TD
    A[Exact pinned OSM source] --> B[Assemble outer and inner rings]
    B --> C{Explicitly reviewed relation?}
    C -->|No| D[Existing strict geometry rules]
    C -->|Yes| E[980 constrained triangles]
    E --> F[5 hole-free partition rings]
    F --> G[8 same-place seam guards]
    G --> H[13 ordinary schema-v3 geometry rows]
    H --> I[Verify serialized union, city exclusion and coordinate lookup]
    I --> J[Review-only candidate, not catalog activation]
```

### Coverage and naming

The pinned source contains 693 island/islet objects with at least one reviewed naming tag. Of these, 656 source-backed island/islet candidates were added as existing `locality` rows; 33 need source-name review (native-only, generic or commercial-only), two have invalid or cross-pack geometry, one is missing an eligible feature, and one is a duplicate same-name geometry/contained point. See [object-level audit](reviews/maldives-island-review.tsv). The 21 databases contain 726 place rows (28 administrative, 698 settlement/locality rows). The seven mapped lower-level boundaries are **not** a complete verified lower-level hierarchy. Two existing settlement labels, `Staffarea` in MV-00 and MV-04, also need review. No invented Roman spellings or automatic Tamil/Sanskrit labels were introduced. A Latin spelling from OSM is source-backed, not necessarily independently attested as an official name.

### Independent candidate checks

| Check | Result |
| --- | --- |
| Country packs / DB validation | 21/21 |
| Coordinate smoke tests | 23/23 |
| Interior seam points with RTree and runtime-style ray casting | 2,949/2,949 |
| Capital interior exclusions | 4/4 |
| Gzip archives and manifest SHA-256 | 21/21 |
| New geometry/naming and draft-gate regressions | 5/5 |

Total compressed DB bytes: 392,293. The candidate used Shapely 2.2.0 and osmium 4.4.0 on Linux. Shapely is build-time only; no Android dependency or database schema change. An Android device still needs offline containment, naming, boundary and timing checks, including the Malé City hole. The artifact source is fixed; do not replace the pinned extract with a new latest download without rediscovery and review.

### WSL2 rebuild (no publication)

```bash
cd /mnt/c/AR_Files/code/localtell-data
conda activate wsl2
python -m pip install 'shapely>=2.1,<3'
npm run data:mv:build
npm run data:mv:validate
npm run data:mv:smoke
npm run data:mv:package
npm run data:mv:manifest
```

Reuse the existing PBF and matching MD5 in `~/localtell-osm-work/countries/maldives/source/`. The SHA-256 is enforced by the config. Output DBs and archives are in `output/`; the review manifest and provenance are in `release-test/`. If prior DBs exist, inspect them before rebuilding with `--force`. The manifest is a candidate, not a published release. No country-catalog pointer is modified by these commands.
