"""Exercise migration and maintenance JSON recovery through the notebook buttons."""

from copy import deepcopy
from datetime import datetime, timezone
from html import escape
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

from host_maintenance_practice import start_practice as maintenance_practice
from host_maintenance_ui import HostMaintenanceWorkbook
from live_migration_practice import start_practice as migration_practice
from live_migration_ui import LiveMigrationWorkbook


def click(workbook, label):
    controls = [workbook.view]
    while controls:
        control = controls.pop()
        if getattr(control, "description", None) == label:
            control.click()
            return
        controls.extend(getattr(control, "children", ()))
    raise AssertionError(f"Missing {label!r} button")


def issue_draft(workbook):
    issue = dict(
        subject_refs=[workbook.session.ref(workbook.session.owner)],
        blocking=False,
        summary="Synthetic issue for the save-limit rehearsal",
        evidence_refs=["Local practice observation"],
    )
    workbook.event_selector.value = "issue"
    schema = workbook.forms.pop("issue").schema
    workbook.group_form("issue", schema, issue)
    workbook.show_event()
    workbook.mark("issue")


class SaveRecoveryChecks:
    @classmethod
    def setUpClass(cls):
        cls.session, cls.at = cls.practice(
            "standalone", datetime(2026, 11, 22, 12, tzinfo=timezone.utc)
        )

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name).resolve() / "Practice & evidence"
        self.workbook = self.new_workbook()
        self.workbook.install(deepcopy(self.session))

    def new_workbook(self):
        return self.workbook_type(self.directory, None, clock=lambda: self.at)

    def save(self):
        click(self.workbook, "Save JSON")
        (saved,) = self.directory.glob("*.json")
        return saved

    def test_failed_save_identifies_last_good_json_and_fresh_workbook_recovers(self):
        saved = self.save()
        original = saved.read_bytes()
        # Calibrate a small real record to exercise the inclusive byte boundary.
        with patch(self.limit, len(original) - 1):
            click(self.workbook, "Save JSON")
        self.assertIn("Save JSON failed", self.workbook.message.value)
        self.assertIn("exceeds 4 MiB", self.workbook.message.value)
        self.assertIn(escape(str(saved)), self.workbook.message.value)
        self.assertEqual(list(self.directory.glob("*.json")), [saved])
        self.assertEqual(saved.read_bytes(), original)

        recovered = self.new_workbook()
        recovered.import_path.value = str(saved)
        click(recovered, "Open record")
        self.assertEqual(
            recovered.session.to_dict()[self.stage]["events"][:-1],
            self.session.to_dict()[self.stage]["events"],
        )
        issue_draft(recovered)
        click(recovered, "Record issue")
        self.assertEqual(
            next(reversed(recovered.session.events.values()))["kind"], "issue"
        )
        click(recovered, "Save JSON")
        self.assertEqual(len(list(self.directory.glob("*.json"))), 2)
        self.assertEqual(saved.read_bytes(), original)

    def test_record_rejection_preserves_draft_and_names_reopened_file(self):
        saved = self.save()
        original = saved.read_bytes()
        workbook = self.new_workbook()
        workbook.import_path.value = str(saved)
        click(workbook, "Open record")
        before = workbook.session.to_dict()
        issue_draft(workbook)
        attempted = workbook.forms["issue"].value()
        with patch(self.limit, len(original)):
            click(workbook, "Record issue")
        self.assertIn("Draft was not recorded", workbook.message.value)
        self.assertIn("exceeds 4 MiB", workbook.message.value)
        self.assertIn(escape(str(saved)), workbook.message.value)
        self.assertEqual(workbook.forms["issue"].value(), attempted)
        self.assertEqual(workbook.dirty, {"issue"})
        self.assertEqual(workbook.session.to_dict(), before)
        self.assertEqual(saved.read_bytes(), original)

    def test_preview_identifies_immutable_file_and_forbids_saving_other_session(self):
        saved = self.save()
        original = saved.read_bytes()
        self.workbook.import_path.value = str(saved)
        with patch(self.limit, len(original)):
            click(self.workbook, "Open record")
        self.assertIsNotNone(self.workbook.preview)
        self.assertIn("no room for reopen", self.workbook.message.value)
        self.assertIn(escape(str(saved)), self.workbook.message.value[:1000])
        click(self.workbook, "Save JSON")
        self.assertIn("read-only", self.workbook.message.value)
        self.assertEqual(list(self.directory.glob("*.json")), [saved])
        self.assertEqual(saved.read_bytes(), original)

    def test_new_session_never_suggests_previous_or_unopened_file(self):
        saved = self.save()
        self.workbook.install(deepcopy(self.session))
        invalid = self.directory / "unopened.json"
        self.workbook.import_path.value = str(invalid)
        click(self.workbook, "Open record")
        self.workbook.discard("import")
        with patch(self.limit, 1):
            click(self.workbook, "Save JSON")
        message = self.workbook.message.value
        self.assertIn("No JSON has been saved or reopened", message)
        self.assertNotIn(escape(str(saved)), message)
        self.assertNotIn(escape(str(invalid)), message)
        self.assertEqual(list(self.directory.glob("*.json")), [saved])

    def test_latest_successful_json_survives_export_and_failed_open(self):
        first = self.save()
        click(self.workbook, "Save JSON")
        (latest,) = set(self.directory.glob("*.json")) - {first}
        click(self.workbook, "Export HTML")
        (report,) = self.directory.glob("*.html")
        missing = self.directory / "never-opened.json"
        self.workbook.import_path.value = str(missing)
        click(self.workbook, "Open record")
        self.workbook.discard("import")
        with patch(self.limit, 1):
            click(self.workbook, "Save JSON")
        message = self.workbook.message.value
        self.assertIn(escape(str(latest)), message)
        for other in (first, report, missing):
            self.assertNotIn(escape(str(other)), message)
        self.assertEqual(set(self.directory.glob("*.json")), {first, latest})


class MaintenanceRecoveryTests(SaveRecoveryChecks, unittest.TestCase):
    practice = staticmethod(maintenance_practice)
    workbook_type = HostMaintenanceWorkbook
    stage = "host_maintenance"
    limit = "host_maintenance_records.MAX_BYTES"


class MigrationRecoveryTests(SaveRecoveryChecks, unittest.TestCase):
    practice = staticmethod(migration_practice)
    workbook_type = LiveMigrationWorkbook
    stage = "live_migration"
    limit = "live_migration_records.MAX_BYTES"
