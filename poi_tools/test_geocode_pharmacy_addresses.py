import unittest
from geocode_pharmacy_addresses import normalize,split_address,match_registry

class PharmacyGeocodeTests(unittest.TestCase):
    def test_extract_real_addresses(self):
        self.assertEqual(("ηνωμενων πολιτειων","9","λαρνακα"),
            split_address("Λεωφ. Ηνωμένων Πολιτειών 9, Λάρνακα"))
        self.assertEqual(("πενταδακτυλου","57","αραδιππου"),
            split_address("Πενταδακτύλου 57, Αραδίππου"))
    def test_exact_address_and_municipality(self):
        rows=[dict(registration="758",address="Ηνωμένων Πολιτειών 9, Λάρνακα",
                   lat=34.9,lon=33.6)]
        pts=[dict(id="node/5",street="Ηνωμένων Πολιτειών",number="9",
             locality="Λάρνακα",lat=34.923,lon=33.635)]
        m,_=match_registry(rows,pts)
        self.assertEqual(m["758"]["osm_id"],"node/5")
    def test_reject_same_street_number_in_different_town(self):
        rows=[dict(registration="758",address="Ηνωμένων Πολιτειών 9, Λάρνακα",
                   lat=34.9,lon=33.6)]
        pts=[dict(id="node/5",street="Ηνωμένων Πολιτειών",number="9",
             locality="Πάφος",lat=34.923,lon=33.635)]
        self.assertEqual(match_registry(rows,pts)[0],{})
    def test_reject_multiple_candidate_entrances(self):
        rows=[dict(registration="758",address="Ηνωμένων Πολιτειών 9, Λάρνακα",
                   lat=34.9,lon=33.6)]
        pts=[dict(id="node/5",street="Ηνωμένων Πολιτειών",number="9",
             locality="Λάρνακα",lat=34.923,lon=33.635),
             dict(id="node/6",street="Ηνωμένων Πολιτειών",number="9",
             locality="Λάρνακα",lat=34.925,lon=33.635)]
        self.assertEqual(match_registry(rows,pts)[0],{})

if __name__=="__main__":unittest.main()
