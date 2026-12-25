export interface CoverageInfo {
  readonly title: Readonly<Record<string, string>>;
  readonly message: Readonly<Record<string, string>>;
  readonly contactEmail: string | null;
}

const MAX_BYTES = 64 * 1024;
const EMAIL = /^[A-Za-z0-9._+\-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}$/;
export const DEFAULT_COVERAGE_MESSAGE = 'LocalTell currently supports India and selected nearby countries. More countries are planned for future updates. If your country is not listed yet, please check again after a future update.';

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function localized(value: unknown, maxLength: number): Record<string, string> {
  if (!record(value)) throw new Error('Invalid coverage text');
  const result: Record<string, string> = {};
  for (const language of ['en', 'ta', 'sa']) {
    const text = value[language];
    if (text === null || text === undefined || text === '') continue;
    if (typeof text !== 'string' || !text.trim() || text.length > maxLength) throw new Error('Invalid coverage text');
    result[language] = text;
  }
  if (!result['en']) throw new Error('Missing English coverage text');
  return result;
}

export function parseCoverageInfo(text: string): CoverageInfo | null {
  if (new TextEncoder().encode(text).byteLength > MAX_BYTES) throw new Error('Coverage document too large');
  const root: unknown = JSON.parse(text);
  if (!record(root) || root['schemaVersion'] !== 1 || typeof root['enabled'] !== 'boolean') throw new Error('Invalid coverage schema');
  if (!root['enabled']) return null;
  const email = root['contactEmail'];
  return {
    title: localized(root['title'], 120),
    message: localized(root['message'], 1200),
    contactEmail: typeof email === 'string' && email.length <= 254 && EMAIL.test(email) ? email : null,
  };
}

export function localizeCoverageText(text: Readonly<Record<string, string>>, language: string): string {
  const code = language.split('-')[0].toLowerCase();
  return Object.hasOwn(text, code) ? text[code] : text['en'];
}

/** Never cache remote coverage text; return null only for a valid disabled document. */
export async function fetchCoverageInfo(url: string, signal: AbortSignal): Promise<CoverageInfo | null> {
  const response = await fetch(url, { credentials: 'omit', referrerPolicy: 'no-referrer', cache: 'no-store', redirect: 'error', signal, headers: { Accept: 'application/json' } });
  const body = response.body;
  if (!response.ok || !body || Number(response.headers.get('content-length')) > MAX_BYTES) throw new Error('Coverage request failed');
  const reader = body.getReader();
  const decoder = new TextDecoder('utf-8', { fatal: true });
  let total = 0;
  let text = '';
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > MAX_BYTES) throw new Error('Coverage document too large');
      text += decoder.decode(value, { stream: true });
    }
    text += decoder.decode();
  } finally {
    await reader.cancel().catch(() => undefined);
  }
  return parseCoverageInfo(text);
}
