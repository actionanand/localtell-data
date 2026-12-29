# Runtime country catalog and announcements

The Android remote-catalog migration needs one client update. After that, release data and edit the static JSON in this repository; compatible flat countries do not require a client release. India remains primary. Nothing here changes geographic resolution, recommendation, pack install or announcement UI behavior.

## Catalog

The runtime client reads catalog/countries.json on master. A valid catalog uses schemaVersion 1, a countries array, and entries containing countryCode, countryName, packType, layout, manifestUrl, enabled. India must remain enabled with state_ut and regions. Other countries use flat. URLs must be explicit tagged manifests under this repository; IDs must be unique. Never point to the repository-wide latest release. India, Sri Lanka and Nepal are currently enabled. For future countries, keep their entries disabled until the data is public and verified.

The optional [localized place-name API](localized-names-api.md) adds language-manifest discovery without changing any base release. Older clients ignore the additional catalog property. Initially India advertises an empty language manifest.

For each future country:
1. Publish and independently verify the release and manifest, including pack hashes.
2. Add/enable a country entry.
3. Run python3 scripts/validate_runtime_catalog.py.
4. Publish the catalog change to master. App users with the remote-catalog version discover it on refresh; the last validated catalog or original bundled sources are used if retrieval fails.
5. For the first remote-catalog app version, record its actual Android versionCode; use this as the minimum compatible version for announcements about remotely added countries. Do not change the automated Android version file.

## Announcements

The existing announcements/home.json is the separate, authoritative source for Home and Easy notices. No app republish is needed for content edits. The Nepal notice is enabled with priority 101, its existing minVersionCode 50 and expiry 2027-03-25T00:00:00Z. Expiry is optional; use it for time-limited notices. Do not modify version bounds without checking actual compatibility. Supply nonblank English, Tamil and Sanskrit in every published title and message. The client retains English fallback for legacy documents or other locales. Use unique IDs for new subjects and revision increments for revised subjects.

Supported existing types: general, feature, maintenance, downtime, migration, critical. For example, to stage an outage, add the following object to announcements (replace the date/text with real information and enable only when needed):

```json
{
  "id": "service-status-example",
  "enabled": false,
  "type": "downtime",
  "revision": 1,
  "repeatPolicy": "every_launch",
  "priority": 1000,
  "title": {
    "en": "Pack downloads temporarily unavailable",
    "ta": "தொகுப்புப் பதிவிறக்கங்கள் தற்காலிகமாகக் கிடைக்கவில்லை",
    "sa": "सञ्चयावरोहणम् अस्थायिरूपेण अनुपलब्धम्"
  },
  "message": {
    "en": "We are working to restore downloads. Installed offline data remains usable.",
    "ta": "பதிவிறக்கங்களை மீண்டும் செயல்படுத்தி வருகிறோம். ஏற்கெனவே நிறுவிய இணையமில்லா தரவைப் பயன்படுத்தலாம்.",
    "sa": "अवरोहणसेवां पुनः स्थापयितुं वयं प्रयतामहे। संस्थापिताः अन्तर्जालरहितदत्तांशाः उपयोक्तुं शक्यन्ते।"
  },
  "action": "none"
}
```

Add a real expiry for temporary notices, and disable/remove them after recovery. The existing app selects the highest-priority eligible notice on Home/Easy, before location results, and preserves dismissal and results-loaded suppression. This is best-effort foreground refresh via GitHub, not an instant push notification, forced dialog or remote kill switch. Never claim an app outage unless verified. The example above stays disabled and is not added to the live JSON.

The independent [Coverage information](remote-coverage-info.md) can be updated in coverage/info.json. Keep the content aligned with enabled countries.

No local machine paths or raw OSM files belong in the runtime documents.
