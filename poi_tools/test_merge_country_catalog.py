#!/usr/bin/env python3
"""Offline regression tests for simultaneous country pack publication."""
import unittest
from merge_country_catalog import merged_catalog


def catalog(*countries):
    return {"schema_version": 1, "countries": [
        {"id": key, "name": key.title(), "places": count}
        for key, count in countries
    ]}


class MergeCountryCatalogTests(unittest.TestCase):
    def test_preserves_other_batch_when_current_batch_finishes(self):
        remote = catalog(("cyprus", 13945), ("greece", 80000),
                         ("georgia", 12000))
        local = catalog(("cyprus", 13945), ("latvia", 20000),
                        ("lithuania", 27000))
        merged = merged_catalog(remote, local, ["latvia", "lithuania"])
        values = {item["id"]: item["places"] for item in merged["countries"]}
        self.assertEqual(values, {
            "cyprus": 13945, "greece": 80000, "georgia": 12000,
            "latvia": 20000, "lithuania": 27000
        })

    def test_selected_update_does_not_replace_unrelated_remote(self):
        remote = catalog(("cyprus", 13945), ("greece", 80000))
        local = catalog(("cyprus", 100), ("greece", 90000))
        result = merged_catalog(remote, local, ["greece"])
        values = {item["id"]: item["places"] for item in result["countries"]}
        self.assertEqual(values["cyprus"], 13945)
        self.assertEqual(values["greece"], 90000)

    def test_rejects_missing_selected_country(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            merged_catalog(catalog(("cyprus", 1)),
                           catalog(("cyprus", 1)), ["latvia"])

    def test_rejects_duplicate_country_ids(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            merged_catalog(catalog(("cyprus", 1), ("cyprus", 2)),
                           catalog(("cyprus", 1)), ["cyprus"])


if __name__ == "__main__":
    unittest.main()
