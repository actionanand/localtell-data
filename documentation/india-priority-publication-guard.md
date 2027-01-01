# India-priority publication guard

## Purpose

Every new or revised non-India **geographic base** release must pass this gate
before creating a draft release, before making it public, and before adding or
changing its live catalog pointer. This applies especially to Pakistan, China,
Nepal, Bhutan, Bangladesh and Myanmar; use it for other countries as well.
It protects the LocalTell product's India-priority lookup policy and does not
determine international sovereignty, official boundaries or actual
administration. The check is deliberately conservative.

The exact reference is the existing India priority exclusion asset published
in `india-territorial-preview-v1`, SHA-256
`8c78e029ea9d145f25d850cab3f0afd050ee8dc20b443ae9d471a2167fe343b3`.
It is the same reference recorded for the app's India-exclusion guard source.
Changing the India policy/reference requires a separately reviewed version
update and a new audit of already published neighbouring packs. Never bypass
the checksum by supplying an arbitrary alternative reference.

## Workflow

```mermaid
flowchart TD
    A[Candidate schema-v3 packs] --> B[Validate manifest and archive hashes]
    B --> C[Verify pinned India exclusion reference]
    C --> D[Open decompressed SQLite databases read-only]
    D --> E[Check all stored polygons and locality points]
    E --> F{Any conflict or invalid input?}
    F -- Yes --> G[Block publication and write review report]
    F -- No --> H[Allow reviewed draft upload]
    H --> I[Download draft assets and repeat guard]
    I --> J[Publish release]
    J --> K[Download public assets and repeat guard]
    K --> L[Activate catalog after approval]
```

The guard does not clip, reassign, rename or remove places. It checks serialized
geometry, not merely the source map or the representative point. It blocks:

- every positive-area intersection between a stored foreign polygon and the
  reference, including district and settlement geometry;
- every stored representative point inside or on its boundary;
- invalid or ambiguous polygon rings (including unsplit antimeridian rings),
  invalid points, missing region geometry, malformed input, bad SQLite integrity,
  wrong country/schema metadata, duplicate or missing/extra archives, and mismatched
  SHA-256 or declared sizes.

Exactly touching polygon edges without positive-area overlap are permitted;
representative points exactly on the exclusion boundary are blocked.
No numerical area threshold is used. A failed report contains counts and up to
100 diagnostic samples per pack; areas are expressed in square degrees and
should not be interpreted as cadastral area. Review all failures, fix upstream
geometry and matching names if necessary, rebuild, then run again.

## WSL2 usage

Python 3 and Shapely 2.x are required. Tested with Shapely 2.1.2. Use an existing
compatible installation, or install in the existing WSL environment:

```bash
python -m pip install 'shapely>=2.1,<3'
python -m unittest discover -s tests -p 'test_india_priority_overlap.py' -v
```

From the localtell-data repository root:

```bash
OUT="$HOME/localtell-pakistan-production-v1/release"
REPORT="$HOME/pk-india-guard-$(date +%s).json"

bash scripts/countries/run_india_priority_guard.sh \
  "$OUT/manifest-PK.json" "$OUT" "$REPORT"
```

This downloads the pinned reference via HTTPS and independently verifies it.
For an offline audit with a previously downloaded exact reference:

```bash
python scripts/countries/check_india_priority_overlap.py \
  --manifest "$OUT/manifest-PK.json" --assets "$OUT" \
  --reference /path/to/india-priority-exclusion.geojson.gz \
  --report "$REPORT"
```

The report must use a fresh filename. Success exits 0; failures exit nonzero.
Insert the wrapper immediately before each publication or activation step in
release scripts using `set -euo pipefail`, and use the freshly downloaded asset
directory at the draft/public verification stages. Publication tools that do not
invoke the guard are not automatically protected. Do not use `|| true` to bypass
it. No credentials are needed for the public reference.

## Scope and validation

The guard applies to a complete country manifest with schema-v3 base archives.
Language-name sidecars have separate base compatibility verification; this guard
does not recompute their names. Marine data, India pack changes, country-specific
source completeness and Android built-in recommendations require their own audits.
A PASS is relative to the pinned geometry and serialized data; it is not a
guarantee of geographic truth, GPS accuracy, map completeness, or every possible
runtime issue. Existing releases are not automatically changed.

Synthetic tests cover disjoint geometry, border contact, crossing polygons with
outside representatives, points on/inside the mask, invalid geometry/coordinates,
tampered/missing/extra archives, wrong reference and India manifests.
A real archive run on the five published Pakistan V1 packs passed all 30,648
stored points (including administrative representatives) and 1,838 geometry
rings, with zero conflicts. See
`documentation/reviews/india-priority-guard-pakistan-v1.json`.
Other previously published countries have not yet been audited by this guard.
