# Runtime country catalog and announcements

The Android remote-catalog migration needs one client update. After that, release data and edit the static JSON in this repository; compatible flat countries do not require a client release. India remains primary. Nothing here changes geographic resolution, recommendation, pack install or announcement UI behavior.

## Catalog

The runtime client reads catalog/countries.json on master. A valid catalog uses schemaVersion 1, a countries array, and entries containing countryCode, countryName, packType, layout, manifestUrl, enabled. India must remain enabled with state_ut and regions. Other countries use flat. URLs must be explicit tagged manifests under this repository; IDs must be unique. Never point to the repository-wide latest release. India, Sri Lanka and Nepal are currently enabled. For future countries, keep their entries disabled until the data is public and verified.

For each future country:
1. Publish and independently verify the release and manifest, including pack hashes.
2. Add/enable a country entry.
3. Run python3 scripts/validate_runtime_catalog.py.
4. Publish the catalog change to master. App users with the remote-catalog version discover it on refresh; the last validated catalog or original bundled sources are used if retrieval fails.
5. For the first remote-catalog app version, record its actual Android versionCode; use this as the minimum compatible version for announcements about remotely added countries. Do not change the automated Android version file.

## Announcements

The existing announcements/home.json is the separate, authoritative source for Home and Easy notices. No app republish is needed for content edits. The Nepal notice is enabled with priority 101, its existing minVersionCode 50 and no expiry. Expiry is optional; use it for time-limited notices. Do not modify version bounds without checking actual compatibility. The title and message are plain text; unsupported/missing translations fall back to English. Use unique IDs for new subjects and revision increments for revised subjects.

Supported existing types: general, feature, maintenance, downtime, migration, critical. For example, to stage an outage, add the following object to announcements (replace the date/text with real information and enable only when needed):

```json
{
  "id": "service-status-example",
  "enabled": false,
  "type": "downtime",
  "revision": 1,
  "repeatPolicy": "every_launch",
  "priority": 1000,
  "title": { "en": "Pack downloads temporarily unavailable" },
  "message": { "en": "We are working to restore downloads. Installed offline data remains usable." },
  "action": "none"
}
```

Add a real expiry for temporary notices, and disable/remove them after recovery. The existing app selects the highest-priority eligible notice on Home/Easy, before location results, and preserves dismissal and results-loaded suppression. This is best-effort foreground refresh via GitHub, not an instant push notification, forced dialog or remote kill switch. Never claim an app outage unless verified. The example above stays disabled and is not added to the live JSON.

The independent [Coverage information](remote-coverage-info.md) can be updated in coverage/info.json. Keep the content aligned with enabled countries.

No local machine paths or raw OSM files belong in the runtime documents.
