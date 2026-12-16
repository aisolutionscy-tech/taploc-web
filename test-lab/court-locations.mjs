// Official contact directory identities + specific OpenStreetMap features.
// Coordinates are mapped building/site points (ODbL), not verified entrances.
// Multiple services may intentionally share one verified site when the official
// directory gives the exact same street address. An explicit allow-list prevents
// a future unrelated record at that address from inheriting coordinates.
const sites=[
 {
  address:'Charalambos Mouskos Street 1404 Nicosia',lat:35.17441,lon:33.35176,
  mapSourceId:'way/207051214',
  services:['Supreme Court of Cyprus','Supreme Constiturional Court of Cyprus']
 },
 {
  address:'Charalambos Mouskos Street 1405 Nicosia',lat:35.17488,lon:33.35211,
  mapSourceId:'way/207051247',
  services:['Administrative Court','Nicosia District Court','Kerynia District Court','Nicosia Rent Control Court']
 },
 {
  address:'8 Lord Byron Avenue 3726 - Limassol P. O. Box 54619',lat:34.6855,lon:33.05373,
  mapSourceId:'node/2739127493',
  services:['Limassol District Court','Limassol Rent Control Court','Limassol Industrial Dispute Tribunal','Limassol Family Court']
 },
 {
  address:'83 Megalou Alexandrou str., 5290 Paralimni',lat:35.05177,lon:33.9929,
  mapSourceId:'node/12443780409',
  services:['Famagusta District Court','Famagusta Family Court']
 }
];

const verified=new Map(sites.flatMap(site=>site.services.map(name=>[
 name+'\n'+site.address,site
])));

export function reconcileCourts(rows){
 return rows.map(p=>{
  if(p.category!=='courthouse')return p;
  const site=verified.get(p.name+'\n'+p.address);
  if(!site)return p;
  return {...p,lat:site.lat,lon:site.lon,location_quality:'mapped',
   map_source_id:site.mapSourceId,
   map_source:'https://www.openstreetmap.org/'+site.mapSourceId};
 });
}
