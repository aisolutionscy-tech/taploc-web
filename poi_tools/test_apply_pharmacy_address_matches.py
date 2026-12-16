import json,sqlite3,tempfile,unittest
from pathlib import Path
from apply_pharmacy_address_matches import apply

class ApplyAddressMatchesTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.db=Path(self.tmp.name)/"test.sqlite"
  self.report=Path(self.tmp.name)/"report.json"
  with sqlite3.connect(self.db) as c:
   c.execute("""CREATE TABLE places (
     id TEXT PRIMARY KEY,category TEXT,name TEXT,lat REAL,lon REAL,
     phone TEXT,address TEXT,source TEXT,location_quality TEXT)""")
   c.execute("""CREATE TABLE pharmacy_registry (
     registration TEXT PRIMARY KEY, name TEXT,address TEXT,phone TEXT,
     lat REAL,lon REAL,location_quality TEXT,source TEXT)""")
   c.executemany("INSERT INTO pharmacy_registry VALUES(?,?,?,?,?,?,?,?)",[
    ("1","Pharmacy One","Road 9, Λάρνακα",None,34.9,33.6,"approximate","cyprus-official"),
    ("2","Pharmacy Two","Road 3, Λάρνακα",None,34.9,33.6,"exact","cyprus-official")])
   c.executemany("INSERT INTO places VALUES(?,?,?,?,?,?,?,?,?)",[
    ("cypharm/1","pharmacy","Pharmacy One",34.9,33.6,None,"Road 9, Λάρνακα",
     "cyprus-official","approximate"),
    ("cypharm/2","pharmacy","Pharmacy Two",34.9,33.6,None,"Road 3, Λάρνακα",
     "cyprus-official","exact")])
 def tearDown(self):self.tmp.cleanup()
 def write(self,matches):
  self.report.write_text(json.dumps({"matches":matches}))
 def test_update_only_matching_street_and_keep_exact(self):
  self.write({"1":{"street":"road","number":"9","locality":"λαρνακα","lat":34.923,
     "lon":33.634,"osm_id":"node/111"},"2":{"street":"road","number":"3",
     "locality":"λαρνακα","lat":34.99,"lon":33.635,"osm_id":"node/222"}})
  stats=apply(self.db,self.report)
  self.assertEqual(stats["updated"],1)
  self.assertEqual(stats["skipped_existing_exact"],1)
  self.assertEqual(stats["original_pois"],stats["final_pois"])
  with sqlite3.connect(self.db) as c:
   self.assertEqual(c.execute("SELECT lat FROM places WHERE id='cypharm/1'").fetchone()[0],34.923)
   self.assertEqual(c.execute("SELECT location_quality FROM places WHERE id='cypharm/1'").fetchone()[0],"address_point")
   self.assertEqual(c.execute("SELECT lat FROM places WHERE id='cypharm/2'").fetchone()[0],34.9)
 def test_mismatched_address_never_applied(self):
  self.write({"1":{"street":"wrong","number":"9","locality":"λαρνακα",
                 "lat":34.923,"lon":33.634,"osm_id":"node/111"}})
  self.assertEqual(apply(self.db,self.report)["updated"],0)

 def matching_report(self):
  self.write({"1":{"street":"road","number":"9","locality":"λαρνακα","lat":34.923,
     "lon":33.634,"osm_id":"node/111"}})
 def test_preserve_mapped_or_address_point_registry(self):
  self.matching_report()
  for quality in ("mapped","address_point"):
   with sqlite3.connect(self.db) as c:
    c.execute("UPDATE pharmacy_registry SET location_quality=? WHERE registration='1'",(quality,))
    c.execute("UPDATE places SET location_quality=? WHERE id='cypharm/1'",(quality,))
   self.assertEqual(apply(self.db,self.report)["skipped_existing_located"],1)
   with sqlite3.connect(self.db) as c:
    self.assertEqual(c.execute("SELECT lat,location_quality FROM pharmacy_registry WHERE registration='1'").fetchone(),(34.9,quality))
    self.assertEqual(c.execute("SELECT lat,location_quality FROM places WHERE id='cypharm/1'").fetchone(),(34.9,quality))
 def test_preserve_consistency_if_poi_already_located(self):
  self.matching_report()
  with sqlite3.connect(self.db) as c:
   c.execute("UPDATE places SET location_quality='mapped' WHERE id='cypharm/1'")
  self.assertEqual(apply(self.db,self.report)["updated"],0)
  with sqlite3.connect(self.db) as c:
   self.assertEqual(c.execute("SELECT lat,location_quality FROM pharmacy_registry WHERE registration='1'").fetchone(),(34.9,"approximate"))
 def test_conflicting_poi_identity_never_applied(self):
  self.matching_report()
  with sqlite3.connect(self.db) as c:
   c.execute("UPDATE places SET name='Other business' WHERE id='cypharm/1'")
  self.assertEqual(apply(self.db,self.report)["updated"],0)
 def test_invalid_coordinates_are_skipped(self):
  for lat in (None,"34.923",float("nan"),0):
   self.write({"1":{"street":"road","number":"9","locality":"λαρνακα","lat":lat,
     "lon":33.634,"osm_id":"node/111"}})
   self.assertEqual(apply(self.db,self.report)["updated"],0)
 def test_missing_poi_appended_once(self):
  self.matching_report()
  with sqlite3.connect(self.db) as c:
   c.execute("DELETE FROM places WHERE id='cypharm/1'")
  self.assertEqual(apply(self.db,self.report)["appended"],1)
  self.assertEqual(apply(self.db,self.report)["updated"],0)

if __name__=="__main__":unittest.main()

