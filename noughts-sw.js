/* Noughts & Crosses service worker. Only touches this game's own files, so the rest of the site is never cached or intercepted.
   Network first, so updates show straight away when online; falls back to the saved copy offline.
   Bump CACHE to force every device to refresh. */
var CACHE = 'noughts-v11';
var FILES = ['noughts.html', 'noughts.webmanifest', 'noughts-favicon.svg', 'noughts-icon-192.png', 'noughts-icon-512.png', 'noughts-icon-maskable-512.png', 'noughts-apple-touch-icon.png', 'menu.js', 'menu.css'];

self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) {
    return Promise.all(FILES.map(function (f) { return c.add(f).catch(function () {}); }));
  }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.filter(function (k) { return k !== CACHE; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var url = new URL(req.url);
  if (url.origin !== location.origin) return;
  var file = url.pathname.split('/').pop();
  if (FILES.indexOf(file) === -1) return;
  e.respondWith(
    fetch(req).then(function (res) {
      var copy = res.clone();
      caches.open(CACHE).then(function (c) { c.put(req, copy); });
      return res;
    }).catch(function () { return caches.match(req, { ignoreSearch: true }); })
  );
});
