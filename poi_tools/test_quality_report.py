#!/usr/bin/env python3
"""Synthetic schema-compatibility tests for public pack quality reports."""
import sqlite3
import unittest
from quality_report import analyze


class QualityReportTests(unittest.TestCase):
    def test_enriched_fields_count_as_mapped_identity(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE places(category TEXT,name TEXT,brand TEXT,operator TEXT,network TEXT)")
            db.executemany("INSERT INTO places VALUES(?,?,?,?,?)", [
                ("pharmacy", None, None, None, None),
                ("pharmacy", "Φαρμακείο Μαρία", None, None, None),
                ("atm", None, "Bank of Cyprus", None, None),
                ("atm", None, None, "Another bank", None),
            ])
            result=analyze(db)
            self.assertEqual(result["total"], 4)
            self.assertEqual(result["identified"], 3)
            self.assertEqual(result["pharmacies"]["unidentified"], 1)
            self.assertEqual(result["categories"]["atm"]["identified"], 2)

    def test_placeholder_names_are_not_counted_as_real_business_identities(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE places(category TEXT,name TEXT,brand TEXT,operator TEXT,network TEXT)")
            db.executemany("INSERT INTO places VALUES(?,?,?,?,?)", [
                ("pharmacy", "Unnamed Place", None, None, None),
                ("pharmacy", "Unknown", None, None, None),
                ("pharmacy", "N/A", None, None, None),
                ("pharmacy", None, "Actual mapped brand", None, None),
                ("pharmacy", "Real Pharmacy", None, None, None),
            ])
            result = analyze(db)
            self.assertEqual(result["pharmacies"]["total"], 5)
            self.assertEqual(result["pharmacies"]["identified"], 2)
            self.assertEqual(result["pharmacies"]["unidentified"], 3)

    def test_legacy_schema_without_brand_does_not_fail(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE places(category TEXT,name TEXT)")
            db.execute("INSERT INTO places VALUES('pharmacy',NULL)")
            self.assertEqual(analyze(db)["pharmacies"]["unidentified"], 1)

    def test_empty_database_has_zero_counts(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE places(category TEXT,name TEXT)")
            self.assertEqual(analyze(db)["total"], 0)


if __name__=="__main__":
    unittest.main()
