# LocalTell Nepal geographic pack guide

Nepal configuration is finalized for the reviewed source snapshot; local real-data inspection, build, validation and the configured coordinate smoke tests passed on 2026-12-24; packaging and publication remain pending. Nepal is not yet supported in a production release.

| Field | Reviewed source mapping |
|---|---|
| Country | Nepal (NP) |
| Pack type | Province |
| Pack boundary | admin_level 4 |
| District | admin_level 6 |
| Subdistrict | Disabled until independently verified |
| Localities | Existing seven schema-v3 locality types |

The discovery summary confirms seven province candidates and 77 named district relations with usable outer-ring assembly and a single Nepal province parent candidate. Their district counts are 14, 8, 13, 11, 12, 10 and 9 in province order. The 77 relation IDs are mapped to internal codes, not fabricated ISO codes. The configuration pins the reviewed source SHA-256 and contains smoke test coordinates; additional real settlement polygon review and release verification are still required. Native settlement names are retained; administrative names prefer English where tagged, then use the source name. Review this policy against discovery results.

Settlement polygons use a configurable simplification tolerance of 0.00015 degrees (the existing Sri Lanka default); administrative boundaries remain unsimplified in Nepal strict mode. The offline schema retains the same seven locality types, and municipality/ward data is intentionally excluded until verified.

The pack metadata retains the source hash and selected district level. This is additive metadata; the existing manifest and SQLite schema contracts remain unchanged. The existing client expects level-4 extent boundaries. Required boundaries with incomplete geometry or inner holes are blocked by strict mode because the schema-v3 client cannot accurately encode holes. Local inspection found all seven provinces and 77 curated districts. Thirteen configured coordinates passed in all seven databases (91 lookups), including wrong-province and India-side checks. These are sampled checks, not proof of exhaustive coverage or border accuracy. All positive samples used nearest-place fallback; see the build guide for additional real polygon checks.

After successful release, the client catalog may register the following entry (do not enable before verifying that the manifest and all assets exist):

```json
{
  "countryCode": "NP",
  "countryName": "Nepal",
  "packType": "province",
  "layout": "flat",
  "manifestUrl": "https://github.com/actionanand/localtell-data/releases/download/country-np-v1/manifest-NP.json"
}
```

See [Nepal data build guide](localtell-nepal-data-build-guide.md) for steps and quality gates.
