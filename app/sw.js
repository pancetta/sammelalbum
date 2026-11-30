// Offline launch: keep the app's own files in a cache, serve them from there,
// and refresh them in the background. When the page itself changed, tell the open app,
// which then offers "Neue Version da · Jetzt laden".
const CACHE = 'sammelalbum-v1';
const FILES = ['./', 'index.html', 'manifest.webmanifest', 'icon.svg', 'icon-180.png', 'icon-192.png', 'icon-512.png',
  'vendor/qrcode.js', 'vendor/jsQR.js',
  ...['barlow-400', 'barlow-500', 'barlow-600', 'barlow-condensed-600', 'barlow-condensed-700', 'barlow-condensed-800']
    .flatMap(f => [`fonts/${f}-latin.woff2`, `fonts/${f}-latin-ext.woff2`])];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES)));
  self.skipWaiting();
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

const notify = () => self.clients.matchAll({type: 'window'})
  .then(cs => cs.forEach(cl => cl.postMessage({type: 'update'})));

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    const hit = await c.match(e.request, {ignoreSearch: true});
    const page = e.request.mode === 'navigate' || /\/(index\.html)?$/.test(url.pathname);
    const old = page && hit ? hit.clone() : null;  // copy now: the browser reads `hit` itself once it is returned
    const net = fetch(e.request).then(async r => {
      if (r.ok) {
        if (old && await old.text() !== await r.clone().text()) notify();
        await c.put(e.request, r.clone());
      }
      return r;
    }).catch(() => hit || Response.error());
    e.waitUntil(net.then(() => {}, () => {}));  // let the background refresh finish
    return hit || net;
  })());
});
