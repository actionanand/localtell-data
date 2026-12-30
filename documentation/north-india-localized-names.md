# Northern India Tamil and Sanskrit name candidates

Review-only continuation of the 40-offer India catalog at commit
`916bea2570f7e6bb860c177f09d4e6ea2e65d51b`. The eight packs follow the
existing catalog's Northern region; the North-East is a separate future batch.

| Pack | Places | Nonblank fields per language | Geographic version |
|---|---:|---:|---:|
| RJ | 36,802 | 147,208 | 6 |
| PB | 8,058 | 32,232 | 6 |
| HR | 2,683 | 10,732 | 5 |
| HP | 14,585 | 58,340 | 6 |
| CH | 74 | 296 | 3 |
| DL | 1,061 | 3,183 | 3 |
| JK | 4,825 | 19,199 | 5 |
| LA | 1,285 | 4,229 | 5 |

## Naming and evidence

Follow the [Tamil policy](india-tamil-naming-policy.md) and
[Sanskrit policy](india-sanskrit-naming-policy.md). State/UT names and a
small selection of exact district index and city point names were visually
checked against the Survey of India [Sanskrit political map, 8th edition
2025](https://surveyofindia.gov.in/UserFiles/files/Polmap-sanskrit-21-03-2025%281%29.pdf)
(SHA-256 `738af17ea97d47f8e6fa0f2899e0909c20a9d8faee87ae34c13d9ec8f89b5fa6`)
and [Tamil political map, 2nd edition 2026](https://surveyofindia.gov.in/UserFiles/files/POL_MAP_4M_TAMIL.pdf)
(SHA-256 `485ba6169aaf8016cd56f69352129c2502686cf5f8809ed179ffef8402f60e73`).
They establish particular modern entity names, not blanket attestation
for other similarly named places. Delhi has a conventional display
reading, not a verified UT attestation from the capital marker.

Generated Tamil and Sanskrit come separately from canonical source
spellings, not from each other's localized fields. The canonical
Devanagari and Gurmukhi pairs were inspected individually; e.g.
`ਬਲਾਣਾ ਪੁਆਧ (Balana)` retains Puadh. The eight native-only Urdu labels
are bound to the exact pinned geographic pack and ID and remain
manual-review candidates (some native readings have no independent source).
Londi has an administrative-owner discrepancy between the base and
external references; the geographic base is **not** edited.

Every generated spelling remains a manual-review item; it is not proof
of native pronunciation or a Sanskrit attestation. Distinct Arabic-script
aliases that appear to denote an alternative name retain a provisional
localized reading until equivalence is resolved; no original foreign
script is displayed. Numeric labels, survey initials and sector/ward
Roman numerals are retained. Explicit geographical descriptors are
translated; Sanskrit proper names do not acquire grammatical endings
merely because they have Sanskrit roots. Unusual source punctuation and
unverified abbreviations are preserved or represented and flagged; bad
canonical data is not silently repaired in the language sidecars.

## Stage, verify and publication gate

The exact nationwide manifest and exact 40-offer live catalog are
checksum-pinned. All base archives are read-only. The command verifies
schema-v3 base identity, archive hashes, SQLite integrity and complete
nonblank name, subdistrict, district and state field coverage. It also
checks that numeric identifiers survive, both display scripts are valid,
review TSVs reproduce exactly and all 40 existing offers are unchanged.
All 16 new sidecars use names schema 1, version 1, proposed release tag
`localized-names-in-v9`.

```bash
python3 -m unittest discover -s tests -p test_north_india_languages.py -v
python3 scripts/stage_north_india_languages.py --base-dir "$WORK" \
  --prior-catalog "$WORK/IN.json" --output-dir "$NORTH"
python3 scripts/stage_north_india_languages.py --base-dir "$WORK" \
  --prior-catalog "$WORK/IN.json" --verify-dir "$NORTH"
```

Before any publication, fetch the **fresh** master catalog and current
geographic manifest from GitHub and repeat verification against those
bytes. Reject a changed parent or tag conflict; don't replace previously
released assets. Upload and verify every public archive byte-for-byte
before conditional activation. No merge, publication or runtime catalog
activation is performed by this staging script. The full report and
manual review queues must be evaluated before choosing to publish.
