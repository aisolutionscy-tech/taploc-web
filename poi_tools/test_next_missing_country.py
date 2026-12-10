#!/usr/bin/env python3
"""Offline tests for persistent country rollout selection."""
import unittest
from next_missing_country import next_missing


class RolloutTests(unittest.TestCase):
    def test_selects_first_missing_country(self):
        c = {"schema_version": 1, "countries": [{"id": "estonia"}]}
        self.assertEqual(next_missing(c), "faroe-islands")

    def test_cancelled_country_is_still_eligible(self):
        c = {"schema_version": 1, "countries": [{"id": "cyprus"}]}
        self.assertEqual(next_missing(c), "estonia")
        self.assertEqual(next_missing(c), "estonia")

    def test_rotation_skips_temporarily_failed_country(self):
        c = {"schema_version": 1, "countries": [{"id": "cyprus"}]}
        self.assertEqual(next_missing(c, rotation=0), "estonia")
        self.assertEqual(next_missing(c, rotation=1), "faroe-islands")
        self.assertEqual(next_missing(c, rotation=2), "georgia")

    def test_all_done(self):
        c = {"schema_version": 1, "countries": [
            {"id": "estonia"}, {"id": "greece"}
        ]}
        self.assertIsNone(next_missing(c, ("estonia", "greece")))

    def test_bad_catalog_fails_closed(self):
        with self.assertRaises(ValueError):
            next_missing({"schema_version": 2, "countries": []})


if __name__ == "__main__":
    unittest.main()
