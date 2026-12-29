# Residual hierarchy: Kerala civic boundaries and role classification

## Verified source scope

Candidate manifest SHA-256:
`b4a3ac1d2d9f23628db2649a20374419aaf718ba8320aab1b427040f28ccd880`.
Source-review SHA-256:
`1f4a32f01594c3ec1d369451aa01f11e3a44952226e39a038d834e741a7ca6ce`.
The existing priority and targeted reference reports are also hash-pinned.
All 36 archive checksums are verified before staging.

The official websites identify Alamkode (21 wards) and Nannamukku
(19 wards) as village-level gram panchayats in Ponnani Taluk,
Malappuram District, Kerala. These are not revenue districts or
taluks. The stored priority inventory includes two panchayat features
and 41 ward representations (40 numbered wards, with a second stored
representation of Ward 10). The two panchayat IDs are 9364 and 9379;
the ward candidates are the other IDs in 9356–9398.

### Reconcile the historical inventory before evaluating roles

The original priority inventory predates the verified residual-admin
artifact stage. ID 9361 (Ward 12, Kokkur West, Alamkode Grama
Panchayath, Malappuram District), geometry ID 214, matched the open
OSM way 1338782420. The earlier staged artifact correction removed this
false standalone polygon/administrative object after confirming zero
contained/assigned settlements, no same-name relation, no hierarchy
coverage loss, and unchanged settlement rows, state gate and lookup
regressions. It did not remove an actual ward's settlements.

The role stage now requires the exact earlier publication-review.json
via `--artifact-review` (SHA-256
`686330f4ae12450473b08ab1a4cc0a27c48cff7c256a60a811625f3b0c42a773`).
It verifies this historical deletion and the absence of both the owner
and its geometry/RTree entry in the pinned current candidate. The actual
scope is therefore 42 retained owners (2 panchayats and 40 stored ward
representations), plus one separately documented historical disposition.
All retained owners still require the original exact row/geometry checks.
An unexpected missing ID, a reappearing removed ID, remaining geometry
or mismatching safety proof stops staging. No new removal or restoration
is authorized. This fixes the earlier KeyError for ID 9361.

Primary government references:

- https://alamkodepanchayat.lsgkerala.gov.in/en/node/19
- https://alamkodepanchayat.lsgkerala.gov.in/en/page/elected-representatives
- https://nannammukkupanchayat.lsgkerala.gov.in/en/node/19
- https://nannammukkupanchayat.lsgkerala.gov.in/en/members-list

The existing schema uses 4/5/6 for state/district/revenue subdivision.
For civic boundaries, we use the corresponding documented India OSM
local-authority convention for the retained metadata: 8 for gram
panchayat and 10 for wards. The schema does not include the OSM
`boundary=local_authority` and `ward=*` tags; no schema change is
introduced. Sources:

- https://wiki.openstreetmap.org/wiki/India/Administrative_Boundaries
- https://wiki.openstreetmap.org/wiki/India/Local_Government_Boundaries

No official boundary geometry is claimed to be newly validated by
the government roster. Ward spelling/number changes are not authorized.
The labels for IDs 9367, 9374, 9378, 9391, 9392 differ from the
current roster, so they are preserved as existing named ward objects.
The generic Ward 10 record (9356) is retained separately, with role
correction considered only if its geometry substantially overlaps
the named Ward 10 record (9363); never merge or delete it.

## Safety checks and output

For each candidate, require the exact original row and owned ring ID,
valid nonempty stored polygon, representative inside its civic parent
and canonical state coverage, and at least 98% of its polygon area
inside its identified civic parent. The generic Ward 10 must have at
least 98% of its area within the named Ward 10 geometry. These fractions
are conservative evidence thresholds, not authoritative new boundary
measurements. The parent panchayat row itself uses its own polygon.

Require a genuine existing Malappuram district or Ponnani taluk owner
at the representative and at every settlement affected by reclassifying
the old level. Require no settlement assigned to the misclassified
owner's name. All other cases are preserved and the failed tests are
recorded; coverage gaps do not authorize speculative polygon expansion.
The review also measures the existing revenue-area overlap without
using that measure to modify rings.

Only the approved `admin_level` fields can change; no names, point
coordinates, polygon coordinates, RTree, settlement records, metadata
version, schema or other tables may change. The existing state-gate
and settlement selection SQL does not use non-state admin levels to
rank settlements. Regress every changed civic representative and
affected settlement against the exact before/after lookup output.
Validate schema-v3 and gzip round-trip. Preserve the 27 other updated
archives byte-for-byte, and keep version KL v7 (only one version
increment from the frozen published baseline). Output remains staged,
not published.

## Other residual roles and spatial conflicts

Existing ledger: 281 administrative metadata flags, consisting of
148 level-7/8 administrative areas, 108 polygon-owning settlements
with administrative levels, and 25 point-only settlements with
administrative levels. These are not inherently invalid in schema-v3.
For settlement lookup, the place type and geometry or nearest point
determine the winner; the level field is not a ranking criterion.
The source-role identity of these 281 records is NOT independently
verified by this classification. Retain them, and inspect specific
anomalies as evidence warrants.

The 251 spatial flags from the earlier candidate are grouped into
69 stored-overlap groups (a settlement may belong to more than one
group). Preserve explicit reference disagreements; no clipping based
solely on an older mismatching subdistrict reference. Major groups
include Rajsamand/Beawar, Narbal/Beerwah, and MP urban/rural tehsils.
Further targeted owner cases comprise UP/5135, MH/34191, JK/4712,
and UP/5230. The previously reviewed 22 Bhim rows remain unchanged
pending village-specific identity and membership evidence. A possible
bounded source is the LGD/Bharatmaps village layer,
https://mapservice.gov.in/gismapservice/rest/services/BharatMapService/Village_Boundary/MapServer/0
or documented mirror
https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/villages.
Neither village-boundary source was retrieved or compared in this stage.

Tests: scope validation, historical removal reconciliation and
fail-closed missing/reappearing owner and geometry guards,
polygon-overlap fraction, synthetic SQLite
role-only stage and actual lookup regressions. The production
geometry coverage checks require Shapely in the user's existing WSL
environment. No publication action is performed.
