import importlib, sqlite3, unittest
reconcile=importlib.import_module('reconcile-pharmacy-points').reconcile

class PharmacyReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.executescript("""
        CREATE TABLE pharmacy_registry(registration TEXT PRIMARY KEY,name TEXT,address TEXT,phone TEXT,lat REAL,lon REAL,location_quality TEXT,source TEXT);
        CREATE TABLE places(id TEXT PRIMARY KEY,category TEXT,name TEXT,phone TEXT,address TEXT,lat REAL,lon REAL,source TEXT,location_quality TEXT);
        """)
        self.registry('1')
        self.point('node/1')
    def tearDown(self):
        self.db.close()
    def registry(self,id,name='Φαρμακείο Andreas Christou',phone='24123456',quality='approximate'):
        self.db.execute('INSERT INTO pharmacy_registry VALUES(?,?,?,?,?,?,?,?)',(id,name,'Test address',phone,34.92,33.62,quality,'official'))
    def point(self,id,name='Andreas Christou Pharmacy',phone='+357 24123456',lat=34.921,quality='mapped'):
        self.db.execute('INSERT INTO places VALUES(?,?,?,?,?,?,?,?,?)',(id,'pharmacy',name,phone,'Test address',lat,33.62,'osm',quality))
    def quality(self):
        return self.db.execute("SELECT location_quality FROM pharmacy_registry WHERE registration='1'").fetchone()[0]
    def test_unique_match_upgrades(self):
        self.assertEqual(reconcile(self.db)['counts']['upgraded'],1)
        self.assertEqual(self.quality(),'address_point')
    def test_multiple_candidates_rejected(self):
        self.point('way/2')
        self.assertEqual(reconcile(self.db)['counts']['upgraded'],0)
    def test_shared_official_phone_rejected(self):
        self.registry('2',name='Different Pharmacist')
        self.assertEqual(reconcile(self.db)['counts']['upgraded'],0)
    def test_geographic_conflict_rejected(self):
        self.db.execute("UPDATE places SET lat=35.1")
        self.assertEqual(reconcile(self.db)['counts']['upgraded'],0)
    def test_existing_exact_preserved(self):
        self.db.execute("UPDATE pharmacy_registry SET location_quality='exact'")
        self.assertEqual(reconcile(self.db)['counts']['upgraded'],0)
        self.assertEqual(self.quality(),'exact')
    def test_centroid_map_not_accepted(self):
        self.db.execute("UPDATE places SET location_quality='approximate'")
        self.assertEqual(reconcile(self.db)['counts']['upgraded'],0)
if __name__=='__main__':unittest.main()
