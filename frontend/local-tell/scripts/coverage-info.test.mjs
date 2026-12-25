import assert from 'node:assert/strict';
import { test } from 'node:test';
import { parseCoverageInfo, localizeCoverageText, fetchCoverageInfo, defaultCoverage } from '../src/app/core/geographic-packs/coverage-info.ts';

const doc = { schemaVersion: 1, enabled: true, title: { en: 'Coverage', ta: 'சேவைப் பரப்பு' }, message: { en: 'Offline coverage' } };
const parse = (changes = {}) => parseCoverageInfo(JSON.stringify({ ...doc, ...changes }));

test('coverage accepts optional email, and missing translations fall back to English', () => {
  const info = parse();
  assert.equal(info.contactEmail, null);
  assert.equal(localizeCoverageText(info.title, 'ta-IN'), 'சேவைப் பரப்பு');
  assert.equal(localizeCoverageText(info.title, 'sa'), 'Coverage');
  assert.equal(parse({ contactEmail: 'anand.official.in@gmail.com' }).contactEmail, 'anand.official.in@gmail.com');
  assert.equal(parse({ contactEmail: 'local-tell+coverage@example.com' }).contactEmail, 'local-tell+coverage@example.com');
  assert.equal(parse({ contactEmail: 'https://example.com' }).contactEmail, null);
});

test('disabled, malformed and oversized documents cannot replace defaults', () => {
  assert.equal(parse({ enabled: false }), null);
  assert.throws(() => parse({ schemaVersion: 2 }));
  assert.throws(() => parse({ enabled: 'true' }));
  assert.throws(() => parse({ title: { en: ' ' } }));
  assert.throws(() => parse({ message: { en: 'a'.repeat(65536) } }));
});

test('network failures remain errors for the caller to use the default message', async (t) => {
  t.mock.method(globalThis, 'fetch', async () => new Response('unavailable', { status: 503 }));
  await assert.rejects(fetchCoverageInfo('https://example.com/coverage.json', new AbortController().signal));
});

test('successful fetch parses the remote document and uses no-store', async (t) => {
  const fetchMock = t.mock.method(globalThis, 'fetch', async () => new Response(JSON.stringify(doc)));
  const result = await fetchCoverageInfo('https://example.com/coverage.json', new AbortController().signal);
  assert.equal(result.title.en, 'Coverage');
  assert.equal(fetchMock.mock.calls[0].arguments[1].cache, 'no-store');
});

test('bundled offline coverage is localized in English, Tamil and Sanskrit', () => {
  assert.equal(defaultCoverage('en').title, 'Coverage');
  assert.equal(defaultCoverage('ta-IN').title, 'ஆதரவு பரப்பு');
  assert.equal(defaultCoverage('sa-IN').title, 'आवरणम्');
  assert.match(defaultCoverage('ta').message, /இந்தியா/);
  assert.match(defaultCoverage('sa').message, /भारत/);
  assert.equal(defaultCoverage('fr').message, defaultCoverage('en').message);
  assert.equal(defaultCoverage('ta').contactEmail, null);
});
