import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location("civic", pathlib.Path(__file__).with_name("audit-civic-coordinates.py"))
civic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(civic)


class CivicCoordinateTests(unittest.TestCase):
    def test_exact_address_and_aliases(self):
        for street in ("Αικατερίνης Κορνάρο", "Aikaterinis Kornarou Street"):
            reasons = civic.candidate_reasons({"addr:street": street, "addr:housenumber": "8"}, 35.15601, 33.39254)
            self.assertEqual(reasons, ["exact_official_address:nicosia-service-aglantzia"])

    def test_no_fuzzy_address_or_wrong_region(self):
        for street, number in (("Aikaterinis Kornarou", "8A"), ("Aikaterinis Kornarou", "8-10"),
                               ("Kornarou", "8"), ("Aikaterinis Kornarou", "")):
            self.assertEqual(civic.candidate_reasons({"addr:street": street, "addr:housenumber": number}, 35.15601, 33.39254), [])
        self.assertEqual(civic.candidate_reasons({"addr:street": "Eptanisou", "addr:housenumber": "11"}, 34.68, 33.04), [])

    def test_same_street_wrong_postcode_and_private_house(self):
        # Actual false candidate found by the initial Cyprus extract audit:
        # Agiou Georgiou 20 in Strovolos, not the public office in Agios Dometios.
        base = {"addr:street": "Αγίου Γεωργίου", "addr:housenumber": "20"}
        self.assertEqual(civic.candidate_reasons({**base, "addr:postcode": "2058", "addr:city": "Στρόβολος",
                                                "building": "house"}, 35.1474511, 33.3401438), [])
        self.assertEqual(civic.candidate_reasons({**base, "addr:postcode": "2058"}, 35.1474511, 33.3401438), [])
        self.assertEqual(civic.candidate_reasons({**base, "building": "house", "addr:postcode": "2369"}, 35.17, 33.35), [])
        self.assertEqual(civic.candidate_reasons({**base, "office": "government", "addr:postcode": "2369"}, 35.17, 33.35),
                         ["exact_official_address:nicosia-service-agios-dometios"])
        self.assertEqual(civic.candidate_reasons({"addr:street": "Agiou Andreou", "addr:housenumber": "7",
                                                "addr:postcode": "1048"}, 35.17, 33.36),
                         ["exact_official_address:nicosia-service-nicosia"])

    def test_exclude_conflicting_geometry_or_category(self):
        for extra in ({"highway": "bus_stop"}, {"amenity": "parking"}, {"public_transport": "platform"}):
            self.assertEqual(civic.candidate_reasons({"addr:street": "Eptanisou", "addr:housenumber": "11", **extra}, 35.17, 33.36), [])
        self.assertEqual(civic.candidate_reasons({"amenity": "townhall"}, float("nan"), 33.36), [])

    def test_courts_and_named_municipal_offices_are_only_candidates(self):
        row = civic.make_candidate("node/1", {"amenity": "courthouse"}, 34.68, 33.04, "osm_node")
        self.assertTrue(row["review_required"])
        self.assertEqual(row["reasons"], ["courthouse"])
        self.assertEqual(civic.candidate_reasons({"office": "government", "name": "Δημοτικό γραφείο"}, 35.17, 33.36), ["named_civic_office"])
        self.assertEqual(civic.candidate_reasons({"name": "Nicosia"}, 35.17, 33.36), [])

    def test_evidence_bands_never_claim_coordinate_readiness(self):
        official = civic.make_candidate("node/1",
            {"addr:street": "Eptanisou", "addr:housenumber": "11", "name": "Office"},
            35.17, 33.36, "osm_node")
        self.assertEqual(official["evidence_band"], "official_address_match")
        self.assertFalse(official["coordinates_ready"])
        named = civic.make_candidate("node/2", {"amenity": "courthouse", "name": "District Court"},
                                     34.68, 33.04, "osm_node")
        self.assertEqual(named["evidence_band"], "named_osm_point")
        weak = civic.make_candidate("way/3", {"amenity": "courthouse", "building": "yes"},
                                    34.68, 33.04, "approximate_closed_way_vertex_mean")
        self.assertEqual(weak["evidence_band"], "low_evidence_candidate")
        self.assertTrue(all(row["review_required"] for row in (official, named, weak)))

    def test_closed_way_approximation_never_open_or_invalid(self):
        points = [(35.1, 33.3), (35.2, 33.3), (35.2, 33.4), (35.1, 33.3)]
        self.assertIsNone(civic.way_position(points, False))
        self.assertIsNone(civic.way_position(points[:-1], True))
        self.assertIsNone(civic.way_position([(35.1, 33.3)] * 4, True))
        self.assertIsNotNone(civic.way_position(points, True))
        row = civic.make_candidate("way/1", {"amenity": "townhall"}, *civic.way_position(points, True),
                                   "approximate_closed_way_vertex_mean")
        self.assertEqual(row["geometry"], "approximate_closed_way_vertex_mean")
        self.assertTrue(row["review_required"])


if __name__ == "__main__":
    unittest.main()
