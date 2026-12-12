#!/usr/bin/env python3
"""Offline tests of the Cyprus official register importer: no network or private locations."""
import sqlite3,tempfile,unittest
from pathlib import Path
from enrich_cyprus_pharmacies import enrich

class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.db=Path(self.temp.name)/"cyprus.sqlite"
        with sqlite3.connect(self.db) as c:
            c.executescript("""
            CREATE TABLE places(
              id TEXT PRIMARY KEY, category TEXT, name TEXT, lat REAL, lon REAL,
              opening_hours TEXT, phone TEXT, website TEXT,
              brand TEXT, operator TEXT, network TEXT, address TEXT
            );
            INSERT INTO places(id,category,lat,lon,phone)
                VALUES('node/1','pharmacy',34.912,33.625,'+35724678900');
            INSERT INTO places(id,category,name,lat,lon)
                VALUES('node/2','pharmacy','Known Pharmacy',34.900,33.610);
            CREATE VIRTUAL TABLE geo USING rtree(place_rowid,min_lat,max_lat,min_lon,max_lon);
            INSERT INTO geo SELECT rowid,lat,lat,lon,lon FROM places;
            """)
    def tearDown(self):
        self.temp.cleanup()
    def row(self,reg,name,lat,lng,quality="exact",phone=""):
        return dict(reg=reg,name_el=name,lat=str(lat),lng=str(lng),
            location=quality,phone=phone,address_el="Test Road 1")
    def test_exact_phone_match_fills_missing_name(self):
        stats=enrich(self.db,[self.row("900","Ελένη Δοκιμή",34.912,33.625,phone="+35724678900")])
        self.assertEqual(stats["matched_existing"],1)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute("SELECT name FROM places WHERE id='node/1'")
                             .fetchone()[0],"Φαρμακείο Ελένη Δοκιμή")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM places").fetchone()[0],2)
    def test_official_name_overrides_generic_pharmacy_osm_label(self):
        with sqlite3.connect(self.db) as c:
            c.execute("UPDATE places SET name='Pharmacy' WHERE id='node/1'")
        stats=enrich(self.db,[self.row("911","Ελένη Δοκιμή",34.912,33.625,
                             phone="+35724678900")])
        self.assertEqual(stats["matched_existing"],1)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute(
                "SELECT name FROM places WHERE id='node/1'").fetchone()[0],
                "Φαρμακείο Ελένη Δοκιμή")

    def test_real_osm_name_remains_when_official_phone_matches(self):
        with sqlite3.connect(self.db) as c:
            c.execute("UPDATE places SET name='Actual Pharmacy' WHERE id='node/1'")
        enrich(self.db,[self.row("912","Ελένη Δοκιμή",34.912,33.625,
                             phone="+35724678900")])
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute(
                "SELECT name FROM places WHERE id='node/1'").fetchone()[0],
                "Actual Pharmacy")

    def test_matching_name_and_phone_merge_despite_wrong_official_coordinates(self):
        with sqlite3.connect(self.db) as c:
            c.execute("UPDATE places SET name='Anna Test',phone='24123456' WHERE id='node/1'")
        # A stale shared registry pin must not create another copy of this pharmacy.
        stats=enrich(self.db,[self.row("920","Anna Test",35.5,34.1,
                             quality="approximate",phone="+35724123456")])
        self.assertEqual(stats["matched_existing"],1)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute(
                "SELECT COUNT(*) FROM places WHERE category='pharmacy'"
            ).fetchone()[0],2)
            self.assertEqual(c.execute(
                "SELECT location_quality FROM places WHERE id='node/1'"
            ).fetchone()[0],"mapped")
            self.assertEqual(c.execute(
                "SELECT location_quality FROM pharmacy_registry WHERE registration='920'"
            ).fetchone()[0],"approximate")

    def test_same_phone_wrong_name_and_distant_location_cannot_merge(self):
        with sqlite3.connect(self.db) as c:
            c.execute("UPDATE places SET name='Maria Other',phone='24123456' WHERE id='node/1'")
        stats=enrich(self.db,[self.row("921","Anna Test",35.5,34.1,
                             quality="approximate",phone="+35724123456")])
        self.assertEqual(stats["added_approximate"],1)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute(
                "SELECT COUNT(*) FROM places WHERE id='cypharm/921'"
            ).fetchone()[0],1)

    def test_previous_verified_address_point_survives_registry_refresh(self):
        official=self.row("925","Anna Test",35.0,33.9,
                          quality="approximate",phone="+35724123456")
        enrich(self.db,[official])
        with sqlite3.connect(self.db) as c:
            c.execute("""UPDATE pharmacy_registry SET lat=34.93,lon=33.62,
                source='cyprus-official+osm-address',
                location_quality='address_point' WHERE registration='925'""")
            c.execute("""UPDATE places SET lat=34.93,lon=33.62,
                source='cyprus-official+osm-address',
                location_quality='address_point' WHERE id='cypharm/925'""")
        stats=enrich(self.db,[official])
        self.assertEqual(stats["preserved_verified_address_points"],1)
        with sqlite3.connect(self.db) as c:
            for table,field,key in (
                ("places","id","cypharm/925"),
                ("pharmacy_registry","registration","925")
            ):
                row=c.execute(
                    "SELECT lat,lon,location_quality,source FROM "+table+
                    " WHERE "+field+"=?",(key,)).fetchone()
                self.assertEqual(row,(34.93,33.62,"address_point",
                                      "cyprus-official+osm-address"))

    def test_verified_address_point_rejected_if_registered_identity_changes(self):
        official=self.row("926","Anna Test",35.0,33.9,
                          quality="approximate",phone="+35724123456")
        enrich(self.db,[official])
        with sqlite3.connect(self.db) as c:
            c.execute("""UPDATE pharmacy_registry SET lat=34.93,lon=33.62,
                location_quality='address_point' WHERE registration='926'""")
        changed=self.row("926","Another Pharmacist",35.0,33.9,
                         quality="approximate",phone="+35724123456")
        stats=enrich(self.db,[changed])
        self.assertEqual(stats.get("preserved_verified_address_points",0),0)
        with sqlite3.connect(self.db) as c:
            row=c.execute("""SELECT lat,location_quality FROM pharmacy_registry
                WHERE registration='926'""").fetchone()
            self.assertEqual(row,(35.0,"approximate"))

    def test_new_approximate_pharmacy_keeps_warning(self):
        stats=enrich(self.db,[self.row("901","Άννα Δοκιμή",34.922,33.635,"approximate")])
        self.assertEqual(stats["added_approximate"],1)
        with sqlite3.connect(self.db) as c:
            row=c.execute("SELECT name,location_quality,source FROM places WHERE id='cypharm/901'").fetchone()
            self.assertEqual(row,("Φαρμακείο Άννα Δοκιμή","approximate","cyprus-official"))
    def test_identical_coordinates_without_phone_must_not_rename_osm(self):
        enrich(self.db,[self.row("902","Λάθος Όνομα",34.912,33.625)])
        with sqlite3.connect(self.db) as c:
            self.assertIsNone(c.execute("SELECT name FROM places WHERE id='node/1'").fetchone()[0])
            self.assertEqual(c.execute("SELECT COUNT(*) FROM places").fetchone()[0],3)
    def test_reimport_does_not_change_official_provenance(self):
        registry=[self.row("904","Άννα Δοκιμή",34.922,33.635,
                           "approximate",phone="+35724677777")]
        first=enrich(self.db,registry)
        second=enrich(self.db,registry)
        self.assertEqual(first["added_approximate"],1)
        self.assertEqual(second["updated_official"],1)
        with sqlite3.connect(self.db) as c:
            rec=c.execute(
                "SELECT source,location_quality FROM places WHERE id='cypharm/904'"
            ).fetchone()
            self.assertEqual(rec,("cyprus-official","approximate"))
            self.assertEqual(c.execute(
                "SELECT COUNT(*) FROM places WHERE id='cypharm/904'"
            ).fetchone()[0],1)

    def test_repeat_import_refreshes_name_and_location_quality(self):
        first=self.row("907","Παλαιό Όνομα",34.922,33.635,"approximate")
        revised=self.row("907","Νέο Όνομα",34.923,33.634,"exact")
        enrich(self.db,[first])
        stats=enrich(self.db,[revised])
        self.assertEqual(stats["updated_official"],1)
        with sqlite3.connect(self.db) as c:
            rec=c.execute(
                "SELECT name,lat,lon,source,location_quality FROM places "
                "WHERE id='cypharm/907'"
            ).fetchone()
            self.assertEqual(rec,("Φαρμακείο Νέο Όνομα",34.923,33.634,
                                  "cyprus-official","exact"))

    def test_official_entry_never_matches_another_official_entry(self):
        first=self.row("905","Μαρία Α",34.922,33.635,
                       "exact",phone="+35724677777")
        second=self.row("906","Μαρία Β",34.922,33.635,
                        "exact",phone="+35724677777")
        stats=enrich(self.db,[first,second])
        self.assertEqual(stats["added_exact"],2)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute(
                "SELECT COUNT(*) FROM places WHERE source='cyprus-official'"
            ).fetchone()[0],2)

    def test_one_osm_record_cannot_absorb_two_official_registrations(self):
        rows=[
            self.row("908","Μαρία Α",34.912,33.625,
                     phone="+35724678900"),
            self.row("909","Άννα Β",34.91201,33.62501,
                     phone="+35724678900"),
        ]
        stats=enrich(self.db,rows)
        self.assertEqual(stats["matched_existing"],1)
        self.assertEqual(stats["added_exact"],1)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute(
                "SELECT COUNT(*) FROM places WHERE id='cypharm/909'"
            ).fetchone()[0],1)
            self.assertEqual(c.execute(
                "SELECT COUNT(*) FROM places WHERE id='node/1'"
            ).fetchone()[0],1)

    def test_legacy_spatial_index_includes_new_official_pharmacy(self):
        stats=enrich(self.db,[self.row("910","Προσθήκη",34.922,33.635)])
        with sqlite3.connect(self.db) as c:
            count=c.execute("SELECT COUNT(*) FROM places").fetchone()[0]
            spatial=c.execute("SELECT COUNT(*) FROM geo").fetchone()[0]
            registered=c.execute(
                "SELECT rowid,lat,lon FROM places WHERE id='cypharm/910'"
            ).fetchone()
            indexed=c.execute(
                "SELECT place_rowid,min_lat,min_lon FROM geo "
                "WHERE place_rowid=?",(registered[0],)
            ).fetchone()
            self.assertEqual(spatial,count)
            self.assertEqual(stats["spatial_index_rows"],count)
            self.assertEqual(indexed[0],registered[0])
            self.assertAlmostEqual(indexed[1],registered[1],places=4)
            self.assertAlmostEqual(indexed[2],registered[2],places=4)

    def test_registered_pharmacy_without_coordinates_is_preserved_in_directory(self):
        rows=[self.row("918","Χωρίς GPS","","",quality="unknown",phone="+35724000001")]
        stats=enrich(self.db,rows)
        self.assertEqual(stats["registry_total"],1)
        self.assertEqual(stats["registry_unlocated"],1)
        self.assertEqual(stats["registry_with_address"],1)
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM places").fetchone()[0],2)
            result=db.execute("""SELECT registration,name,address,phone,lat,lon,location_quality
                                 FROM pharmacy_registry WHERE registration='918'""").fetchone()
            self.assertEqual(result,("918","Φαρμακείο Χωρίς GPS","Test Road 1",
                "+35724000001",None,None,"unlocated"))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM geo").fetchone()[0],2)

    def test_reimport_updates_directory_and_does_not_duplicate_registration(self):
        enrich(self.db,[self.row("918","Παλαιό","","",quality="unknown")])
        stats=enrich(self.db,[self.row("918","Νέο",34.922,33.635,quality="exact")])
        self.assertEqual(stats["registry_total"],1)
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM pharmacy_registry").fetchone()[0],1)
            rec=db.execute("""SELECT name,lat,lon,location_quality FROM pharmacy_registry
                              WHERE registration='918'""").fetchone()
            self.assertEqual(rec,("Φαρμακείο Νέο",34.922,33.635,"exact"))

    def test_invalid_coords_never_published(self):
        stats=enrich(self.db,[self.row("903","Αλλο",55.0,33.0)])
        self.assertEqual(stats["invalid_coordinates"],1)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM places").fetchone()[0],2)
if __name__=="__main__":unittest.main()
