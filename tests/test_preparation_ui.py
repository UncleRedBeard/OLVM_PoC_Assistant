"""Exercise widget transactions with actual models, without claiming native QA."""

import copy
from datetime import timedelta
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from preparation_ui import PoCWorkbook
from preparation_model import synthetic_preparation
from preparation_records import save_record
from readiness_model import utcnow


class WidgetTests(unittest.TestCase):
    def make(self, tmp, topology="standalone"):
        ui = PoCWorkbook(Path(tmp)).b
        ui.topology.value = topology
        ui.load_sample()
        return ui

    def test_draft_blocks_navigation_import_save_export_and_discard_stays_stale(self):
        with tempfile.TemporaryDirectory(
            dir=str(Path(tempfile.gettempdir()).resolve())
        ) as tmp:
            ui = self.make(tmp)
            original = ui.session
            current = ui.check.value
            ui.entries["running_kernel"].control.value = "changed kernel"
            ui.check.value = next(k for k in ui.session.required() if k != current)
            self.assertEqual(current, ui.check.value)
            self.assertEqual("changed kernel", ui.entries["running_kernel"].value())
            for action in (ui.save_current, ui.export_current, ui.load_current):
                with self.assertRaises(ValueError):
                    action()
            self.assertIs(original, ui.session)
            ui.discard_edits()
            self.assertFalse(ui.session.summary()["ready"])

    def test_bad_import_preserves_object_and_good_import_stales_it(self):
        with tempfile.TemporaryDirectory(
            dir=str(Path(tempfile.gettempdir()).resolve())
        ) as tmp:
            ui = self.make(tmp)
            original = ui.session
            path = Path(tmp) / "bad.json"
            path.write_text('{"schema":3,"schema":3}')
            ui.path.value = str(path)
            with self.assertRaises(ValueError):
                ui.load_current()
            self.assertIs(original, ui.session)
            path = save_record(ui.session, Path(tmp))
            ui.path.value = str(path)
            ui.load_current()
            self.assertIsNot(original, ui.session)
            self.assertFalse(ui.session.summary()["ready"])
            self.assertEqual(original.observations, ui.session.observations)

    def test_action_controls_do_not_execute_and_unlock_only_observed_next_stage(self):
        with tempfile.TemporaryDirectory(
            dir=str(Path(tempfile.gettempdir()).resolve())
        ) as tmp:
            ui = self.make(tmp)
            self.assertEqual(1, len(ui.stage.options))
            now = utcnow().isoformat()
            for key, value in {
                "start": now,
                "end": now,
                "identity": "Synthetic engine",
                "details": "Synthetic observed setup success",
            }.items():
                ui.action_fields[key].control.value = value
            ui.action_origin.value = "synthetic"
            ui.record_action()
            self.assertEqual(1, len(ui.session.actions))
            choices = [choice for label, choice in ui.stage.options]
            self.assertIn(("host-enroll", "host01", ""), choices)
            self.assertNotIn(("storage-attach", "host01", "vm-data"), choices)

    def test_labeled_structured_rows_and_profile_mismatch(self):
        with tempfile.TemporaryDirectory(
            dir=str(Path(tempfile.gettempdir()).resolve())
        ) as tmp:
            ui = self.make(tmp, "she")
            self.assertEqual("packages", ui.entries["packages"].field.kind)
            ui.profile_entries["kernel"].control.value = "different kernel"
            ui.record_profile()
            self.assertFalse(ui.session.summary()["ready"])

    def test_historical_preview_requires_explicit_empty_draft(self):
        import json

        with tempfile.TemporaryDirectory(
            dir=str(Path(tempfile.gettempdir()).resolve())
        ) as tmp:
            ui = PoCWorkbook(Path(tmp)).b
            data = synthetic_preparation("standalone").baseline["record"]
            path = Path(tmp) / "old.json"
            path.write_text(json.dumps(data))
            ui.path.value = str(path)
            ui.load_current()
            self.assertIsNone(ui.session)
            ui.migrate_history()
            self.assertEqual({}, ui.session.observations)
            self.assertEqual("", ui.session.baseline["accepted_at"])
            self.assertFalse(ui.session.summary()["ready"])


if __name__ == "__main__":
    unittest.main()


class LinkedATests(unittest.TestCase):
    def test_a_fqdn_and_evidence_edits_invalidate_linked_b(self):
        from preparation_model import restore_a

        with tempfile.TemporaryDirectory(
            dir=str(Path(tempfile.gettempdir()).resolve())
        ) as tmp:
            parent = PoCWorkbook(Path(tmp))
            ui = parent.b
            synthetic = synthetic_preparation("standalone")
            parent.a.session = restore_a(synthetic._data["current_a"])
            parent.a._load_plan_controls()
            ui.create_from_a()
            ui.session = synthetic
            parent.a.node_fields["engine"]["fqdn"].value = "changed.example.test"
            ui.refresh_review()
            self.assertTrue(ui.session.pending)
            self.assertFalse(ui.session.summary()["ready"])
            for callback in (ui.save_current, ui.export_current, ui.record_action):
                with self.assertRaises(ValueError):
                    callback()
            parent.a._dirty = False
            parent.a._drafts["some-check"] = {"value": "changed evidence"}
            ui.refresh_review()
            self.assertFalse(ui.session.summary()["ready"])


class CollectionTimeTests(unittest.TestCase):
    def test_entering_just_collected_evidence_does_not_invent_later_physical_change(
        self,
    ):
        with tempfile.TemporaryDirectory(
            dir=str(Path(tempfile.gettempdir()).resolve())
        ) as tmp:
            ui = PoCWorkbook(Path(tmp)).b
            ui.topology.value = "standalone"
            ui.load_sample()
            observed = utcnow().isoformat()
            ui.entries["running_kernel"].control.value = "wrong-running-kernel"
            ui.metadata["observed_at"].control.value = observed
            ui.record_check()
            self.assertEqual("FAIL", ui.session.result(ui.check.value)[0])
            self.assertFalse(ui.session.summary()["ready"])


class ReceiptPickerTests(unittest.TestCase):
    def test_original_receipt_selection_preserves_times_without_inventing_review(self):
        from preparation_model import fill_synthetic_stage

        with tempfile.TemporaryDirectory(
            dir=str(Path(tempfile.gettempdir()).resolve())
        ) as tmp:
            ui = PoCWorkbook(Path(tmp)).b
            ui.topology.value = "she"
            ui.load_sample()
            s = ui.session
            now = utcnow()
            s.record_action(
                "completed",
                now.isoformat(),
                now.isoformat(),
                "Synthetic Engine",
                "Synthetic deployment",
                "synthetic",
                now,
            )
            s.select_stage("storage-attach", "host01", "vm-data")
            ui.render()
            ui.check.value = next(k for k in s.required() if "|P03|" in k)
            original = next(o for o in s.observations.values() if "|P03|" in o["key"])
            ui.entries["receipt_id"].control.value = original["id"]
            self.assertEqual(
                original["values"]["run_end"], ui.entries["run_end"].value()
            )
            self.assertEqual(
                original["values"]["findings"], ui.entries["findings"].value()
            )
            self.assertEqual("", ui.metadata["reviewer"].value())
            self.assertEqual("", ui.metadata["observed_at"].value())
            self.assertTrue(ui.session.pending)
