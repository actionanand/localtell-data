import assert from 'node:assert/strict';
import test from 'node:test';
import { parseCountrySourceCatalog, fetchCountrySourceCatalog, COUNTRY_CATALOG_URL } from '../src/app/core/geographic-packs/country-source-catalog.ts';

const source = (countryCode, enabled = true) => ({
  countryCode,
  countryName: countryCode === 'IN' ? 'India' : countryCode === 'LK' ? 'Sri Lanka' : 'Nepal',
  packType: countryCode === 'IN' ? 'state_ut' : 'province',
  layout: countryCode === 'IN' ? 'regions' : 'flat',
  manifestUrl: 'https://github.com/actionanand/localtell-data/releases/download/' +
    (countryCode === 'IN' ? 'cell-data-v3/manifest.json' : `country-${countryCode.toLowerCase()}-v1/manifest-${countryCode}.json`),
  enabled,
});
const json = (...countries) => JSON.stringify({schemaVersion: 1, countries});

test('remote sources normalize layouts, pin India first and exclude disabled countries', () => {
  const parsed = parseCountrySourceCatalog(json(source('LK'), source('NP'), source('IN')));
  assert.deepEqual(parsed.map(({countryCode, layout, sourceOrder}) => [countryCode, layout, sourceOrder]),
    [['IN', 'REGIONS', 0], ['LK', 'FLAT', 1], ['NP', 'FLAT', 2]]);
  assert.deepEqual(parseCountrySourceCatalog(json(source('IN'), source('LK', false), source('NP'))).map(s => s.countryCode), ['IN', 'NP']);
});

test('rejects invalid catalogs instead of silently changing India or trusting URLs', () => {
  for (const text of [
    json(source('LK')),
    json(source('IN', false)),
    json(source('IN'), source('IN')),
    json(source('IN'), {...source('NP'), enabled: 'true'}),
    json(source('IN'), {...source('NP'), layout: 'regions'}),
    json(source('IN'), {...source('NP'), manifestUrl: 'https://evil.test/manifest-NP.json'}),
    json(source('IN'), {...source('NP'), manifestUrl: source('LK').manifestUrl}),
    json(source('IN'), {...source('NP'), manifestUrl: source('NP').manifestUrl + '?x=1'}),
    JSON.stringify({schemaVersion: 2, countries: [source('IN')]}),
    ' '.repeat(65537),
  ]) assert.throws(() => parseCountrySourceCatalog(text));
});

test('shared fetch uses the same source as Android, omits credentials and refuses redirects', async (t) => {
  const mock = t.mock.method(globalThis, 'fetch', async (url, options) => {
    assert.equal(url, COUNTRY_CATALOG_URL);
    assert.equal(options.credentials, 'omit');
    assert.equal(options.redirect, 'error');
    assert.equal(options.referrerPolicy, 'no-referrer');
    return new Response(json(source('IN'), source('NP')));
  });
  const result = await fetchCountrySourceCatalog();
  assert.deepEqual(result.sources.map(s => s.countryCode), ['IN', 'NP']);
  assert.equal(mock.mock.callCount(), 1);
});

test('remote HTTP and oversized document failures reject the request', async (t) => {
  const mock = t.mock.method(globalThis, 'fetch', async () => new Response('not found', {status: 404}));
  await assert.rejects(fetchCountrySourceCatalog());
  mock.mock.mockImplementation(async () => new Response('x'.repeat(65537)));
  await assert.rejects(fetchCountrySourceCatalog());
});
