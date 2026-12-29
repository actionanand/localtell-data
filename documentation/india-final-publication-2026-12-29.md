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
This document itself does not assert publication has occurred.
