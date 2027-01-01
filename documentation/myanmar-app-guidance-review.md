# Myanmar / India app guidance review (2027-01-02 IST)

Review only. Do not activate Myanmar. This is a cross-repository regression review, not a new territorial determination.

## App baseline

LocalTell feature/soi-border-resolution; source assets independently hashed and matched to app provenance:

- boundaries.ltgz: b227942aa39e14d0775260f3785876e3dfff2eac23a5adc58eb29b6a650c2a0a
- india-priority.ltgz: 140392ea39058b8fd729734367807f9d2e3225694240b8e16a2869a17d7836b8
- india-exclusion-guard.ltgz: e0b8e71704e8f78f26571099d8d0bd54281fbea7ef39ccc73636d2bb5e721702

Current app first checks reviewed Indian points, then the India priority overlay, then the India exclusion guard, then the world country index. OfflineDataGuidancePolicy selects an Indian state pack where an admin code exists, otherwise a supported country's pack list. Myanmar is currently country-only and not enabled in the catalog.

## Results

The generated witness inventory uses the pinned source export, selects one town/city per region without using app predictions, and includes 63 reverse Indian ring overlap witnesses. `generate_myanmar_guidance_witnesses.py` imports the existing review_myanmar_v2 module; run with `--v1`, `--reference`, `--reverse-report`, `--output`. The app review branch feature/myanmar-boundary-guidance-review contains the exact JSON fixture, host audit, and Android instrumentation checks. In the app repository:

    python3 -B scripts/audit_myanmar_guidance.py
    python3 -B scripts/audit_myanmar_guidance.py --require-ready

The baseline audit passed 216 India/border checks and 54 Myanmar checks for absence of wrong-country recommendations; the readiness gate FAILED for nine fixes (Kyunsu, Dawei and Myeik at 0, 20 and 200 m). 14 of the 15 region witnesses resolved to MM; Kyunsu did not. Tamu resolved to MM. Moreh and the four Indian state interiors resolved to the correct Indian state. All 63 reverse ring witnesses yielded either Indian guidance or no recommendation at all three accuracies. Namphalong remains unresolved. The nine original host regression tests passed.

The existing world index has a 2000 m uncertainty margin on the Myanmar polygons; Kyunsu and Dawei fall inside a simplified polygon but near its edge; Myeik falls outside the simplified polygon and near its edge. This is not a reason to reduce the global safety margin or use administrative sea polygons for land recommendations. No app production boundary asset, Indian geometry, language sidecar, or catalog is changed by this review.

## Next sources and release gate

Obtain the countrywide MIMU PCode v9.7 workbook and MIMU/HDX COD-AB geometry, verify edition, checksum, attribution and terms, and review coastline land polygons from a separately pinned source. Compare surveyed/independent evidence for both sides of the India–Myanmar border. No changes to China or Tibet. Do not use an annotation or nearest locality to manufacture a border.

- https://www.themimu.info/states_regions/country-wide
- https://data.humdata.org/dataset/cod-ab-mmr
- https://data.themimu.info/en/dataset/myanmar-administrative-boundary
- https://myanmargeographicalsociety.org/kyunsu-township/
- https://osmdata.openstreetmap.de/data/land-polygons.html

Build the same reviewed land-only shapes for the Myanmar download guidance and locality packs, retain coastal uncertainty, verify high-accuracy land and actual offshore points, and repeat all India guards. If Indian base bytes change, rebuild/rebind both Tamil and Sanskrit sidecars to those exact base versions and hashes. Require successful Android workflow and exact manifest/geometry binding before new-generation catalog activation. Keep existing releases and old catalogs unchanged.
