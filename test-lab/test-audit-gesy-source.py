#!/usr/bin/env python3
"""Offline regression tests for the read-only HIO source audit."""
import importlib.util
import pathlib
import unittest

PATH = pathlib.Path(__file__).with_name("audit-gesy-source.py")
SPEC = importlib.util.spec_from_file_location("audit_gesy_source", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

class GesySourceAuditTest(unittest.TestCase):
    def test_discovers_official_inpatient_pdf_without_verifying_contracts(self):
        html = """<a href="/el-gr/announcementdef/ghs-contracted-inpatient-companies--v-12.6.24.pdf">
            Κατάλογος Νοσηλευτηρίων ΓεΣΥ
        </a>"""
        links = MODULE.discover("https://www.gesy.org.cy/el-gr/test", html)
        self.assertEqual(len(links), 1)
        self.assertTrue(links[0]["document_link"])
        self.assertEqual(links[0]["status"], "requires_source_and_effective_date_review")

    def test_rejects_non_official_and_credentialed_urls(self):
        self.assertFalse(MODULE.approved("https://example.com/hospitals.pdf"))
        self.assertFalse(MODULE.approved("https://user:pass@www.gesy.org.cy/file.pdf"))
        self.assertTrue(MODULE.approved(MODULE.OFFICIAL_DOCUMENTS[0]["url"]))

    def test_direct_document_is_never_contract_proof(self):
        document = MODULE.OFFICIAL_DOCUMENTS[0]
        self.assertIn("landing_page", document)
        self.assertIn("12.6.24", document["url"])

    def test_live_registry_checkpoint_is_identity_only(self):
        checkpoint = MODULE.LIVE_DIRECTORY_CHECKPOINT
        self.assertEqual(checkpoint["result_count"], 75)
        self.assertTrue(checkpoint["sample_only"])
        self.assertTrue(checkpoint["provider_identity_verified_in_live_registry"])
        self.assertFalse(checkpoint["coordinates_verified"])
        self.assertFalse(checkpoint["production_imported"])
        codes = [row["code"] for row in checkpoint["sampled_rows"]]
        self.assertEqual(len(codes), len(set(codes)))
        self.assertIn("C1050", codes)
        self.assertIn("C2225", codes)

if __name__ == "__main__":
    unittest.main()
