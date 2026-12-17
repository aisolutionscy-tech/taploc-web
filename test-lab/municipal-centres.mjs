// Partial municipal directory. Coordinates from mapped OSM townhall features,
// cross-checked against the Union of Cyprus Municipalities where contact data was available.
// OSM contributors — ODbL 1.0, https://www.openstreetmap.org/copyright.
// Building points are mapped locations, not surveyed entrance coordinates.
// Reviewed contacts (2026-12-16): the website field points to the relevant official contact page where available.
const mappedMunicipalCentres=[
  [
    "node/11880576221",
    "Δημαρχείο Λάρνακας",
    "Λεωφόρος Αθηνών, Λάρνακα",
    34.91303,
    33.63754,
    "24653333",
    "https://www.larnaka.org.cy/en/contact/"
  ],
  [
    "way/738548800",
    "Δημαρχείο Αραδίππου",
    "Αραδίππου",
    34.94878,
    33.58676,
    "24811081",
    "https://www.aradippou.org.cy"
  ],
  [
    "way/634987082",
    "Δημαρχείο Αθηένου",
    "Αθηένου",
    35.06384,
    33.5388,
    "24811370",
    "https://www.athienou.org.cy"
  ],
  [
    "node/7369493811",
    "Δημαρχείο Δρομολαξιάς–Μενεού",
    "Ελευθερίας 10, 7020 Δρομολαξιά",
    34.87011,
    33.59159,
    "24422414",
    "https://dromolaxia-meneou.com.cy/epikoinonia/"
  ],
  [
    "way/90868553",
    "Δημαρχείο Λεμεσού",
    "Αρχιεπισκόπου Κυπριανού 23, 3036 Λεμεσός",
    34.6748,
    33.04404,
    "25884300",
    "https://www.limassol.org.cy/en/contact"
  ],
  [
    "way/8075619",
    "Δημαρχείο Πάφου",
    "Πλατεία 28ης Οκτωβρίου, Πάφος",
    34.77422,
    32.42298,
    "26822270",
    "https://pafos.org.cy/locations/dimarxio/"
  ],
  [
    "way/28311217",
    "Δημαρχείο Στροβόλου",
    "Λεωφόρος Στροβόλου 100, 2020 Στρόβολος",
    35.14423,
    33.34342,
    "22470470",
    "https://www.strovolos.org.cy/archiki-selida/epikinonia/"
  ],
  [
    "way/533934080",
    "Δημαρχείο Πόλης Χρυσοχούς",
    "25ης Μαρτίου, Πόλη Χρυσοχούς",
    35.03598,
    32.42221,
    "26321321",
    "https://www.polis.org.cy/en/contact-information"
  ],
["way/291150708","Δημαρχείο Λακατάμειας","Λακατάμεια",35.11011,33.30011,"22364000","https://www.lakatameia.org.cy"],
["way/256708494","Δημαρχείο Λατσιών–Γερίου (Λατσιά)","Λεωφόρος Γιάννου Κρανιδιώτη 57, 2235 Λατσιά",35.1071,33.37848,"22878688","https://latsia-geri.eu/epikoinonia/"],
["node/12361418524","Δημαρχείο Κουρίου (Ύψωνας)","Μακαρίου Γ΄ 120, 4182 Ύψωνας",34.69115,32.95538,"25395600","https://kourion.org/epikoinonia/"],
// Phone: Cyprus eProcurement organisation 1483 and a current district notice (2026-11-03).
// Keep the broad address: older records disagree on the street number.
["node/1759842323","Δημοτικό γραφείο Δερύνειας","Δερύνεια",35.06471,33.96124,"23811000",""],
["way/22790578","Δημαρχείο Ιεροκηπίας (Γεροσκήπου)","Γεροσκήπου, Πάφος",34.75933,32.45347,"26962324","https://www.geroskipou.org.cy"],
["way/35918784","Δημαρχείο Αμαθούντας (Άγιος Αθανάσιος)","Σταυραετού του Μαχαιρά 42, 4104 Άγιος Αθανάσιος",34.70901,33.05005,"25864100","https://amathounta.org.cy/epikoinonia/"],
["way/1031012389","Δημοτικό γραφείο Αυγόρου","Αυγόρου, Αμμόχωστος",35.03828,33.84053,"",""]
].map(([id,name,address,lat,lon,phone,website])=>({id:'municipal/'+id,category:'townhall',name,address,lat,lon,phone,website,source:'https://www.openstreetmap.org/'+id,location_quality:'mapped',...(id==='node/1759842323'?{contact_source:'https://www.eprocurement.gov.cy/epps/prepareViewCAOrganisation.do?id=1483',contact_corroboration:'https://famagusta.news/local/deryneia/ferte-tis-christougenniatikes-anamniseis-sas-sto-christougenniatiko-chorio-deryneias/amp'}:{})}));



// Official Nicosia contact directory (checked 2026-12-16). Keep stable IDs
// and shared central contact. Only assign coordinates after cross-checking
// the official street address against a mapped public office.
const nicosiaSource='https://www.nicosia.org.cy/el-GR/informations/contact/';
// Official address: https://www.nicosia.org.cy/el-GR/news/announcements/2024/20144/
// OSM government office node 10102618921 matches Aikaterinis Kornarou 8, 2108.
const reviewedNicosiaPoints={
 // Official address matches the building-level Wikidata/Wikimedia record Q124408034 (CC0).
 'nicosia-townhall':{lat:35.1735194,lon:33.3656306,map_source_id:'wikidata/Q124408034',
  map_source:'https://www.wikidata.org/wiki/Q124408034'},
 'nicosia-service-aglantzia':{lat:35.15601,lon:33.39254,map_source_id:'node/10102618921'},
 // Official address is independently matched by the former Engomi Municipality listing;
 // its published Directions target resolves to this building-level destination.
 'nicosia-service-engomi':{lat:35.1685,lon:33.3264,map_source_id:'directory/engomi-municipality',
  map_source:'https://www.google.com/maps/dir/?api=1&destination=35.1685,33.3264',
  map_evidence:'https://www.ngos1.com/CY/Agios-Dometios/144806199188079/%CE%94%CE%AE%CE%BC%CE%BF%CF%82-%CE%88%CE%B3%CE%BA%CF%89%CE%BC%CE%B7%CF%82'}
};
const nicosiaMunicipalCentres=[
 ['nicosia-townhall','Δημαρχείο Λευκωσίας','Επτανήσου 11, 1016 Λευκωσία'],
 ['nicosia-service-nicosia','Γραφείο εξυπηρέτησης Δήμου Λευκωσίας (Παλλουριώτισσα)','Αγίου Ανδρέου 7, 1040 Λευκωσία'],
 ['nicosia-service-aglantzia','Γραφείο εξυπηρέτησης Δήμου Λευκωσίας (Αγλαντζιά)','Αικατερίνης Κορνάρο 8, 2108 Λευκωσία'],
 ['nicosia-service-engomi','Γραφείο εξυπηρέτησης Δήμου Λευκωσίας (Έγκωμη)','Λεωφόρος Κυριάκου Μάτση 42, 2409 Λευκωσία'],
 ['nicosia-service-agios-dometios','Γραφείο εξυπηρέτησης Δήμου Λευκωσίας (Άγιος Δομέτιος)','Αγίου Γεωργίου 20, 2369 Λευκωσία']
].map(([id,name,address])=>{
 const point=reviewedNicosiaPoints[id];
 return {id:'municipal/'+id,category:'townhall',name,address,lat:null,lon:null,
  phone:'22797000',website:nicosiaSource,source:nicosiaSource,location_quality:'unlocated',
  ...(point?{...point,source:point.map_source||'https://www.openstreetmap.org/'+point.map_source_id,
    contact_source:nicosiaSource,location_quality:'mapped'}:{})};
});

export const municipalCentres=[...mappedMunicipalCentres,...nicosiaMunicipalCentres];
