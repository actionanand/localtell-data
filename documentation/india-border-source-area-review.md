# India border source-area follow-up — review-only v4

The ten withheld records from the 32-point reconciliation have a safe
operational disposition. This is not a claim that the ten exact geometries or
settlement identities are now independently verified. Nine are area-only;
Ishneya is an independently attested administrative/village-name area, but
Census distinguishes Ishneya I and II and does not validate the exact point.
Zoji La, the separately flagged JK/LA mismatch, is also reviewed: official
sources confirm the pass between Kashmir and Ladakh, while the pinned SOI
reference places the old LA point in JK. The original identity is preserved.

| Source | Qualified context | Finding |
|---|---|---|
| Lepcha | Spiti, Lahaul and Spiti | Conflicting geographical attribution; no exact civilian locality established |
| Phadej | Tyuni, Dehradun | Official tehsil, but UK source and HP reference disagree |
| Ishneya | Taksing Circle, Upper Subansiri | Official Census attests the village-name area, exact I/II not determined |
| Juga | Taksing Circle, Upper Subansiri | Census Ojugu does not establish exact identity |
| Taksing administrative area | Taksing Circle, Upper Subansiri | Area only |
| Drakshung, Taklung | Chaglagam Circle, Anjaw | Official circle; exact source points unverified |
| Ahu Cheko, both Etalin placeholders | Etalin Circle, Dibang Valley | Official circle; exact points or village identities unverified |
| Zoji La (additional) | Jammu and Kashmir / Ladakh boundary area | Confirmed pass name; UT source/reference disagreement |

All original point coordinates, English names, Tamil/Sanskrit names and
geometry remain unchanged. The source-map hierarchy is verified against the
original stored administrative polygons for the ten records, and official
administrative sources corroborate the **existence of the areas**, not
jurisdiction of each coordinate. Qualified labels concatenate the exact
existing localized hierarchy and a conservative generic explanation.
Evidence URLs and reasons are machine-readable in
`config/india-border-source-area-evidence.json`. For Zoji La, Drass is not
used as a district label. No source statement is treated as a surveyed
boundary or proof of actual occupation.

## Verification and Android contract

The review script validates all 30 exact compressed archives (eight v3 bases
plus the JK and LA preview bases; 20 sidecars) against prior checksum-pinned
reports, checks SQLite integrity, exact localized field coverage and base
version/hash bindings, reads the original lookup gates and administrative
geometry, and writes a new schema-2 registry. The registry is a separate
derived display asset; it does not modify canonical names or source geometry.
All 89,717 base rows and 715,636 localized fields are preserved.

`config/india-reviewed-points-v4.json` contains 30 review points (ten named,
nine region-only, eleven qualified source-area) and one interior witness for
each of the 36 Indian states/UTs. The source-area hints remain exact-record
bound and respect GPS accuracy for download guidance. The app source, and
APK/AAB packaging checks, must match the registry SHA-256.

The claim-based territorial reference and conservative foreign exclusion
guard are unchanged, including Jammu & Kashmir, Ladakh and Arunachal Pradesh.
The conservative exclusion is intentionally broader than the reference in
source-disagreement areas; it is not a sovereignty polygon. An Indian
source-map recommendation there is explicitly qualified, not a statement
that the coordinate is under Indian administration. Existing Nepal and Bhutan
pack overlaps remain separate release gates (see the earlier pinned audit).
No Pakistan pack, live catalog or announcement is modified.

## Reproduce (review only)

```sh
python scripts/countries/verify_india_border_source_areas.py \
  --v3 /path/to/reconciliation-v3 \
  --jkla /path/to/india-territorial-preview/release \
  --reference /path/to/india-territorial-reference.geojson.gz \
  --output /path/to/new-v4-review
cmp /path/to/new-v4-review/india-reviewed-points-v4.json config/india-reviewed-points-v4.json
cmp /path/to/new-v4-review/source-area-review.json documentation/reviews/india-border-source-area-review.json
```

All review packs remain marked review-only. The data fix is a review registry
and app handling change, not a new release. Require Android validation on the
latest commit and compatible active catalogs before publication.

## Cross-repository boundary recommendation samples

The independent host-side verifier in `scripts/countries/verify_india_guidance_samples.py`
uses the packaged application geography assets. All 36 interior state/UT witnesses
resolved correctly. Of 576 deterministic reference-interior samples (including
near-edge samples with 20 m claimed GPS accuracy), 277 recommended the state,
199 returned India-country-only guidance, and 100 returned uncertainty. None
recommended a foreign map. These samples do not prove every possible coordinate
or internationally disputed boundary claim. The exact summary is in
`documentation/reviews/india-border-guidance-sampling-v4.json`.
