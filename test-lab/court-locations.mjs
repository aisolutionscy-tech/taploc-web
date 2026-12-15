// Official contact directory identities + specific OpenStreetMap features.
// Coordinates are mapped building/site points (ODbL), not verified entrances.
const points=[
 ['gov/121e9d824d3f122f20ec','Supreme Court of Cyprus','Charalambos Mouskos Street 1404 Nicosia',35.17441,33.35176,'way/207051214'],
 ['gov/c894aab7cb1f685d9662','Nicosia District Court','Charalambos Mouskos Street 1405 Nicosia',35.17488,33.35211,'way/207051247'],
 ['gov/b19e6c492785610bccee','Limassol District Court','8 Lord Byron Avenue 3726 - Limassol P. O. Box 54619',34.6855,33.05373,'node/2739127493'],
 ['gov/598d970c8a640c48d92b','Famagusta District Court','83 Megalou Alexandrou str., 5290 Paralimni',35.05177,33.9929,'node/12443780409']
];
const mapped=new Map(points.map(p=>[p[0],p]));
export function reconcileCourts(rows){
 return rows.map(p=>{
  const match=mapped.get(p.id);
  if(p.category!=='courthouse'||!match||p.name!==match[1]||p.address!==match[2])return p;
  return {...p,lat:match[3],lon:match[4],location_quality:'mapped',map_source_id:match[5],map_source:'https://www.openstreetmap.org/'+match[5]};
 });
}
