"""Behavioral preparation tests; all evidence is synthetic and clocks are fixed."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

from preparation_catalog import rpm_compare, specs
from preparation_model import PreparationSession, synthetic_preparation

NOW = datetime(2026, 11, 18, 18, tzinfo=timezone.utc)


class PreparationTests(unittest.TestCase):
    def test_rpm_order_is_numeric_and_respects_epoch_prerelease_snapshot(self):
        for older, newer in [
            ("0:4.5.5-1.9", "0:4.5.5-1.65"),
            ("0:9.0-1", "1:1.0-1"),
            ("1.0~rc1", "1.0"),
            ("1.0", "1.0^git1"),
            ("1.0^git1", "1.0.1"),
        ]:
            self.assertLess(rpm_compare(older, newer), 0)
            self.assertGreater(rpm_compare(newer, older), 0)
        self.assertEqual(rpm_compare("1.01", "1.1"), 0)

    def test_success_is_practice_only_and_later_storage_is_not_passed(self):
        s = synthetic_preparation("standalone", now=NOW)
        self.assertTrue(s.summary(NOW)["ready"])
        self.assertIn("Practice only", s.summary(NOW)["state"])
        self.assertFalse(s.summary(NOW)["storage_complete"])
        self.assertTrue(any(x["state"] == "Not due yet" for x in s.obligations(NOW)))

    def test_ol9_engine_order_cannot_be_overridden_by_manual_pass(self):
        s = synthetic_preparation("standalone", now=NOW)
        plan = deepcopy(s.plan)
        plan["targets"][0].update(os_major="9", kernel="UEK R8")
        s.configure(plan, s.profiles, now=NOW)
        self.assertFalse(s.summary(NOW)["ready"])
        self.assertTrue(any("order" in x.lower() for x in s.summary(NOW)["blockers"]))

    def test_installed_kernel_does_not_substitute_for_running_kernel(self):
        s = synthetic_preparation("standalone", now=NOW)
        key = next(k for k in s.observations if "|P01|" in k)
        old = s.observations[key]
        values = deepcopy(old["values"])
        values["running_kernel"] = "wrong-kernel"
        s.submit(
            key,
            values,
            NOW.isoformat(),
            "synthetic",
            "PASS",
            "Reviewer",
            "Wrong boot",
            now=NOW,
        )
        self.assertEqual(s.result(key, NOW)[0], "FAIL")
        self.assertFalse(s.summary(NOW)["ready"])

    def test_reopen_is_stale_and_does_not_rewrite_collection_time(self):
        s = synthetic_preparation("standalone", now=NOW)
        from preparation_records import from_dict

        data = s.to_dict()
        reopened = from_dict(data, NOW + timedelta(minutes=1))
        self.assertFalse(reopened.summary(NOW + timedelta(minutes=1))["ready"])
        self.assertEqual(data["observations"], reopened.to_dict()["observations"])


if __name__ == "__main__":
    unittest.main()
