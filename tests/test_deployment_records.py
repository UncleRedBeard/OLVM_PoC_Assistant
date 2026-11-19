"""Deployment journal imports must recompute proof and reject corrupt candidates."""

from copy import deepcopy
from datetime import timedelta
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from test_deployment import NOW
from deployment_practice import complete_practice


class RecordTests(unittest.TestCase):
    def test_roundtrip_and_reopen(self):
        from deployment_records import validate_payload, from_dict

        s, at = complete_practice("standalone", NOW)
        raw = json.loads(json.dumps(s.to_dict()))
        copy = validate_payload(raw, at)
        self.assertEqual(raw, copy.to_dict())
        self.assertTrue(copy.summary(at)["verified"])
        opened = from_dict(raw, at + timedelta(seconds=1))
        self.assertFalse(opened.summary(at + timedelta(seconds=1))["verified"])
        self.assertEqual(s.observations, opened.observations)

    def test_unknown_source_field_duplicate_and_future_are_rejected(self):
        from deployment_records import validate_payload

        s, at = complete_practice("standalone", NOW)
        for change in (
            lambda d: d.update(verified=True),
            lambda d: d["deployment"].update(ruleset="invented"),
            lambda d: d["deployment"]["events"].append(
                deepcopy(d["deployment"]["events"][-1])
            ),
            lambda d: d.update(created_at=(at + timedelta(days=1)).isoformat()),
        ):
            raw = s.to_dict()
            change(raw)
            with self.assertRaises(ValueError):
                validate_payload(raw, at)

    def test_cross_layer_identity_collision_rejected(self):
        from deployment_records import validate_payload

        s, at = complete_practice("standalone", NOW)
        data = s.to_dict()
        review = next(e for e in data["deployment"]["events"] if e["kind"] == "review")
        review["id"] = next(iter(data["preparation"]["observations"].values()))["id"]
        with self.assertRaises(ValueError):
            validate_payload(data, at)

    def test_legacy_b_is_preview_only(self):
        from deployment_records import historical_record

        s, at = complete_practice("standalone", NOW)
        preview = historical_record(s.b.to_dict())
        self.assertIn("Historical", preview["label"])
        self.assertEqual(3, preview["data"]["schema"])

    def test_report_escapes_and_wraps(self):
        from deployment_records import report_html

        s, at = complete_practice("standalone", NOW)
        s.record_issue(
            ["E03|host01"],
            "expected",
            "<script>alert(1)</script>",
            "SC",
            "blocked",
            "local reference",
            "synthetic",
            at,
        )
        html = report_html(s, at)
        self.assertNotIn("<script", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("overflow-wrap:anywhere", html)
        self.assertIn("VM networking", html)

    def test_embedded_preparation_times_cannot_postdate_initial_container(self):
        from deployment_model import DeploymentSession
        from deployment_records import validate_payload
        from preparation_records import validate_payload as validate_b
        from preparation_model import synthetic_preparation

        s = DeploymentSession.from_b(synthetic_preparation("standalone", NOW), NOW)
        later = (NOW + timedelta(seconds=1)).isoformat()
        for field in (
            "created_at",
            "imported_at",
            "invalidated_at",
            "snapshot",
            "current_a",
            "cycle",
            "baseline",
            "p_values",
        ):
            with self.subTest(field=field):
                raw = s.to_dict()
                b = raw["preparation"]
                if field == "snapshot":
                    for snap in b["snapshots"]:
                        snap["created_at"] = later
                elif field == "current_a":
                    o = next(iter(b["current_a"]["observations"].values()))
                    o.update(observed_at=later, supplied_at=later, interpreted_at=later)
                elif field == "cycle":
                    b["cycle"]["start"] = later
                elif field == "baseline":
                    b["baseline"]["accepted_at"] = later
                elif field == "p_values":
                    o = next(
                        o
                        for o in b["observations"].values()
                        if "boot_at" in o["values"]
                    )
                    o["values"]["boot_at"] = later
                else:
                    b[field] = later
                validate_b(b)  # Historical schema3 contract stays unchanged.
                with self.assertRaises(ValueError):
                    validate_payload(raw, NOW + timedelta(seconds=10))

    def test_reconciliation_rejects_future_snapshots_transactionally(self):
        from deployment_model import DeploymentSession
        from deployment_records import validate_payload
        from preparation_model import synthetic_preparation
        from preparation_records import validate_payload as validate_b

        for topology in ("standalone", "she"):
            with self.subTest(topology=topology):
                s = DeploymentSession.from_b(synthetic_preparation(topology, NOW), NOW)
                b = deepcopy(s.b)
                for snap in b._data["snapshots"]:
                    snap["created_at"] = (NOW + timedelta(seconds=2)).isoformat()
                validate_b(b.to_dict())
                before = s.to_dict()
                with self.assertRaises(ValueError):
                    s.sync_b(b, "synthetic", NOW + timedelta(seconds=1))
                self.assertEqual(before, s.to_dict())
                s.sync_b(deepcopy(s.b), "synthetic", NOW + timedelta(seconds=1))
                raw = s.to_dict()
                raw["deployment"]["events"][-1]["payload"]["record"] = b.to_dict()
                with self.assertRaises(ValueError):
                    validate_payload(raw, NOW + timedelta(seconds=10))

    def test_snapshot_must_exist_when_embedded_evidence_relies_on_it(self):
        from deployment_model import DeploymentSession
        from preparation_model import synthetic_preparation
        from preparation_records import validate_payload as validate_b

        b = synthetic_preparation("standalone", NOW)
        for snap in b._data["snapshots"]:
            snap["created_at"] = (NOW + timedelta(seconds=1)).isoformat()
        validate_b(b.to_dict())
        with self.assertRaises(ValueError):
            DeploymentSession.from_b(b, NOW + timedelta(seconds=2))

    def test_future_expiry_and_equal_time_embedded_evidence_remain_valid(self):
        from deployment_records import validate_payload

        for topology in ("standalone", "she"):
            with self.subTest(topology=topology):
                s, at = complete_practice(topology, NOW)
                self.assertGreater(s.b.cycle["expiry"], at.isoformat())
                replay = validate_payload(s.to_dict(), at)
                self.assertTrue(replay.summary(at)["verified"])


if __name__ == "__main__":
    unittest.main()
