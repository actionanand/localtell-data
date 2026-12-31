# Worldwide ocean and sea pack (review candidate v1)

## Product contract

One optional worldwide download in LocalTell → More → Offline Data:

**World – Oceans & seas** (English / Tamil / Sanskrit).

It is not a country, state or UT and must not be listed as one. The current
country/base/localized-name catalogs, packs, schema-v3 and territorial guidance
stay untouched. Rivers, lakes, reservoirs, ponds, inland seas and lagoons retain
the existing locality behavior. Never infer marine water from a failed land
lookup. Do not replace a usable land result with sea merely because a user is
near a shore. The first candidate deliberately sacrifices near-shore coverage.

```mermaid
flowchart TD
    A[GPS location and accuracy] --> B[Existing confident land/locality result?]
    B -->|Yes| C[Existing land display]
    B -->|No| D[Installed and verified marine index?]
    D -->|No| E[Existing fallback]
    D -->|Yes| F[Positive seawater polygon and uncertainty margin?]
    F -->|No| E
    F -->|Yes, name approved| G[Named sea or ocean]
    F -->|Yes, name unavailable or ambiguous| H[Generic at sea or ocean]
```

The Android foundation is in
[feature/marine-coastal-location](https://github.com/actionanand/local-tell/tree/feature/marine-coastal-location)
at revision `f4f6b07f89ec38f188bdbf05be6cfe7e3dafa2e1`.
It reads a gzip LTW1 asset and uses a positive-water test, with a
50 m + source allowance + twice GPS accuracy clearance. It rejects missing GPS
accuracy or accuracy >250 m. It currently loads an optional **bundled** asset,
not a remotely downloaded pack. Before production, add a separate marine
manifest reader, Offline Data card, atomic verification/install, update/remove,
and local-file loader. Test downloading and updating on Android, including
background work, corruption and old-install recovery. No current app will
discover this review-only pack automatically.

## Sources and naming

* [OSM full-resolution water polygons](https://osmdata.openstreetmap.de/data/water-polygons.html):
  derived from coastline; 53,339 polygons from 2026-12-30T13:00:00Z.
  Source archive ~913 MB, not a mobile download. Only positive-water evidence
  can create marine coverage.
* [Natural Earth marine areas](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-geography-marine-polys/):
  306 source rows, including seven ocean subdivisions and 266 eligible named
  marine records after excluding rivers, lagoons, reefs, ambiguous estuaries,
  inland seas and unnamed/generic records. These polygons are cartographic
  **name** areas generalized for small-scale mapping, not a precise coastline,
  international boundary, EEZ, navigation or sovereign area.
* Natural Earth ocean mask, minor islands and reefs are additional restrictive
  checks, never positive-water proof by themselves. Selected inland water
  bounding boxes deliberately withhold potentially ambiguous coastal water.
* Wikidata evidence snapshot has 268 distinct entities, 112 Tamil and 10
  Sanskrit entries. Among 266 eligible marine source rows, 108 have Tamil and
  10 have Sanskrit candidates (some rows share an entity). The evidence is
  crowdsourced, not verified attestation.
* 38 priority rows have draft English/Tamil/Sanskrit triplets. The seven ocean
  subdivisions preserve their direction qualifiers. Remaining eligible areas
  receive generic sea/ocean output, because LTW1 Android currently requires
  either all three localized labels or none. See
  [complete inventory](reviews/world-marine-name-inventory.json).
  Sanskrit descriptive renderings and phonetic spellings are **proposals**,
  not historical attestations; review with qualified speakers before release.
  Do not borrow Hindi names or remove distinguishing qualifiers. Future pack
  revisions may add more reviewed names. A later app contract could permit
  language-specific fallback to give full English coverage while other
  languages are reviewed.

### Attribution and license

The derived positive-water pack is subject to the Open Database License
(ODbL 1.0) for OpenStreetMap data. Provide **© OpenStreetMap contributors** and
a link to <https://www.openstreetmap.org/copyright> in app About / Offline Data
and release documentation. Publish the derived database and required notices as
ODbL, not simply under a repository software license. Natural Earth is public
domain; Wikidata name evidence is CC0. See the pinned
[inputs](../config/marine/source-lock.json) for source URLs and hashes.
No OSM archive or production pack is committed to this branch.

## Conservative build

```mermaid
flowchart LR
    A[Full OSM water polygons] --> B[Entire cell covered by a valid positive polygon]
    B --> C[Intersect secondary ocean mask]
    D[Minor islands / reefs / inland exclusion] --> C
    C --> E[Marine name areas; draft localized labels]
    E --> F[Polygonize without expanding cells]
    F --> G[LTW1 gzip + checksum manifest]
    G --> H[Decode and compare raster + reference witnesses]
    H --> I[Review only]
```

Review v1 uses 0.05° cells (~5.6 km north-south; shorter east-west at
higher latitudes). A cell is admitted only if a single valid full-resolution
OSM positive polygon covers its **entire rectangle**. Partial-water cells,
including cells containing even small mapped islands, are withheld. Invalid
source geometries are not repaired into positive evidence. The coarse grid is
an intentional limitation; exact coastal detection, narrow channels, and
small island/atoll waterways require a finer/adaptive conservative grid with
separate review. A 500 m dataset safety allowance is a chosen conservative
policy, not a measured bound on OSM accuracy. Android adds its own 50 m and
twice GPS accuracy. Data gaps, coastline errors and unmatched lagoon/estuary
features can still exist. Do not claim shoreline guarantees. Latitude range
is ±85° and the antimeridian has a conservative seam.

Name geometry is assigned from broad to smaller areas. It never expands
the accepted seawater mask; smaller named water areas may override broad
ocean labels, but are only indicative and do not express political claims.
Unreviewed names fall back to generic. Output contains one gzip LTW1 index,
not a visual raster basemap or country pack. The independent decoder validates
all serialized coordinates, closure, holes, grid references, SHA-256,
and raster equivalence to approved cells.

## WSL2 rebuild

Run on Linux with GDAL Python bindings, NumPy and Shapely. For example,
on a system with Debian/Ubuntu GDAL packages:

```bash
sudo apt install python3-gdal python3-numpy python3-venv unzip
/usr/bin/python3 -m venv --system-site-packages ~/localtell-marine-venv
source ~/localtell-marine-venv/bin/activate
python -m pip install 'shapely==2.2.0'
```

Use the exact downloaded review inputs listed in `config/marine/source-lock.json`.
The OSM URL rolls forward; a newer archive must not be substituted for the
reviewed snapshot. A changed hash requires new coverage and language review.
Extract archives into separate directories matching their zip basename
(the OSM archive already contains its own top-level directory).

```bash
set -euo pipefail
cd /mnt/c/AR_Files/code/localtell-data
INPUT="$HOME/localtell-osm-work/marine/input"
OUT="$HOME/localtell-osm-work/marine/review-v1"
mkdir -p "$OUT"
python scripts/marine/verify_source_inputs.py \
  --inputs "$INPUT" --lock config/marine/source-lock.json \
  --wikidata config/marine/wikidata-marine-labels.json

python scripts/marine/build_water_mask.py \
  --water-shp "$INPUT/water-polygons-split-4326/water_polygons.shp" \
  --workers 4 --output "$OUT/water-mask.npz"

python scripts/marine/build_marine_pack.py \
  --water-mask "$OUT/water-mask.npz" \
  --marine-names "$INPUT/ne_10m_geography_marine_polys/ne_10m_geography_marine_polys.shp" \
  --ocean "$INPUT/ne_10m_ocean/ne_10m_ocean.shp" \
  --minor-islands "$INPUT/ne_10m_minor_islands/ne_10m_minor_islands.shp" \
  --reefs "$INPUT/ne_10m_reefs/ne_10m_reefs.shp" \
  --labels config/marine/preview-labels.json \
  --wikidata config/marine/wikidata-marine-labels.json \
  --output "$OUT/pack"

python -m unittest discover -s tests -p test_marine_pack.py -v
python scripts/marine/verify_marine_pack.py \
  --candidate "$OUT/pack" --water-mask "$OUT/water-mask.npz" \
  --witnesses config/marine/witnesses.json
```

No GitHub release or catalog is created by these commands. The prospective
download manifest is deliberately `reviewOnly: true`. Production publication
must wait for Android download integration, actual Kotlin/Android lookup tests
on the exact asset, source/ODbL compliance, wider island/coast/estuary evidence,
approval of name labels, and explicit maintainer approval. Publish the verified
asset first, then activate a separate marine catalog only after app compatibility
is confirmed. Preserve existing country catalogs byte-for-byte.

## First full-world build result (2026-12-31)

| Check | Result |
|---|---:|
| Full OSM positive polygons processed | 53,339 |
| Invalid polygons withheld | 0 |
| Fully covered 0.05° cells before extra masks | 16,214,200 |
| Final positive cells | 16,172,489 |
| Serialized polygons | 3,991 |
| Serialized vertices | 397,501 / 2,000,000 |
| Indexed 2° blocks | 11,782 |
| Download asset | 291,649 bytes (~285 KiB) |
| Three-language draft areas represented in geometry | 37 of 38 |
| Synthetic focused tests | 5 passed |
| Real coordinate reference checks | 38 passed |

The Strait of Gibraltar triplet is in the name inventory but this coarse
conservative candidate has no remaining named polygon there. Current source
review includes all other 37 triplets in encoded geometry. This illustrates
why smaller channels should not be promised before finer-resolution review.

Named offshore checks around India and Sri Lanka passed for Arabian Sea,
Bay of Bengal, Indian Ocean, Andaman Sea, Laccadive Sea, Palk Strait and
Gulf of Mannar. Inland/coastal checks returned **no marine result**, including
Chennai Marina Beach, Mumbai waterfront, Kanyakumari, Colombo, Malé, Gan,
Minicoy, Port Blair, Chilika, Pulicat, Vembanad, Kolleru, Loktak, Dal, Wular,
Pangong, Ganga, Hooghly, Brahmaputra, Cauvery and the Caspian Sea. This is a
reference lookup test, not a finding that every possible land coordinate is
covered. A 300 m inaccurate GPS fix was also rejected.

- [Review manifest](reviews/world-marine-v1-manifest.json)
- [Build report](reviews/world-marine-v1-report.json)
- [Coordinate results](reviews/world-marine-v1-witnesses.json)

The source archives passed the pinned checksum check and the independent
decoder verified exact raster coverage, grid and names. Android runtime and
download integration remain **release gates**.
