"""Customer forms keep independent drafts and transactional record imports."""

from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
import tempfile
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
NOW = datetime(2026, 11, 20, 12, tzinfo=timezone.utc)


class UITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from template_vm_practice import complete_practice

        cls.fixture, cls.at = complete_practice("standalone", NOW)

    def ui(self):
        from template_vm_ui import TemplateVMWorkbook

        ui = TemplateVMWorkbook(
            Path(tempfile.gettempdir()), None, clock=lambda: self.at
        )
        ui.install(deepcopy(self.fixture))
        return ui

    def test_five_stages_and_blank_new_collection_time(self):
        ui = self.ui()
        self.assertEqual(len(ui.stages.children), 5)
        self.assertEqual(ui.observed_at.value, "")
        self.assertIn("Retained evidence", ui.history.value)
        self.assertIn("Practice only", ui.status.value)

    def test_action_layout_visibility_keeps_common_form_fields_visible(self):
        from template_vm_catalog import ACTIONS

        ui = self.ui()
        for action in ACTIONS:
            ui.action.value = action
            for control in (
                ui.path,
                ui.origin,
                ui.check,
                ui.observed_at,
                ui.reviewer,
                ui.method,
                ui.request,
                ui.issue_observed,
                ui.plan_form.children["vm_name"].control,
                ui.observation_form.children["observed_digest"].control,
                ui.event_forms["action"].children["details"].control,
            ):
                with self.subTest(action=action, field=control.description):
                    self.assertNotEqual(control.layout.display, "none")
                    self.assertEqual(control.layout.width, "98%")
            with self.subTest(action=action, field="Endpoint scope"):
                self.assertEqual(
                    ui.endpoint.layout.display,
                    "" if action == "guest-connectivity-probe" else "none",
                )
            with self.subTest(action=action, field="Existing template ID"):
                self.assertEqual(
                    ui.inspection_object.layout.display,
                    "" if action == "inspect-existing" else "none",
                )

    def test_action_layout_visibility_is_independent_between_workbooks(self):
        first = self.ui()
        first.action.value = "inspect-existing"
        self.assertEqual(first.inspection_object.layout.display, "")
        second = self.ui()
        self.assertEqual(first.inspection_object.layout.display, "")
        second.action.value = "guest-connectivity-probe"
        self.assertEqual(second.endpoint.layout.display, "")
        self.assertEqual(first.endpoint.layout.display, "none")
        first.action.value = "import-template"
        self.assertEqual(second.endpoint.layout.display, "")
        self.assertNotEqual(first.observed_at.layout.display, "none")
        self.assertNotEqual(second.observed_at.layout.display, "none")

    def test_successful_observation_does_not_erase_issue_draft(self):
        ui = self.ui()
        ui.issue_observed.value = "Retain this separate draft"
        ui.check.value = "TV01"
        ui.observed_at.value = self.at.isoformat()
        ui.reviewer.value = "Synthetic UI reviewer"
        ui.rationale.value = "Explicit synthetic recheck"
        ui.evidence.value = "Synthetic UI evidence"
        ui.submit_observation()
        self.assertEqual(ui.issue_observed.value, "Retain this separate draft")
        self.assertIn("issue", ui.dirty)
        self.assertNotIn("observation", ui.dirty)
        self.assertEqual(ui.observed_at.value, "")

    def test_check_switch_refuses_unsaved_observation(self):
        ui = self.ui()
        before = ui.check.value
        ui.observed_at.value = self.at.isoformat()
        ui.check.value = "TV08"
        self.assertEqual(ui.check.value, before)
        self.assertEqual(ui.observed_at.value, self.at.isoformat())

    def test_rejected_import_preserves_all_drafts_and_selection(self):
        ui = self.ui()
        ui.issue_observed.value = "pending"
        ui.observed_at.value = self.at.isoformat()
        old = ui.session.to_dict()
        selected = ui.check.value
        with tempfile.TemporaryDirectory() as root:
            path = Path(root).resolve() / "bad.json"
            path.write_text("{bad", encoding="utf-8")
            ui.path.value = str(path)
            with self.assertRaises(ValueError):
                ui.load_current()
        self.assertEqual(ui.session.to_dict(), old)
        self.assertEqual(ui.issue_observed.value, "pending")
        self.assertEqual(ui.observed_at.value, self.at.isoformat())
        self.assertEqual(ui.check.value, selected)

    def test_save_export_refuse_any_pending_group(self):
        ui = self.ui()
        ui.issue_observed.value = "pending"
        with self.assertRaises(ValueError):
            ui.save_current()
        with self.assertRaises(ValueError):
            ui.export_current()

    def test_empty_numeric_controls_produce_numbers(self):
        from template_vm_ui import TypedForm, initial
        from template_vm_catalog import PLAN, VALUES

        plan = TypedForm(PLAN, initial(PLAN), lambda: None)
        self.assertIs(type(plan.value()["sizing"]["vcpu"]), int)
        self.assertIs(type(plan.value()["guest"]["probe_bytes"]), int)
        self.assertIs(type(plan.value()["guest"]["mtu"]), int)
        io = TypedForm(VALUES["TV07"], initial(VALUES["TV07"]), lambda: None)
        self.assertIs(type(io.value()["byte_count"]), int)

    def test_action_switch_refreshes_clean_payload_and_preserves_dirty_payload(self):
        ui = self.ui()
        ui.action.value = "create-test-vm"
        self.assertEqual(ui.event_forms["action"].value()["action"], "create-test-vm")
        ui.event_forms["action"].children[
            "details"
        ].control.value = "Actual creation report draft"
        ui.action.value = "start-test-vm"
        self.assertEqual(ui.action.value, "create-test-vm")
        self.assertEqual(
            ui.event_forms["action"].value()["details"], "Actual creation report draft"
        )

    def test_discard_binding_removes_only_binding_draft(self):
        ui = self.ui()
        ui.event_kind.value = "bind"
        ui.event_forms["bind"].children[
            "reviewer"
        ].control.value = "Unsaved binding reviewer"
        ui.issue_observed.value = "Keep separate issue"
        ui.discard_group.value = "binding"
        ui.discard()
        self.assertNotIn("bind", ui.dirty)
        self.assertEqual(ui.event_forms["bind"].value()["reviewer"], "")
        self.assertEqual(ui.issue_observed.value, "Keep separate issue")
        self.assertIn("issue", ui.dirty)

    def test_discard_review_and_lifecycle_really_resets_controls(self):
        ui = self.ui()
        ui.request.value = "unsaved-request"
        ui.discard_group.value = "review"
        ui.discard()
        self.assertEqual(ui.request.value, "")
        ui.cycle_name.value = "unsaved cycle"
        ui.cycle_start.value = self.at.isoformat()
        ui.discard_group.value = "lifecycle"
        ui.discard()
        self.assertEqual(ui.cycle_name.value, "")
        self.assertEqual(ui.cycle_start.value, "")

    def test_observation_requires_explicit_attribution_and_evidence(self):
        ui = self.ui()
        ui.observed_at.value = self.at.isoformat()
        before = ui.session.to_dict()
        with self.assertRaises(ValueError):
            ui.submit_observation()
        self.assertEqual(ui.session.to_dict(), before)
        self.assertIn("observation", ui.dirty)

    def test_typed_method_and_review_attribution_controls_exist(self):
        ui = self.ui()
        self.assertTrue(hasattr(ui, "method"))
        self.assertTrue(hasattr(ui, "review_reviewer"))
        self.assertTrue(hasattr(ui, "review_rationale"))
        self.assertTrue(hasattr(ui, "cycle_reviewer"))
        self.assertTrue(hasattr(ui, "cycle_rationale"))
        self.assertTrue(hasattr(ui, "inspection_object"))

    def test_retained_tv02_capacity_is_not_replaced_with_zero(self):
        ui = self.ui()
        ui.check.value = "TV02"
        self.assertEqual(
            ui.observation_form.value()["capacity"],
            ui.session.current("TV02")["values"]["capacity"],
        )

    def test_plan_qualification_reference_is_an_editable_reference(self):
        from template_vm_ui import TypedForm
        from template_vm_catalog import PLAN

        plan = deepcopy(self.fixture.plan)
        plan["qualification_refs"] = [
            self.fixture.ref(self.fixture.current("TV02")["id"])
        ]
        form = TypedForm(PLAN, plan, lambda: None)
        self.assertEqual(form.value()["qualification_refs"], plan["qualification_refs"])

    def test_event_draft_survives_switch_to_another_event(self):
        ui = self.ui()
        ui.event_kind.value = "correction"
        ui.event_forms["correction"].children[
            "decision"
        ].control.value = "Keep correction"
        ui.event_kind.value = "resolve"
        ui.event_forms["resolve"].children[
            "rationale"
        ].control.value = "Keep resolution"
        ui.event_kind.value = "correction"
        self.assertEqual(
            ui.event_forms["correction"].value()["decision"], "Keep correction"
        )
        self.assertEqual(
            ui.event_forms["resolve"].value()["rationale"], "Keep resolution"
        )
        self.assertTrue({"correction", "resolve"} <= ui.dirty)

    def test_review_records_explicit_inspection_scope_and_reviewer(self):
        ui = self.ui()
        ui.action.value = "inspect-existing"
        ui.inspection_object.value = ui.session.binding["template_id"]
        ui.request.value = "synthetic-inspection-ui"
        ui.review_reviewer.value = "Synthetic named reviewer"
        ui.review_rationale.value = "Read-only inspection for exact existing template"
        ui.submit_review()
        receipt = next(reversed(ui.session.receipts.values()))
        self.assertEqual(
            receipt["scope"]["object_id"], ui.session.binding["template_id"]
        )
        self.assertEqual(receipt["reviewer"], "Synthetic named reviewer")
        self.assertEqual(
            ui.event_forms["action"].value()["receipt_ref"],
            ui.session.ref(receipt["id"]),
        )

    def test_cycle_records_explicit_attribution_and_preserves_issue(self):
        ui = self.ui()
        ui.issue_observed.value = "Keep issue across new cycle"
        ui.cycle_name.value = "Fresh UI cycle"
        ui.cycle_start.value = self.at.isoformat()
        ui.cycle_expiry.value = (self.at + timedelta(minutes=20)).isoformat()
        ui.cycle_reviewer.value = "Synthetic cycle reviewer"
        ui.cycle_rationale.value = "Revalidate current supplied state"
        ui.submit_cycle()
        self.assertEqual(ui.session.cycle["reviewer"], "Synthetic cycle reviewer")
        self.assertEqual(ui.issue_observed.value, "Keep issue across new cycle")
        self.assertEqual(ui.dirty, {"issue"})
        self.assertNotEqual(ui.session.result("TV01", now=self.at)[0], "PASS")

    def test_reopen_preserves_original_history_and_requires_fresh_cycle(self):
        from template_vm_records import save_record

        ui = self.ui()
        original = deepcopy(ui.session.to_dict()["template_vm"]["events"])
        with tempfile.TemporaryDirectory() as directory:
            path = save_record(ui.session, Path(directory).resolve(), self.at)
            ui.path.value = str(path)
            ui.load_current()
        self.assertEqual(ui.session.to_dict()["template_vm"]["events"][:-1], original)
        self.assertTrue(ui.session.needs_cycle)
        self.assertEqual(ui.observed_at.value, "")
        self.assertNotEqual(ui.session.result("TV01", now=self.at)[0], "PASS")

    def test_superseded_observation_remains_visible_in_original_history(self):
        ui = self.ui()
        original = deepcopy(ui.session.current("TV01"))
        ui.reviewer.value = "Synthetic new reviewer"
        ui.rationale.value = "Repeated current check"
        ui.evidence.value = "Synthetic recheck evidence"
        ui.observed_at.value = self.at.isoformat()
        ui.submit_observation()
        self.assertNotEqual(ui.session.current("TV01")["id"], original["id"])
        # Original fact has a dedicated retained observation entry, not only raw journal JSON.
        self.assertIn(
            original["id"] + " · collected " + original["observed_at"], ui.history.value
        )

    def test_empty_continuation_provides_both_host_capacity_fields(self):
        from template_vm_model import TemplateVMSession

        ui = self.ui()
        ui.install(TemplateVMSession.from_storage(ui.session.base, self.at))
        ui.check.value = "TV02"
        capacity = ui.observation_form.value()["capacity"]
        expected = set(ui.session.expected_context()["host_ids"])
        self.assertEqual(set(capacity["host_available_memory_bytes"]), expected)
        self.assertEqual(set(capacity["host_required_memory_bytes"]), expected)


if __name__ == "__main__":
    unittest.main()
