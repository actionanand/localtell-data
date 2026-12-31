# India border point reconciliation — review-only v3

The previous seven-state review exposed 32 already-published representative
points outside the revised reference. This review records one explicit
disposition for each point; it neither claims all identities are verified nor
alters geopolitical boundaries to force a match. The reference describes India's
territorial position, not actual control or a cadastral survey.

| Disposition | Input points | Outcome |
| --- | ---: | --- |
| Correct state ownership | 1 | Garhi Nazir PB:3004 -> HR:2685, government district evidence |
| Remove duplicate | 1 | Dadra GJ:962 and duplicate administrative row GJ:3774 removed; DH:18 and DH:41 preserved |
| Administrative representative | 3 | Inside prior administrative geometry, old locality gate and revised reference |
| Named locality hints | 8 | Existing named civilian points, no invented coordinates |
| Region-only recommendation | 9 | Existing source area; do not claim a street/village name |
| Withhold | 10 | Identity or coordinates lack sufficient corroboration; no new recommended state/name |

Evidence URLs, reasons, source IDs, original coordinates and all 32 decisions
are in `config/india-border-point-decisions.json`. The app registry
`config/india-reviewed-points.json` binds 29 retained source points to exact
canonical identities (three representative revisions do not need hints).
A 50 m radius is a recommendation limit, not a geographic boundary change.

## Archive and localization checks

Eight base files and both Tamil/Sanskrit sidecars (24 archives) are staged:
PB, RJ, GJ, HP, UK, SK, AR, HR. RJ, UK, SK and AR are byte-identical to the
previous review. HR retains its original geometry and original locality gate;
no broad HR boundary rewrite. No additional canonical records were removed
except duplicate Dadra entries and the transferred PB source row. Original
coordinate and name of Garhi Nazir are preserved; translated hierarchy fields
come from identical previously published HR translations. Tamil and Sanskrit
name-field coverage exactly matches all 83,607 canonical records, with 668,780
localized fields across both languages, and exact base archive hashes/versions.
No claim is made that all existing transliterations have been manually attested.
All packs remain marked review-only; DH base and names are unchanged.

`scripts/countries/reconcile_india_border_points.py` rebuilds the candidates
from pinned historical inputs. `scripts/countries/verify_india_border_reconciliation.py`
independently opens archive bytes and compares row changes, geometry and gates,
localized field identity, transferred labels and the registry against the prior
review and committed report. Both accept only pinned source inputs. See
`documentation/reviews/india-border-reconciliation-report.json` for exact
hashes, counts and coordinate changes.

## Release gates

- Ten unresolved source identities remain deliberately withheld; do not
  convert them into presumed settlements or alter border polygons.
- JK/LA preview and prior Zoji La coverage discrepancy are separate.
- Confirm neighbouring pack overlap checks, source attribution, actual
  Android lint/unit/instrumentation and built APK/AAB asset equality, then
  device upgrade and install tests with the future active packs.
- Only after approval, create active base archives, rebind both name
  sidecars to the new hashes and verify separate compatible catalogs.
  Neither this script nor this review changes live catalogs, announcements,
  release assets or the production app.

