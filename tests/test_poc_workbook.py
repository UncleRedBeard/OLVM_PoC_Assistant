"""Offline acceptance checks using synthetic data; no OLVM hosts are contacted."""

from dataclasses import asdict
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from poc_workbook import (  # noqa: E402
    LIMITATION, SAMPLE, Record, Workbook, architecture, assess_os_release,
    load_record, report_html, save_record,
)


class PrototypeTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="olvm-notebook-test-"))

    def record(self):
        return Record("standalone", "KVM host01", "synthetic", SAMPLE)

    def test_os_identity_cases(self):
        for raw, status in [
            ("", "No evidence"),
            ('ID=ol\nVERSION_ID="8.10"', "Baseline identity matches"),
            (SAMPLE, "Baseline identity matches"),
            ('ID=ubuntu\nVERSION_ID="24.04"', "Baseline mismatch"),
            ('ID=ol\nVERSION_ID="10"', "Baseline mismatch"),
            ('NAME="Oracle Linux"', "Malformed evidence"),
            ('ID=ol\nVERSION_ID="9', "Malformed evidence"),
            ('ID=ol\nID=ubuntu\nVERSION_ID=9', "Malformed evidence"),
            ('ID=$(touch /tmp/should-not-run)\nVERSION_ID=9', "Malformed evidence"),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(assess_os_release(raw)[0], status)
        self.assertIn(LIMITATION, assess_os_release(SAMPLE)[1])

    def test_identity_hash_suffixes_are_rejected(self):
        for raw in [
            'ID=ol#wrong\nVERSION_ID=9',
            'ID=ol\nVERSION_ID=9.4#wrong',
            'ID="ol"#wrong\nVERSION_ID=9',
            'ID=ol\nVERSION_ID="9.4"#wrong',
            'ID="ol#wrong"\nVERSION_ID=9',
            'ID=ol\nVERSION_ID="9.4#wrong"',
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(assess_os_release(raw)[0], "Malformed evidence")

    def test_full_comment_lines_remain_supported(self):
        raw = '# OS identity\nID=ol\n  # Version follows\nVERSION_ID="9.4"\n'
        self.assertEqual(assess_os_release(raw)[0], "Baseline identity matches")

    def test_each_input_change_invalidates_interpretation(self):
        for field, value in {"topology": "she", "target": "KVM host02", "origin": "administrator",
                             "evidence": "ID=ol\nVERSION_ID=8", "note": "Review again"}.items():
            with self.subTest(field=field):
                record = self.record()
                record.interpret()
                record.update(**{field: value})
                self.assertEqual(record.result()[0], "Not interpreted")

    def test_requires_selected_target(self):
        record = Record(evidence=SAMPLE)
        self.assertEqual(record.interpret()[0], "Choose a target")
        self.assertFalse(record.reviewed_at)

    def test_explicit_topology_and_correct_engine_placement(self):
        self.assertNotIn("<svg", architecture(""))
        self.assertIn("Dedicated Engine node", architecture("standalone"))
        self.assertIn("Engine VM (SHE)", architecture("she"))
        self.assertNotIn("Dedicated Engine node", architecture("she"))
        self.assertIn("Two physical KVM nodes", architecture("she"))

    def test_save_reopen_preserves_inputs_but_requires_reinterpretation(self):
        record = self.record()
        record.interpret()
        path = save_record(record, self.directory)
        restored = load_record(path)
        self.assertEqual(restored.evidence, SAMPLE)
        self.assertEqual(restored.origin, "synthetic")
        self.assertEqual(restored.target, "KVM host01")
        self.assertEqual(restored.result()[0], "Not interpreted")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertNotEqual(path, save_record(record, self.directory))

    def test_maximum_unicode_input_round_trips(self):
        record = self.record()
        record.evidence = "🧪" * 8192
        record.note = "é" * 1000
        self.assertEqual(load_record(save_record(record, self.directory)).evidence, record.evidence)

    def test_rejects_unrecognized_or_oversized_session(self):
        payload = {"schema": 1, "record": asdict(self.record())}
        bad = [[], {**payload, "schema": True}, {**payload, "schema": 2},
               {**payload, "record": {**payload["record"], "target": "Other host"}},
               {**payload, "record": {**payload["record"], "evidence": "x" * 8193}}]
        for index, content in enumerate(bad):
            path = self.directory / f"invalid-{index}.json"
            path.write_text(json.dumps(content))
            with self.subTest(index=index), self.assertRaises(ValueError):
                load_record(path)

    def test_html_escapes_supplied_content_and_keeps_provenance(self):
        record = self.record()
        record.note = '<script>alert("example")</script>'
        record.evidence += '\nEXTRA="<img src=x onerror=alert(1)>"'
        record.interpret()
        html = report_html(record)
        self.assertNotIn("<script>", html)
        self.assertNotIn("<img src=x", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("SYNTHETIC SAMPLE", html)
        self.assertIn("not deployment evidence", html)
        self.assertIn(LIMITATION, html)
        record.update(note="Changed")
        self.assertIn("Not interpreted", report_html(record))

    def test_widget_target_and_origin_changes_clear_evidence(self):
        book = Workbook(self.directory)
        self.assertNotIn("<svg", book.diagram.value)
        book.topology.value = "standalone"
        book.target.value = "KVM host01"
        book.sample.click()
        book.interpret_button.click()
        self.assertIn("Baseline identity matches", book.result.value)
        book.target.value = "KVM host02"
        self.assertEqual(book.evidence.value, "")
        self.assertIn("Not interpreted", book.result.value)
        book.sample.click()
        book.origin.value = "administrator"
        self.assertEqual(book.evidence.value, "")
        book.topology.value = "she"
        self.assertNotIn("Engine", [option[1] for option in book.target.options])
        self.assertEqual(book.target.value, "")

    def test_fresh_widget_reopens_saved_record_and_exports(self):
        original = Workbook(self.directory)
        original.topology.value = "she"
        original.target.value = "KVM host02"
        original.sample.click()
        original.interpret_button.click()
        original.save_button.click()
        fresh = Workbook(self.directory)
        fresh.files.value = original.files.value
        fresh.reload_button.click()
        self.assertEqual(fresh.topology.value, "she")
        self.assertEqual(fresh.target.value, "KVM host02")
        self.assertEqual(fresh.origin.value, "synthetic")
        self.assertEqual(fresh.evidence.value, SAMPLE)
        self.assertIn("Not interpreted", fresh.result.value)
        fresh.interpret_button.click()
        fresh.export_button.click()
        html = next(self.directory.glob("*.html")).read_text()
        self.assertIn("Baseline identity matches", html)
        self.assertIn("SYNTHETIC SAMPLE", html)


if __name__ == "__main__":
    unittest.main()
