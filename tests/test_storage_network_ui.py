"""Actual widget controls preserve unrecorded drafts on failed operations."""

from datetime import datetime, timezone
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))


class StorageNetworkUITests(unittest.TestCase):
    def test_wrapper_preserves_earlier_tabs_and_adds_storage(self):
        from storage_network_ui import PoCWorkbook

        with tempfile.TemporaryDirectory() as directory:
            w = PoCWorkbook(Path(directory))
            self.assertEqual(len(w.tabs.children), 4)
            self.assertEqual(w.tabs.get_title(3), "Storage and networks")
            self.assertIsNotNone(w.d)
            self.assertIsNotNone(w.sn)

    def test_failed_import_keeps_active_record_and_draft(self):
        from storage_network_ui import PoCWorkbook

        with tempfile.TemporaryDirectory() as directory:
            w = PoCWorkbook(Path(directory))
            panel = w.sn
            panel.load_practice()
            before = panel.session.to_dict()
            panel.reviewer.value = "Draft reviewer"
            bad = Path(directory) / "bad.json"
            bad.write_text('{"schema": 999}')
            panel.path.value = str(bad)
            with self.assertRaises(ValueError):
                panel.load_current()
            self.assertEqual(panel.session.to_dict(), before)
            self.assertEqual(panel.reviewer.value, "Draft reviewer")


if __name__ == "__main__":
    unittest.main()


class StorageNetworkDraftTests(unittest.TestCase):
    def panel(self, directory):
        from storage_network_ui import PoCWorkbook

        workbook = PoCWorkbook(Path(directory))
        workbook.sn.load_practice()
        return workbook.sn

    def button(self, widget, label):
        if getattr(widget, "description", None) == label and hasattr(widget, "click"):
            return widget
        for child in getattr(widget, "children", ()):
            found = self.button(child, label)
            if found:
                return found
        return None

    def test_saved_deployment_preview_is_consumed_and_reopen_clears_it(self):
        import json

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            p = self.panel(root)
            saved = root / "storage.json"
            saved.write_text(json.dumps(p.session.to_dict()))
            seed = root / "deployment.json"
            seed.write_text(json.dumps(p.session.base.to_dict()))
            for open_own in (False, True):
                p.path.value = str(seed)
                self.button(p.view, "Open / preview record").click()
                self.assertIsNotNone(p.historical, p.message.value)
                if open_own:
                    p.path.value = str(saved)
                    self.button(p.view, "Open / preview record").click()
                else:
                    self.button(p.view, "Continue historical deployment").click()
                active = p.session
                self.assertTrue(p.historical is None, p.message.value)
                self.button(p.view, "Continue historical deployment").click()
                self.assertIs(p.session, active)
            invalid = root / "invalid.json"
            invalid.write_text("{")
            original = seed.read_text()
            for changed_path in (True, False):
                seed.write_text(original)
                p.path.value = str(seed)
                self.button(p.view, "Open / preview record").click()
                if changed_path:
                    p.path.value = str(invalid)
                    self.button(p.view, "Continue historical deployment").click()
                    self.assertIs(p.session, active)
                else:
                    seed.write_text("{")
                self.button(p.view, "Open / preview record").click()
                self.button(p.view, "Continue historical deployment").click()
                self.assertIs(p.session, active)

    def test_review_capture_does_not_discard_unfinished_outcome(self):
        with tempfile.TemporaryDirectory() as directory:
            p = self.panel(directory)
            p.operator.value = "Unrecorded operator"
            p.details.value = "Unrecorded outcome details"
            p.review_name.value = "Reviewer"
            p.review_reason.value = "Qualification"
            before = p.session.to_dict()
            self.button(p.view, "Capture prerequisite review").click()
            self.assertEqual(p.session.to_dict(), before)
            self.assertEqual(p.operator.value, "Unrecorded operator")
            self.assertEqual(p.details.value, "Unrecorded outcome details")
            self.assertIn("unfinished", p.message.value)

    def test_receipt_displays_binding_times_and_changed_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            p = self.panel(directory)
            p.review_name.value = "Reviewer"
            p.review_reason.value = "Qualification"
            self.button(p.view, "Capture prerequisite review").click()
            self.assertTrue(p.receipt.value, p.message.value)
            for field in ("domain-create", "host01", "expiry", "revision", "origin"):
                self.assertIn(field, p.receipt_summary.value)
            self.assertFalse(p._dirty)
            p.host.value = "host02"
            self.assertIn("Selection differs", p.receipt_summary.value)

    def test_reconciled_root_identity_is_shown_for_explicit_adoption(self):
        from storage_network_model import StorageNetworkSession
        from storage_network_practice import practice_plan
        from deployment_practice import complete_practice
        from datetime import timedelta
        from readiness_model import utcnow

        with tempfile.TemporaryDirectory() as directory:
            p = self.panel(directory)
            d, at = complete_practice("standalone", utcnow() - timedelta(minutes=1))
            s = StorageNetworkSession.from_deployment(d, at)
            s.configure(practice_plan(d), "synthetic", at)
            choices = dict(d.choices, engine_id="new-engine")
            d.configure_choices(choices, "synthetic", at)
            s.reconcile(d, "synthetic", at)
            p.install(s)
            self.assertEqual(p.session.plan["engine_id"], "sample-engine")
            self.assertEqual(p.plan_template()["engine_id"], "new-engine")
            self.button(p.view, "Record qualified plan").click()
            self.assertEqual(p.session.plan["engine_id"], "new-engine", p.message.value)
            self.assertEqual(p.session.plans[1]["engine_id"], "sample-engine")


class StorageNetworkCorrectionUITests(unittest.TestCase):
    button = StorageNetworkDraftTests.button

    @classmethod
    def setUpClass(cls):
        from datetime import timedelta
        from readiness_model import utcnow
        from storage_network_practice import complete_storage_practice

        cls.fixture, cls.at = complete_storage_practice(
            "standalone", utcnow() - timedelta(minutes=2)
        )

    def panel(self, directory):
        from copy import deepcopy
        from storage_network_ui import PoCWorkbook

        panel = PoCWorkbook(Path(directory)).sn
        panel.install(deepcopy(self.fixture))
        return panel

    def html(self, widget):
        value = getattr(widget, "value", "")
        return (
            (value if isinstance(value, str) else "")
            + "\n"
            + "\n".join(self.html(c) for c in getattr(widget, "children", ()))
        )

    def test_issue_operations_preserve_each_other_drafts(self):
        import itertools

        operations = {
            "create": ("issue_expected", "Open bound issue"),
            "correct": ("correction_details", "Record correction attempt"),
            "resolve": ("resolution_rationale", "Resolve with fresh rechecks"),
        }
        for first, second in itertools.permutations(operations, 2):
            with self.subTest(
                first=first, second=second
            ), tempfile.TemporaryDirectory() as directory:
                p = self.panel(directory)
                a, b = operations[first][0], operations[second][0]
                getattr(p, a).value = "Unrecorded " + first
                getattr(p, b).value = "Unrecorded " + second
                before, dirty = p.session.to_dict(), set(p._dirty)
                self.button(p.view, operations[first][1]).click()
                self.assertEqual(p.session.to_dict(), before)
                self.assertEqual(getattr(p, a).value, "Unrecorded " + first)
                self.assertEqual(getattr(p, b).value, "Unrecorded " + second)
                self.assertEqual(p._dirty, dirty)
                self.assertIn("unfinished", p.message.value)

    def test_independent_issue_operations_can_complete(self):
        from readiness_model import utcnow
        from storage_network_practice import observe

        with tempfile.TemporaryDirectory() as directory:
            p = self.panel(directory)
            p.issue_keys.value = ("SN01",)
            for name, value in {
                "issue_expected": "Active domain",
                "issue_observed": "Review needed",
                "issue_impact": "Verify",
                "issue_owner": "SC",
            }.items():
                getattr(p, name).value = value
            self.button(p.view, "Open bound issue").click()
            self.assertEqual(len(p.session.issues), 1, p.message.value)
            iid = next(iter(p.session.issues))
            p.issue_id.value = iid
            p.correction_outcome.value = "completed"
            p.correction_details.value = "Inspected condition"
            self.button(p.view, "Record correction attempt").click()
            self.assertEqual(
                len(p.session.issues[iid]["corrections"]), 1, p.message.value
            )
            observe(p.session, "SN01", utcnow())
            p.install(p.session)
            p.resolution_issue_id.value = iid
            p.resolution_rationale.value = "Fresh recheck confirms condition"
            p.recheck_refs.value = p.session.observations["SN01"]["id"]
            self.button(p.view, "Resolve with fresh rechecks").click()
            self.assertEqual(
                len(p.session.issues[iid]["resolutions"]), 1, p.message.value
            )
            self.assertFalse(p._dirty)

    def test_retained_metadata_is_visible_and_separate_from_new_draft(self):
        from readiness_model import utcnow
        from storage_network_practice import observe

        with tempfile.TemporaryDirectory() as directory:
            p = self.panel(directory)
            old = dict(p.session.observations["SN01"])
            p.observed_at.value = utcnow().isoformat()
            p.reviewer.value = "UNSAVED <script>note</script>"
            rendered = self.html(p.view)
            for value in (
                old["id"],
                old["observed_at"],
                old["origin"],
                p.session.existing_attempts[0]["id"],
                "New observation / recheck",
                "Retained evidence",
            ):
                self.assertIn(value, rendered)
            before, dirty = p.session.to_dict(), set(p._dirty)
            p.refresh()
            self.assertEqual(p.session.to_dict(), before)
            self.assertEqual(p._dirty, dirty)
            self.assertEqual(p.reviewer.value, "UNSAVED <script>note</script>")
            p.discard()
            observe(p.session, "SN01", utcnow())
            p.session.reopen("synthetic", utcnow())
            p.install(p.session)
            rendered = self.html(p.view)
            self.assertIn(old["id"], rendered)
            self.assertIn(old["observed_at"], rendered)
            self.assertIn("Practice only", rendered)

    def test_retained_actual_outcomes_escape_values_and_wrap_long_references(self):
        from readiness_model import utcnow
        from storage_network_practice import effects

        with tempfile.TemporaryDirectory() as directory:
            p = self.panel(directory)
            at = utcnow()
            aid = p.session.record_action(
                "network-define",
                "host01",
                "",
                at.isoformat(),
                at.isoformat(),
                "failed",
                effects(at),
                "<script>operator</script>",
                "LONG" * 300,
                "synthetic",
                at,
            )
            p.install(p.session)
            rendered = self.html(p.view)
            self.assertIn(aid, rendered)
            self.assertIn("unqualified", rendered.lower())
            self.assertIn("&lt;script&gt;operator&lt;/script&gt;", rendered)
            self.assertNotIn("<script>operator</script>", rendered)
            self.assertIn("overflow-wrap:anywhere", rendered)
            self.assertIn("LONG" * 300, rendered)

    def test_rejected_order_and_owner_imports_preserve_session_and_drafts(self):
        import json

        with tempfile.TemporaryDirectory() as directory:
            p = self.panel(directory)
            p.reviewer.value = "Pending reviewer"
            before, dirty = p.session.to_dict(), set(p._dirty)
            for mutation in ("forward", "owner"):
                data = p.session.to_dict()
                if mutation == "owner":
                    data["base"]["record_id"] = data["base"]["preparation"]["record_id"]
                else:
                    events = data["storage_networking"]["events"]
                    row = next(
                        e
                        for e in events
                        if e["kind"] == "observe" and e["payload"]["key"] == "SN02"
                    )
                    ref = next(
                        e
                        for e in events
                        if e["id"] == row["payload"]["values"]["prepare_ref"]
                    )
                    events.remove(row)
                    events.insert(events.index(ref), row)
                    for n, e in enumerate(events, 1):
                        e["sequence"] = n
                path = Path(directory) / (mutation + ".json")
                path.write_text(json.dumps(data))
                p.path.value = str(path)
                with self.assertRaises(ValueError):
                    p.load_current()
                self.assertEqual(p.session.to_dict(), before)
                self.assertEqual(p.reviewer.value, "Pending reviewer")
                self.assertEqual(p._dirty, dirty)
