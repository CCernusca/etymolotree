// Cloudflare Worker: forwards EtymoloTree's word lookups to lexvo.com.
//
// Does the same job as lexvo_local.py for the GitHub Pages copy of the app:
// lexvo.com is http only and sends no CORS headers, so an https page cannot read it
// directly. Only /info/<lang>/<word> paths are forwarded, and only to lexvo.com.

const LEXVO = 'http://www.lexvo.com';
const ALLOWED_ORIGINS = new Set(['https://ccernusca.github.io']);
const ENTRY = /^\/info\/[A-Za-z0-9_-]+\/[^/?#\s]+$/;

export default {
  async fetch(request) {
    const origin = request.headers.get('Origin');
    // Requests from other websites are refused; requests without an Origin (curl, tests) are allowed.
    if (origin && !ALLOWED_ORIGINS.has(origin)) return reply(403, 'text/plain', 'Origin not allowed', null);

    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: {
        ...corsHeaders(origin), 'Access-Control-Allow-Methods': 'GET', 'Access-Control-Max-Age': '86400' } });
    }
    if (request.method !== 'GET') return reply(405, 'text/plain', 'Method not allowed', origin);

    const url = new URL(request.url);
    if (url.search || !ENTRY.test(url.pathname)) return reply(404, 'text/plain', 'Not found', origin);

    try {
      const upstream = await fetch(LEXVO + url.pathname, {
        headers: { 'User-Agent': 'etymolotree-proxy' },
        signal: AbortSignal.timeout(30000),
        cf: { cacheEverything: true, cacheTtl: 86400 },   // cache entries for a day, to spare lexvo.com
      });
      if (!upstream.ok) return reply(upstream.status, 'text/plain', 'lexvo.com returned an error', origin);
      return reply(200, upstream.headers.get('Content-Type') || 'text/html', upstream.body, origin);
    } catch (error) {                                       // no connection, timeout, ...
      return reply(502, 'text/plain; charset=utf-8', String(error), origin);
    }
  },
};

function corsHeaders(origin) {
  return origin ? {
    'Access-Control-Allow-Origin': origin,
    'Access-Control-Expose-Headers': 'X-Lexvo-Local',
    'Vary': 'Origin',
  } : { 'Vary': 'Origin' };
}

function reply(status, contentType, body, origin) {
  return new Response(body, { status, headers: {
    ...corsHeaders(origin),
    'Content-Type': contentType,
    'X-Lexvo-Local': '1',                                   // tells index.html the proxy answered
  } });
}
