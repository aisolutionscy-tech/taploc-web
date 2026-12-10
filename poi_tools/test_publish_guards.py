#!/usr/bin/env python3
"""Publisher safety checks with synthetic SQLite fixtures, no network."""
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from publish_pack import publish


class PublishGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.database = self.root / "source.sqlite"
        with sqlite3.connect(self.database) as db:
            db.executescript("""
                CREATE TABLE places(
                    id TEXT PRIMARY KEY, category TEXT NOT NULL, name TEXT,
                    lat REAL, lon REAL, opening_hours TEXT, phone TEXT, website TEXT,
                    brand TEXT, operator TEXT, network TEXT, address TEXT,
                    source TEXT, location_quality TEXT
                );
                CREATE INDEX idx_category_coords ON places(category,lat,lon);
                INSERT INTO places (id,category,name,lat,lon,source,location_quality)
                VALUES ('node/1','pharmacy','Test Pharmacy',35.0,33.0,
                        'cyprus-official','exact');
            """)
        self.meta = self.root / "source.json"

    def tearDown(self):
        self.temp.cleanup()

    def metadata(self, country, additional=None):
        data = {
            "region": country,
            "places": 1,
            "sha256": hashlib.sha256(self.database.read_bytes()).hexdigest(),
        }
        if additional is not None:
            data["additional_source"] = additional
        self.meta.write_text(json.dumps(data), encoding="utf-8")

    def test_refuses_incomplete_cyprus_official_registry(self):
        self.metadata("cyprus", "Official Cyprus registry")
        with self.assertRaisesRegex(ValueError, "Incomplete Cyprus pharmacy registry"):
            publish("cyprus", self.database, self.meta, self.root / "output")
        self.assertFalse((self.root / "output" / "countries.json").exists())

    def test_refuses_large_loss_of_existing_country_pois(self):
        self.metadata("malta")
        destination = self.root / "output"
        destination.mkdir()
        original = {"schema_version": 1, "countries": [
            {"id": "malta", "name": "Malta", "places": 100}
        ]}
        path = destination / "countries.json"
        path.write_text(json.dumps(original), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "major POI coverage regression"):
            publish("malta", self.database, self.meta, destination)
        self.assertEqual(json.loads(path.read_text()), original)

    def test_osm_only_country_has_osm_only_license(self):
        self.metadata("malta")
        publish("malta", self.database, self.meta, self.root / "output")
        catalog = json.loads((self.root / "output" / "countries.json").read_text())
        entry = catalog["countries"][0]
        self.assertEqual(entry["license"], "ODbL 1.0")
        self.assertIsNone(entry["additional_source"])
        self.assertEqual(entry["places"], 1)


if __name__ == "__main__":
    unittest.main()
