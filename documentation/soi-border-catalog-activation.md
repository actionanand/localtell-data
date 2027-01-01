# SOI boundary catalog activation

The corrected releases are available under distinct published tags. LocalTell 1.0.43 selects
the versioned `catalog/countries-soi-v1.json` endpoint; its paired Indian names
manifest is `catalog/localized-names/IN-soi-v1.json`. Neither old catalog is modified.
Existing app installations retain their previous catalog and map compatibility.

India: 36 base offers (13 revised), 72 language offers (26 revised).
Bangladesh: 6 revised packs; Bhutan: 9; Nepal: 6. Pakistan is unchanged.
Review: 36 domestic packs and 40 neighbour packs, zero audited polygon/point conflicts.

The reusable forward guard now pins the corrected conservative exclusion reference
published in `cell-data-v3-border-soi-v1`. Run it for each non-India candidate with
`scripts/countries/run_india_priority_guard.sh MANIFEST ASSETS NEW_REPORT`.
Use `scripts/countries/audit_india_reverse.py --packs NEIGHBOUR_PACK_ROOT --manifest INDIA_MANIFEST --india INDIA_ARCHIVES --report NEW_REPORT`
to check the other direction before a release. This is a geometric guard, not a
sovereignty claim; ambiguous source areas and the recognized enclave remain documented.
See `localtell-india-border-source-audit.md` for legal and source evidence.

Android instrumentation and exact fixture CI are still required before deploying
the new app. The catalog is enabled only for the new app endpoint.
