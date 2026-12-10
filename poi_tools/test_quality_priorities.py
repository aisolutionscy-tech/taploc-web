#!/usr/bin/env python3
"""Synthetic, offline regression tests for pharmacy data enrichment priorities."""
import unittest
from quality_priorities import rank_pharmacy_gaps


class PharmacyPrioritiesTests(unittest.TestCase):
    def test_orders_by_missing_real_pharmacy_identities(self):
        quality = {"countries": {
            "cyprus": {"pharmacies": {
                "total": 1295, "identified": 1100, "unidentified": 195}},
            "greece": {"pharmacies": {
                "total": 5740, "identified": 2988, "unidentified": 2752}},
            "unknown": {"pharmacies": {
                "total": 0, "identified": 0, "unidentified": 0}},
        }}
        ranked = rank_pharmacy_gaps(quality)
        self.assertEqual([x["country"] for x in ranked], ["greece", "cyprus"])
        self.assertEqual(ranked[0]["missing_identity_percent"], 47.9)

    def test_missing_and_identified_must_sum_to_total(self):
        with self.assertRaisesRegex(ValueError, "Inconsistent"):
            rank_pharmacy_gaps({"countries": {
                "x": {"pharmacies": {
                    "total": 2, "identified": 1, "unidentified": 2}}
            }})

    def test_threshold_omits_small_gaps(self):
        report = {"countries": {"x": {"pharmacies": {
            "total": 10, "identified": 9, "unidentified": 1}}}}
        self.assertEqual(rank_pharmacy_gaps(report, min_unidentified=2), [])


if __name__ == "__main__":
    unittest.main()
