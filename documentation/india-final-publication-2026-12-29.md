# Indian pack publication checkpoint

The 36-pack post-Belagavi scan passed, including polygon topology,
RTree counts, foreign keys and the Han/Bopomofo display-script gate.

- Candidate manifest SHA-256: `e2e3d266f61b92b6d4e846d6b6a4ab93de9cbde1bd94d57537ef114fde9951ae`
- Previous published baseline SHA-256: `95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`
- 313,607 place rows; 13,443 geometry and RTree rows
- Zero geometry findings, foreign-key violations or Han/Bopomofo findings
- 28 corrected packs; eight unchanged
- Each corrected pack advances exactly one version from this baseline
- 612 remaining targeted screening candidates are not 612 confirmed
  errors. The unresolved administrative and reference conflicts are
  documented and preserved.

`scripts/publish_india_belagavi_candidate.py` verifies the exact pinned
reports, candidate and all 36 local archives, downloads and verifies a
complete live backup, and rechecks the live baseline manifest. Without
`--publish` it performs only preflight. With that flag it replaces
only the 28 changed pack assets, uploads the manifest last, downloads
the entire live release again, and confirms all 36 digests.

The fixed download URLs in the existing release make the file-by-file
update non-atomic. Brief client checksum mismatches may occur during
the publication window. Do not run two publishers concurrently.
The upload journal and backup are preserved; on a caught upload or
verification failure the script attempts to restore the original
attempted assets (including a failed attempted asset) and the original
manifest if touched, then verifies the restored 36-pack release.
A hard interruption or network outage can prevent rollback; use the
saved backup and journal to recover manually if necessary.

Only a successful live re-download produces `publication-receipt.json`.

## Published and verified on 29 December 2026

The operator's successful publication receipt and terminal output confirm
publication of the approved candidate to `cell-data-v3` at
`2026-12-29T11:27:03.857319+00:00` (16:57 IST).

- Published manifest SHA-256: `e2e3d266f61b92b6d4e846d6b6a4ab93de9cbde1bd94d57537ef114fde9951ae`
- Changed packs: AP, AS, BR, CG, DH, GA, GJ, HP, HR, JH, JK, KA, KL, LA, LD, MH, ML, MN, MP, OD, PB, PY, RJ, TN, TR, TS, UP, WB.
- Eight unchanged packs: AN, AR, CH, DL, MZ, NL, SK, UK.
- All 36 live archives verified by re-download against the published manifest.
- 313,607 place records and 13,443 geometry rows validated in the matching candidate.
- Publication tests: 6 passed, including simulated upload/verification failures and rollback.
- Publication receipt SHA-256: `943497b7f86f037b5c35ef4fbd69acaec219183d27d3297594ef00861b534c90`.
- The operator retained the complete verified backup, upload journal and published re-download.

This is a verified release checkpoint, not a claim that every geographic
name, administrative assignment or real-world boundary is independently
certified. The final screening retained 49 name-review and 563 hierarchy-review
category entries, plus 3,623 coverage-review entries. These are screening
candidates, not confirmed errors; unresolved cases remain documented.
