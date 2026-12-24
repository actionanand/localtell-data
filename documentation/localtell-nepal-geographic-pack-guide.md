# LocalTell Nepal geographic pack guide

This is a planned schema-v3 country; Nepal is not yet supported in a production release.

| Field | Initial candidate |
|---|---|
| Country | Nepal (NP) |
| Pack type | Province |
| Pack boundary | admin_level 4 (verify) |
| District | admin_level 6 (verify) |
| Subdistrict | Disabled until independently verified |
| Localities | Existing seven schema-v3 locality types |

The expected seven provinces and 77 districts are hypotheses to verify using the actual source. The configuration contains no unverified pack IDs, district assignments or coordinate fixtures. Native settlement names are retained; administrative names prefer English where tagged, then use the source name. Review this policy against discovery results.

Settlement polygons use a configurable simplification tolerance of 0.00015 degrees (the existing Sri Lanka default); administrative boundaries remain unsimplified in Nepal strict mode. The offline schema retains the same seven locality types, and municipality/ward data is intentionally excluded until verified.

The pack metadata retains the source hash and selected district level. This is additive metadata; the existing manifest and SQLite schema contracts remain unchanged. The existing client expects level-4 extent boundaries. Required boundaries with incomplete geometry or inner holes are blocked by strict mode because the schema-v3 client cannot accurately encode holes. No proof of actual Nepal coverage or border accuracy exists until the real data is inspected and validated.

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
