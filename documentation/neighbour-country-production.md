# Neighbour-country map production: first handoff

**Status:** Maldives production-builder candidate; Bhutan, Pakistan and Bangladesh discovery-only. No release or runtime catalog changes.

The same SHA-256-pinned Geofabrik PBFs supplied in the WSL2 discovery handoff were downloaded and rechecked. The country workspace and existing schema-v3 producer remain isolated from India's pipeline; existing India, Sri Lanka and Nepal catalog entries are unchanged.

| Country | Pinned snapshot SHA-256 | Current review |
| --- | --- | --- |
| Maldives | `36f8145e4cd02d30493a35c84a37eb3971b1a1a3751f913582a2fb5cd83c12d9` | 21 candidate packs built, validated and packaged; see [geometry and coverage review](maldives-schema-v3-geometry.md). |
| Bhutan | `0222e6adabbc5d5e5c50989816b6173fb4a5e987051f9081eb2fa77749f28cb5` | 19/20 usable country-coded extent candidates. Chukha relation 3899603 lacks way 751503085. |
| Pakistan | `e2f81be71ad5300838dbebbf85e1ea86804eb91be18b31f0610b30980e03195c` | 6/7 usable source-coded extent candidates before hole review. Sindh relation 357981 has 77 outer and seven inner ways, all present with closed endpoint connectivity. Territorial scope is not approved. |
| Bangladesh | `da4296c71a81c0c950bc2cb2081dafc64b007bc37c826a2cef8c8cecb3510a74` | Eight usable country-coded division candidates and 64 named, uniquely parented district relations. Point/name audit completed; 308 source names unresolved. Full internal polygon containment subsequently passed; cross-border and naming gates remain (see [Bangladesh review](bangladesh-boundary-review.md)). |

See [candidate identities](reviews/neighbour-country-candidates.json) for source codes, relation IDs and preliminary hierarchy. These are source objects, not a declaration of sovereignty or final coverage.

## Why production is gated

- **Bhutan:** Chukha's 59 available outer ways leave two unmatched endpoint IDs, 5630602091 and 7025442212. Retrieve the missing source member from a snapshot-consistent, authoritative source or choose a new reviewed complete extract; never close the gap with a straight line. The 239 lower-level candidates include 33 open or missing rings. The preliminary settlement point audit in the 19 usable extents found 1,119 candidates, including four unresolved source-backed Latin names; 252 candidate points are outside the usable extents. See [name review](reviews/bhutan-unresolved-names.json).
- **Pakistan:** Sindh is a separate hole-preservation review, not yet opted in. The seven source inner ways must assemble into valid, contained, non-overlapping holes, and their union and neighbouring extents must be independently verified before applying the Maldives approach. Six preliminary usable source-coded extents contained 23,756 settlement candidates, including 473 without a selected Latin source spelling; 8,573 points were outside the six usable extents (including the omitted Sindh extent). See [name review](reviews/pakistan-unresolved-names.json). Do not use country-coded OSM relations to override Indian territory, derive publication membership from source labels alone, or publish any disputed/overlapping area without explicit geographic scope review and overlap checks against the current canonical India packs. The draft has no enabled packs.
- **Bangladesh:** the discovery report contains 64 named district relations with one candidate parent, plus an unnamed usable way. Representative-point membership is not sufficient proof of complete containment; check district polygons, lower-level non-members and names. The 32 other malformed/inner-ring lower-level candidates must be assessed for relevance rather than silently imported. The preliminary point audit found 5,889 settlement candidates within the eight usable extents, including 308 unresolved Latin names, 112 points outside and zero ambiguous points. See [name review](reviews/bangladesh-unresolved-names.json). The draft has no enabled packs.

```mermaid
flowchart TD
    S[Pinned PBF] --> D[Discovery and source identity]
    D --> G{Complete and valid geometry?}
    G -->|Missing member| M[Obtain complete reviewed source]
    G -->|Reviewed holes| H[Exact single-ring cover and lookup checks]
    G -->|Ordinary rings| N[Country and hierarchy membership]
    H --> N
    N --> R[Source-backed names and overlap audit]
    R --> Q{All release gates passed?}
    Q -->|No| F[Draft or unpublished review candidate]
    Q -->|Yes| P[Build, validate and package]
    P --> A[Maintainer approval and separate catalog activation]
```

## WSL2 continuation

The full Linux regression suite had 245 passes and one error out of 246 tests; master had 240 passes and the identical error out of 241 tests (the localized-names catalog fixture lacks LK). All five new tests passed.

The three draft configurations are deliberately rejected by build, packaging and manifest commands. Run discovery only with the exact existing source files/checksums, and use the read-only name and membership audit for each draft. It counts point membership only, not full polygon containment; avoid running all large country scans in parallel on a memory-constrained WSL2 machine.

```bash
cd /mnt/c/AR_Files/code/localtell-data
conda activate wsl2
python -m pip install 'shapely>=2.1,<3'
npm run data:bt:discover
npm run data:pk:discover
npm run data:bd:discover

# Run separately, as needed. Reports are written under each country's inspection/ directory.
python scripts/countries/audit_country_candidates.py --config config/countries/bangladesh.json
```

Bangladesh has advanced to a full [polygon and cross-border review](bangladesh-boundary-review.md) but is still draft. Bhutan follows after source repair and Pakistan after source and scope review. Tamil and Sanskrit sidecars are a later independent step after the canonical base IDs and names are frozen. Preserve attested Tamil/native names, authentic Sanskrit where attested, and native pronunciation with explicit halants when needed; neither a generated transliteration nor a Latin source label is proof of official naming.

Bhutan now has an isolated [20-district schema-v3 review candidate](bhutan-geographic-review.md), using an exact source-way repair and checksummed published India lookup extents. It remains disabled while boundary coverage, local-name evidence and an inner-ring settlement are reviewed.

Bhutan's [v2 production-format preparation](bhutan-release-preparation.md) now promotes the exact reviewed district content, preserving all runtime boundaries and recording the separately designated Haa unassigned/disputed reference. Public distribution and activation remain separate gates.
