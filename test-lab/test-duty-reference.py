#!/usr/bin/env python3
import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location("duty_reference", pathlib.Path(__file__).with_name("audit-duty-reference.py"))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class DutyReferenceTests(unittest.TestCase):
    def compare(self, first, last, rows):
        return audit.compare(first, last, rows, "2026-12-15", {"nic": ["Άννα Γεωργίου"]})

    def test_expired_reference_is_not_a_match(self):
        report, code = self.compare("2026-12-16", "2027-01-15", [])
        self.assertEqual((report["status"], code), ("not_applicable_expired_reference", 0))
        self.assertNotIn("districts", report)

    def test_empty_pack_fails(self):
        self.assertEqual(self.compare(None, None, [])[1], 1)

    def test_future_reference_fails(self):
        self.assertEqual(self.compare("2026-12-13", "2026-12-14", [])[1], 1)

    def test_hole_inside_range_fails(self):
        self.assertEqual(self.compare("2026-12-14", "2026-12-16", [])[1], 1)

    def test_matching_name_order_and_accents(self):
        report, code = self.compare("2026-12-15", "2026-12-16", [("nic", "Γεωργιου Αννα", 35, 33)])
        self.assertEqual((report["status"], code), ("matched", 0))

    def test_mismatch_and_unexpected_district_fail(self):
        rows = [("nic", "Άλλο όνομα", 35, 33), ("lim", "Άννα Γεωργίου", 35, 33)]
        report, code = self.compare("2026-12-15", "2026-12-15", rows)
        self.assertEqual((report["status"], code), ("mismatch", 1))
        self.assertEqual(report["districts"]["lim"]["extra"], ["Άννα Γεωργίου"])

    def test_duplicate_rows_fail(self):
        rows = [("nic", "Άννα Γεωργίου", 35, 33)] * 2
        self.assertEqual(self.compare("2026-12-15", "2026-12-15", rows)[1], 1)


if __name__ == "__main__":
    unittest.main()
