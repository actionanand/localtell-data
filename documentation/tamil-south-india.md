# South India Tamil names — staged, not published

The first Tamil language rollout covers TN, PY, KL, KA, AP, TS and LD.
This extends the reviewed Tamil Nadu/Puducherry candidate without regenerating
either of those name archives. The five new packs retain their published
geographic base versions, hashes, place IDs, coordinates and hierarchy.
The inherited TN v8 candidate is bound to its own verified base; it must not
be offered against the currently published TN v7 archive.

Every nonblank name, subdistrict, district and state field has a Tamil-script
display value. Missing base fields stay empty. Numeric labels retain their
numbers; no settlement is invented. Canonical names remain unchanged.
Exact OSM Tamil tags have source provenance (not official-name certification);
reviewed conventional spellings and generated regional phonetic transliterations
are separately marked. Generated spellings are approximations, not evidence
that an administrative identity or an official Tamil spelling was confirmed.

| Pack | Base version | Names version | Base records | Localized fields | Exact source-backed primary names (new packs only) |
| --- | ---: | ---: | ---: | ---: | ---: |
| TN | 8 (candidate) | 1 | 22655 | 90331 | — |
| PY | 5 | 1 | 111 | 444 | — |
| KL | 7 | 1 | 9439 | 37756 | 409 |
| KA | 7 | 1 | 25629 | 102516 | 305 |
| AP | 7 | 1 | 37302 | 149208 | 41 |
| TS | 4 | 1 | 15902 | 63608 | 20 |
| LD | 4 | 1 | 23 | 90 | 2 |
| Total | | | 111061 | 443953 | 777 |

Evidence: `documentation/reviews/IN-ta-south-evidence.json.gz` contains
exact matched identities, capture hashes and timestamps, and matching
statistics for the five new packs. Source: © OpenStreetMap contributors,
ODbL 1.0, via the recorded Overpass endpoint. The immutable input manifest
SHA-256 is `e2e3d266f61b92b6d4e846d6b6a4ab93de9cbde1bd94d57537ef114fde9951ae`.
The per-pack TSVs generated locally record the spelling, original value,
hierarchy, provenance and transliteration method for linguistic review.

## Stage and validate

Use a verified copy of the above published base manifest and seven base
archives, and the previously staged complete TN/PY candidate. Choose a
fresh output directory; staging never modifies the source archives.

```bash
python3 -m unittest discover -s tests -p 'test_south_india_tamil.py' -v
python3 scripts/stage_south_india_tamil.py \
  --base-dir "$BASE" --prior-candidate-dir "$PRIOR" --output-dir "$FINAL"
python3 scripts/stage_south_india_tamil.py \
  --base-dir "$BASE" --prior-candidate-dir "$PRIOR" --verify-dir "$FINAL"
```

The verifier independently checks the candidate TN base against the prior
published base (including all preexisting rows, geometry and RTree), exact
inherited sidecar hashes, compatibility, schema, integrity, round-trip
archive identity, complete field coverage, and reproducible localized rows
from the pinned evidence and rules for the five new packs.

## Publication gate

Use the existing names API v1 and geographic SQLite v3. No additional client
code or schema change is required by these new entries. Keep the published
country manifest unchanged until the complete candidate is approved, the
client has passed Android validation, and the release assets are available
and independently checksum-verified. The prior reviewed TN base update
must be published and verified before exposing its Tamil offer; the other
six geographic base archives are not changed. Upload new immutable sidecars
to the names release before publishing their catalog entries. Do not replace
an existing names asset with different bytes under the same version/URL.
Validate the final catalog with the exact live India base manifest and
re-download all seven names assets before declaring publication complete.
See [localized names API](localized-names-api.md) for the compatibility
and rollback contract. Sanskrit and other countries' names are not included
in this rollout.

### Publish the reviewed candidate

After the Android gate and review, merge the staging code to master without
populating the live names catalog. On WSL2, with the candidate verified and
GitHub CLI authenticated, use a new receipt directory:

```bash
python3 -m unittest discover -s tests -p 'test_publish_south_india_tamil.py' -v
python3 scripts/publish_south_india_tamil.py \
  --base-dir "$BASE" --prior-candidate-dir "$PRIOR" \
  --candidate-dir "$FINAL" --output-dir "$RECEIPT" --publish
```

This retains the verified TN predecessor, checks all seven compatible base
archives, creates the separate names release (without making it the latest
release), verifies all seven immutable names archives, then publishes TN v8
and its base manifest. If the TN write or re-download fails it attempts
verified restoration of the predecessor. In case of interrupted restoration,
do not populate the names catalog; inspect the saved backup and live pair.
An exact completed release can be re-verified in a new receipt directory;
unexpected live digests or mismatched existing names assets stop publication.
The final receipt and IN.json come from the actual local candidate. Only
after successful publication, copy the receipt's IN.json into
`catalog/localized-names/IN.json`, validate with the live manifest, commit
and publish the catalog. No Git branch or catalog changes are made by the
publication script itself.
