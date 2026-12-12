#!/usr/bin/env python3
"""Portable pack tests use synthetic POIs, never claims of real geographic coverage."""
import sqlite3,tempfile,unittest
from pathlib import Path
from make_mobile_pack import convert

class PortablePackTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.source=self.root/"input.sqlite"
        self.output=self.root/"portable.sqlite"
        with sqlite3.connect(self.source) as db:
            db.executescript("""
                CREATE TABLE places(
                  id TEXT PRIMARY KEY, category TEXT, name TEXT, lat REAL,
                  lon REAL, opening_hours TEXT, phone TEXT, website TEXT
                );
                CREATE VIRTUAL TABLE geo USING rtree(place_rowid,min_lat,max_lat,min_lon,max_lon);
                INSERT INTO places VALUES('node/1','pharmacy','Test Pharmacy',34.92,33.63,NULL,NULL,NULL);
                INSERT INTO places VALUES('node/2','supermarket','Test Market',34.93,33.64,'Mo-Fr 09:00-17:00',NULL,NULL);
                INSERT INTO geo SELECT rowid,lat,lat,lon,lon FROM places;
            """)
    def tearDown(self):
        self.temp.cleanup()
    def test_strips_rtree_and_preserves_rows(self):
        metadata=convert(self.source,self.output,2)
        self.assertEqual(metadata["places"],2)
        self.assertEqual(metadata["schema"],"mobile-portable-v2")
        with sqlite3.connect(self.output) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM places").fetchone()[0],2)
            self.assertFalse(any("VIRTUAL TABLE" in (x[0] or "").upper()
                for x in db.execute("SELECT sql FROM sqlite_master")))
            self.assertIn("idx_category_coords",[x[1] for x in db.execute("PRAGMA index_list(places)")])
            cols={x[1] for x in db.execute("PRAGMA table_info(places)")}
            self.assertTrue({"brand","operator","network","address"}.issubset(cols))
            self.assertIsNone(db.execute("SELECT brand FROM places LIMIT 1").fetchone()[0])
    def test_preserves_official_registered_pharmacies_without_coordinates(self):
        with sqlite3.connect(self.source) as db:
            db.executescript("""
                CREATE TABLE pharmacy_registry (
                  registration TEXT PRIMARY KEY, name TEXT NOT NULL, address TEXT,
                  phone TEXT, lat REAL, lon REAL,
                  location_quality TEXT NOT NULL, source TEXT NOT NULL);
                INSERT INTO pharmacy_registry VALUES
                  ('758','Φαρμακείο Άντρη Καλαϊτζή',
                   'Λεωφ. Ηνωμένων Πολιτειών 9, Λάρνακα',
                   '+35724638387',NULL,NULL,'unlocated','cyprus-official');
                INSERT INTO pharmacy_registry VALUES
                  ('1274','Φαρμακείο Ηλιάνα Πύριλλου',
                   'Πενταδακτύλου 57, Αραδίππου',
                   '+35724530004',NULL,NULL,'unlocated','cyprus-official');
            """)
        metadata=convert(self.source,self.output,2)
        self.assertEqual(metadata["schema"],"mobile-portable-v3")
        with sqlite3.connect(self.output) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM places").fetchone()[0],2)
            records=db.execute("""SELECT registration,address,lat,lon
                FROM pharmacy_registry ORDER BY registration""").fetchall()
            self.assertEqual(len(records),2)
            self.assertTrue(all(lat is None and lon is None
                for _,_,lat,lon in records))
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")

    def test_mismatching_count_never_publishes(self):
        with self.assertRaises(ValueError):convert(self.source,self.output,3)
        self.assertFalse(self.output.exists())

if __name__=="__main__":unittest.main()
