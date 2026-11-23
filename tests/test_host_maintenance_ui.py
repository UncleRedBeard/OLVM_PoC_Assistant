"""Typed maintenance inputs and independent workbook transactions."""

from copy import deepcopy
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))


class FormTests(unittest.TestCase):
    def test_qualification_control_uses_catalogue_or_typed_reference(self):
        from host_maintenance_forms import MaintenanceForm
        from host_maintenance_catalog import qualification_ref

        form = MaintenanceForm(qualification_ref, "S55", lambda: None)
        self.assertEqual(form.value(), "S55")
        form.qualification_kind.value = "Earlier evidence"
        form.qualification_ref.children["owner"].control.value = "synthetic-owner"
        form.qualification_ref.children["id"].control.value = "synthetic-observation"
        self.assertEqual(
            form.value(), {"owner": "synthetic-owner", "id": "synthetic-observation"}
        )

    def test_inventory_custom_validator_keeps_nested_typed_controls(self):
        from host_maintenance_forms import MaintenanceForm, form_initial
        from host_maintenance_catalog import VALUES

        schema = VALUES["HM02"]
        form = MaintenanceForm(schema, form_initial(schema), lambda: None)
        hosts = form.children["hosts"]
        self.assertEqual(len(hosts.items), 2)
        hosts.items[0].children["host_id"].control.value = "synthetic-host01"
        self.assertEqual(form.value()["hosts"][0]["host_id"], "synthetic-host01")
        self.assertIn("complete", form.children)

    def test_horizon_and_generation_are_integers(self):
        from host_maintenance_forms import MaintenanceForm
        from template_vm_catalog import text

        schema = {"status_horizon_ms": text, "generation": text}
        form = MaintenanceForm(
            schema, {"status_horizon_ms": "", "generation": ""}, lambda: None
        )
        form.children["status_horizon_ms"].control.value = 60000
        form.children["generation"].control.value = 2
        self.assertEqual(form.value(), {"status_horizon_ms": 60000, "generation": 2})
        self.assertIs(type(form.value()["generation"]), int)

    def test_optional_sample_latency_and_reference_stay_typed(self):
        from host_maintenance_forms import MaintenanceForm
        from live_migration_catalog import SAMPLE
        from template_vm_ui import initial
        from template_vm_catalog import validate

        form = MaintenanceForm(SAMPLE, initial(SAMPLE), lambda: None)
        form.children["index"].control.value = 1
        form.children["scheduled_at"].control.value = "2026-11-22T12:00:00+00:00"
        form.children["observed_at"].optional.value = False
        form.children["observed_at"].inner.control.value = "2026-11-22T12:00:00+00:00"
        form.children["result"].control.value = "success"
        form.children["latency_ms"].optional.value = False
        form.children["latency_ms"].inner.control.value = 1.5
        validate(form.value(), SAMPLE)


class UITests(unittest.TestCase):
    def test_malformed_import_is_transactional_without_other_drafts(self):
        from host_maintenance_ui import HostMaintenanceWorkbook

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "malformed.json"
            path.write_text('{"schema":8,"schema":8}', encoding="utf-8")
            workbook = HostMaintenanceWorkbook(Path(directory).resolve(), None)
            workbook.import_path.value = str(path)
            with self.assertRaises(ValueError):
                workbook.load_current()
            self.assertIsNone(workbook.session)
            self.assertIsNone(workbook.preview)
            self.assertEqual(workbook.import_path.value, str(path))
            self.assertEqual(workbook.dirty, {"import"})

    def test_seventh_tab_keeps_live_migration(self):
        from host_maintenance_ui import build_notebook

        with tempfile.TemporaryDirectory() as directory:
            workbook = build_notebook(Path(directory).resolve())
            self.assertEqual(len(workbook.tabs.children), 7)
            self.assertEqual(workbook.tabs.get_title(5), "Live migration")
            self.assertEqual(workbook.tabs.get_title(6), "Host maintenance")
            self.assertIs(workbook.hm.lm, workbook.lm)
            self.assertEqual(len(workbook.hm.stages.children), 6)

    def test_startup_save_has_useful_guidance(self):
        from host_maintenance_ui import HostMaintenanceWorkbook

        with tempfile.TemporaryDirectory() as directory:
            workbook = HostMaintenanceWorkbook(Path(directory).resolve(), None)
            for callback in (workbook.save_current, workbook.export_current):
                with self.assertRaisesRegex(ValueError, "Continue.*practice"):
                    callback()

    def test_each_draft_is_independent_and_failed_import_preserves_it(self):
        from host_maintenance_ui import HostMaintenanceWorkbook

        with tempfile.TemporaryDirectory() as directory:
            workbook = HostMaintenanceWorkbook(Path(directory).resolve(), None)
            groups = (
                "plan",
                "cycle",
                "observe/HM02",
                "review",
                "action",
                "action-progress",
                "monitor-status",
                "evacuation-report",
                "issue",
                "correction",
                "resolve",
            )
            for group in groups:
                workbook.mark(group)
            workbook.import_path.value = str(Path(directory).resolve() / "missing.json")
            before = set(workbook.dirty)
            with self.assertRaises((ValueError, OSError)):
                workbook.load_current()
            self.assertEqual(workbook.dirty, before)
            workbook.discard("issue")
            self.assertEqual(workbook.dirty, before - {"issue"})
            workbook.discard("observe/HM02")
            self.assertIn("import", workbook.dirty)
            self.assertIn("action", workbook.dirty)


class ActiveUITests(unittest.TestCase):
    topology = "standalone"

    @classmethod
    def setUpClass(cls):
        from host_maintenance_practice import start_practice

        cls.baseline, cls.at = start_practice(
            cls.topology, datetime(2026, 11, 22, 12, tzinfo=timezone.utc)
        )

    def test_pristine_defaults_refresh_and_dirty_drafts_survive_state_changes(self):
        from host_maintenance_ui import HostMaintenanceWorkbook
        from host_maintenance_forms import MaintenanceForm
        from host_maintenance_catalog import PAYLOADS
        from host_maintenance_model import HostMaintenanceSession
        from host_maintenance_practice import practice_plan

        with tempfile.TemporaryDirectory() as directory:
            clock = {"at": self.at}
            workbook = HostMaintenanceWorkbook(
                Path(directory).resolve(), None, clock=lambda: clock["at"]
            )
            workbook.install(
                HostMaintenanceSession.from_migration(self.baseline.seed, self.at)
            )
            workbook.selector.value = "HM02"
            draft = workbook.forms["observe/HM02"]
            draft.children["rationale"].control.value = (
                "Keep this independently edited inventory"
            )
            workbook.import_path.value = "preserved-import.json"
            workbook.selector.value = "HM01"
            old_cycle_form = workbook.forms["cycle"]
            workbook.forms["plan"] = MaintenanceForm(
                PAYLOADS["plan"],
                practice_plan(workbook.session),
                lambda: workbook.mark("plan"),
            )
            workbook.mark("plan")
            workbook.submit("plan")
            self.assertIsNot(workbook.forms["cycle"], old_cycle_form)
            self.assertEqual(
                workbook.forms["cycle"].value()["plan_ref"], workbook.session.plan_ref
            )

            for seconds in (0, 1):
                clock["at"] = self.at + timedelta(seconds=seconds)
                cycle = workbook.forms["cycle"]
                cycle.children["started_at"].control.value = clock["at"].isoformat()
                cycle.children["expires_at"].control.value = (
                    self.at + timedelta(minutes=3)
                ).isoformat()
                old_observation = workbook.forms["observe/HM01"]
                workbook.submit("cycle")
                self.assertIsNot(workbook.forms["observe/HM01"], old_observation)
                self.assertEqual(
                    workbook.forms["observe/HM01"].value()["cycle_ref"],
                    workbook.session.cycle_ref,
                )
                self.assertIs(workbook.forms["observe/HM02"], draft)
                self.assertEqual(workbook.import_path.value, "preserved-import.json")
                self.assertEqual(workbook.dirty, {"observe/HM02", "import"})

            # A new accepted actual action invalidates the current generation.
            # Record the unreviewed attempt honestly rather than inventing a pass.
            from host_maintenance_practice import observe

            candidate = deepcopy(workbook.session)
            candidate.pending = False
            observe(candidate, "HM01", clock["at"])
            observe(candidate, "HM02", clock["at"])
            workbook.session = candidate
            scope = candidate.scope_for("enter")
            payload = dict(
                action="enter",
                receipt_ref=None,
                scope=scope,
                request_id="synthetic-unreviewed-entry",
                started_at=clock["at"].isoformat(),
                ended_at=None,
                outcome="unknown",
                returned=dict(
                    native_operation_id=None,
                    host_id=scope["selected_host_id"],
                    vm_id=None,
                    boot_id=None,
                    terminal_state=None,
                ),
                effects=[],
                details="Synthetic actual unreviewed attempt",
                evidence_refs=["Synthetic supplied action"],
            )
            workbook.forms["action"] = MaintenanceForm(
                PAYLOADS["action"], payload, lambda: workbook.mark("action")
            )
            workbook.mark("action")
            workbook.submit("action")
            self.assertGreater(workbook.session.generation, 0)
            self.assertEqual(
                workbook.forms["cycle"].value()["generation"],
                workbook.session.generation,
            )
            self.assertIs(workbook.forms["observe/HM02"], draft)
            self.assertEqual(workbook.dirty, {"observe/HM02", "import"})

    def test_current_topology_renderer_and_guidance_are_visible(self):
        from host_maintenance_ui import HostMaintenanceWorkbook
        from poc_workbook import architecture

        with tempfile.TemporaryDirectory() as directory:
            workbook = HostMaintenanceWorkbook(
                Path(directory).resolve(), None, clock=lambda: self.at
            )
            workbook.install(deepcopy(self.baseline))
            self.assertIn(architecture(self.topology), workbook.diagram.value)
            self.assertIn(workbook.diagram, workbook.view.children)
            header = workbook.view.children[0].value
            self.assertIn("../docs/NATIVE_HOST_MAINTENANCE.md", header)
            self.assertIn("../docs/HOST_MAINTENANCE_WORKFLOW_DESIGN.md", header)

    def test_navigation_and_one_submission_preserve_other_drafts(self):
        from host_maintenance_ui import HostMaintenanceWorkbook
        from host_maintenance_forms import MaintenanceForm
        from host_maintenance_catalog import PAYLOADS

        with tempfile.TemporaryDirectory() as directory:
            workbook = HostMaintenanceWorkbook(
                Path(directory).resolve(), None, clock=lambda: self.at
            )
            workbook.install(deepcopy(self.baseline))
            workbook.selector.value = "HM02"
            inventory_form = workbook.forms["observe/HM02"]
            inventory_form.children["rationale"].control.value = (
                "Unsubmitted inventory draft"
            )
            payload = dict(
                subject_refs=[workbook.session.ref(workbook.session.owner)],
                blocking=False,
                summary="<script>Retain the observation</script>",
                evidence_refs=["Synthetic issue"],
            )
            workbook.forms["issue"] = MaintenanceForm(
                PAYLOADS["issue"], payload, lambda: workbook.mark("issue")
            )
            workbook.mark("issue")
            workbook.import_path.value = "pending-import.json"
            workbook.event_selector.value = "monitor-status"
            workbook.selector.value = "HM03"
            workbook.stages.selected_index = 5
            self.assertIs(workbook.forms["observe/HM02"], inventory_form)
            before = len(workbook.session.events)
            workbook.submit("issue")
            self.assertEqual(len(workbook.session.events), before + 1)
            self.assertEqual(workbook.dirty, {"observe/HM02", "import"})
            self.assertTrue(workbook.session.pending)
            self.assertIn("&lt;script&gt;", workbook.history.value)
            self.assertNotIn("<script>", workbook.history.value)
            workbook.discard("observe/HM02")
            self.assertEqual(workbook.dirty, {"import"})

    def test_rejected_submission_preserves_record_and_draft(self):
        from host_maintenance_ui import HostMaintenanceWorkbook

        with tempfile.TemporaryDirectory() as directory:
            workbook = HostMaintenanceWorkbook(
                Path(directory).resolve(), None, clock=lambda: self.at
            )
            workbook.install(deepcopy(self.baseline))
            workbook.event_selector.value = "issue"
            workbook.forms["issue"].children[
                "summary"
            ].control.value = "Draft lacks subject evidence"
            before = workbook.session.to_dict()
            form = workbook.forms["issue"]
            with self.assertRaises(ValueError):
                workbook.submit("issue")
            self.assertEqual(workbook.session.to_dict(), before)
            self.assertIs(workbook.forms["issue"], form)
            self.assertEqual(workbook.dirty, {"issue"})

    def test_schema7_preview_and_explicit_continuation_create_empty8(self):
        from host_maintenance_ui import HostMaintenanceWorkbook

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "migration.json"
            path.write_text(json.dumps(self.baseline.seed.to_dict()), encoding="utf-8")
            workbook = HostMaintenanceWorkbook(
                Path(directory).resolve(), None, clock=lambda: self.at
            )
            workbook.import_path.value = str(path)
            workbook.load_current()
            self.assertIsNone(workbook.session)
            self.assertEqual(workbook.preview["data"]["schema"], 7)
            self.assertFalse(workbook.dirty)
            workbook.continue_history()
            self.assertEqual(workbook.session.to_dict()["schema"], 8)
            self.assertEqual(workbook.session.events, {})
            self.assertIsNone(workbook.session.plan)


class SHEActiveUITests(ActiveUITests):
    topology = "she"


if __name__ == "__main__":
    unittest.main()
