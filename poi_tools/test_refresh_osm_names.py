#!/usr/bin/env python3
import unittest
from refresh_osm_names import find_name

class ExactOsmIdentityTests(unittest.TestCase):
    def test_extract_real_greek_name_for_matching_category(self):
        self.assertEqual('Φαρμακείο Μαρία',find_name(
          {'amenity':'pharmacy','name:el':'Φαρμακείο Μαρία'},'pharmacy'))
    def test_reject_wrong_category(self):
        self.assertIsNone(find_name(
          {'amenity':'bank','name':'Some Pharmacy'},'pharmacy'))
    def test_reject_generic_placeholders(self):
        self.assertIsNone(find_name({'amenity':'pharmacy','name':'Pharmacy'},'pharmacy'))
    def test_recover_official_tag(self):
        self.assertEqual('MAS Aradippou',find_name(
          {'shop':'supermarket','official_name':'MAS Aradippou'},'supermarket'))
    def test_never_infer_name_from_brand_or_address(self):
        self.assertIsNone(find_name(
          {'shop':'convenience','brand':'Chain','addr:street':'Some Street'},'convenience'))
    def test_no_location_only_matches(self):
        self.assertIsNone(find_name(
          {'name':'Maria','lat':'34.9','lon':'33.6'},'pharmacy'))

if __name__=='__main__':
    unittest.main()
