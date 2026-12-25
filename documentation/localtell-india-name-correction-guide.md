# India geographic name review — preparation

India remains primary. This first stage is read-only: it audits currently published schema-v3 packs, not raw OSM extracts, and does not change any production data. No automatic translation, geometry change, or publishing is performed.

## Proposed naming policy

- Keep existing Latin-script names unchanged, including English labels and established romanizations.
- Review fields containing native or mixed scripts. For a local-only settlement name, prefer a verified Latin spelling from the same object's OSM tags (name:en, int_name, name:latin, official_name:en, etc.), then a reviewed romanization if none exists.
- Use native-first `original local name (Romanized name)` for approved affected names only. Nepal's previously published Latin-first fallback remains unchanged.
- A mixed-script label may already contain a valid romanization. Review it without duplicating or dropping text. Never guess missing place identity or translate proper names into their literal meanings.
- Audit name, sub_district, district and state separately. Keep pack names, state codes, identity, geometry, coordinates, hierarchy and lookup order unchanged. Administrative label changes require separate consistency review. Do not modify unrelated Sri Lanka or Nepal data.
- Record matching source object identity and coordinate, original exact spelling, selected Latin spelling, source/method and review status. AI-assisted romanization is an approximate reading, not an official spelling.
- Script identification is not language identification. Hindi, Marathi and other languages may share Devanagari; verify source and geographic context.

## Stage 1: download published packs and run read-only audit

Use the existing local WSL environment and GitHub CLI, from the repository root.

```sh
audit_root="$HOME/localtell-osm-work/india-name-review"
mkdir -p "$audit_root/published"
gh release download cell-data-v3 --repo actionanand/localtell-data \
  --pattern 'manifest.json' --pattern '*.db.gz' --dir "$audit_root/published"

python3 scripts/audit_india_names.py \
  --release-dir "$audit_root/published" \
  --output-dir "$audit_root/audit-all"
```

The script prints pack-by-pack progress and checks every selected archive against the published manifest hash, size and pack metadata. It opens decompressed databases read-only and deletes only its own temporary copies. It never edits downloaded archives, contacts the network, downloads OSM maps or republishes data. Choose a new output directory on repeat runs.

For a small pilot, use the same manifest plus TN.db.gz and pass `--pack TN` with a separate output directory. Multiple `--pack` flags are supported. Percentages measure completed packs, not byte counts.

## Output

- `india-name-audit-summary.json`: affected records/fields, counts per pack, examples, source manifest checksum.
- `naming-review-IN-<ID>.jsonl`: affected rows only, including pack ID, original name fields, local SQLite row ID, type, administrative context, coordinates and classifications. Row IDs are specific to this exact published pack/hash, not OSM IDs.

First review the summary. Use the per-pack JSONL only for affected packs. Mixed-script rows are candidates for review, not evidence of a defect. Totals are not the number of unique settlements (administrative names repeat across rows). Do not upload or commit downloaded packs or raw map data.

## Stage 2: source matching and correction (not part of this audit)

After reviewing actual counts, use exact OSM object identities from the relevant source snapshot when available. The India builder currently stores the plain name tag, not all alternate tags or a persistent OSM ID. Match by coordinate, type, hierarchy and original name, with ambiguity routed to manual review. Never replace a locality based on spelling alone. Prefer existing source English/Latin spellings over AI romanization; preserve original script verbatim. Stage modifications with a deterministic approved mapping and report all unresolved/ambiguous names.

Before publishing a corrected pack, compare row, geometry, RTree, boundary, coordinate, hierarchy and identity inventories against the published baseline. Verify only reviewed names and expected metadata changed, no regressions in coordinate or border lookups, correct rejection by other packs, and representative polygon and nearest-place cases. Verify checksum and package size, increase only the changed pack versions, and publish with a consistent manifest after approval. Never overwrite a current release asset during preparation. Refresh the Web mirror after a release update. No client schema migration is proposed.
