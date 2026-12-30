# Bangladesh production-format release preparation

**Status: revised Romanized production-format bundle; not published or activated.**
The maintainer's WSL2 run at `8af5c25` independently reproduced the eight
review databases, 5,889 settlement points, 112 outside points, three point-only
exceptions, exact district coverage and 26 reference lookups. The
[review candidate](bangladesh-candidate-review.md) is the input to the
dedicated, checksum-pinned promotion pipeline.

## Romanized display labels (maintainer-approved follow-up)

The original Bengali fallback review remains immutable. At production
promotion, the 289 Bengali-only display names (288 original names and one
complete Bengali fragment) receive a readable, plain Latin-script prefix
while preserving their full original Bengali text in the same name field.
For example:

| Original | Production display |
|---|---|
| মাইজবাগ | Maijbag (মাইজবাগ) |
| লকনাহাড় খাড়িপাড়া | Loknahar Kharipara (লকনাহাড় খাড়িপাড়া) |
| দক্ষিণ বেদকাশী | Dakshin Bedkashi (দক্ষিণ বেদকাশী) |
| ২ নং ফুলহারা | 2 No. Fulhara (২ নং ফুলহারা) |

These are generated, pronunciation-oriented Romanizations, not independently
attested English or official spellings. The source-backed Latin labels have
priority and remain unchanged; the exact source numeric label `32` is also
unchanged. The separately pinned
[Romanized name evidence](reviews/bangladesh-romanized-names.json)
binds each generated name to the source identity, pack, stable place ID and
exact Bengali name. The original decision evidence retains the full source
tag, type, location and district. No schema change, extra column, new pack,
or app upgrade is required for the data format; on-device presentation still
requires testing. This is the canonical display name, not a new localized
language sidecar.

The earlier Romanization-free `release-test/country-bd-v1` bundle must
**not** be published. Build the revised bundle into
`release-test/country-bd-v1-romanized` using the same reviewed candidate.

## Why this is separate from the generic country builder

Bangladesh must never be generated directly from its raw OSM extent without
the reviewed India protection and the identity-scoped name policy. The generic
configuration `config/countries/bangladesh.json` stays draft with no enabled
pack IDs, and the generic loader explicitly refuses a finalized BD config.
The [release specification](../config/bangladesh-reviewed-release.json) is a
distinct pinned document, not a config accepted by the generic country builder.

The dedicated script `scripts/countries/prepare_bangladesh_release.py`:

1. Requires the exact reviewed India manifest and verifies the five existing
   border pack archives. It independently tests the supplied review candidate's
   actual schema-v3 polygons, district assignments, reviewed names and 26
   reference coordinates.
2. Checks each pack's full logical dataset (every place ID, name, type,
   hierarchy field, coordinate at seven-decimal schema-v3 precision and exact
   encoded ring) against the pinned independent release specification.
   SQLite physical bytes can differ by environment; the original stored
   coordinates are not changed, and RTree bounds and integrity are checked
   separately.
3. Copies each review DB using SQLite backup. Replaces review metadata with
   pinned production provenance and updates only the 289 exact approved
   display names. All other place fields, IDs, coordinates, districts,
   geometries and spatial indexes remain untouched. The input review DBs
   are read-only. Each pack has a separately pinned expected production
   logical digest, distinct from its review digest where names changed.
4. Generates eight gzip archives, a schema-v1 country manifest, a source and
   review provenance document, and a local `SHA256SUMS` inventory.
5. Decompresses the **actual output archives**, checks SQLite and RTree
   integrity and exact pinned logical content again, compares all manifest
   entries with archive sizes/checksums, and reruns the existing schema-v3
   reference lookup across the eight packed datasets and the unchanged India
   references.
6. Moves the complete verified bundle to a new directory under the dedicated
   Bangladesh `release-test/` workspace. No output is committed if validation
   fails. No GitHub tag/release or runtime catalog is written.

```mermaid
flowchart TD
    A[Locally verified Bangladesh review DBs] --> B[Pinned logical IDs, names and geometry]
    I[Published India manifest and five packs: read-only] --> B
    B --> C[Copy DB; pinned bilingual name updates and metadata]
    C --> D[8 gzip archives + manifest + provenance]
    D --> E[Decompress, validate contents and reference lookup]
    E -->|Pass| R[Local production-format release bundle]
    E -->|Fail| X[No release bundle]
    R -. separate maintainer approval .-> P[Release assets]
    P -. verify published bytes first .-> Q[Country catalog activation]
```

## Review result

| Check | Result |
|---|---:|
| Divisions | 8 |
| Districts | 64 |
| Settlement names | 5,889 |
| Total place rows | 5,961 |
| Encoded geometry rows | 350 |
| Source-backed Latin settlement labels | 5,599 |
| Generated Romanized labels with original Bengali retained | 289 |
| Bengali-only display names | 0 |
| Exact source numeric label | 1 |
| Production gzip archives | 8 |
| Production-format lookup tests including 11 India witness coordinates | 26/26 |
| Bangladesh-focused tests | 27/27 |
| Full suite | 272 passed, 1 pre-existing Sri Lanka fixture error |
| Exact non-name place fields, geometry and RTree comparison | 8/8 |

The source and boundary policy are unchanged from the approved candidate. All
308 identity-bound naming choices and the 289 generated Romanizations are checked
for exact identity and preservation of source text; they are not official-spelling
or full manual linguistic certification. The narrow
lookup clearance and three named point-only records remain intentional.
No existing India, Sri Lanka, Nepal or Maldives map is rebuilt or changed.

The current LocalTell Android master source (version 1.0.41/versionCode 54)
was checked for catalog and manifest format compatibility:
[CountrySourceCatalog](https://github.com/actionanand/local-tell/blob/master/app/src/main/java/com/actionanand/localtell/app/data/CountrySourceCatalog.kt)
accepts flat countries with a generic pack-type string and a trusted
`manifest-BD.json` release URL;
[ManifestRepository](https://github.com/actionanand/local-tell/blob/master/app/src/main/java/com/actionanand/localtell/app/data/ManifestRepository.kt)
accepts schema version 1, country and pack type matching the catalog,
country-prefixed pack IDs, and flat packs without a region. The proposed
`division` pack type fits those rules. This is source inspection and Python
reference validation, **not a physical Android device or Play Store test**.
Bengali font rendering and real device lookup should be checked before broad
activation.

## WSL2 promotion and verification

Reuse the already validated `inspection/candidate-v1` directory. No PBF
reprocessing and no new ZIP download are needed. The following finds an existing
reference directory having the precise India manifest. The script verifies
the five archives again. If none are present, download a fresh reference
using the instructions in [the candidate review](bangladesh-candidate-review.md);
do not replace the pinned India manifest with a different one.

```bash
(
  set -euo pipefail
  cd /mnt/c/AR_Files/code/localtell-data

  CAND="$HOME/localtell-osm-work/countries/bangladesh/inspection/candidate-v1"
  OUT="$HOME/localtell-osm-work/countries/bangladesh/release-test/country-bd-v1-romanized"
  REF=""

  for d in "$HOME"/localtell-bd-india-ref.*; do
    if [ -f "$d/manifest.json" ] &&
       [ "$(sha256sum "$d/manifest.json" | cut -d' ' -f1)" = \
         "935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173" ] &&
       [ -f "$d/AS.db.gz" ] && [ -f "$d/ML.db.gz" ] &&
       [ -f "$d/MZ.db.gz" ] && [ -f "$d/TR.db.gz" ] &&
       [ -f "$d/WB.db.gz" ]; then
      REF="$d"
      break
    fi
  done

  test -n "$REF"
  test -d "$CAND"
  test ! -e "$OUT"

  python scripts/countries/prepare_bangladesh_release.py \
    --candidate "$CAND" \
    --india-manifest "$REF/manifest.json" \
    --india-assets "$REF" \
    --output "$OUT"

  (cd "$OUT" && sha256sum -c SHA256SUMS --quiet)
  ls -lh "$OUT"
)
```

The script independently verifies its own final decompressed artifacts. To
repeat release verification without rebuilding:

```bash
python scripts/countries/prepare_bangladesh_release.py \
  --verify-release "$OUT" \
  --india-manifest "$REF/manifest.json" \
  --india-assets "$REF"
```

Set the same `REF` and `OUT` variables if running in a different shell. If
the logical dataset differs from the checked-in digest (including encoding
variation from different geometry libraries), stop and compare the review
artifacts rather than weakening the checks. The physical gzip byte sizes and
hashes may differ from the local test environment; the release manifest is
created from the **actual independently verified local archives**.
The WSL2 CLI requires Git commit provenance; the scratch test environment
was not a Git checkout.

## Publication gates

- Review the WSL2 production-format bundle and confirm readiness.
- Merge the reviewed code using a fast-forward only (if the live master is
  still the expected ancestor).
- Upload the eight archives plus `manifest-BD.json` and
  `provenance-BD.json` to a draft `country-bd-v1` release. The local
  `SHA256SUMS` inventory checks all ten files.
- Verify draft and published asset bytes and the published manifest.
- Separately activate the new flat Bangladesh source in the runtime catalog
  with `packType: division`. Preserve all existing entries and announcements.
  Do not announce or activate a missing/incomplete archive set.
- Validate real Android lookup and Bengali display; Tamil/Sanskrit sidecars
  follow the published canonical base with stable place IDs.

No publication, merge, or catalog activation occurs from these scripts.
