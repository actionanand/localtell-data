# Myanmar source audit — review v1

Status: **publication blocked**. No production pack or catalog changes.

## Evidence and scope

- Geofabrik Myanmar PBF: SHA-256 `e71b9f96a89602f4cc0bed19560285aa2a633aeff935c8927b91e60868652cde`, 290,927,609 bytes, verified on WSL2. The two exported reports identify this same source; the PBF itself was not transferred for independent verification.
- Review ZIP SHA-256: `dc14532062a85d7bd33bc36fb970c613dcb366fff9b63dd3f2cbd21898e4674e`; both ZIP members passed integrity validation.
- Current guard: `cell-data-v3-border-soi-v1/india-priority-exclusion.geojson.gz`, SHA-256 `f9e7ebfc949ccd57a93942c6e093d71b21bc6510ccc74afe735ea5f02a597f27`, matching the current branch's guard.
- Analysis used GDAL/GEOS, prepared point-in-polygon tests, and a local Lambert azimuthal equal-area projection centered at 21N, 96E for approximate area comparisons.
- China and Tibet are not in scope; foreign records from the extract are not eligible for Myanmar packs. No other country is being published.

## Results

The administrative export contains 2,671 features; the geographic export contains 61,182, of which 60,164 are settlement-type candidates (including foreign/outside candidates). All 15 ISO-coded Myanmar level-4 polygons are valid in the exported representation; no positive-area overlap between them was detected. These are provisional pack identities, not yet approved for publication.

| Pack | State/region | Settlement candidates outside India guard and uniquely assigned | Unresolved names | India reference intersection (approx km²) | Level-6 polygon coverage (%) |
|---|---|---:|---:|---:|---:|
| MM-01 | Sagaing | 6248 | 124 | 34.86215 | 85.4981 |
| MM-02 | Bago | 5948 | 36 | 0 | 80.2374 |
| MM-03 | Magway | 6740 | 1459 | 0 | 100 |
| MM-04 | Mandalay | 5367 | 229 | 0 | 100 |
| MM-05 | Tanintharyi | 1463 | 7 | 0 | 100 |
| MM-06 | Yangon | 1993 | 27 | 0 | 63.3852 |
| MM-07 | Ayeyarwady | 10199 | 22 | 0 | 99.9994 |
| MM-11 | Kachin | 1687 | 45 | 63.66190 | 99.55 |
| MM-12 | Kayah | 491 | 0 | 0 | 100 |
| MM-13 | Kayin | 1595 | 31 | 0 | 100 |
| MM-14 | Chin | 1344 | 3 | 52.11682 | 100 |
| MM-15 | Mon | 1036 | 18 | 0 | 100 |
| MM-16 | Rakhine | 3782 | 17 | 0 | 100 |
| MM-17 | Shan | 10541 | 718 | 0 | 88.3869 |
| MM-18 | Naypyitaw | 839 | 8 | 0 | 100 |
| **Total** | | **59273** | **2744** | **150.64087** | |

These are discovery counts, not final deduplicated place rows. Of the remaining settlement candidates, 772 did not intersect any state/region, 104 intersected the India exclusion (100 outside the Myanmar state/region footprints), and 15 lacked a point. Four features intersected both the source region and the SOI exclusion: Namphalong Bazar, Z. Choro, Kaka and Choro Khunou, all in MM-01. These need identity and boundary-source review; the geometric overlap is not a determination of sovereignty.

The national administrative footprint exceeds the union of selected regions by about 82,594 km². A large gap witness lies offshore; maritime extent must not be interpreted as missing land coverage or used to fill sea with a land fallback. The Yangon source includes two remote maritime components. Verify land/water classification and actual district identity separately.

District gaps are especially visible in Bago, Sagaing, Shan and Yangon. Not all level-6 relations are necessarily districts; cross-check self-administered zones and real district hierarchy. Three Myanmar level-6 relations are explicitly flagged for inner rings unsupported by the original collector: 16742699 (Hsee Lu), 17020741 (Mupang), 17020742 (Kutkai). Collect original outer and inner geometry, then use the existing schema-v3 partition/guard approach rather than silently filling holes.

## Next steps and evidence sources

- Compare state, district, township and settlement identities with [MIMU GIS resources](https://www.themimu.info/gis-resources), [MIMU administrative boundaries](https://data.themimu.info/en/dataset/myanmar-administrative-boundary), [MIMU settlement points](https://data.themimu.info/en/dataset/myanmar-settlements), and [HDX COD-AB Myanmar](https://data.humdata.org/dataset/cod-ab-mmr). These provide independent evidence and bilingual/romanized labels. Record exact versions, checksums, attribution and applicable reuse conditions before incorporating records. Do not match by spelling alone or treat mismatched boundary scales as proof of ownership.
- Inspect Indian/Myanmar source conflicts in both directions, including the actual current Indian AR, MN, NL and MZ packs. Any genuine non-Indian territory unexpectedly covered by the reference must be reviewed, not silently deleted. Reverse pack audit not yet performed in this stage.
- Prefer established source-backed Latin names; preserve original native spelling in evidence, and distinguish any generated romanization from attested spelling. 2,744 currently eligible settlement candidates require additional name review. No sidecars or translated maps yet.
- Verify schema-v3 partitioning, RTree, byte checksums, stable IDs, coordinate tests, Android download guidance, coast/water behavior, and final serialized pack guard. Activate only the new SOI catalog after all publication gates pass.

## Reproduction

From the feature branch, with GDAL Python bindings (e.g. Ubuntu system Python with python3-gdal), run:

    /usr/bin/python3 scripts/countries/audit_myanmar_review.py \
      --review-zip /mnt/c/AR_Files/localtell-myanmar-review-v1.zip \
      --reference /path/to/india-priority-exclusion.geojson.gz \
      --report /path/to/new-myanmar-audit.json

The script pins the exact ZIP and reference SHA-256. It writes a new review report only and does not build or publish packs.
