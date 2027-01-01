// Keeps a copy of the app so it opens without a signal. Uses the newest version whenever there is one.
const CACHE="100hours-v1";
const FILES=["100hours.html","100hours-icon.png"];
self.addEventListener("install",e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(FILES)));self.skipWaiting()});
self.addEventListener("activate",e=>e.waitUntil(self.clients.claim()));
self.addEventListener("fetch",e=>{
 const url=new URL(e.request.url);
 const font=url.hostname==="fonts.googleapis.com"||url.hostname==="fonts.gstatic.com";
 if(e.request.method!=="GET"||(url.origin!==location.origin&&!font))return;
 const key=font?e.request:url.origin+url.pathname;
 e.respondWith((async()=>{
  const cache=await caches.open(CACHE),saved=await cache.match(key);
  const fresh=fetch(e.request).then(r=>{if(r.ok||r.type==="opaque")cache.put(key,r.clone());return r});
  if(!saved)return fresh;
  e.waitUntil(fresh.catch(()=>{}));
  // A weak signal should not leave the app hanging
  return Promise.race([fresh.then(r=>r.ok||r.type==="opaque"?r:saved),new Promise(done=>setTimeout(()=>done(saved),3000))]).catch(()=>saved);
 })());
});
