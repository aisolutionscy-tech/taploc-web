import csv
import gzip
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import build_pack
import build_public_cyprus_duty
import enrich_cyprus_pharmacies


class EnglishDataTests(unittest.TestCase):
    def test_packs_and_verified_pharmacy(self):
        class Fixture:
            def apply_file(self, *args, **kwargs):
                self.save("node/1", {"shop": "bakery", "name": "Φούρνος",
                          "name:en": "Bakery", "addr:city": "Λάρνακα",
                          "addr:city:en": "Larnaca"}, 34.9, 33.6)

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pbf = root / "input.pbf"
            pbf.write_bytes(bytes(1024))
            pack = root / "cy.sqlite"
            with patch.dict(sys.modules, {"osmium": SimpleNamespace(SimpleHandler=Fixture)}):
                build_pack.build(pbf, pack, "cyprus")
            row = dict(date="2026-12-28", district_code="lar", reg="1",
                       name_el="Μαρία", name_en="Maria", phone="24123456",
                       address_el="Οδός", address_en="Street", location="approximate",
                       lat="34.92", lng="33.62")
            enrich_cyprus_pharmacies.enrich(pack, [row])
            with sqlite3.connect(pack) as db:
                self.assertEqual(db.execute("SELECT name,address FROM places WHERE id='node/1'").fetchone(),
                                 ("Bakery", "Larnaca"))
                db.execute("""UPDATE pharmacy_registry SET name='Φαρμακείο Μαρία',
                           address='Οδός',location_quality='address_point',lat=34.93""")
            enrich_cyprus_pharmacies.enrich(pack, [row])
            with sqlite3.connect(pack) as db:
                self.assertEqual(db.execute("SELECT name,address,lat FROM pharmacy_registry").fetchone(),
                                 ("Pharmacy Maria", "Street", 34.93))
            roster = root / "duty.csv"
            with roster.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=row)
                writer.writeheader()
                for i in range(50):
                    writer.writerow(dict(row, reg=str(i+1), name_en="Maria" if i else " "))
            build_public_cyprus_duty.build(roster, root)
            unpacked = root / "readback.sqlite"
            unpacked.write_bytes(gzip.decompress((root / "cyprus-duty.sqlite.gz").read_bytes()))
            with sqlite3.connect(unpacked) as db:
                self.assertEqual(db.execute("SELECT name,address FROM duties WHERE registration='2'").fetchone(),
                                 ("Maria", "Street"))
                self.assertEqual(db.execute("SELECT name FROM duties WHERE registration='1'").fetchone(),
                                 ("Μαρία",))
