"""Local widget transaction and notebook integration checks."""

from pathlib import Path
from datetime import datetime, timezone
import tempfile
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))


class UITests(unittest.TestCase):
    def test_independent_drafts_and_failed_import_are_preserved(self):
        from live_migration_ui import LiveMigrationWorkbook

        with tempfile.TemporaryDirectory() as root:
            w = LiveMigrationWorkbook(Path(root), None)
            w.mark("issue")
            w.mark("plan")
            w.import_path.value = str(Path(root) / "missing.json")
            before = set(w.dirty)
            with self.assertRaises(ValueError):
                w.load_current()
            self.assertEqual(w.dirty, before)
            w.discard("issue")
            self.assertIn("plan", w.dirty)
            self.assertNotIn("issue", w.dirty)
            with self.assertRaises(ValueError):
                w.save_current()

    def test_sixth_tab_integrates_existing_five(self):
        from live_migration_ui import PoCWorkbook

        with tempfile.TemporaryDirectory() as root:
            w = PoCWorkbook(Path(root))
            self.assertEqual(len(w.tabs.children), 6)
            self.assertEqual(w.tabs.get_title(4), "Template and test VM")
            self.assertEqual(w.tabs.get_title(5), "Live migration")
            self.assertEqual(len(w.lm.stages.children), 6)

    def test_sample_controls_return_numbers_and_optional_latency(self):
        from live_migration_forms import MigrationForm
        from live_migration_catalog import SAMPLE
        from template_vm_ui import initial
        from template_vm_catalog import validate

        form = MigrationForm(SAMPLE, initial(SAMPLE), lambda: None)
        form.children["index"].control.value = 1
        form.children["scheduled_at"].control.value = "2026-11-21T12:00:00+00:00"
        form.children["observed_at"].optional.value = False
        form.children["observed_at"].inner.control.value = "2026-11-21T12:00:00+00:00"
        form.children["result"].control.value = "success"
        form.children["latency_ms"].optional.value = False
        form.children["latency_ms"].inner.control.value = 1.5
        validate(form.value(), SAMPLE)
        self.assertIs(type(form.value()["index"]), int)
        self.assertEqual(form.value()["latency_ms"], 1.5)

    def test_preview_does_not_leave_hidden_pending_flag(self):
        from unittest.mock import patch
        from live_migration_ui import LiveMigrationWorkbook
        from live_migration_practice import complete_practice

        now = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)
        session, at = complete_practice("standalone", now)
        with tempfile.TemporaryDirectory() as root:
            widget = LiveMigrationWorkbook(Path(root), None, clock=lambda: at)
            widget.install(session)
            widget.import_path.value = "synthetic-preview.json"
            preview = dict(label="Historical schema6", data=session.seed.to_dict())
            with patch("live_migration_ui.load_record", return_value=preview):
                widget.load_current()
            self.assertFalse(widget.dirty)
            self.assertFalse(widget.session.pending)
            self.assertIn("Historical record contents", widget.message.value)

    def test_import_earlier_record_rejects_lineage_attempt_reset(self):
        from unittest.mock import patch
        from live_migration_ui import LiveMigrationWorkbook
        from live_migration_practice import complete_practice
        from live_migration_records import from_dict

        now = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)
        session, at = complete_practice("standalone", now)
        data = session.to_dict()
        index = next(
            i
            for i, e in enumerate(data["live_migration"]["events"])
            if e["kind"] == "action" and e["payload"]["action"] == "migrate"
        )
        data["live_migration"]["events"] = data["live_migration"]["events"][:index]
        earlier = from_dict(data, at, "synthetic")
        with tempfile.TemporaryDirectory() as root:
            widget = LiveMigrationWorkbook(Path(root), None, clock=lambda: at)
            widget.install(session)
            old = widget.session.to_dict()
            widget.import_path.value = "earlier.json"
            with patch("live_migration_ui.load_record", return_value=earlier):
                with self.assertRaisesRegex(ValueError, "history"):
                    widget.load_current()
            self.assertEqual(widget.session.to_dict(), old)
            self.assertIn("import", widget.dirty)

    def test_unavailable_observation_can_supply_null_values(self):
        from live_migration_forms import MigrationForm
        from live_migration_catalog import VALUES
        from template_vm_catalog import nullable

        schema = nullable(VALUES["LM02"])
        form = MigrationForm(schema, None, lambda: None)
        self.assertIsNone(form.value())

    def test_repeated_practice_and_topology_switch_use_distinct_synthetic_vms(self):
        from live_migration_ui import LiveMigrationWorkbook

        now = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as root:
            widget = LiveMigrationWorkbook(Path(root), None, clock=lambda: now)
            ids = []
            for topology in ("standalone", "standalone", "she"):
                widget.practice(topology)
                ids.append(widget.session.seed.binding["vm_id"])
                self.assertTrue(widget.session.summary(now)["satisfied"])
                self.assertIn("Practice only", widget.session.summary(now)["state"])
            self.assertEqual(len(set(ids)), 3)
            self.assertEqual(len(widget.retained), 2)
