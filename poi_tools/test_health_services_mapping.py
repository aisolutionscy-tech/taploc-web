#!/usr/bin/env python3
"""Coverage for critical health and civic OSM tag conventions."""
import unittest
from build_pack import category

class CivicMedicalMappingTests(unittest.TestCase):
    def test_healthcare_amenity_and_healthcare_only(self):
        for tags, expected in [
            ({"amenity":"hospital"},"hospital"),
            ({"healthcare":"hospital"},"hospital"),
            ({"amenity":"clinic"},"clinic"),
            ({"healthcare":"clinic"},"clinic"),
            ({"amenity":"doctors"},"doctor"),
            ({"healthcare":"doctor"},"doctor"),
            ({"healthcare":"dentist"},"dentist"),
            ({"amenity":"dentist"},"dentist"),
        ]:
            with self.subTest(tags=tags):
                self.assertEqual(category(tags),expected)

    def test_public_services_and_emergency(self):
        for tags, expected in [
            ({"amenity":"police"},"police"),
            ({"amenity":"post_office"},"post_office"),
            ({"amenity":"fire_station"},"fire_station"),
            ({"amenity":"townhall"},"townhall"),
            ({"amenity":"courthouse"},"courthouse"),
        ]:
            with self.subTest(tags=tags):
                self.assertEqual(category(tags),expected)

    def test_non_pharmacy_chemist_does_not_claim_pharmacy(self):
        self.assertEqual(category({"shop":"chemist"}),"chemist")
        self.assertEqual(category({"shop":"chemist","dispensing":"yes"}),"pharmacy")

if __name__=="__main__":
    unittest.main()
