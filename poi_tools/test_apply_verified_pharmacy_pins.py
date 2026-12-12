import tempfile,unittest,sqlite3
from pathlib import Path
from apply_verified_pharmacy_pins import update,PINS

class VerifiedPinTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.file=Path(self.tmp.name)/"test.sqlite"
  with sqlite3.connect(self.file) as db:
   db.execute("""CREATE TABLE places(
       id TEXT PRIMARY KEY, category TEXT,name TEXT,lat REAL,lon REAL,
       address TEXT,source TEXT,location_quality TEXT)""")
   db.execute("""CREATE TABLE pharmacy_registry(
       registration TEXT PRIMARY KEY,name TEXT,address TEXT,phone TEXT,
       lat REAL,lon REAL,location_quality TEXT,source TEXT)""")
   db.executemany("INSERT INTO places VALUES(?,?,?,?,?,?,?,?)",[
     ("cypharm/758","pharmacy",PINS["758"]["name"],34.92361,33.62362,
      "Λεωφ. Ηνωμένων Πολιτειών 9, Λάρνακα","cyprus-official","approximate"),
     ("cypharm/1274","pharmacy",PINS["1274"]["name"],34.94962,33.59268,
      "Πενταδακτύλου 57, Αραδίππου","cyprus-official","approximate")])
   db.executemany("INSERT INTO pharmacy_registry VALUES(?,?,?,?,?,?,?,?)",[
     ("758",PINS["758"]["name"],"Λεωφ. Ηνωμένων Πολιτειών 9, Λάρνακα",
      "+35724638387",34.92361,33.62362,"approximate","cyprus-official"),
     ("1274",PINS["1274"]["name"],"Πενταδακτύλου 57, Αραδίππου",
      "+35724530004",34.94962,33.59268,"approximate","cyprus-official")])
 def tearDown(self):self.tmp.cleanup()
 def test_updates_both_official_records_without_deleting(self):
  result=update(self.file)
  self.assertEqual(result["updated"],2)
  with sqlite3.connect(self.file) as db:
   self.assertEqual(db.execute("SELECT COUNT(*) FROM places").fetchone()[0],2)
   for reg in PINS:
    row=db.execute("""SELECT lat,lon,location_quality FROM pharmacy_registry
          WHERE registration=?""",(reg,)).fetchone()
    self.assertEqual(row,(PINS[reg]["lat"],PINS[reg]["lon"],"address_point"))
 def test_wrong_address_blocks_correction(self):
  with sqlite3.connect(self.file) as db:
   db.execute("""UPDATE pharmacy_registry SET address='Unknown 8, Larnaca'
     WHERE registration='758'""")
  result=update(self.file)
  self.assertEqual(result["rejected"],1)
  with sqlite3.connect(self.file) as db:
   self.assertEqual(db.execute("""SELECT lat FROM places WHERE id='cypharm/758'""")
                    .fetchone()[0],34.92361)

if __name__=="__main__":unittest.main()
