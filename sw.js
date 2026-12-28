const CACHE = 'qanuni-v4';
const SHELL = ['./','./index.html','./manifest.webmanifest','./icon.svg','./icon-192.png','./icon-512.png','./data/laws.json'];
self.addEventListener('install', e=>{
  e.waitUntil(caches.open(CACHE).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting()));
});
self.addEventListener('activate', e=>{
  e.waitUntil(caches.keys()
    .then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k))))
    .then(()=>self.clients.claim()));
});
self.addEventListener('fetch', e=>{
  const req = e.request;
  if(req.method!=='GET') return;
  if(req.url.includes('generativelanguage.googleapis.com')) return;
  const isDoc = req.mode==='navigate' || req.destination==='document';
  if(isDoc){
    // network first so a new deploy shows up immediately; cache is the offline fallback
    e.respondWith(
      fetch(req).then(res=>{
        const copy = res.clone();
        caches.open(CACHE).then(c=>c.put(req, copy)).catch(()=>{});
        return res;
      }).catch(()=>caches.match(req).then(hit=>hit || caches.match('./index.html')))
    );
    return;
  }
  // stale-while-revalidate for assets
  e.respondWith(
    caches.match(req).then(hit=>{
      const net = fetch(req).then(res=>{
        const copy = res.clone();
        caches.open(CACHE).then(c=>c.put(req, copy)).catch(()=>{});
        return res;
      }).catch(()=>hit);
      return hit || net;
    })
  );
});
