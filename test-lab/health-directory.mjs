// Official public hospital identities/contact details: https://www.shso.org.cy/en/pos-na-mas-vreite/
// Public-hospital subset also listed by the Ministry of Health under GESY Healthcare Providers.
// https://www.gov.cy/moh/en/cross-border-healthcare/healthcare-providers/
// Do not infer a current private-provider contract or invent a GPS point.
export const publicHospitals=[
 ['nicosia','Nicosia General Hospital','215 Old Nicosia–Limassol Road, Strovolos','80000408',['Γενικό Νοσοκομείο Λευκωσίας','Nicosia General Hospital','General Hospital of Nicosia']],
 ['makarios','Archbishop Makarios III Hospital','6 Korytsas, Strovolos','80000407',['Νοσοκομείο Αρχιεπίσκοπος Μακάριος ΙΙΙ','Μακάρειο Νοσοκομείο','Makarios III Hospital','Archbishop Makarios III Hospital']],
 ['limassol','Limassol General Hospital','1 Nikaias, Kato Polemidia','25801100',['Γενικό Νοσοκομείο Λεμεσού','Limassol General Hospital','General Hospital of Limassol']],
 ['larnaca','Larnaca General Hospital','United States of America Street, Larnaca','24800500',['Γενικό Νοσοκομείο Λάρνακας','Larnaca General Hospital','General Hospital of Larnaca']],
 ['famagusta','Famagusta General Hospital','Ippokratous, Paralimni','23200000',['Γενικό Νοσοκομείο Αμμοχώστου','Famagusta General Hospital','Paralimni General Hospital']],
 ['paphos','Paphos General Hospital','Ahepas, Anavargos, Paphos','26803100',['Γενικό Νοσοκομείο Πάφου','Paphos General Hospital','Pafos General Hospital']],
 ['troodos','Troodos Hospital','115 Louka Papachristodoulou, Kyperounta','25806700',['Νοσοκομείο Τροόδους','Troodos Hospital','Kyperounta Hospital','Νοσοκομείο Κυπερούντας','Regional Hospital of Kyperounta','Περιφερειακό Νοσοκομείο Κυπερούντας']],
 ['polis','Polis Chrysochous Hospital','25 Verginas, Polis Chrysochous','26821800',['Νοσοκομείο Πόλεως Χρυσοχούς','Νοσοκομείο Πόλης Χρυσοχούς','Polis Chrysochous Hospital','Polis Hospital']]
];
const norm=v=>String(v??'').normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/ς/g,'σ').replace(/[^\p{L}\p{N}]/gu,'');
const valid=p=>Number.isFinite(p.lat)&&Number.isFinite(p.lon)&&p.lat>=34&&p.lat<=36&&p.lon>=31&&p.lon<=35;
export function matchPublicHospitals(rows){
 const report=[];
 for(const [id,name,address,phone,aliases] of publicHospitals){
  const keys=new Set(aliases.map(norm));
  const matches=rows.filter(p=>p.category==='hospital'&&keys.has(norm(p.name))&&valid(p)&&!['approximate','unlocated'].includes(String(p.location_quality??'').trim().toLowerCase()));
  const unique=new Map(matches.map(p=>[p.id,p]));
  const candidates=[...unique.values()];
  // Ambiguous names must be independently reviewed, not guessed.
  // The Troodos hospital is also independently identified as OSM node 6002795974.
  // Use that specific mapped point if this older pack omitted the feature.
  const troodosMapped=id==='troodos'&&candidates.length===0?{id:'node/6002795974',lat:34.95099,lon:32.9524}:null;
  const selected=candidates.length===1?candidates[0]:troodosMapped;
  report.push({id:'shso/'+id,category:'hospital',name,address,phone,lat:selected?.lat??null,lon:selected?.lon??null,location_quality:selected?'mapped':'unlocated',source:'https://www.shso.org.cy/en/pos-na-mas-vreite/',map_source_id:selected?.id??null,candidate_count:candidates.length});
 }
 return report;
}
