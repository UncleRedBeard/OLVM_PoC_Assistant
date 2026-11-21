"""Schema6 constructor and strict reader contracts."""

from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
NOW = datetime(2026, 11, 20, 12, tzinfo=timezone.utc)


class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from storage_network_practice import complete_storage_practice

        cls.storage, cls.at = complete_storage_practice("standalone", NOW)

    def session(self):
        from template_vm_model import TemplateVMSession

        return TemplateVMSession.from_storage(self.storage, self.at)

    def test_empty_continuation_preserves_seed_and_roundtrips(self):
        from template_vm_records import validate_payload

        s = self.session()
        self.assertEqual(s.to_dict()["base"], self.storage.to_dict())
        self.assertEqual(s.to_dict()["template_vm"]["events"], [])
        self.assertEqual(validate_payload(s.to_dict(), self.at).to_dict(), s.to_dict())
        self.assertFalse(s.summary(self.at)["satisfied"])
        self.assertIn("Practice only", s.summary(self.at)["provenance"])

    def test_empty_future_creation_and_wrong_revision_reject(self):
        from template_vm_records import validate_payload

        for key in ("created_at", "schema", "ruleset"):
            data = self.session().to_dict()
            if key == "created_at":
                data[key] = (self.at + timedelta(seconds=1)).isoformat()
            elif key == "schema":
                data[key] = True
            else:
                data["template_vm"][key] = "future"
            with self.assertRaises(ValueError):
                validate_payload(data, self.at)

    def test_outer_owner_cannot_alias_any_embedded_owner(self):
        from template_vm_records import validate_payload

        data = self.session().to_dict()
        data["record_id"] = data["base"]["record_id"]
        with self.assertRaises(ValueError):
            validate_payload(data, self.at)

    def test_limits_depth_and_finite_and_control_strings(self):
        from template_vm_catalog import limits

        value = "x"
        for _ in range(29):
            value = [value]
        limits(value)
        with self.assertRaises(ValueError):
            limits([value])
        for value in (float("nan"), float("inf"), "bad\x00", "bad\x07"):
            with self.assertRaises(ValueError):
                limits(value)

    def test_constructor_budget_failure_preserves_input(self):
        from template_vm_records import check_bounds

        data = self.session().to_dict()
        original = deepcopy(data)
        data["template_vm"]["events"] = [{"kind": "action-progress"}] * 501
        with self.assertRaisesRegex(ValueError, "actions"):
            check_bounds(data)
        self.assertEqual(self.storage.to_dict(), original["base"])


if __name__ == "__main__":
    unittest.main()


class RegressionTests(unittest.TestCase):
    setUpClass = classmethod(RecordTests.setUpClass.__func__)
    session = RecordTests.session

    def test_equal_refs_with_different_key_order_are_duplicates(self):
        from template_vm_catalog import REFS

        with self.assertRaises(ValueError):
            REFS([{"owner": "o", "id": "i"}, {"id": "i", "owner": "o"}])

    def test_base_is_valid_event_identifier(self):
        from template_vm_records import validate_payload

        s = self.session()
        s.reopen("synthetic", self.at)
        data = s.to_dict()
        data["template_vm"]["events"][0]["id"] = "base"
        self.assertEqual(validate_payload(data, self.at).to_dict(), data)

    def test_equivalent_timestamp_text_and_raw_base_preserved(self):
        from template_vm_records import validate_payload

        data = self.session().to_dict()
        data["created_at"] = data["created_at"].replace("+00:00", "Z")
        data["base"]["created_at"] = data["base"]["created_at"].replace("+00:00", "Z")
        self.assertEqual(validate_payload(data, self.at).to_dict(), data)

    def test_outer_owner_cannot_alias_old_observation_id(self):
        from template_vm_records import validate_payload

        data = self.session().to_dict()
        data["record_id"] = next(iter(self.storage.base.b.observations.values()))["id"]
        with self.assertRaises(ValueError):
            validate_payload(data, self.at)

    def test_explicit_continuation_preserves_supplied_seed_text(self):
        from template_vm_records import continue_storage

        raw = self.storage.to_dict()
        raw["created_at"] = raw["created_at"].replace("+00:00", "Z")
        self.assertEqual(continue_storage(raw, self.at).to_dict()["base"], raw)

    def test_export_exposes_immutable_seed_and_escapes_text(self):
        from template_vm_records import report_html

        s = self.session()
        s.reopen("synthetic", self.at)
        s._data["template_vm"]["events"][-1]["payload"][
            "reason"
        ] = "<script>alert(1)</script>"
        html = report_html(s, self.at)
        self.assertIn("Immutable schema5 seed", html)
        self.assertIn(s.to_dict()["base"]["record_id"], html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn("Practice only", html)
