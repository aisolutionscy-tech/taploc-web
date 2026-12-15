// Cyprus National Open Data Portal, CSC CSV (snapshot 2026-01-20, checked 2026-12-15).
// https://www.data.gov.cy/el/resource/kentra-exypiretisis-politon-csv
// Source: Department of Public Administration and Personnel, Republic of Cyprus.
// Coordinates reproduced from the public dataset; hours not used as live availability.
export const citizenCentres = [
  [
    "engomi",
    "ΚΕΠ Λευκωσίας 1 - Έγκωμη",
    "Οδός Γεωργίου Σεφέρη, 2415 Έγκωμη Λευκωσία",
    35.151899,
    33.311654
  ],
  [
    "limassol",
    "ΚΕΠ Λεμεσού",
    "Οδός Σπύρου Αραούζου 21, 3036 Λεμεσός",
    34.672162,
    33.043045
  ],
  [
    "larnaca",
    "ΚΕΠ Λάρνακας",
    "Λεωφόρος Σπύρου Κυπριανού 42, 6051 Λάρνακα",
    34.930691,
    33.631506
  ],
  [
    "paphos",
    "ΚΕΠ Πάφου",
    "Λεωφόρος Ελευθερίου Βενιζέλου 62, 8021 Πάφος",
    34.781281,
    32.435868
  ],
  [
    "deryneia",
    "ΚΕΠ Αμμοχώστου",
    "Οδός Ελευθερίας 83, 5380 Δερύνεια",
    35.057492,
    33.969783
  ],
  [
    "polis",
    "ΚΕΠ Πόλις Χρυσοχούς",
    "Οδός Ευαγόρα Παλληκαρίδη 1, 8820 Πόλη Χρυσοχούς",
    35.034117,
    32.425238
  ],
  [
    "pelendri",
    "ΚΕΠ Πελενδρίου",
    "Οδός Αρχ. Μακαρίου Γ΄ 70, 4878 Πελένδρι",
    34.894599,
    32.967306
  ],
  [
    "kolossi",
    "ΚΕΠ Κολοσσίου",
    "Οδός Αμμοχώστου 67, 4636",
    34.682996,
    32.939865
  ],
  [
    "pyrgos",
    "Μονάδα ΚΕΠ Κάτω Πύργου Τηλληρίας",
    "Οδός Χριστοδούλου Αγαπίου 2, 2940, Κάτω Πύργος Τηλλυρίας",
    35.181271,
    32.68548
  ]
].map(([id,name,address,lat,lon])=>({id:'gov-kep/'+id,category:'citizen_service',name,address,lat,lon,phone:'22309100',website:'https://kep-kepo.gov.cy/appointments',source:'Cyprus National Open Data Portal',location_quality:'exact'}));
