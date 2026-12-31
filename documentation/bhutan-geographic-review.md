# Bhutan (BT) — schema-v3 geographic review

**Status: review only. Do not publish or enable Bhutan yet.** This review is based on a newer, explicitly pinned OSM extract than the earlier draft config. That config remains disabled. India's, Sri Lanka's, Nepal's, Maldives' and Bangladesh's released assets and catalog entries are unchanged.

## Inputs and evidence

- Geofabrik archived extract: [bhutan-261230.osm.pbf](https://download.geofabrik.de/asia/bhutan/bhutan-261230.osm.pbf), replication timestamp 2026-12-30T21:21:26Z; SHA-256 `4f61d437c5e2f94275c3d2aa573f34b1909ba2803e1927a2a54c922086df4d8d`, published MD5 `68cefde26447f470dc0ceae78e22b8a4`. The archive checksum matches the downloaded latest extract.
- [Pinned reviewed inputs](reviews/bhutan-reviewed-inputs.json): exact source district identities, localized-name decisions, OSM relation/way evidence, node IDs, coordinates, versions and SHA-256 of the downloaded OSM responses. The complete original names are retained in the report.
- India: the live `cell-data-v3` manifest and its AR, AS, SK and WB archives; each archive verified against its manifest. No India polygon or database is modified.
- Bhutan's [National Spatial Data Infrastructure](https://nsdi.gov.bt/) is an appropriate administrative-map reference for future district boundary verification. Bhutan's [Ministry of Foreign Affairs joint press release](https://www.mfa.gov.bt/joint-press-release-6/) records ongoing Bhutan–China boundary talks; an OSM geometry gap is not evidence of sovereignty or an official border conclusion.

### Exact Chukha source repair

The PBF has relation 3899603 (v50) for Chukha, but its member way 751503085 is absent. The OpenStreetMap API returned [the relation](https://api.openstreetmap.org/api/0.6/relation/3899603/50) and [the missing full way](https://api.openstreetmap.org/api/0.6/way/751503085/full), v6. The relation's complete ordered membership and version match the PBF. The way contains exactly two nodes (5630602091 v4 and 7025442212 v2). Both node IDs, versions and coordinates match the PBF exactly. No invented closing segment or extrapolation is used. The restored way also completes national relation 184629 v307. All 20 district boundaries now assemble as valid rings.

```mermaid
flowchart LR
    P[Checksum-pinned Bhutan extract] --> R[Chukha relation: missing member way]
    O[OSM API: original way and nodes] --> V[Match relation membership and node versions / coordinates]
    R --> V
    V --> A[Assemble valid rings]
    A --> D[20 district polygons]
    A --> N[National source polygon]
    D --> C[Check district coverage and India overlap]
    N --> C
    C --> Q[Review-only candidate; no catalog activation]
```

## Lookup footprint, not a territorial determination

The source district polygons have no positive-area intersections, and their union is inside the OSM national polygon. The source national polygon contains a separate approximately 189.499772 km² area adjoining the west of Haa that no district covers. Its approximate bounding box (longitude/latitude) is `89.0075004, 27.2282271, 89.179799, 27.4424921`. This discrepancy is **not** assigned to Haa or any other district. Two source localities, node:13239171227 (打浦) and node:14501262806 (鲁林地区), fall in this gap and are excluded. This is an input discrepancy, not a claim about country boundaries. The report includes a coordinate test requiring all 20 packs to reject the unassigned area.

There are 11 pairs of small positive-area intersections between raw Bhutan districts and currently released Indian packs. To avoid double resolution from already installed maps, subtract the published India lookup extents with the same conservative 7-decimal precision approach as Bangladesh. A 0.0000002-degree buffer protects round-trip serialization. This is only a lookup mask, not a redrawn political border.

```mermaid
flowchart TD
    A[Raw Bhutan district footprints] --> B[Subtract published India lookup extents]
    I[India packs: immutable] --> B
    B --> S[Encode actual schema-v3 rings at 7 decimals]
    S --> V{Positive-area overlap?}
    V -->|Yes| X[Stop and review]
    V -->|No| R[Store review DBs]
    G[National area with no district] --> U[Unassigned: outside every pack]
```

| Review result | Count / approximate area |
|---|---:|
| Valid district packs | 20 |
| Source district union | 37,638.372 km² |
| Unassigned national-source area | 189.500 km² |
| Raw Bhutan/India overlapping pairs | 11 |
| Area removed from Bhutan lookup footprints | 0.749785 km² |
| Area added by coordinate rounding | 0.000097 km² |
| Positive-area overlap after encoding | 0 |
| Settlement rows in district packs | 1,194 |
| Source points outside every district | 177 (11 inside India; 2 in the national gap) |
| Unsupported settlement relation | 1 |
| Settlement polygon-to-point downgrades | 0 |
| Stored geometry rows across all packs | 132 |

All areas use the existing approximate local conversion, not a certified geodesic or official area measurement. Check [the full row-level audit and stored logical hashes](reviews/bhutan-review-report.json).

## Names

Prefer source-backed Latin names. Four names inside district coverage lacked complete Latin labels. For review only, the candidate includes a provisional Romanized prefix followed by the **unchanged original source label**; none of these generated spellings claims official status.

| Pack | Candidate label | Review needed |
|---|---|---|
| Paro | Lungnyi Kyichu (ལུང་གཉིས་Kyichu) | Local Dzongkha spelling/pronunciation; Kyichu is source Latin |
| Trongsa | Khril Si Sbis (ཁྲིལ་སི་སྦིས།) | Letter-preserving transliteration, not verified pronunciation |
| Lhuntse | Zhaxi Langmuzong (扎西朗木宗) | Chinese pinyin only; independent local identity and geographic scope |
| Lhuntse | Songka'er (松卡尔) | Chinese pinyin only; independent local identity and geographic scope |

The [Paro government page about Kyichu](https://paro.gov.bt/tourism/kyichu-monastery/) supports the Kyichu part only, not the whole compound. The two northern Lhuntse labels are not attested Bhutanese names; require independent evidence before release. The two Chinese-script labels in the national gap are not added to a district. No language is treated as proof of nationality. No Tamil/Sanskrit packs are generated until the canonical base is frozen.

## Validation and WSL2 reproduction

The staged candidate contains only schema-v3 review SQLite databases and a JSON report. It adds no columns, changes no Android code, does not generate production archives or a manifest and creates no release. The generic country pipeline rejects a finalized BT config until a dedicated review is implemented. All 20 DBs passed SQLite integrity, foreign-key, exact stored row and geometry checks and RTree bounds verification. All 32 reference coordinate cases (640 pack lookups) passed: 20 district interior points, 11 formerly overlapping India witnesses and one national-gap witness. The four focused tests, 26 existing country tests and 27 existing Bangladesh tests passed. No Android device test was performed.

Run from the repository in WSL2. The source is stored separately from the old draft extract.

```bash
set -euo pipefail
ROOT="$HOME/localtell-osm-work/countries/bhutan"
INPUT="$ROOT/inspection/review-input-261230"
OUT="$ROOT/inspection/review-v1"
mkdir -p "$INPUT"
test ! -e "$OUT"

curl -fL --retry 3 \
  https://download.geofabrik.de/asia/bhutan/bhutan-261230.osm.pbf \
  -o "$INPUT/bhutan-261230.osm.pbf"
printf '%s  %s\n' \
  4f61d437c5e2f94275c3d2aa573f34b1909ba2803e1927a2a54c922086df4d8d \
  "$INPUT/bhutan-261230.osm.pbf" | sha256sum -c -

REF="$(mktemp -d "$HOME/localtell-bt-india-ref.XXXXXX")"
gh release download cell-data-v3 --repo actionanand/localtell-data \
  --dir "$REF" --pattern manifest.json --pattern AR.db.gz \
  --pattern AS.db.gz --pattern SK.db.gz --pattern WB.db.gz
printf '%s  %s\n' \
  935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173 \
  "$REF/manifest.json" | sha256sum -c -

python -m pip install 'osmium==4.4.0' 'shapely==2.2.0'
python scripts/countries/stage_bhutan_review.py \
  --source "$INPUT/bhutan-261230.osm.pbf" \
  --india-manifest "$REF/manifest.json" --india-assets "$REF" \
  --output "$OUT"

python - "$OUT/review-report.json" <<'PY'
import json, sys
from pathlib import Path
expected = json.loads(Path("documentation/reviews/bhutan-review-report.json").read_text(encoding="utf-8"))
actual = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
assert actual["databases"] == expected["databases"], "Logical content changed; stop and review"
assert actual["status"] == "review-only; publication blocked"
print("PASS: All 20 logical databases match independently reviewed contents")
PY
```

If either input checksum changes or a reviewed hash differs, stop rather than weakening the gate. Logical hashes include the complete stored schema-v3 place rows, rings and metadata, with representative coordinates compared at seven decimal places. RTree is verified independently.

## Publication blockers

1. Resolve the national/district source discrepancy with authoritative administrative evidence, without deciding a disputed border or assigning unverified localities.
2. Verify the four generated labels with native-language evidence, especially the two Lhuntse identities. Review the two gap localities independently.
3. Sengphu Village (relation 14110880) has inner rings that the existing generic schema-v3 collector deliberately rejects; verify its topology and preserve a correct polygon-with-holes cover or reviewed representative point. It is excluded from these review DBs, not silently published with its outer ring alone.
4. Verify physical Android lookup and pack discovery with the final canonical base; prepare checksum-pinned production releases separately. Obtain maintainer approval before any catalog change.


## Follow-up review (v2)

The [NLCS evidence and locality follow-up](bhutan-followup-review.md) corroborates the Haa administrative reference, corrects two provisional labels, withholds two unresolved Lhuntse rows, and restores Sengphu as an approximate point-only locality. It keeps all district geometries and the v1 baseline unchanged; see the follow-up for the current publication blockers.
