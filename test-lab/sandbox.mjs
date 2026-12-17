import {meters,simulate,deduplicateNearby,defensibleDistance,directionsDestination,isDisplayable,directoryEligible} from './engine.mjs';
import {prepareOffline} from './offline.mjs';
import {citizenCentres} from './citizen-centres.mjs';
import {municipalCentres} from './municipal-centres.mjs';
import {matchPublicHospitals} from './health-directory.mjs';
import {reconcileCourts} from './court-locations.mjs';
const $=id=>document.getElementById(id);
const categories=[['all','All nearby'],['food','Markets'],['pharmacy','Pharmacies'],['atm','ATM'],['fuel','Fuel'],['health','Hospitals & Clinics'],['services','Public Services']];
const services=[['sos','Emergency & SOS'],['police','Police'],['fire_station','Fire & Rescue'],['post_office','Postal Services'],['townhall','Municipal Services'],['courthouse','Courts & Legal Services'],['citizen_service','Citizen Service Centres (KEP)']];
const groups={food:['supermarket','grocery','convenience'],pharmacy:['pharmacy'],atm:['atm'],fuel:['fuel'],health:['hospital','clinic'],services:services.slice(1).map(x=>x[0])};
const cap=new Set(['food','pharmacy','atm','fuel']);
const nearbyCategories=[...cap].flatMap(k=>groups[k]);
const expandedAll=new Set();
const serviceCache=new Map();
let healthDirectory=null;
let governmentServices=null;
let governmentLoading=false;
let categoryExpanded=true;
async function loadGovernmentServices(){const response=await fetch('./government-services.json');if(!response.ok)throw Error('Official directory unavailable');const data=await response.json();if(!Array.isArray(data.places)||!data.places.length)throw Error('Invalid official directory');governmentServices=reconcileCourts(data.places);}
// Cyprus public numbers, checked against government sources on 2026-12-15.
// Bundled with the application shell so SOS does not require the POI database.
const emergencyNumbers=[
 ['Emergency services','112','Immediate police, fire or ambulance assistance','https://www.gov.cy/moh/112-arithmoi-ektaktis-anagkis-kai-klisi-asthenoforoy/'],
 ['National emergency number','199','Immediate emergency assistance','https://www.gov.cy/police/monades/limeniki-naytiki-astynomia-l-n-a/voitheia-pros-to-koino-epikoinonia/'],
 ['Poison Centre','1401','Poisoning emergencies','https://www.gov.cy/mlsi-dli/en/documents/clp/the-cyprus-appointed-body-poison-centre-notifications/'],
 ['Search & Rescue','1441','Marine and aviation emergencies','https://www.gov.cy/dms/diakinisi-tachyploon-skafon/'],
 ['Police Citizen Line','1460','Non-emergency police assistance','https://www.gov.cy/police/contact/']
];
const state={fix:{lat:34.92,lon:33.62,accuracy:null},virtual:true,filter:'all',sub:null,duty:false,db:null,dutyDb:null,anchor:null,rows:[],date:null,premium:false,page:20,queryCount:0,gpsCount:0,cacheHits:0,queryMs:0,loading:false,version:0};
const text=(tag,value,cls)=>{let n=document.createElement(tag);n.textContent=value??'';if(cls)n.className=cls;return n};
function button(label,fn,cls){let n=text('button',label,cls);n.type='button';n.onclick=fn;return n}
function sql(db,q,args=[]){let st=db.prepare(q,args),out=[];try{while(st.step())out.push(st.getAsObject());return out}finally{st.free()}}
async function pack(url,SQL){
 const cache=await window.caches?.open('taploc-sandbox-packs-v1').catch(()=>null);
 const table=url.includes('/duty/')?'duties':'places';
 const stampKey='taploc-pack-checked:'+url;
 const refreshInterval=24*60*60*1000;
 function checkedAt(){try{return Number(localStorage.getItem(stampKey))||0}catch{return 0}}
 async function decode(response){
  const bytes=await new Response(response.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  const db=new SQL.Database(new Uint8Array(bytes));
  try{
   if(!sql(db,"SELECT name FROM sqlite_master WHERE type='table' AND name=?",[table]).length)throw Error('Missing expected table');
   if(!sql(db,'SELECT 1 FROM '+table+' LIMIT 1').length)throw Error('Empty database');
   if(sql(db,'PRAGMA quick_check(1)')[0]?.quick_check!=='ok')throw Error('SQLite integrity check failed');
   return db;
  }catch(e){db.close();throw e}
 }
 async function download(){
  const response=await fetch(url,{cache:'no-cache',signal:AbortSignal.timeout(10000)});
  if(!response.ok)throw Error('HTTP '+response.status);
  const copy=cache?response.clone():null;
  const db=await decode(response);
  // Only replace the last known working pack after validation succeeds.
  if(copy)try{await cache.put(url,copy);localStorage.setItem(stampKey,String(Date.now()))}catch{}
  return db;
 }
 // Static nearby data is local-first. Updates are validated separately,
 // never swapping the open database underneath an active session.
 if(table==='places'&&cache){
  const saved=await cache.match(url);
  if(saved){
   let installed=null;
   try{installed=await decode(saved)}catch(e){console.warn('Invalid saved POI pack',e)}
   if(installed){
    if(navigator.onLine&&Date.now()-checkedAt()>=refreshInterval){
     download().then(next=>{next.close();console.info('POI pack update validated')})
      .catch(()=>console.warn('Rejected POI pack refresh; retained working database'));
    }
    return installed;
   }
  }
 }
 // The dated duty roster remains network-first, with a bounded wait.
 try{return await download()}catch(error){
  const saved=await cache?.match(url);
  if(!saved)throw error;
  return decode(saved);
 }
}
function group(p){return Object.keys(groups).find(k=>groups[k].includes(p.category))??p.category}
function valid(p){return Number.isFinite(p.lat)&&Number.isFinite(p.lon)&&Math.abs(p.lat)<=90&&Math.abs(p.lon)<=180}
const genericNames=new Set(['unknown','unnamedplace','unnamed','noname','pharmacy','φαρμακειο','supermarket','conveniencestore','grocery','grocerystore','atm','fuelstation','hospital','clinic','policestation','postoffice','firestation','townhall','courthouse']);
function title(p){return [p.name,p.brand,p.operator,p.network].find(x=>typeof x==='string'&&x.trim()&&!genericNames.has(norm(x))&&!/^(unnamed|unknown|unidentified)\\s/i.test(x.trim()))?.trim()??''}
function norm(s){return String(s??'').normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/[^\p{L}\p{N}]/gu,'')}
function currentDutyDate(){let p=Object.fromEntries(new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Nicosia',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',hourCycle:'h23'}).formatToParts(new Date()).map(x=>[x.type,x.value]));let d=new Date(Date.UTC(+p.year,+p.month-1,+p.day));if(+p.hour<8)d.setUTCDate(d.getUTCDate()-1);return d.toISOString().slice(0,10)}
function query(force=false){if(!state.db)return;let now=performance.now(),fix=state.fix,a=state.anchor;if(!force&&a&&now-a.at<120000&&meters(a,fix)<=Math.min(500,Math.max(50,a.accuracy??0,fix.accuracy??0))){state.cacheHits++;return}let t=performance.now(),dy=21/110,dx=Math.min(180,dy/Math.max(.000001,Math.abs(Math.cos(fix.lat*Math.PI/180))));let rows=sql(state.db,'SELECT * FROM places WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ? AND category IN ('+nearbyCategories.map(()=>'?').join(',')+')',[fix.lat-dy,fix.lat+dy,fix.lon-dx,fix.lon+dx,...nearbyCategories]);if(sql(state.db,"SELECT name FROM sqlite_master WHERE type='table' AND name='pharmacy_registry'").length){let reg=sql(state.db,"SELECT 'cypharm/'||registration AS id,name,address,phone,lat,lon,location_quality,'pharmacy' AS category FROM pharmacy_registry WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?",[fix.lat-dy,fix.lat+dy,fix.lon-dx,fix.lon+dx]);rows=reg.concat(rows)}state.rows=rows;state.anchor={...fix,at:now};state.queryCount++;state.queryMs=performance.now()-t}
function ordered(rows,roster=false){const named=rows.filter(p=>isDisplayable(p)&&title(p)).map(p=>({...p,name:title(p)}));const unique=roster?Array.from(new Map(named.map(p=>[String(p.id),p])).values()):deduplicateNearby(named);return unique.map(p=>({...p,distance:defensibleDistance(p,state.fix)})).sort((a,b)=>(a.distance??Infinity)-(b.distance??Infinity)||String(a.id).localeCompare(String(b.id)))}
function card(p){let a=text('article'),top=text('div',null,'top');let icon=({food:'🛒',pharmacy:'✚',duty:'✚',atm:'▤',fuel:'⛽',health:'✚',services:'▣'})[group(p)]??'⌖';top.append(text('span',icon,'symbol'),text('span',p.name,'name'));const distance=text('span',p.distance===null?'Distance unavailable':(p.location_quality&&p.location_quality!=='exact'?'≈':'')+(p.distance<1000?Math.round(p.distance)+' m':(p.distance/1000).toFixed(2)+' km'),'distance');a.append(top,distance,text('div',state.duty?'On duty · '+state.date:group(p)==='food'?'Market':p.category.replaceAll('_',' '),'meta'));if(p.location_quality&&p.location_quality!=='exact')a.append(text('div',p.distance===null?'Check address before visiting':'Approximate distance','note'));if(p.address)a.append(text('div',p.address,'address'));let actions=text('div',null,'actions');let destination=directionsDestination(p);if(destination){actions.append(button('Directions',()=>{if(confirm('Open external Google Maps for this destination?'))window.open('https://www.google.com/maps/dir/?api=1&destination='+encodeURIComponent(destination),'_blank','noopener')},'action-primary'))}let phone=String(p.phone??'').match(/\+?\d[\d ()-]{5,}\d/)?.[0];if(phone)actions.append(button('Call',()=>alert('QA preview — no call placed. Number: '+phone)));if(actions.childElementCount)a.append(actions);return a}
function publicServiceRows(key){
 if(key==='citizen_service')return citizenCentres;
 if(key==='townhall')return municipalCentres;
 if(['fire_station','courthouse'].includes(key)&&governmentServices)return governmentServices.filter(p=>p.category===key);
 if(!state.db)return [];
 if(!serviceCache.has(key))serviceCache.set(key,sql(state.db,'SELECT * FROM places WHERE category=?',[key]));
 return serviceCache.get(key);
}
function healthRows(){
 if(!state.db)return [];
 if(!healthDirectory)healthDirectory=matchPublicHospitals(sql(state.db,"SELECT * FROM places WHERE category='hospital'"));
 return ordered(healthDirectory.filter(directoryEligible),true);
}
function showAll(matches){
 const nearby=ordered(state.rows).filter(p=>p.distance!==null&&p.distance<=20000&&matches(p));
 const sections=[...cap].map(key=>({key,label:categories.find(([k])=>k===key)[1],rows:nearby.filter(p=>group(p)===key)}));
 sections.push({key:'health',label:'Hospitals & Clinics',rows:healthRows().filter(matches)});

 let total=0;
 for(const {key,label,rows} of sections){
  const limited=cap.has(key)&&!state.premium;
  const eligible=limited?rows.slice(0,5):rows;
  total+=eligible.length;
  if(!eligible.length)continue;
  const section=text('section',null,'all-group');section.dataset.group=key;
  section.append(text('h3',label+' · '+eligible.length,'meta'));
  const visible=!state.premium||expandedAll.has(key)?eligible:eligible.slice(0,5);
  for(const p of visible)section.append(card(p));
  if(state.premium&&eligible.length>5)section.append(button(expandedAll.has(key)?'Show less':'Show all '+eligible.length,()=>{if(expandedAll.has(key))expandedAll.delete(key);else expandedAll.add(key);show()}));
  $('results').append(section);
 }
 const publicDirectory=text('section',null,'all-group');publicDirectory.dataset.group='services';
 publicDirectory.append(text('h3','Public services','meta'),button('Browse public services',()=>setFilter('services')));
 $('results').append(publicDirectory);
 const emergency=text('section',null,'all-group');emergency.dataset.group='sos';
 emergency.append(text('h3','Emergency & SOS','meta'),button('View emergency numbers',()=>{setFilter('services');state.sub='sos';show()}));
 $('results').append(emergency);
 $('status').textContent=total+' eligible results · Grouped by category'+(state.virtual?' · Virtual GPS':'');
}
function show(){let t=performance.now();const term=norm($('placeSearch').value);const matches=p=>!term||[p.name,p.address,p.phone,p.brand,p.operator].some(v=>norm(v).includes(term));$('results').replaceChildren();$('duty').hidden=!state.duty&&!['all','pharmacy'].includes(state.filter);$('duty').textContent=state.duty?'Show nearby pharmacies':'On-duty pharmacies';const chooser=state.filter==='services'&&!state.duty&&!state.sub;$('subcategories').hidden=!chooser;$('backServices').hidden=state.filter!=='services'||state.duty||!state.sub;$('qaSearch').hidden=chooser;$('categories').hidden=!categoryExpanded;$('categoryToggle').textContent=categoryExpanded?'Hide categories':'Categories · '+categories.find(([key])=>key===state.filter)?.[1];$('categoryToggle').setAttribute('aria-expanded',String(categoryExpanded));for(let b of $('categories').children){b.classList.toggle('active',b.dataset.key===state.filter);b.setAttribute('aria-pressed',String(b.dataset.key===state.filter))}let rows=[];
if(state.duty){if(!state.dutyDb){$('status').textContent=state.dutyLoading?'Loading offline duty roster…':'Offline duty roster unavailable';return}rows=ordered(sql(state.dutyDb,"SELECT district||':'||registration AS id,name,address,phone,lat,lon,location_quality,'duty' AS category FROM duties WHERE duty_date=?",[state.date]),true);$('results').append(text('p','Published roster · All Cyprus · Not live verified. Call before visiting.','note'))}
else if(state.filter==='all'&&state.db){showAll(matches);$('metrics').textContent=JSON.stringify({sqliteQueries:state.queryCount,cacheHits:state.cacheHits,deviceGpsRequests:state.gpsCount,lastQueryMs:Math.round(state.queryMs*100)/100,renderMs:Math.round((performance.now()-t)*100)/100,loadedCandidates:state.rows.length},null,2);return}
else if(state.filter==='health'){
 if(!state.db){$('status').textContent='Offline healthcare database unavailable';return}
 rows=healthRows();
 $('results').append(text('p','Official public hospitals · '+rows.length+'/'+healthDirectory.length+' geographically matched · Private GeSY providers not yet validated. Confirm availability directly.','note'));
 if(!rows.length)$('results').append(text('p','No verified map matches available in the installed pack.','note'));
}
else if(state.filter==='services'&&state.sub==='sos'){$('status').textContent=state.sub==='sos'?'Emergency & SOS · QA preview':'Choose a public service';if(state.sub==='sos')for(let [n,v,description,source] of emergencyNumbers){let a=text('article');a.append(text('strong',n),text('p',v,'name'),text('p',description,'meta'));let link=text('a','Official source','meta');link.href=source;link.target='_blank';link.rel='noopener noreferrer';a.append(button('Test call',()=>alert('QA preview — no call placed. Number: '+v)),link);$('results').append(a)}return}
else if(state.filter==='services'&&!state.sub){$('status').textContent='Choose a public service category';renderServiceChooser();return}
else if(state.filter==='services'&&state.sub==='townhall'){rows=ordered(municipalCentres.filter(directoryEligible),true);$('results').append(text('p','Municipal offices · Partial Cyprus coverage · Confirm address and service hours before visiting.','note'))}
else if(state.filter==='services'&&state.sub==='citizen_service'){rows=ordered(citizenCentres.filter(directoryEligible),true);$('results').append(text('p','Official Cyprus directory · All centres · Appointment required; confirm before visiting.','note'))}
else if(state.filter==='services'&&['fire_station','courthouse'].includes(state.sub)&&governmentLoading){$('status').textContent='Loading official directory…';return}
else if(state.filter==='services'&&['fire_station','courthouse'].includes(state.sub)&&governmentServices){rows=ordered(governmentServices.filter(p=>p.category===state.sub&&directoryEligible(p)),true);$('results').append(text('p',state.sub==='courthouse'?'Official contact directory · Mapped court locations first; address-only services provide address-based directions.':'Official fire station directory · Source last modified January 2024; coverage may be incomplete.','note'))}
else if(state.filter==='services'&&state.sub){if(!state.db){$('status').textContent='Offline places database unavailable · SOS still accessible';return}if(!serviceCache.has(state.sub))serviceCache.set(state.sub,sql(state.db,'SELECT * FROM places WHERE category=?',[state.sub]));rows=ordered(serviceCache.get(state.sub).filter(directoryEligible)).filter(p=>p.distance!==null);if(!rows.length)$('results').append(text('p','No verified named locations in the installed pack for this service. Coverage incomplete.','note'))}
else{if(!state.db){$('status').textContent='Offline places database unavailable · SOS still accessible';return}rows=ordered(state.rows).filter(p=>p.distance!==null&&p.distance<=20000&&(state.filter==='all'?cap.has(group(p)):state.filter==='services'?p.category===state.sub:group(p)===state.filter));rows=rows.filter(matches);let counts=new Map();if(!state.premium)rows=rows.filter(p=>{let g=group(p),n=counts.get(g)||0;counts.set(g,n+1);return !cap.has(g)||n<5})}
rows=rows.filter(matches);if(term&&!rows.length)$('results').append(text('p','No matching results in this category.','note'));$('status').textContent=rows.length+' '+(state.duty?'on-duty pharmacies · '+state.date:'nearby results · Distance-ranked')+(state.virtual?' · Virtual GPS':'');for(let p of (state.premium?rows.slice(0,state.page):rows))$('results').append(card(p));if(state.premium&&rows.length>state.page)$('results').append(button('Show more',()=>{state.page+=20;show()}));$('metrics').textContent=JSON.stringify({sqliteQueries:state.queryCount,cacheHits:state.cacheHits,deviceGpsRequests:state.gpsCount,lastQueryMs:Math.round(state.queryMs*100)/100,renderMs:Math.round((performance.now()-t)*100)/100,loadedCandidates:state.rows.length},null,2)}
function setFilter(k){expandedAll.clear();$('placeSearch').value='';state.filter=k;state.duty=false;state.sub=null;state.page=20;categoryExpanded=k==='all';show()}
function setFix(f,virtual,force=false){if(!valid(f))return alert('Invalid coordinates');state.fix=f;state.virtual=virtual;state.page=20;$('location').textContent='⌖ '+(virtual?'Virtual location':'Device location')+' · '+f.lat.toFixed(5)+', '+f.lon.toFixed(5);query(force);show()}
function getGPS(){if(state.loading)return;state.loading=true;const request=++state.version;state.gpsCount++;$('status').textContent='Updating location… Previous results retained.';navigator.geolocation?.getCurrentPosition(p=>{state.loading=false;if(request!==state.version)return;if(!Number.isFinite(p.coords.accuracy)||p.coords.accuracy>150||p.coords.accuracy<=0){$('status').textContent='Location too inaccurate · Previous results retained';return}setFix({lat:p.coords.latitude,lon:p.coords.longitude,accuracy:p.coords.accuracy},false,false)},()=>{state.loading=false;if(request!==state.version)return;$('status').textContent='Location unavailable · Previous results retained'},{enableHighAccuracy:true,maximumAge:5000,timeout:10000});if(!navigator.geolocation){state.loading=false;$('status').textContent='GPS unavailable'}}
for(let [k,label] of categories){let b=button(label,()=>setFilter(k));b.dataset.key=k;$('categories').append(b)}
const serviceSymbols={sos:'!',police:'P',fire_station:'F',post_office:'✉',townhall:'M',courthouse:'C',citizen_service:'K'};
function renderServiceChooser(){
 const root=$('subcategories');root.replaceChildren(text('h2','Public services'),text('p','Choose the type of service you need.','subheading'));
 for(const [key,label] of services){
  const tile=button('',()=>{$('placeSearch').value='';state.sub=key;state.page=20;show()},'service-tile');
  tile.setAttribute('aria-label',label);
  const mark=text('span',serviceSymbols[key],'service-symbol');mark.setAttribute('aria-hidden','true');
  const details=text('span',null,'service-details');details.append(text('strong',label));
  const ready=key==='sos'||key==='townhall'||key==='citizen_service'||(state.db&&!governmentLoading);
  if(ready){
   const rows=key==='sos'?emergencyNumbers:ordered(publicServiceRows(key).filter(directoryEligible),!['police','post_office'].includes(key)).filter(p=>p.distance!==null||p.category==='townhall'||p.category==='courthouse');
   details.append(text('small',rows.length?rows.length+' verified entries':'No verified entries in this pack'));
  }
  const chevron=text('span','›','chevron');chevron.setAttribute('aria-hidden','true');
  tile.append(mark,details,chevron);root.append(tile);
 }
}
$('categoryToggle').onclick=()=>{categoryExpanded=!categoryExpanded;show()};
$('backServices').onclick=()=>{state.sub=null;state.page=20;$('placeSearch').value='';show()};
$('duty').onclick=()=>{state.duty=!state.duty;state.filter='pharmacy';state.page=20;show()};$('settings').onclick=()=>$('panel').showModal();$('close').onclick=()=>$('panel').close();$('gps').onclick=()=>{$('panel').close();getGPS()};$('refresh').onclick=()=>state.virtual?(query(true),show()):getGPS();$('virtual').onclick=()=>{let lat=$('lat').value,lon=$('lon').value;if(!lat||!lon)return alert('Enter both coordinates');state.version++;setFix({lat:Number(lat),lon:Number(lon),accuracy:null},true);$('panel').close()};$('premium').onchange=()=>{state.premium=$('premium').checked;expandedAll.clear();state.page=20;show()};$('applyDate').onclick=()=>{state.date=$('date').value||currentDutyDate();show()};$('simulate').onclick=()=>$('simulation').textContent=JSON.stringify(simulate($('scenario').value),null,2);
state.date=currentDutyDate();$('date').value=state.date;
$('placeSearch').addEventListener('input',()=>{state.page=20;show()});$('clearSearch').onclick=()=>{$('placeSearch').value='';state.page=20;show()};
async function start(){governmentLoading=true;const directory=loadGovernmentServices().catch(e=>console.warn('Government directory',e)).finally(()=>{governmentLoading=false;if(state.filter==='all'||(state.filter==='services'&&(!state.sub||['fire_station','courthouse'].includes(state.sub))))show()});try{if(typeof window.initSqlJs!=='function')throw Error('SQLite runtime unavailable');let SQL=await window.initSqlJs({locateFile:f=>'https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/'+f});state.db=await pack('../data/packs/cyprus.sqlite.gz',SQL);query(true);show();state.dutyLoading=true;try{state.dutyDb=await pack('../data/duty/cyprus-duty.sqlite.gz',SQL)}catch(e){console.warn('Duty pack',e)}finally{state.dutyLoading=false;if(state.duty)show()}await directory;prepareOffline().then(()=>{$('offlineStatus').textContent='Offline ready · Saved Cyprus data'}).catch(e=>{$('offlineStatus').textContent='Offline access not ready: '+e.message})}catch(e){$('offlineStatus').textContent='Offline places not ready';if(state.filter==='services'&&(!state.sub||state.sub==='sos'))show();else $('status').textContent='Unable to load Cyprus SQLite pack: '+e.message}}
window.addEventListener('load',start,{once:true});


