// Emailed links carry their token in the URL fragment (``#token=...``), which
// browsers never send to a server, so it cannot end up in proxy or access logs.

/** The token in a location hash such as ``#token=abc``, or null when absent. */
export function readLinkToken(hash: string): string | null {
  const token = new URLSearchParams(hash.replace(/^#/, '')).get('token');
  return token === null || token === '' ? null : token;
}
