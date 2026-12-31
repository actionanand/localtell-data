# India territorial v1 activation handoff

The published release `cell-data-v3-territorial-v1` is a separate, checksum-pinned
schema-v3 release. The reviewed activation candidate contains an optional paired India base and names
manifest pointer. It does not replace the old manifest, old names catalog or
announcement. The earlier production Android client ignores the optional fields.
The compatible app must recognize the territorial archive filenames and must
select the two pointers together.

## Merge and activation are separate

The Android instrumentation gate passed in [workflow 52966000950](https://github.com/actionanand/local-tell/actions/runs/52966000950) for
LocalTell commit `66b1dc336af35a49f4ec4689b96549f80dc7aef3`. The workflow verified
all 75 downloaded archives, the exact packaged test APK fixtures, the 41 existing
instrumentation tests, both exact territorial installation/overlap tests, three
encrypted-policy tests, lint and unit tests, and release APK/AAB compilation and
packaged assets. The public territorial prerelease has 35 assets, including 34
checksum-listed assets matching GitHub's recorded release-asset digests.

This activation reapplies **only** the two reviewed India pointer fields from
commit `67adf8b64eb1eb30e630441c5f03704234fbd2a1`. The legacy India manifest and
names URL, other countries, and announcements are unchanged. Older clients
continue using the legacy files. The compatible app must be installed before
users can select the territorial map release; merely activating the catalog does
not distribute an Android app update.

## Gate before enabling the territorial pointers

Require a successful Android feature validation workflow for LocalTell commit
`b5e78edc3c4befed6554272a20ad89541006167d` (or a subsequently reviewed successor).
The workflow installs and upgrades the exact published legacy and territorial
assets in an isolated store, and verifies the India-priority guard against
published neighbouring archives. Do not read the existence of the release or
this candidate as proof that the workflow passed.

| Input | SHA-256 |
|---|---|
| Legacy India base manifest | `935945b2e9772709dca8ce32ea04495256c888ee56633d93131c27cd34cc4173` |
| Legacy India names catalog | `cddea759c764b772cb86b4f7f6ce509e2a1cdcb642b1265437b87722bd262ddc` |
| Territorial India base manifest | `6bdbb6cba88315a3d09d9c66df6ae5d24ff95bed3e6160ca442520c49e314a85` |
| Territorial India names catalog | `ac34bf3261ac16b2eb4d56d35199d345de59cd19a7717b2d2dad847bdb61f5ad` |

The territorial manifest preserves the 36 base offers and 72 language offers.
English is the canonical geographic data. Tamil and Sanskrit sidecars are
bound to exact base version and SHA-256, and share the same geometry and IDs.
The current release revises 10 bases; nine have territorial extent changes
and Haryana has a locality reconciliation. 26 unaffected bases remain intact.

## Limitations and coverage

The [coverage audit](reviews/india-territorial-activation-coverage-audit.json)
compares the serialized base gate of each of the 36 selected packs against the
India-priority reference. All 36 interior witnesses are covered. The nine
revised territorial polygons match their reference within tiny serialization
differences (under 0.01 square kilometres each). The remaining 27 gates still
differ from the reference. These are *per-state* area differences, not a
measurement of national territorial loss; coastal and marine geometry can
differ substantially. This is not a guarantee of exact boundaries or a finding
about sovereignty or effective territorial administration. The app priority
overlay and conservative guard distinguish claimed coverage from ambiguous
source areas and suppress foreign recommendations when appropriate.

The 58 host-tested witnesses in 15 overlapping published Nepal/Bhutan packs
received no foreign-country recommendation. The actual neighbouring polygons
are not modified by this release. The exact Android instrumentation regression
must still pass before activation. Source-area and region-only fallback avoid
inventing an unverified locality. Automated checks establish data alignment,
not human linguistic verification of every translated spelling.

No Pakistan release is authorized by this candidate. Reconcile its geometry
against the same reviewed exclusion reference before introducing it.
