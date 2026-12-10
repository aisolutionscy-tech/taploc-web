#!/usr/bin/env python3
"""Ensure every independent region build is accepted by the real publisher."""
import re
import unittest
from pathlib import Path
from publish_pack import NAMES


ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"


class IndependentRegionManifestTests(unittest.TestCase):
    def test_all_independent_batch_countries_can_publish(self):
        names = sorted(set(WORKFLOWS.glob("publish-independent-batch*.yml")) |
                       set(WORKFLOWS.glob("publish-global-batch*.yml")))
        self.assertGreaterEqual(len(names), 4)
        for file in names:
            content = file.read_text(encoding="utf-8")
            match = re.search(r"^\s*region:\s*\[([^]]+)\]", content, re.M)
            self.assertIsNotNone(match, f"Missing region matrix in {file.name}")
            regions = [part.strip() for part in match.group(1).split(",")]
            with self.subTest(workflow=file.name):
                self.assertEqual(len(regions), len(set(regions)))
                self.assertTrue(all(region in NAMES for region in regions),
                                f"Unsupported countries: {set(regions) - NAMES.keys()}")

    def test_single_country_workflow_choices_are_supported(self):
        file = WORKFLOWS / "publish-independent-country.yml"
        content = file.read_text(encoding="utf-8")
        match = re.search(r"^\s*options:\s*\[([^]]+)\]", content, re.M)
        self.assertIsNotNone(match)
        self.assertTrue(all(region.strip() in NAMES for region in match.group(1).split(",")))


if __name__ == "__main__":
    unittest.main()
