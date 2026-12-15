// Partial municipal directory. Coordinates from mapped OSM townhall features,
// cross-checked against the Union of Cyprus Municipalities where contact data was available.
// OSM contributors — ODbL 1.0, https://www.openstreetmap.org/copyright.
// Building points are mapped locations, not surveyed entrance coordinates.
export const municipalCentres=[
  [
    "node/11880576221",
    "Δημαρχείο Λάρνακας",
    "Λεωφόρος Αθηνών, Λάρνακα",
    34.91303,
    33.63754,
    "",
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
    "Αρχιεπισκόπου Κυπριανού, Λεμεσός",
    34.6748,
    33.04404,
    "",
    ""
  ],
  [
    "way/8075619",
    "Δημαρχείο Πάφου",
    "Πάφος",
    34.77422,
    32.42298,
    "",
    ""
  ],
  [
    "way/28311217",
    "Δημαρχείο Στροβόλου",
    "Λεωφόρος Στροβόλου 100, Στρόβολος",
    35.14423,
    33.34342,
    "",
    ""
  ],
  [
    "way/533934080",
    "Δημαρχείο Πόλης Χρυσοχούς",
    "Πόλη Χρυσοχούς",
    35.03598,
    32.42221,
    "",
    ""
  ]
].map(([id,name,address,lat,lon,phone,website])=>({id:'municipal/'+id,category:'townhall',name,address,lat,lon,phone,website,source:'https://www.openstreetmap.org/'+id,location_quality:'mapped'}));
