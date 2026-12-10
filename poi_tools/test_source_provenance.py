#!/usr/bin/env python3
"""Verify complete-extract provider provenance without network requests."""
import tempfile
import unittest
from pathlib import Path
from build_pack import source_for_pbf


class ProviderTests(unittest.TestCase):
    def test_explicit_bbbike_source(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "austria.osm.pbf"
            Path(str(p) + ".source").write_text("OpenStreetMap via BBBike\n")
            self.assertEqual(source_for_pbf(p), "OpenStreetMap via BBBike")

    def test_geofabrik_source_is_backward_compatible(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "austria.osm.pbf"
            self.assertEqual(source_for_pbf(p), "OpenStreetMap via Geofabrik")

    def test_rejects_unrecognized_source(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "austria.osm.pbf"
            Path(str(p) + ".source").write_text("untrusted")
            with self.assertRaisesRegex(ValueError, "Unrecognized"):
                source_for_pbf(p)


if __name__ == "__main__":
    unittest.main()
