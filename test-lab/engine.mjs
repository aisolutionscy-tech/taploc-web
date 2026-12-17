// Deterministic reference model for browser QA; not native production code.
export const TTL=120000;
export function meters(a,b){const r=Math.PI/180,d=(b.lat-a.lat)*r,e=(b.lon-a.lon)*r;const h=Math.sin(d/2)**2+Math.cos(a.lat*r)*Math.cos(b.lat*r)*Math.sin(e/2)**2;return 12742017.6*Math.asin(Math.sqrt(Math.min(1,h)));}
export function decide(previous,next,now){if(!next||!Number.isFinite(next.lat)||!Number.isFinite(next.lon)||!Number.isFinite(next.accuracy)||next.accuracy<=0||next.accuracy>150||Math.abs(next.lat)>90||Math.abs(next.lon)>180||!Number.isFinite(next.time)||next.time>now||now-next.time>10000)return previous?"stale":"unavailable";if(!previous)return "query";return now-previous.time>=TTL||meters(previous,next)>Math.max(50,previous.accuracy,next.accuracy)?"query":"reuse";}
export function ranked(places,fix,category="all",premium=false){const capped=new Set(["food","pharmacy","atm","fuel"]);const group=p=>["supermarket","grocery","convenience"].includes(p.category)?"food":p.category;const seen=new Set(),counts=new Map();return places.filter(p=>p.name&&p.id&&(category==="all"||group(p)===category)&&!seen.has(p.id)&&seen.add(p.id)).map(p=>({...p,distance:Number.isFinite(p.lat)&&Number.isFinite(p.lon)?meters(fix,p):null})).sort((a,b)=>(a.distance??Infinity)-(b.distance??Infinity)||a.id.localeCompare(b.id)).filter(p=>{const g=group(p),n=counts.get(g)||0;counts.set(g,n+1);return premium||!capped.has(g)||n<5;});}
export function fixture(){return ["food","pharmacy","duty","atm","fuel","health","police","fire","post"].flatMap((category,c)=>Array.from({length:8},(_,i)=>({id:category+i,name:category.toUpperCase()+" demo "+(i+1),category,lat:34.92+(i+1)*.001,lon:33.62+c*.001}))).concat([{id:"duty-unknown",name:"Duty demo without coordinates",category:"duty"}]);}
export function simulate(mode){let anchor=null,queries=0,reuses=0,stale=0;for(let i=0;i<120;i++){let t=i*1000;let fix=mode==="loss"&&i>10?null:{lat:34.92+Math.sin(i)*.00008+i*(mode==="drive"?.00018:mode==="walk"?.000012:0),lon:33.62,accuracy:15,time:t};let d=decide(anchor,fix,t);if(d==="query"){anchor=fix;queries++;}else if(d==="reuse")reuses++;else stale++;}return {queries,reuses,stale};}

/** Conservative display-only identity reconciliation; no database rows are removed. */
export function cyprusPhone(value){
 let n=String(value??'').replace(/[^0-9]/g,'');
 if(n.length===13&&n.startsWith('00357'))n=n.slice(5);
 else if(n.length===11&&n.startsWith('357'))n=n.slice(3);
 return n.length===8?n:'';
}
export function deduplicateNearby(rows){
 const norm=s=>String(s??'').normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/[^\p{L}\p{N}]/gu,'');
 const group=p=>['supermarket','grocery','convenience'].includes(p.category)?'food':p.category;
 const registry=p=>String(p.id).startsWith('cypharm/');
 const located=p=>Number.isFinite(p.lat)&&Number.isFinite(p.lon)&&Math.abs(p.lat)<=90&&Math.abs(p.lon)<=180&&!['approximate','unlocated'].includes(p.location_quality);
 const score=p=>(p.location_quality==='exact'?8:0)+(registry(p)?4:0)+(p.address?2:0)+(p.phone?1:0);
 const byIdentity=new Map(),output=[],seenIds=new Set();
 for(const p of rows){
  const id=String(p.id??'');
  if(id&&seenIds.has(id))continue;
  if(id)seenIds.add(id);
  const name=norm(p.name);
  if(!name)continue;
  const key=group(p)+'|'+name;
  const indices=byIdentity.get(key)??[];
  let match=-1;
  for(const i of indices){
   const q=output[i];
   // Different official registrations must remain distinct.
   if(registry(p)&&registry(q))continue;
   if(!located(p)||!located(q))continue;
   const a=norm(p.address),b=norm(q.address);
   if(a&&b&&a!==b)continue;
   const dist=meters(p,q);
   if(dist>25)continue;
   const pn=cyprusPhone(p.phone),qn=cyprusPhone(q.phone);
   if(pn&&qn&&pn!==qn)continue;
   if((pn&&pn===qn)||(a&&a===b)){
    match=i;break;
   }
  }
  if(match<0){indices.push(output.length);byIdentity.set(key,indices);output.push(p)}
  else{
   const q=output[match],best=score(p)>score(q)?p:q,other=best===p?q:p;
   const official=registry(q)?q:registry(p)?p:null;
   output[match]={...best,id:official?.id??best.id,name:official?.name??best.name,phone:official?.phone||best.phone||other.phone,address:official?.address||best.address||other.address,website:best.website||other.website};
  }
 }
 return output;
}

/** A municipal centroid is not the location of a particular pharmacy. */
export function defensibleDistance(p,fix){
 if(!Number.isFinite(p.lat)||!Number.isFinite(p.lon)||Math.abs(p.lat)>90||Math.abs(p.lon)>180)return null;
 if(!Number.isFinite(fix?.lat)||!Number.isFinite(fix?.lon)||Math.abs(fix.lat)>90||Math.abs(fix.lon)>180)return null;
 const quality=String(p.location_quality??'').trim().toLowerCase();
 if(quality==='unlocated'||(['pharmacy','duty'].includes(p.category)&&quality==='approximate'))return null;
 return meters(fix,p);
}

/** Maps exact points by coordinate; address-only records remain useful without inventing distance. */
export function directionsDestination(p){
 const lat=Number(p?.lat),lon=Number(p?.lon);
 if(Number.isFinite(lat)&&Number.isFinite(lon)&&Math.abs(lat)<=90&&Math.abs(lon)<=180&&p?.location_quality==='exact')return lat+','+lon;
 const address=String(p?.address??'').trim();
 if(!address)return null;
 const name=String(p?.name??'').trim();
 return name?name+', '+address:address;
}
