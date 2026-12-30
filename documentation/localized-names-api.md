# Optional localized place-name API (schema 1)

This is an additive, names-only extension to the runtime country catalog. It
does not change the existing geographic pack schema, manifest versions, release
URLs, pack IDs or archive checksums. Old clients ignore the optional property
and keep using their existing schema-v3 geographic databases. No maintenance
notice or forced update is needed for the empty extension.

## Discovery

The existing schema-1 catalog `catalog/countries.json` gains an optional
`localizedNamesManifestUrl` on a country entry. The only accepted URL for a
country code CC is:

```text
https://raw.githubusercontent.com/actionanand/localtell-data/master/catalog/localized-names/CC.json
```

Initially only India has this property and its manifest contains no packs.
Sri Lanka, Nepal and other countries can opt in independently in the future.
An absent property or a valid empty list means no published localized data.
A fetch or validation failure is not proof of absence: preserve the last valid
local cache/installation and do not block base maps.

## Country language manifest

`catalog/localized-names/IN.json` initially contains:

```json
{
  "schemaVersion": 1,
  "countryCode": "IN",
  "packs": []
}
```

Future entries use the following structure. This example is illustrative only;
it is not a published asset, and the checksums must be real before publication.

```json
{
  "schemaVersion": 1,
  "countryCode": "IN",
  "packs": [
    {
      "packId": "TN",
      "language": "ta",
      "version": 1,
      "basePackVersion": 7,
      "basePackSha256": "<sha256 of the exact geographic .db.gz>",
      "downloadUrl": "https://github.com/actionanand/localtell-data/releases/download/localized-names-in-v1/TN-ta-base-v7-names-v1.db.gz",
      "sha256": "<sha256 of the localized .db.gz>",
      "compressedBytes": 1000,
      "uncompressedBytes": 4096
    }
  ]
}
```

- `countryCode` is the exact catalog country. `packId` is an existing ID
  in that country's standard manifest (ASCII letters, digits, dot, underscore
  and hyphen, 1–64 characters; starts with a letter or digit).
- `language` is `ta` or `sa` for this version of the contract. English is
  the base map, not another localized download. One entry per (packId,
  language); a country's metadata does not duplicate names from other countries.
- `version` is the independent positive names-pack revision. `basePackVersion`
  and `basePackSha256` must exactly match the geographic manifest entry.
  Digests are lowercase 64-character hexadecimal SHA-256 of compressed bytes.
- Sizes and versions are positive integers representable by Android signed
  64-bit Long. Sizes must match the actual compressed and decompressed files.
- Use explicit release tags `localized-names-<lowercase-country>-v<N>` and
  filenames `<packId>-<language>-base-v<B>-names-v<V>.db.gz`; never reuse
  a published filename for different bytes. No arbitrary URL, query, fragment,
  or repository-wide latest link. Verify SHA-256 before decompression.
- Manifest maximum: 512 KiB UTF-8, at most 1,000 entries per country.
  An empty list is valid and does not advertise a nonexistent download.

## Names-only SQLite asset contract

The original API change produced no translation database. The first Tamil
pilot is prepared separately; see [Tamil pilot staging and publication](tamil-pilot.md).
The compressed SQLite sidecar contains only:

```sql
CREATE TABLE pack_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE localized_place_name (
    place_id INTEGER NOT NULL,
    field TEXT NOT NULL CHECK(field IN ('name','sub_district','district','state')),
    name TEXT NOT NULL,
    source_kind TEXT NOT NULL CHECK(source_kind IN ('verified_name','reviewed_transliteration','generated_transliteration')),
    PRIMARY KEY(place_id, field)
);
```

Required `pack_meta` values (string representations where applicable):
`schema_version=1`, `country_code`, `pack_id`, `language`, `version`,
`base_pack_version`, `base_pack_sha256`. Sidecars must match the exact
base archive and the base's stable `place.id` values. Store nonblank NFC-normalized display names with honest provenance:
`verified_name` is source-backed, `reviewed_transliteration` is an explicitly
reviewed rendering (not necessarily official), and `generated_transliteration`
is a deterministic phonetic rendering or unconfirmed spelling hint. The third
value was added before any localized assets were published; the table shape and
schema version remain unchanged. The Android reader must accept all three
values before these assets are advertised.

For India Sanskrit sidecars, the authoring audit distinguishes exact-entity
Sanskrit attestations from reviewed and generated phonetic renderings. The
field-level report also records manual review decisions. The runtime still reads
one localized label and the three schema-1 provenance values.
[India Sanskrit naming policy](india-sanskrit-naming-policy.md).

Missing rows remain valid for other catalogs and older clients use existing
base names. The full Tamil Nadu/Puducherry pilot requires a Tamil-script row
for every nonblank base display field, so it never falls back to a populated
English/base label when the exact compatible Tamil sidecar is active.
An empty base field stays empty, rather than inventing a locality. Preserve IDs, all geometry, coordinates and administrative
assignments. Do not translate official identifiers or overwrite canonical
names. Keep source-name evidence and attribution with future releases.
Before publication, validate each SQLite asset against the base archive
(schema, integrity, size, identity, IDs, uniqueness, text, provenance). The
Tamil pilot stager includes this validation for its pinned evidence. The
generic JSON validator does not certify SQLite assets.

## Client contract

Four independent tabs: English, Tamil, Sanskrit, Downloaded. Only published,
compatible language entries appear in Tamil/Sanskrit; with an empty manifest
show a localized empty state. Preserve India country/zone/State-UT grouping
and other countries' existing flat subdivision grouping.

Existing installed packs migrate as English, without moving or downloading
their SQLite databases. Use a single active language per pack
(country + pack ID); app UI language is independent. Store the exact base
archive identity and localized revision/digest in installation metadata; for
legacy installations without a recorded digest, verify against the exact
expected base (e.g. safely download and validate when necessary) before
activating a sidecar. Do not infer compatibility solely from a version number.

Confirm cross-language replacement and retain the previous working install
until the new data has been verified and atomically activated. Preserve the
base geometry and default names. Switching to English does not need to download
the base again if it is already usable; remove the previous optional names
file only after successful activation. If a base update invalidates a sidecar,
do not apply stale names; preserve the old working combination until update
or use the verified new base with default names after explicit appropriate
action. Missing names use existing default names, which are not guaranteed
to be English-only (the TN/PY Tamil pilot has complete display-field coverage).
An explicitly generated Tamil transcription is not a new place or a verified
official spelling. Do not fabricate identities or administrative membership.

Downloaded tab comes from actual installed data, not remote availability.
Show only installed countries/zones/packs with active language, versions and
storage use. Confirm removals, including individual, zone and country removal.
Show other-language installed badges and updates using real per-pack metadata,
not country-wide guesses. All lookups and language display remain offline.

## Validation and publishing

Run from the data repository root:

```bash
python3 scripts/validate_runtime_catalog.py
python3 -m unittest discover -s tests -p 'test_*catalog.py' -v
```

Once a language manifest is nonempty, provide the exact verified base
manifest for every country with language entries (repeat the option as needed):

```bash
python3 scripts/validate_runtime_catalog.py --base-manifest IN=/path/to/verified/manifest.json
```

Validate the actual names-only assets separately before publication. Upload and
independently verify new versioned name assets first, then publish their
country manifest and (if needed) catalog pointer to master. Do not modify or
republish base manifests or archives merely to add a language. No new asset
or maintenance announcement is needed while the language manifest is empty.
