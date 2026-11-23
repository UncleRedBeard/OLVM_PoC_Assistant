"""Actual-start, bounded-monitor and one-execution maintenance regressions."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from host_maintenance_practice import (
    start_practice,
    perform,
    observe,
    status,
    stop_monitor,
    effect,
    cmp,
)


class OperationTests(unittest.TestCase):
    topology = "standalone"

    @classmethod
    def setUpClass(cls):
        cls.base, cls.at = start_practice(
            cls.topology, datetime(2026, 1, 1, tzinfo=timezone.utc)
        )
        for target in ("test", "manager"):
            perform(cls.base, "monitor", cls.at, target=target, outcome="partial")
        observe(cls.base, "HM06", cls.at)
        cls.status_at = cls.at + timedelta(seconds=10)
        for target in ("test", "manager"):
            status(cls.base, target, cls.status_at)

    def entry(self, session, start, reviewed=None, receipt=None):
        scope = session.scope_for("enter")
        if receipt is None and reviewed is not False:
            receipt = session.review("enter", scope, reviewed or start, "synthetic")
        end = start + timedelta(seconds=2)
        return session.append(
            "action",
            dict(
                action="enter",
                receipt_ref=receipt,
                scope=scope,
                request_id="new-entry",
                started_at=start.isoformat(),
                ended_at=end.isoformat(),
                outcome="succeeded",
                returned=dict(
                    native_operation_id="entry-operation",
                    host_id=scope["selected_host_id"],
                    vm_id=None,
                    boot_id=None,
                    terminal_state="Maintenance",
                ),
                effects=[
                    effect("host-mode", scope["selected_host_id"], "Maintenance", end)
                ],
                details="Supplied native outcome",
                evidence_refs=["test evidence"],
            ),
            "synthetic",
            end,
        )

    def test_human_status_horizon_allows_review20_start40(self):
        s = deepcopy(self.base)
        ref = self.entry(
            s, self.at + timedelta(seconds=40), self.at + timedelta(seconds=20)
        )
        self.assertTrue(s.valid_at_start(s.resolve_ref(ref)))
        self.assertFalse(
            s.qualified(ref), "Entry success alone cannot prove evacuation."
        )
        receipt = s.resolve_ref(s.resolve_ref(ref)["receipt_ref"])
        self.assertEqual(
            receipt["expires_at"], (self.at + timedelta(seconds=70)).isoformat()
        )

    def test_status_at70_does_not_renew_frozen_receipt(self):
        s = deepcopy(self.base)
        receipt = s.review(
            "enter", s.scope_for("enter"), self.at + timedelta(seconds=20), "synthetic"
        )
        for target in ("test", "manager"):
            status(s, target, self.at + timedelta(seconds=69))
        ref = self.entry(s, self.at + timedelta(seconds=70), receipt=receipt)
        self.assertFalse(s.valid_at_start(s.resolve_ref(ref)))

    def test_stopped_monitor_blocks_review_despite_historical_first_sample(self):
        s = deepcopy(self.base)
        stop_monitor(s, "test", self.at + timedelta(seconds=15))
        self.assertEqual(
            s.result("HM06", now=self.at + timedelta(seconds=20))["status"], "PASS"
        )
        with self.assertRaises(ValueError):
            s.review(
                "enter",
                s.scope_for("enter"),
                self.at + timedelta(seconds=20),
                "synthetic",
            )

    def test_late_stop_before_equal_after_start_has_distinct_qualification(self):
        for offset, expected in ((39, False), (40, False), (41, True)):
            with self.subTest(stop=offset):
                s = deepcopy(self.base)
                ref = self.entry(
                    s, self.at + timedelta(seconds=40), self.at + timedelta(seconds=20)
                )
                monitor = next(
                    a
                    for a in s.actions.values()
                    if a["action"] == "monitor" and a["scope"]["target"] == "test"
                )
                returned = deepcopy(monitor["returned"])
                returned["terminal_state"] = "failed"
                s.append(
                    "action-progress",
                    dict(
                        action_ref=s.ref(monitor["id"]),
                        previous_report_ref=s.ref(monitor["id"]),
                        reported_at=(self.at + timedelta(seconds=45)).isoformat(),
                        ended_at=(self.at + timedelta(seconds=offset)).isoformat(),
                        outcome="failed",
                        returned=returned,
                        effects=[],
                        operation_match=cmp(),
                        details="Late timed stop",
                        evidence_refs=["authoritative clock"],
                    ),
                    "synthetic",
                    self.at + timedelta(seconds=45),
                )
                self.assertEqual(s.valid_at_start(s.resolve_ref(ref)), expected)

    def test_unreviewed_actual_effect_is_retained_and_cannot_be_approved_later(self):
        s = deepcopy(self.base)
        ref = self.entry(s, self.at + timedelta(seconds=20), reviewed=False)
        self.assertEqual(s.host_states[s.plan["selected_host_id"]], "Maintenance")
        self.assertFalse(s.qualified(ref))
        with self.assertRaises(ValueError):
            s.review(
                "enter",
                s.scope_for("enter"),
                self.at + timedelta(seconds=23),
                "synthetic",
            )

    def test_generation_advances_once_per_distinct_effect(self):
        s = deepcopy(self.base)
        ref = self.entry(s, self.at + timedelta(seconds=20))
        generation = s.generation
        original = s.resolve_ref(ref)
        payload = {
            k: deepcopy(original[k])
            for k in (
                "ended_at",
                "outcome",
                "returned",
                "effects",
                "details",
                "evidence_refs",
            )
        }
        payload.update(
            action_ref=ref,
            previous_report_ref=ref,
            reported_at=(self.at + timedelta(seconds=23)).isoformat(),
            operation_match=cmp(),
        )
        s.append(
            "action-progress", payload, "synthetic", self.at + timedelta(seconds=23)
        )
        self.assertEqual(s.generation, generation)

    def test_rejected_progress_is_transactional(self):
        s = deepcopy(self.base)
        ref = self.entry(s, self.at + timedelta(seconds=20))
        before = s.to_dict()
        original = s.resolve_ref(ref)
        payload = {
            k: deepcopy(original[k])
            for k in (
                "ended_at",
                "outcome",
                "returned",
                "effects",
                "details",
                "evidence_refs",
            )
        }
        payload.update(
            action_ref=ref,
            previous_report_ref=s.plan_ref,
            reported_at=(self.at + timedelta(seconds=23)).isoformat(),
            operation_match=cmp(),
        )
        with self.assertRaises(ValueError):
            s.append(
                "action-progress", payload, "synthetic", self.at + timedelta(seconds=23)
            )
        self.assertEqual(s.to_dict(), before)

    def test_late_stopped_status_without_actual_stop_time_invalidates_start(self):
        s = deepcopy(self.base)
        ref = self.entry(
            s, self.at + timedelta(seconds=40), self.at + timedelta(seconds=20)
        )
        monitor = next(
            a
            for a in s.actions.values()
            if a["action"] == "monitor" and a["scope"]["target"] == "test"
        )
        s.append(
            "monitor-status",
            dict(
                monitor_ref=s.ref(monitor["id"]),
                observed_at=(self.at + timedelta(seconds=30)).isoformat(),
                collector_state="stopped",
                latest_sample=None,
                evidence_refs=["Late stopped collector observation"],
            ),
            "synthetic",
            self.at + timedelta(seconds=45),
        )
        self.assertFalse(s.valid_at_start(s.resolve_ref(ref)))

    def test_newer_failed_sample_cannot_hide_behind_frozen_positive_status(self):
        s = deepcopy(self.base)
        receipt = s.review(
            "enter", s.scope_for("enter"), self.at + timedelta(seconds=20), "synthetic"
        )
        monitor = next(
            a
            for a in s.actions.values()
            if a["action"] == "monitor" and a["scope"]["target"] == "test"
        )
        at = self.at + timedelta(seconds=30)
        s.append(
            "monitor-status",
            dict(
                monitor_ref=s.ref(monitor["id"]),
                observed_at=at.isoformat(),
                collector_state="active",
                latest_sample=dict(
                    index=31,
                    scheduled_at=at.isoformat(),
                    observed_at=at.isoformat(),
                    result="failure",
                    latency_ms=None,
                ),
                evidence_refs=["Known sample failure"],
            ),
            "synthetic",
            at,
        )
        ref = self.entry(s, self.at + timedelta(seconds=40), receipt=receipt)
        self.assertFalse(s.valid_at_start(s.resolve_ref(ref)))

    def test_new_blocking_issue_between_review_and_start_invalidates_receipt(self):
        s = deepcopy(self.base)
        receipt = s.review(
            "enter", s.scope_for("enter"), self.at + timedelta(seconds=20), "synthetic"
        )
        s.append(
            "issue",
            dict(
                subject_refs=[s.ref(s.current("HM04")["id"])],
                blocking=True,
                summary="Manager unavailable",
                evidence_refs=["Current independently observed outage"],
            ),
            "synthetic",
            self.at + timedelta(seconds=30),
        )
        ref = self.entry(s, self.at + timedelta(seconds=40), receipt=receipt)
        self.assertFalse(s.valid_at_start(s.resolve_ref(ref)))

    def test_future_health_cannot_requalify_start_after_late_sample_failure(self):
        s = deepcopy(self.base)
        ref = self.entry(
            s, self.at + timedelta(seconds=40), self.at + timedelta(seconds=20)
        )
        monitor = next(
            a
            for a in s.actions.values()
            if a["action"] == "monitor" and a["scope"]["target"] == "test"
        )
        failed_at = self.at + timedelta(seconds=30)
        s.append(
            "monitor-status",
            dict(
                monitor_ref=s.ref(monitor["id"]),
                observed_at=failed_at.isoformat(),
                collector_state="active",
                latest_sample=dict(
                    index=31,
                    scheduled_at=failed_at.isoformat(),
                    observed_at=failed_at.isoformat(),
                    result="failure",
                    latency_ms=None,
                ),
                evidence_refs=["Failure discovered after native entry"],
            ),
            "synthetic",
            self.at + timedelta(seconds=45),
        )
        self.assertFalse(s.valid_at_start(s.resolve_ref(ref)))
        for check in ("HM04", "HM05"):
            observe(s, check, self.at + timedelta(seconds=50))
        self.assertFalse(
            s.valid_at_start(s.resolve_ref(ref)),
            "Health observed after start cannot repair original monitor availability",
        )

    def test_later_health_preserves_valid_prestart_monitor_recovery(self):
        s = deepcopy(self.base)
        monitor = next(
            a
            for a in s.actions.values()
            if a["action"] == "monitor" and a["scope"]["target"] == "test"
        )
        failed_at = self.at + timedelta(seconds=15)
        s.append(
            "monitor-status",
            dict(
                monitor_ref=s.ref(monitor["id"]),
                observed_at=failed_at.isoformat(),
                collector_state="active",
                latest_sample=dict(
                    index=16,
                    scheduled_at=failed_at.isoformat(),
                    observed_at=failed_at.isoformat(),
                    result="failure",
                    latency_ms=None,
                ),
                evidence_refs=["Known pre-review sample failure"],
            ),
            "synthetic",
            failed_at,
        )
        for check in ("HM04", "HM05"):
            observe(s, check, self.at + timedelta(seconds=18))
        for target in ("test", "manager"):
            status(s, target, self.at + timedelta(seconds=19))
        ref = self.entry(
            s, self.at + timedelta(seconds=40), self.at + timedelta(seconds=20)
        )
        self.assertTrue(s.valid_at_start(s.resolve_ref(ref)))
        for check in ("HM04", "HM05"):
            observe(s, check, self.at + timedelta(seconds=50))
        self.assertTrue(s.valid_at_start(s.resolve_ref(ref)))

    def test_late_failed_manager_observation_invalidates_original_review(self):
        s = deepcopy(self.base)
        ref = self.entry(
            s, self.at + timedelta(seconds=40), self.at + timedelta(seconds=20)
        )
        values = deepcopy(s.current("HM04")["values"])
        values["manager"]["result"] = "mismatch"
        from host_maintenance_catalog import PAYLOADS

        payload = {k: deepcopy(s.current("HM04")[k]) for k in PAYLOADS["observe"]}
        payload.update(
            values=values, observed_at=(self.at + timedelta(seconds=30)).isoformat()
        )
        s.append("observe", payload, "synthetic", self.at + timedelta(seconds=45))
        self.assertFalse(s.valid_at_start(s.resolve_ref(ref)))


class SHEOperationTests(OperationTests):
    topology = "she"


if __name__ == "__main__":
    unittest.main()
