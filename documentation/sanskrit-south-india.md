# Southern India Sanskrit names

This records the original release. The [current India Sanskrit naming policy and live audit workflow](india-sanskrit-naming-policy.md) governs later Sanskrit candidates. Reproduce the original release from its original revision.

Sanskrit names use the existing schema-1 localized names contract and schema-3 geographic bases. Target language `sa`, names version 1, immutable release tag `localized-names-in-v2`. No change to geographic version, coordinates, place IDs, base or Tamil archives, app, or country catalog pointer is required. The combined India names manifest has 14 offers (7 existing Tamil, 7 new Sanskrit).

## Coverage and evidence

| Pack | Base version | Place IDs | Nonblank display fields |
|---|---:|---:|---:|
| TN | 8 | 22,655 | 90,331 |
| PY | 5 | 111 | 444 |
| KL | 7 | 9,439 | 37,756 |
| KA | 7 | 25,629 | 102,516 |
| AP | 7 | 37,302 | 149,208 |
| TS | 4 | 15,902 | 63,608 |
| LD | 4 | 23 | 90 |
| Total | | 111,061 | 443,953 |

Every primary name and every nonblank canonical `sub_district`, `district` and `state` are included. Blank source fields remain blank. Bilingual aliases, numeric labels, initials and the original place identity are preserved. Explicit native scripts use grapheme transliteration and Romanized labels use deterministic phonetic rules with regional spelling hints. Curated conventional spellings are reviewed transliterations, not official-name determinations. The four exact matching Sanskrit-tagged OSM nodes in the retained December 29 capture are source-verified only for their primary names; this capture was not an exhaustive Sanskrit source search. All other names/fields are reviewed or generated transliterations. Devanagari output (including permitted numerals/punctuation) is checked for NFC and disallowed characters. This is full coverage of **the existing offline database**, not a claim to include every physical habitation in South India or to certify every spelling.

Each per-pack TSV records the ID, field, canonical source, localized label and reason. The verifier decompresses each archive, checks SHA-256 and size, SQLite integrity, exact schema and metadata, exact identity/content and independent field/ID coverage against its read-only base. It checks Tamil catalog preservation and regenerates the TSV digest and report. No local snapshot is publishable: the independently reconstructed TN archive has different compressed bytes from production; production mode pins the live manifest and prior Tamil catalog and requires the actual seven live archives.

## Stage and verify

In a clean checkout of this feature, use authenticated GitHub CLI to fetch the seven base archives and manifest into a fresh directory:

```bash
set -euo pipefail
WORK=$(mktemp -d "$HOME/localtell-sanskrit-south.XXXXXX")
BASE="$WORK/base"
FINAL="$WORK/candidate"
mkdir -p "$BASE"
gh release download cell-data-v3 --repo actionanand/localtell-data \
  --pattern manifest.json --pattern TN.db.gz --pattern PY.db.gz \
  --pattern KL.db.gz --pattern KA.db.gz --pattern AP.db.gz \
  --pattern TS.db.gz --pattern LD.db.gz --dir "$BASE"
git fetch origin master
git show origin/master:catalog/localized-names/IN.json > "$BASE/IN-ta.json"
python3 -m unittest discover -s tests -p 'test_south_india_sanskrit.py' -v
python3 scripts/stage_south_india_sanskrit.py --base-dir "$BASE" \
  --tamil-catalog "$BASE/IN-ta.json" --output-dir "$FINAL"
python3 scripts/stage_south_india_sanskrit.py --base-dir "$BASE" \
  --tamil-catalog "$BASE/IN-ta.json" --verify-dir "$FINAL"
cat "$FINAL/review.json"
```

If any pinned digest changes, stop and re-review, rather than updating the digest blindly. Do not use the explicit `--snapshot-review` mode to create production assets.

## Publish only after review

The publisher requires a production-mode candidate, new output directory, and explicit `--publish`. It verifies live geographic and Tamil archives before and after publishing the seven new assets, checks hashes on the draft prior to publication and on the published assets, and refuses to overwrite an existing different release. It does not edit the catalog, upload base/Tamil assets, or change version counters. No catalog reference should be committed until the published archives are downloaded and verified and the receipt is written. Resume a complete exact release using a fresh receipt directory; an incomplete release must be inspected manually.

```bash
python3 scripts/publish_south_india_sanskrit.py --base-dir "$BASE" \
  --tamil-catalog "$BASE/IN-ta.json" --candidate-dir "$FINAL" \
  --output-dir "$WORK/publication" --publish
```

After receipt review, integrate the feature and the receipt-bound `IN.json` into master without losing concurrent changes. Run the runtime catalog validator against the verified published base manifest (see `--help`) and validate the live manifest after deployment. Only then should LocalTell offer the seven Sanskrit packs after catalog refresh. Test on device by installing a Sanskrit pack, checking Home/Easy, switching languages with confirmation, and verifying existing Tamil/English packs remain usable.

Sources: OpenStreetMap contributors (ODbL 1.0), pinned base archives and `documentation/reviews/IN-sa-south-source-evidence.json`. Generated phonetic spellings are reviewable approximations.
