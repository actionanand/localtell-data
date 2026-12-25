import type { CountryManifestSource } from './pack-manifest';

export const COUNTRY_CATALOG_URL = 'https://raw.githubusercontent.com/actionanand/localtell-data/master/catalog/countries.json';
const MAX_BYTES = 64 * 1024;
const RELEASE_PREFIX = 'https://github.com/actionanand/localtell-data/releases/download/';

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function requireValid(condition: boolean, message: string): asserts condition {
  if (!condition) throw new Error(message);
}

/** Shared by the browser and the Node Pages mirror. All entries are validated, even disabled ones. */
export function parseCountrySourceCatalog(text: string): CountryManifestSource[] {
  requireValid(new TextEncoder().encode(text).byteLength <= MAX_BYTES, 'Country catalog is too large');
  const doc: unknown = JSON.parse(text);
  requireValid(record(doc) && doc['schemaVersion'] === 1, 'Unsupported country catalog schema');
  const countries = doc['countries'];
  requireValid(Array.isArray(countries) && countries.length >= 1 && countries.length <= 250, 'Invalid country count');
  const codes = new Set<string>();
  const urls = new Set<string>();
  const enabled: CountryManifestSource[] = [];
  for (const entry of countries as unknown[]) {
    requireValid(record(entry), 'Invalid country entry');
    const code = entry['countryCode'];
    const name = entry['countryName'];
    const type = entry['packType'];
    const layout = entry['layout'];
    const url = entry['manifestUrl'];
    const isEnabled = entry['enabled'];
    requireValid(typeof code === 'string' && /^[A-Z]{2}$/.test(code) && !codes.has(code), 'Invalid or duplicate country code');
    requireValid(typeof name === 'string' && name.trim().length > 0 && name.trim().length <= 100 && [...name].every((char) => { const n = char.charCodeAt(0); return n >= 32 && (n < 127 || n > 159); }), 'Invalid country name');
    requireValid(typeof type === 'string' && /^[a-z][a-z0-9_]{0,31}$/.test(type), 'Invalid pack type');
    requireValid(typeof isEnabled === 'boolean', 'Country enabled must be a boolean');
    requireValid(typeof url === 'string' && url.startsWith(RELEASE_PREFIX) && !urls.has(url), 'Untrusted or duplicate manifest URL');
    const [tag, manifest, ...extra] = url.slice(RELEASE_PREFIX.length).split('/');
    const expected = code === 'IN' ? 'manifest.json' : `manifest-${code}.json`;
    requireValid(!extra.length && /^[A-Za-z0-9][A-Za-z0-9._-]{0,100}$/.test(tag) && manifest === expected, 'Unexpected manifest URL');
    requireValid(code === 'IN' ? isEnabled && name.trim() === 'India' && type === 'state_ut' && layout === 'regions' : layout === 'flat', 'Invalid country layout or disabled India');
    codes.add(code);
    urls.add(url);
    if (isEnabled) enabled.push({ countryCode: code, countryName: name.trim(), packType: type, layout: code === 'IN' ? 'REGIONS' : 'FLAT', manifestUrl: url, sourceOrder: enabled.length });
  }
  requireValid(enabled.some((source) => source.countryCode === 'IN'), 'India source is required');
  return enabled.sort((a, b) => Number(b.countryCode === 'IN') - Number(a.countryCode === 'IN') || a.sourceOrder - b.sourceOrder)
    .map((source, sourceOrder) => ({ ...source, sourceOrder }));
}

export async function fetchCountrySourceCatalog(url = COUNTRY_CATALOG_URL): Promise<{ text: string; sources: CountryManifestSource[] }> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch(url, { credentials: 'omit', referrerPolicy: 'no-referrer', cache: 'no-cache', redirect: 'error', signal: controller.signal, headers: { Accept: 'application/json' } });
    const body = response.body;
    requireValid(response.ok && body !== null && Number(response.headers.get('content-length')) <= MAX_BYTES, 'Country catalog request failed');
    const reader = body.getReader();
    const decoder = new TextDecoder('utf-8', { fatal: true });
    let total = 0;
    let text = '';
    try {
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        total += value.byteLength;
        requireValid(total <= MAX_BYTES, 'Country catalog is too large');
        text += decoder.decode(value, { stream: true });
      }
      text += decoder.decode();
    } finally {
      await reader.cancel().catch(() => undefined);
    }
    return { text, sources: parseCountrySourceCatalog(text) };
  } finally {
    clearTimeout(timer);
  }
}
