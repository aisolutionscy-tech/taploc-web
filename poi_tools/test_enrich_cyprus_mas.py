#!/usr/bin/env python3
"""Regression tests for two distinct verified Larnaca MAS supermarket branches."""
import sqlite3
import unittest
from enrich_cyprus_mas import BRANCHES, enrich
from verify_public_packs import verify_cyprus_mas


def db():
    conn = sqlite3.connect(":memory:")
    conn.executescript("""
        CREATE TABLE places(
          id TEXT PRIMARY KEY, category TEXT, name TEXT, lat REAL, lon REAL,
          address TEXT, brand TEXT, operator TEXT, source TEXT,
          location_quality TEXT
        );
    """)
    return conn


class CyprusMasTests(unittest.TestCase):
    def test_inserts_two_distinct_verified_branches_without_osm(self):
        with db() as c:
            stats = enrich(c)
            self.assertEqual(stats["added_verified_mas"], 2)
            self.assertEqual(c.execute(
                "SELECT COUNT(*) FROM places WHERE brand='MAS'"
            ).fetchone()[0], 2)
            self.assertEqual({
                x[0] for x in c.execute("SELECT id FROM places")
            }, {"cyshop/mas-tremetousiotis-mystra",
                "cyshop/mas-tremetousiotis-vergina"})

    def test_public_pack_requires_both_mas_branches(self):
        with db() as c:
            enrich(c)
            self.assertEqual(verify_cyprus_mas(c), 2)
            c.execute("DELETE FROM places WHERE id=?",
                      ("cyshop/mas-tremetousiotis-vergina",))
            with self.assertRaisesRegex(ValueError, "vergina"):
                verify_cyprus_mas(c)

    def test_existing_osm_mas_is_not_duplicated(self):
        with db() as c:
            mystra = BRANCHES[0]
            c.execute("""INSERT INTO places(id,category,name,lat,lon)
                VALUES('node/1','supermarket','Mas',?,?)""",
                (mystra[2],mystra[3]))
            stats=enrich(c)
            self.assertEqual(stats["matched_existing_mas"],1)
            self.assertEqual(stats["added_verified_mas"],1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM places").fetchone()[0],2)

    def test_repeated_import_updates_only_stable_curated_ids(self):
        with db() as c:
            enrich(c)
            stats=enrich(c)
            self.assertEqual(stats["updated_curated_mas"],2)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM places").fetchone()[0],2)

    def test_unrelated_supermarket_next_door_is_not_overwritten(self):
        with db() as c:
            mystra=BRANCHES[0]
            c.execute("""INSERT INTO places(id,category,name,lat,lon)
                VALUES('node/2','supermarket','Another Shop',?,?)""",
                (mystra[2],mystra[3]))
            enrich(c)
            self.assertEqual(c.execute(
                "SELECT name FROM places WHERE id='node/2'"
            ).fetchone()[0],"Another Shop")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM places").fetchone()[0],3)


if __name__ == "__main__":
    unittest.main()
