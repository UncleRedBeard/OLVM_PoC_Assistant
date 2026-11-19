"""Widget mutations must preserve drafts and block stale linked reviews."""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))


class UITests(unittest.TestCase):
    def test_integrated_tabs_and_practice(self):
        from deployment_ui import PoCWorkbook

        with tempfile.TemporaryDirectory() as folder:
            book = PoCWorkbook(folder)
            self.assertEqual(3, len(book.tabs.children))
            book.d.load_practice()
            self.assertIn("Practice only", book.d.status.value)
            self.assertFalse(book.d.session.summary()["verified"])

    def test_bad_import_preserves_record_and_drafts(self):
        from deployment_ui import PoCWorkbook

        with tempfile.TemporaryDirectory() as folder:
            book = PoCWorkbook(folder)
            book.d.load_practice()
            before = book.d.session.to_dict()
            book.d.choice_entries["engine_address"].control.value = "192.0.2.99"
            bad = Path(folder) / "bad.json"
            bad.write_text('{"schema":4}')
            book.d.path.value = str(bad)
            with self.assertRaises(ValueError):
                book.d.load_current()
            self.assertEqual(before, book.d.session.to_dict())
            self.assertEqual(
                "192.0.2.99", book.d.choice_entries["engine_address"].value()
            )

    def test_valid_import_preserves_linked_drafts(self):
        from unittest.mock import patch
        from deployment_ui import PoCWorkbook
        from copy import deepcopy

        with tempfile.TemporaryDirectory() as folder:
            book = PoCWorkbook(folder)
            book.d.load_practice()
            before = book.b.session.to_dict()
            book.b._dirty.add("profile")
            with patch(
                "deployment_ui.load_record", return_value=deepcopy(book.d.session)
            ):
                with self.assertRaises(ValueError):
                    book.d.load_current()
            self.assertEqual(before, book.b.session.to_dict())
            self.assertIn("profile", book.b._dirty)

    def test_evidence_selector_preserves_draft_binding(self):
        from deployment_ui import PoCWorkbook

        with tempfile.TemporaryDirectory() as folder:
            book = PoCWorkbook(folder)
            book.d.load_practice()
            book.d.evidence_entries["fqdn"].control.value = "edited.example.test"
            book.d.evidence_key.value = "E03|host02"
            self.assertEqual("E01|engine", book.d.evidence_key.value)
            self.assertTrue(book.d.evidence_key.disabled)
            self.assertEqual(
                "edited.example.test", book.d.evidence_entries["fqdn"].value()
            )

    def test_linked_draft_invalidates_immediately(self):
        from deployment_ui import PoCWorkbook

        with tempfile.TemporaryDirectory() as folder:
            book = PoCWorkbook(folder)
            book.d.load_practice()
            book.b._dirty.add("profile")
            book.d.sync_link()
            self.assertTrue(book.d.session.pending)
            self.assertIn("linked", book.d.status.value.lower())


if __name__ == "__main__":
    unittest.main()
