// The game's program and its data, packed as small as they can be. Pages packs only what is under 25 MiB unpacked, and only
// lightly; packed beforehand they are app/<name>.br.bin and app/<name>.gz.bin, and this says so to the browser, which then
// unpacks them itself. Chrome cannot do that in a script (DecompressionStream knows no Brotli there). _routes.json sends
// only /program/ here, so all other files stay plain files. If this does not answer, loader.js takes the .gz.bin.
const TYPES = {wasm:'application/wasm', data:'application/octet-stream'};

export async function onRequestGet({request, env, params}) {
  // Cloudflare writes its own Accept-Encoding into the request; what the browser said is in cf.
  const accepts = request.cf?.clientAcceptEncoding ?? request.headers.get('Accept-Encoding') ?? '';
  const [ending, encoding] = /\bbr\b/.test(accepts) ? ['br', 'br'] : ['gz', 'gzip'];
  const type = TYPES[params.name.split('.').pop()];
  const file = type && await env.ASSETS.fetch(new URL(`/app/${params.name}.${ending}.bin`, request.url));
  if (!file?.ok) return new Response('Not found', {status:404, headers:{'Cache-Control':'no-store'}});
  return new Response(file.body, {encodeBody:'manual', headers:{
    'Content-Type':type, 'Content-Encoding':encoding, 'Vary':'Accept-Encoding',
    'Cache-Control':'public, max-age=31536000, immutable, no-transform',
    'Cross-Origin-Resource-Policy':'same-origin', 'X-Robots-Tag':'noindex'
  }});
}
