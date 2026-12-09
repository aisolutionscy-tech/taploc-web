#!/usr/bin/env python3
"""Regression tests for OSM business-name and pharmacy tag ingestion."""
import unittest
from build_pack import category

class CategoryTests(unittest.TestCase):
    def test_explicit_pharmacies_are_found(self):
        for tags in [
            {"amenity":"pharmacy"},
            {"healthcare":"pharmacy"},
            {"shop":"chemist","dispensing":"yes"},
        ]:
            with self.subTest(tags=tags):
                self.assertEqual(category(tags),"pharmacy")

    def test_chemist_is_not_assumed_to_be_licensed_pharmacy(self):
        self.assertNotEqual(category({"shop":"chemist"}),"pharmacy")
        self.assertNotEqual(category({"shop":"medical_supply"}),"pharmacy")

    def test_atm_is_not_confused_with_bank(self):
        self.assertEqual(category({"amenity":"atm","operator":"Bank"}),"atm")
        self.assertEqual(category({"amenity":"bank"}),"bank")
if __name__=="__main__":unittest.main()
