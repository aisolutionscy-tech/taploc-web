#!/usr/bin/env python3
"""User-verified MAS restoration and exact erroneous OSM grocery suppression."""
import sqlite3
import unittest
from enrich_cyprus_mas import BRANCHES, enrich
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
    def test_restores_two_mas_branches_in_empty_pack(self):
        with db() as c:
            stats=enrich(c)
            self.assertEqual(stats["added_verified_mas"],2)
            self.assertEqual(verify_cyprus_mas(c),2)

    def test_keeps_existing_osm_mas_and_adds_only_missing_branch(self):
        with db() as c:
            lat,lon=BRANCHES[0][2:4]
            c.execute("INSERT INTO places(id,category,name,lat,lon) "
                      "VALUES('node/1','supermarket','Mas',?,?)",(lat,lon))
            stats=enrich(c)
            self.assertEqual(stats["matched_existing_mas"],1)
            self.assertEqual(stats["added_verified_mas"],1)
            self.assertEqual(verify_cyprus_mas(c),2)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM places").fetchone()[0],2)

    def test_removes_only_disputed_grocery(self):
        with db() as c:
            c.execute("INSERT INTO places(id,category,name,lat,lon) VALUES"
                      "('way/535377967','convenience','Α Ποικακα Κ Ιωννου',34.91686,33.59797)")
            c.execute("INSERT INTO places(id,category,name,lat,lon) VALUES"
                      "('way/555','convenience','Real Market',34.91686,33.59797)")
            stats=enrich(c)
            self.assertEqual(stats["removed_disputed_grocery"],1)
            self.assertIsNone(c.execute("SELECT id FROM places WHERE id='way/535377967'").fetchone())
            self.assertIsNotNone(c.execute("SELECT id FROM places WHERE id='way/555'").fetchone())
            self.assertEqual(verify_cyprus_mas(c),2)

    def test_idempotent_restoration_and_no_overwrite_of_unrelated_shops(self):
        with db() as c:
            c.execute("INSERT INTO places(id,category,name,lat,lon) VALUES"
                      "('node/other','supermarket','Another store',34.92,33.60)")
            enrich(c)
            result=enrich(c)
            self.assertEqual(result["updated_curated_mas"],2)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM places").fetchone()[0],3)

if __name__=="__main__":
    unittest.main()
