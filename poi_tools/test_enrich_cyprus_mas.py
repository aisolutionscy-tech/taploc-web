#!/usr/bin/env python3
"""Reject unverified MAS coordinates but preserve real mapped shops."""
import sqlite3
import unittest
from enrich_cyprus_mas import enrich
from verify_public_packs import verify_cyprus_mas

def db():
    conn=sqlite3.connect(":memory:")
    conn.executescript("""
    CREATE TABLE places(
      id TEXT PRIMARY KEY, category TEXT, name TEXT, lat REAL, lon REAL,
      address TEXT, brand TEXT, operator TEXT, source TEXT,
      location_quality TEXT
    );
    """)
    return conn

class CyprusMasTests(unittest.TestCase):
    def test_removes_unverified_pin_keeps_real_osm_mas(self):
        with db() as c:
            c.execute("""INSERT INTO places(id,category,name,lat,lon,source)
              VALUES('cyshop/mas-tremetousiotis-vergina','supermarket','MAS Βεργίνα',
                34.922,33.592,'verified-mas-branch')""")
            c.execute("""INSERT INTO places(id,category,name,lat,lon,source)
              VALUES('node/1','supermarket','Mas',
                34.920,33.605,'osm')""")
            stats=enrich(c)
            self.assertEqual(stats["removed_unverified_mas_pins"],1)
            self.assertEqual(stats["mapped_mas_records"],1)
            self.assertEqual(verify_cyprus_mas(c),1)

    def test_does_not_invent_coordinates_for_missing_branch(self):
        with db() as c:
            c.execute("""INSERT INTO places(id,category,name,lat,lon,source)
              VALUES('node/1','supermarket','MAS',34.920,33.605,'osm')""")
            self.assertEqual(enrich(c)["removed_unverified_mas_pins"],0)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM places").fetchone()[0],1)

    def test_public_verifier_rejects_misleading_geocoded_pin(self):
        with db() as c:
            c.execute("""INSERT INTO places(id,category,name,lat,lon,source)
              VALUES('node/1','supermarket','MAS',34.920,33.605,'osm')""")
            c.execute("""INSERT INTO places(id,category,name,lat,lon,source)
              VALUES('cyshop/mas-tremetousiotis-vergina','supermarket','MAS',
                34.922,33.592,'verified-mas-branch')""")
            with self.assertRaisesRegex(ValueError,"unverified MAS"):
                verify_cyprus_mas(c)

    def test_does_not_delete_other_mapped_or_curated_stores(self):
        with db() as c:
            c.execute("""INSERT INTO places(id,category,name,lat,lon,source)
              VALUES('node/2','supermarket','Other Shop',34.921,33.606,'osm')""")
            c.execute("""INSERT INTO places(id,category,name,lat,lon,source)
              VALUES('node/3','supermarket','MAS',34.920,33.605,'osm')""")
            enrich(c)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM places").fetchone()[0],2)

if __name__=="__main__":
    unittest.main()
