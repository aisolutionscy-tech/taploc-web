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
