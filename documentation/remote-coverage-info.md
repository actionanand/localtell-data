# Remote Coverage information

The Android and Web Offline Data pages read `https://raw.githubusercontent.com/actionanand/localtell-data/master/coverage/info.json`. Edit `coverage/info.json` on master to update the message without a client release, after the compatible clients have shipped.

## Contract

- `schemaVersion`: 1.
- `enabled`: boolean. Set false to use the original default text.
- `title`: localized plain text, required nonblank English (`en`), optional Tamil (`ta`) and Sanskrit (`sa`); maximum 120 characters per language.
- `message`: same localization rules, maximum 1200 characters per language.
- `contactEmail`: optional plain email address. Omit, use null, or leave empty to hide it. Invalid/non-email values are ignored. No remote URLs or executable markup are used.
- Maximum response size: 64 KiB. No location/user data is sent and no remote coverage document is stored for offline use.

When offline, during loading, disabled, invalid, or on network failure, the existing Android resource message (and the same English default on Web) is displayed. On Android the screen observes validated connectivity while foregrounded; on Web it observes browser connectivity. Entering the screen, reconnecting, or manually refreshing requests fresh content. Requests do not block geographic downloads or change the authoritative country catalog.

Example without contact email:

```json
{
  "schemaVersion": 1,
  "enabled": true,
  "title": { "en": "Coverage" },
  "message": { "en": "LocalTell supports India and selected nearby countries." }
}
```

For future countries, publish and validate the packs, enable the country in `catalog/countries.json`, then update coverage text and the independent announcement as appropriate. Keep country data and names unchanged; translated coverage text is UI copy only.

## Announcement expiry and priority

`expiresAt` is optional; omitting it keeps a notice eligible until disabled, removed, or excluded by other rules. Use expiry for planned outages or genuinely time-limited messages. The Nepal notice has priority 101 (one above Sri Lanka), no expiry, and its existing minimum version code 50. The old Sri Lanka notice retains its own settings. The existing client only shows the highest eligible undismissed announcement and still suppresses notices after location results. No Android version file is changed.
