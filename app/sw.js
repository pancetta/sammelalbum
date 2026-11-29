// Offline launch: keep the app's own files in a cache, serve them from there,
// and refresh them in the background (an update shows on the next start).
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

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    const hit = await c.match(e.request, {ignoreSearch: true});
    const net = fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; })
      .catch(() => hit || Response.error());
    e.waitUntil(net.then(() => {}, () => {}));  // let the background refresh finish
    return hit || net;
  })());
});
