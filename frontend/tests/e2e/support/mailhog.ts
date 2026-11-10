// Reads the emails FinBot sent from MailHog's HTTP API, so journeys can follow
// confirmation and reset links exactly as a user would.
import { expect, type APIRequestContext } from '@playwright/test';

const MAILHOG_API = process.env.MAILHOG_API_URL ?? 'http://127.0.0.1:8025';
const DELIVERY_TIMEOUT_MS = 30_000;
const MIN_BASE64_BLOCK = 16;

interface MailHogMessage {
  Raw: { Data: string };
}

interface MailHogSearch {
  items: MailHogMessage[];
}

/**
 * Every plausible decoding of a raw message. The body may be sent as base64 or
 * quoted-printable, and searching all of them is simpler than parsing MIME.
 */
function readableForms(raw: string): string[] {
  const forms = [raw];
  for (const block of raw.split(/\r?\n\r?\n/)) {
    const compact = block
      .split(/\r?\n/)
      .filter((line) => !line.startsWith('--'))
      .join('');
    if (compact.length >= MIN_BASE64_BLOCK && /^[A-Za-z0-9+/]+=*$/.test(compact)) {
      forms.push(Buffer.from(compact, 'base64').toString('utf8'));
    }
  }
  forms.push(
    raw
      .replace(/=\r?\n/g, '')
      .replace(/=([0-9A-F]{2})/g, (_, hex: string) => String.fromCharCode(parseInt(hex, 16))),
  );
  return forms;
}

function findLink(messages: MailHogMessage[], path: string): string | null {
  const pattern = new RegExp(`https?://[^\\s"<>]*${path}#token=[A-Za-z0-9_-]+`);
  for (const message of messages) {
    for (const form of readableForms(message.Raw.Data)) {
      const match = pattern.exec(form);
      if (match !== null) {
        return match[0];
      }
    }
  }
  return null;
}

/** Wait for the worker to deliver an email to ``recipient`` containing a link to ``path``. */
export async function waitForEmailLink(
  request: APIRequestContext,
  recipient: string,
  path: string,
): Promise<string> {
  const found: { link: string | null } = { link: null };
  await expect
    .poll(
      async () => {
        const response = await request.get(`${MAILHOG_API}/api/v2/search`, {
          params: { kind: 'to', query: recipient },
        });
        const search = (await response.json()) as MailHogSearch;
        found.link = findLink(search.items, path);
        return found.link;
      },
      { timeout: DELIVERY_TIMEOUT_MS, message: `no email with a ${path} link for ${recipient}` },
    )
    .not.toBeNull();
  if (found.link === null) {
    throw new Error(`no email with a ${path} link for ${recipient}`);
  }
  return found.link;
}
