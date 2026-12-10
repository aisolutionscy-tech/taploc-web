#!/usr/bin/env python3
"""Reject stale, incomplete and inconsistent public country catalogs."""
import unittest
from verify_public_packs import require_matching_catalog


def catalog(*records):
    return {"schema_version": 1, "countries": [
        {"id": region, "places": count, "sha256": sha,
         "compressed_bytes": 100}
        for region, count, sha in records
    ]}


class PublicSyncTests(unittest.TestCase):
    def test_published_catalog_matches_all_countries(self):
        full = catalog(("cyprus", 13945, "abc"), ("greece", 60670, "def"))
        require_matching_catalog(full, full)

    def test_missing_new_country_is_failure(self):
        main = catalog(("cyprus", 13945, "abc"), ("greece", 60670, "def"))
        live = catalog(("cyprus", 13945, "abc"))
        with self.assertRaisesRegex(ValueError, "missing.*greece"):
            require_matching_catalog(main, live)

    def test_outdated_pack_checksum_is_failure(self):
        main = catalog(("cyprus", 13945, "abc"))
        live = catalog(("cyprus", 13945, "old"))
        with self.assertRaisesRegex(ValueError, "sha256 differs"):
            require_matching_catalog(main, live)

    def test_wrong_place_count_is_failure(self):
        main = catalog(("cyprus", 13945, "abc"))
        live = catalog(("cyprus", 100, "abc"))
        with self.assertRaisesRegex(ValueError, "places differs"):
            require_matching_catalog(main, live)


if __name__ == "__main__":
    unittest.main()
