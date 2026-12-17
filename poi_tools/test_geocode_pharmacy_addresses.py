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

    def test_numeric_street_names_and_house_suffixes(self):
        for raw,expected in [
            ("25ης Μαρτίου 20Β, Έγκωμη",("25ησ μαρτιου","20b","εγκωμη")),
            ("1ης Απριλίου 184, Παραλίμνι",("1ησ απριλιου","184","παραλιμνι")),
            ("Λεωφ. 28ης Οκτωβρίου 353, Λεμεσός",("28ησ οκτωβριου","353","λεμεσοσ")),
            ("Κωνσταντινουπόλεως 76 Α, Στρόβολος",("κωνσταντινουπολεωσ","76a","στροβολοσ")),
            ("Λυκαβητού 9ΑΒ, Αρχάγγελος, Λακατάμεια",("λυκαβητου","9ab","λακαταμεια")),
            ("Αρχ. Μακαρίου ΙΙΙ, 7, Λακατάμεια",("αρχιεπισκοπου μακαριου iii","7","λακαταμεια")),
            ("Ύψωνας, Ηλία Καννάουρου 50, Ύψωνας",("ηλια κανναουρου","50","υψωνασ")),
            ("Λεωφόρος Νήσι 58, κατάστημα 4, Αγία Νάπα",("νησι","58","αγια ναπα")),
            ("Λεωφ. Αρχ. Μακαρίου Γ΄320Α, Πάνω Λακατάμεια",("αρχιεπισκοπου μακαριου iii","320a","πανω λακαταμεια")),
            ("Λεωφ. Μακαρίου Γ, αρ. 75, Λεμεσός",("μακαριου iii","75","λεμεσοσ")),
            ("Πλατεία Ηρώων αρ.6Β, Σωτήρα",("πλατεια ηρωων","6b","σωτηρα")),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(split_address(raw),expected)

    def test_reject_incomplete_or_compound_street_numbers(self):
        for raw in ("25ης Μαρτίου, Έγκωμη","Road 10-12, Λάρνακα",
                    "Road 10 / 12, Λάρνακα","Road 10, 12, Λάρνακα",
                    "Road 7, 9, Λάρνακα","Road, κατάστημα 4, Λάρνακα",
                    "Road 25ης, Λάρνακα","Road, 3, 5, Λάρνακα","Road & Other Road 3, Λάρνακα",
                    "Road Shop 3, Λάρνακα"):
            with self.subTest(raw=raw):
                self.assertIsNone(split_address(raw))

    def test_house_suffix_not_discarded(self):
        row=dict(registration="1",address="25ης Μαρτίου 20Β, Έγκωμη",lat=35.16,lon=33.32)
        p=dict(id="node/1",street="25ης Μαρτίου",number="20",locality="Έγκωμη",lat=35.161,lon=33.321)
        self.assertEqual(match_registry([row],[p])[0],{})
        p["number"]="20 B"
        self.assertIn("1",match_registry([row],[p])[0])

    def test_abbreviated_makarios_matches_full_ordinal(self):
        row=dict(registration="1",address="Αρχ. Μακαρίου ΙΙΙ, 7, Λακατάμεια",lat=35.12,lon=33.32)
        p=dict(id="node/1",street="Αρχιεπισκόπου Μακαρίου Γ΄",number="7",locality="Λακατάμεια",lat=35.121,lon=33.321)
        self.assertIn("1",match_registry([row],[p])[0])

    def test_no_locality_and_no_anchor_never_accepted(self):
        row=dict(registration="1",address="Road 9, Λάρνακα",lat=None,lon=None)
        p=dict(id="node/1",street="Road",number="9",locality="",lat=34.923,lon=33.634)
        matches,reasons=match_registry([row],[p])
        self.assertEqual(matches,{})
        self.assertEqual(reasons["no_locality_evidence"],1)
        p["locality"]="Λάρνακα"
        self.assertIn("1",match_registry([row],[p])[0])

    def test_missing_locality_needs_close_anchor(self):
        row=dict(registration="1",address="Road 9, Λάρνακα",lat=34.92,lon=33.63)
        p=dict(id="node/1",street="Road",number="9",locality="",lat=34.923,lon=33.634)
        self.assertIn("1",match_registry([row],[p])[0])
        p["lat"]=34.96
        self.assertEqual(match_registry([row],[p])[0],{})

    def test_explicit_locality_does_not_override_distant_anchor(self):
        row=dict(registration="1",address="Road 9, Λάρνακα",lat=34.92,lon=33.63)
        p=dict(id="node/1",street="Road",number="9",locality="Λάρνακα",lat=35.15,lon=33.634)
        self.assertEqual(match_registry([row],[p])[0],{})

    def test_invalid_position_is_never_matched(self):
        row=dict(registration="1",address="Road 9, Λάρνακα",lat=None,lon=None)
        p=dict(id="node/1",street="Road",number="9",locality="Λάρνακα",lat=34.923,lon=33.634)
        for coords in ((None,33.6),(float("nan"),33.6),(0,0),("34.923",33.634)):
            self.assertEqual(match_registry([row],[{**p,"lat":coords[0],"lon":coords[1]}])[0],{})

if __name__=="__main__":unittest.main()

