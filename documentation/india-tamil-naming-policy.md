# India Tamil naming policy and correction release

This change is restricted to Indian states and Union Territories. No Sri
Lankan or other-country data, geographic packs, place IDs, coordinates,
boundaries, or runtime schemas are revised.

## Policy

Prefer an attested Tamil place name when the evidence belongs to the exact
place or administrative owner. Otherwise preserve the native pronunciation
using Tamil orthography. Translate explicit English geographical qualifiers
when their meaning is clear: East -> கிழக்கு, West -> மேற்கு, North -> வடக்கு,
South -> தெற்கு, New -> புதிய, Old -> பழைய. Do not interpret an accented
proper-name substring (e.g. Partāpur) as an English word. Preserve initials,
numbers, Roman numeral identifiers, and distinct qualifiers rather than
dropping them when removing a redundant Roman alias. Do not guess an
abbreviation's expansion or call an automatically edited name verified.

## Audit snapshot

The India base manifest SHA-256 is
`935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173`.
The 16 published Tamil offers cover 830,453 localized fields, 207,959 places.
The four Eastern candidate packs cover 112,507 fields, 28,159 places.
No foreign-script letters were found in those 942,960 display fields. The
audit found 162 proposed display corrections in ten published packs and 107
in the Eastern candidates. These are selected orthographic and qualifier
corrections, not exhaustive linguistic certification.

The [correction inventory](../config/india-tamil-corrections.json) binds the
published revisions to the exact prior offer, base version and digest, place
ID, field, canonical label, previous localized value and provenance. It also
records the Eastern expected changes. The script rejects stale or altered
inputs. Only affected Tamil sidecar versions increment; changed verified
spellings are classified as reviewed transliterations rather than claiming
new independent attestation. The six untouched Tamil sidecars and all
Sanskrit offers are preserved exactly.

Examples:

| Canonical source | Before | After |
|---|---|---|
| Perumaruthur North | பெருமருதூர் | பெருமருதூர் (வடக்கு) |
| Vaniputhur | வாணி்ப்புத்தூர் | வாணிப்புத்தூர் |
| Ghuar Nani 2 | குஹார் நாநீ | குஹார் நாநீ (2) |
| Taloja Phase-II | தலோஜா பஸே-ஈ | தலோஜா கட்டம் 2 |
| Rekula (New) | ரேகுலா (நேவ்) | ரேகுலா (புதிய) |

## Stage and verify (read-only inputs)

Use the fresh live India catalog, the published India base manifest and the
exact base and prior Tamil/Sanskrit archives referenced by those manifests.
The audit inputs are read-only and the candidate directories must be new.

```bash
python3 -m unittest discover -s tests -p 'test_india_tamil_revision.py' -v
python3 scripts/audit_india_sanskrit.py --inputs "$WORK" \
  --release-tag localized-names-in-v7 --stage "$SANSKRIT"
python3 scripts/audit_india_sanskrit.py --inputs "$WORK" \
  --release-tag localized-names-in-v7 --verify "$SANSKRIT"
python3 scripts/stage_india_tamil_revision.py --inputs "$WORK" \
  --parent-catalog "$SANSKRIT/IN.json" --stage "$TAMIL"
python3 scripts/stage_india_tamil_revision.py --inputs "$WORK" \
  --parent-catalog "$SANSKRIT/IN.json" --verify "$TAMIL"
python3 scripts/stage_east_india_languages.py --base-dir "$WORK" \
  --prior-catalog "$TAMIL/IN.json" --output-dir "$EAST"
python3 scripts/stage_east_india_languages.py --base-dir "$WORK" \
  --prior-catalog "$TAMIL/IN.json" --verify-dir "$EAST"
```

## Publication order

Do not publish a catalog before its exact, checksum-verified release assets
are downloadable. Use a fresh live catalog for each check; if master moves
or a tag already exists with different assets, stop. Do not replace existing
assets or overwrite a newer catalog.

1. Publish the approved Sanskrit revisions using `localized-names-in-v7`.
   Verify the exact live parent with `check_india_names_publication.py`
   before activating the 32-offer Sanskrit revision catalog.
2. Fetch the now-live catalog. Publish the ten approved Tamil revisions
   using `localized-names-in-v8`. The Tamil check requires the reviewed
   Sanskrit predecessor and permits only the ten Tamil offer changes:
   ```bash
   python3 scripts/check_india_names_publication.py \
     --base-manifest "$WORK/manifest.json" --live-catalog "$LIVE" \
     --candidate "$TAMIL" --language ta --after-sanskrit "$SANSKRIT"
   ```
   Activate the new 32-offer catalog only after checking the downloaded
   release archives.
3. Fetch the now-live catalog again. Publish eight Eastern names-v1
   assets using `localized-names-in-v6`. Verify the exact Tamil parent:
   ```bash
   python3 scripts/check_india_names_publication.py \
     --base-manifest "$WORK/manifest.json" --live-catalog "$LIVE" \
     --candidate "$EAST" --after-revisions "$TAMIL"
   ```
   Activate the 40-offer catalog only once the new assets are verified.

The release tag identifies asset location, not the names version. Every
catalog activation must be conditional on the checked master revision.
The scripts stage and verify only; they do not upload assets or modify
master.
