const CACHE = 'dosenest-cache-v4';
const FILES = ['dosenest.html','dosenest.webmanifest','dosenest-icon-512.png','dosenest-icon-capsule.png'];
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES))); });
// Only ever delete DoseNest's own old caches: other apps share this site.
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(n => n.startsWith('dosenest-') && n !== CACHE).map(n => caches.delete(n))))));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); } return r; })
    .catch(() => caches.open(CACHE).then(c => c.match(e.request, {ignoreSearch:true}))));
});
