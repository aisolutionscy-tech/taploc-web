const CACHE='taploc-sandbox-shell-v6';
const runtime='https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/';
const assets=['./','./index.html','./sandbox.css','./sandbox.mjs','./engine.mjs','./offline.mjs','./citizen-centres.mjs','./municipal-centres.mjs','./health-directory.mjs','./court-locations.mjs','./government-services.json',runtime+'sql-wasm.js',runtime+'sql-wasm.wasm'];
export async function prepareOffline(){
 if(!('serviceWorker' in navigator)||!('caches' in window))throw Error('Offline storage unavailable');
 const shell=await caches.open(CACHE);
 const urls=assets.map(p=>new URL(p,location.href).href);
 // Reuse cached assets on offline restart; fetch missing assets on first use.
 for(const url of urls){
  if(await shell.match(url))continue;
  const response=await fetch(url,{mode:'cors'});
  if(!response.ok)throw Error('Offline asset unavailable');
  await shell.put(url,response);
 }
 // Wait specifically for the sandbox worker, not a parent PWA worker.
 const ready=()=>navigator.serviceWorker.controller?.scriptURL.endsWith('/test-lab/sandbox-sw.js');
 if(!ready())await navigator.serviceWorker.register('./sandbox-sw.js',{scope:'./'});
 if(!ready())await new Promise((resolve,reject)=>{
  const finish=()=>{if(!ready())return;clearTimeout(timer);navigator.serviceWorker.removeEventListener('controllerchange',finish);resolve()};
  const timer=setTimeout(()=>{navigator.serviceWorker.removeEventListener('controllerchange',finish);reject(Error('Sandbox worker not controlling page'))},10000);
  navigator.serviceWorker.addEventListener('controllerchange',finish);finish();
 });
 const packs=await caches.open('taploc-sandbox-packs-v1');
 for(const p of ['../data/packs/cyprus.sqlite.gz','../data/duty/cyprus-duty.sqlite.gz'])if(!await packs.match(new URL(p,location.href).href))throw Error('Offline data pack unavailable');
}
