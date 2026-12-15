// Scoped to /test-lab/. Never intercept map directions or calls.
const CACHE='taploc-sandbox-shell-v6';
const base=self.registration.scope;
const runtime='https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/';
const allowed=new Set(['','index.html','sandbox.css','sandbox.mjs','engine.mjs','offline.mjs','citizen-centres.mjs','municipal-centres.mjs','health-directory.mjs','court-locations.mjs','government-services.json'].map(p=>new URL(p,base).href).concat([runtime+'sql-wasm.js',runtime+'sql-wasm.wasm']));
self.addEventListener('install',event=>event.waitUntil(self.skipWaiting()));
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
self.addEventListener('fetch',event=>{
 if(event.request.method!=='GET'||!allowed.has(event.request.url))return;
 event.respondWith((async()=>{
  const cache=await caches.open(CACHE);
  const saved=await cache.match(event.request.url);
  if(event.request.url.startsWith(runtime)&&saved)return saved;
  try{
   const response=await fetch(event.request);
   if(response.ok)await cache.put(event.request.url,response.clone()).catch(()=>{});
   if(!response.ok&&saved)return saved;
   return response;
  }catch(e){if(saved)return saved;throw e}
 })());
});
