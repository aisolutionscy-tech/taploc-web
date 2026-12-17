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

 def reviewed_manifest(self):
  return {"qa_only":True,"audit_run":"https://example.org/run","audit_artifact_id":1,
    "matches":{"1":{"street":"road","number":"9","locality":"λαρνακα","lat":34.923,
     "lon":33.634,"osm_id":"node/111","quality":"address_point","source":"osm-address","prior_quality":"approximate"}},
    "reviewed_registry":{"1":{"name":"Pharmacy One","address":"Road 9, Λάρνακα",
     "phone":None,"lat":34.9,"lon":33.6,"quality":"approximate",
     "review_sources":["https://example.org/review"],"review_note":"Test evidence"}},
    "deferred":{"2":{"reason":"Insufficient evidence"}}}
 def write_review(self,payload):
  self.report.write_text(json.dumps(payload))
 def test_reviewed_manifest_rejected_by_default_application(self):
  self.write_review(self.reviewed_manifest())
  with self.assertRaises(ValueError):
   apply(self.db,self.report)
 def test_reviewed_qa_applies_only_approved_address(self):
  self.write_review(self.reviewed_manifest())
  stats=apply(self.db,self.report,reviewed_qa=True)
  self.assertEqual(stats["updated"],1)
  self.assertEqual(stats["original_pois"],stats["final_pois"])
  with sqlite3.connect(self.db) as c:
   self.assertEqual(c.execute("SELECT lat,location_quality FROM pharmacy_registry WHERE registration='1'").fetchone(),(34.923,"address_point"))
   self.assertEqual(c.execute("SELECT lat,location_quality FROM pharmacy_registry WHERE registration='2'").fetchone(),(34.9,"exact"))
 def test_reviewed_qa_rejects_stale_snapshot_and_poi(self):
  for table,column in (("pharmacy_registry","phone"),("places","phone")):
   with sqlite3.connect(self.db) as c:
    c.execute(f"UPDATE {table} SET {column}='changed' WHERE name='Pharmacy One'")
   self.write_review(self.reviewed_manifest())
   with self.assertRaises(ValueError):
    apply(self.db,self.report,reviewed_qa=True)
   with sqlite3.connect(self.db) as c:
    self.assertEqual(c.execute("SELECT lat,location_quality FROM pharmacy_registry WHERE registration='1'").fetchone(),(34.9,"approximate"))
    c.execute(f"UPDATE {table} SET {column}=NULL WHERE name='Pharmacy One'")
 def test_reviewed_qa_rejects_deferred_or_unverified_candidate(self):
  for state in ("overlap","no_qa","way","no_evidence","mismatch"):
   payload=self.reviewed_manifest()
   if state=="overlap":payload["deferred"]["1"]={}
   if state=="no_qa":payload["qa_only"]=False
   if state=="way":payload["matches"]["1"]["osm_id"]="way/111"
   if state=="no_evidence":payload["reviewed_registry"]["1"]["review_sources"]=[]
   if state=="mismatch":payload["matches"]["1"]["street"]="different"
   self.write_review(payload)
   with self.assertRaises(ValueError):
    apply(self.db,self.report,reviewed_qa=True)
   with sqlite3.connect(self.db) as c:
    self.assertEqual(c.execute("SELECT lat,location_quality FROM pharmacy_registry WHERE registration='1'").fetchone(),(34.9,"approximate"))

if __name__=="__main__":unittest.main()


