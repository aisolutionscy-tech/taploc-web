import unittest
from reconcile_registry_locations import reconcile

class RegistryReconciliationTest(unittest.TestCase):
    def setUp(self):
        self.r=dict(registration='7',name='Maria Georgiou',address='Main Street 10',phone='+357 24123456',lat=34.92,lon=33.62,location_quality='approximate')
        self.p=dict(id='node/1',name='Maria Georgiou Pharmacy',address='Main Street 10',phone='24123456',lat=34.921,lon=33.621,location_quality='mapped')
    def test_unique_identity(self):
        matches,_=reconcile([self.r],[self.p])
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0]['map_source_id'],'node/1')
    def test_shared_registry_number_is_ambiguous(self):
        self.assertEqual(reconcile([self.r,{**self.r,'registration':'8'}],[self.p])[0],[])
    def test_multiple_map_candidates_are_not_guessed(self):
        self.assertEqual(reconcile([self.r],[self.p,{**self.p,'id':'way/2'}])[0],[])
    def test_conflicting_address(self):
        self.assertEqual(reconcile([self.r],[{**self.p,'address':'Main Street 15'}])[0],[])
    def test_distant_coordinate(self):
        self.assertEqual(reconcile([self.r],[{**self.p,'lat':35.2}])[0],[])
    def test_no_centroid_as_output(self):
        self.assertEqual(reconcile([self.r],[{**self.p,'location_quality':'approximate'}])[0],[])
    def test_unlocated_requires_matching_address(self):
        r={**self.r,'lat':None,'lon':None,'location_quality':'unlocated'}
        self.assertEqual(len(reconcile([r],[self.p])[0]),1)
        self.assertEqual(reconcile([r],[{**self.p,'address':None}])[0],[])
    def test_preserve_exact_existing(self):
        self.assertEqual(reconcile([{**self.r,'location_quality':'exact'}],[self.p])[0],[])

if __name__=='__main__':unittest.main()
