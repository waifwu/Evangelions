// Serves the Google Search Console HTML verification file directly with HTTP 200
// (bypassing Cloudflare Pages' automatic .html -> 308 clean-URL redirect).
export function onRequestGet() {
  return new Response('google-site-verification: google0f2350a232909af9.html\n', {
    headers: {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'public, max-age=86400'
    }
  });
}
