# Myanmar v2 relation and reverse-border review

Status: **review only; publication blocked**. Date: 2027-01-02 (IST).

## Inputs

- WSL2 v2 input ZIP SHA-256: `fdcbce0b56b3350e7d5fa69af29655160c7d2830bb8cb63eafc978a644295e40`. ZIP integrity passed.
- PBF fingerprint in both v1 and v2 exports: `e71b9f96a89602f4cc0bed19560285aa2a633aeff935c8927b91e60868652cde`. The original PBF was checked on WSL2; it was not transferred.
- Indian manifest SHA-256: `872115cace673b6fd2a37dd4aa4458de5097d8129bb0ea54ab85955f7ff82c39`; identical to the reviewed SOI release manifest.
- SOI exclusion SHA-256: `f9e7ebfc949ccd57a93942c6e093d71b21bc6510ccc74afe735ea5f02a597f27`.
- All four Indian archive SHA-256 values, size, SQLite integrity, foreign keys, RTree integrity and pack metadata passed. Older Indian packs do not carry a country_code metadata field; identity is instead verified against the pinned India manifest and pack ID/version.

## Reconstructed district source shapes

All 83 referenced ways were present. Assemble each outer/inner chain by original node identity and require closed rings, unique hole ownership, valid topology and area equivalence.

| OSM relation | District | Outers | Holes | Approx. area km² |
|---|---|---:|---:|---:|
| 16742699 | Hsee Lu | 1 | 1 | 1909.322835 |
| 17020741 | Mupang | 1 | 1 | 6252.830702 |
| 17020742 | Kutkai | 1 | 1 | 3540.271920 |

All three are wholly inside the source Shan region with zero India reference intersection. Independent GDAL/GEOS constrained triangulation, merging and same-place seam guards (the existing Pakistan review cover routine) produced four stored single-ring polygons per district. Serialized unions had zero symmetric difference from the reconstructed source; each tested hole point remained excluded and each tested interior remained covered. This establishes schema-v3 representability without changing the database schema. The general Shapely-based country_geometry helper should also be exercised when the final candidate is built.

The provisional level-6 union coverage in Shan rises from 88.3869% to 95.5944%; remaining gap ~6807 km². This is not an approved district hierarchy: Hsee Lu overlaps the existing Kengtung district (relation 5996509) by ~319.56 km²; Mupang overlaps Tangyan district (17945417) by ~267.86 km². Review administrative hierarchy/identity and authoritative source polygons before assigning locality districts.

## Reverse Indian pack audit

Myanmar source region union (all 15 provisional regions) compared with every stored point and ring in the four current Indian packs. Geographic area calculated in local equal-area projection; ring overlaps aggregated by union, not by summing duplicate parent and child rings.

| Pack/version | Points checked | Points inside Myanmar source | Rings checked | Rings overlapping Myanmar source | Unique overlap km² | Outside SOI reference km² |
|---|---:|---:|---:|---:|---:|---:|
| AR V9 | 2779 | 0 | 374 | 19 | 69.249333 | ~0 |
| MN V5 | 1607 | 0 | 68 | 14 | 0.122220 | 0.001177 |
| NL V3 | 666 | 0 | 138 | 13 | 0.138799 | 0.001038 |
| MZ V4 | 274 | 0 | 40 | 17 | 0.469818 | 0.004054 |

The approximately 0.006269 km² outside the SOI reference is a geometric discrepancy, not proof of which country owns it. Do not clip or reassign without independent evidence. Most overlap lies within the pinned Indian reference. No existing Indian map or localized sidecar was changed. Reverse result does not waive the final guard.

## Four source settlement conflicts

- Namphalong Bazar (node 11295868784): Indian-government-hosted [Mekong-Ganga Cooperation study](https://mgc.gov.in/public/uploads/track-5.pdf#page=95) identifies Namphalong market in Tamu, Myanmar; [Manipur Today](https://dipr.mn.gov.in/NewsFiles/CE_13Dec19_1233_text%20november%202019%20Rakesh.pdf#page=27) independently distinguishes it from Moreh in India. Supports Myanmar identity, not a survey-grade boundary or exact OSM point. Hold pending exact location/boundary review; do not delete it as Indian.
- Z. Choro (13822812425), Kaka (13844582340), Choro Khunou (14026488280): [Manipur cooperative registry](https://rcsmanipur.gov.in/wp-content/uploads/2022/09/msr-kamjong.pdf#page=3) records Choro in Kamjong; [local reporting](https://www.thesangaiexpress.com/Encyc/2024/5/20/Mungchan-ZimikUkhrul-May-19-Residents-of-the-border-villages-of-Kamjong-district-have-urged-the-Governmen.html) identifies Kaka and Zingshophai Choro as villages in Kamjong district. Exact coordinates, aliases and distinct village identities remain unresolved. Do not conflate Choro Khunou with Choro. Preserve current Indian reference and withhold these conflicting Myanmar candidates until verified.
- The [historical MEA statement of 13 March 2003](https://www.mea.gov.in/Uploads/PublicationDocs/192_Foreign-Relations-2003.pdf#page=780) records the 1967 joint boundary demarcation process; it is historical context, not current authoritative geometry.

## Reproduction

Use GDAL Python bindings and the two exact review ZIPs:

    /usr/bin/python3 scripts/countries/review_myanmar_v2.py \
      --v1 /mnt/c/AR_Files/localtell-myanmar-review-v1.zip \
      --v2 /mnt/c/AR_Files/localtell-myanmar-review-v2-input.zip \
      --reference /path/to/india-priority-exclusion.geojson.gz \
      --output /path/to/new-myanmar-review-v2

Writes a review report and recovered source polygons only. No releases or catalog mutation.

## Remaining gates

- MIMU settlement points (PCode v9.7 villages, v9.4 towns) and administrative boundary sources are needed to review Romanized names and district gaps. See [settlements](https://data.themimu.info/en/dataset/myanmar-settlements), [administrative boundaries](https://data.themimu.info/en/dataset/myanmar-administrative-boundary), [countrywide PCode spreadsheets](https://www.themimu.info/states_regions/country-wide), and [HDX COD-AB Myanmar](https://data.humdata.org/dataset/cod-ab-mmr). Verify editions and applicable terms.
- Resolve remaining boundary discrepancies conservatively, audit coastal geometry, final serialized schema-v3 and Android guidance.
- Do not publish until the review gates pass. China and Tibet remain outside scope. No legacy catalog changes.
