"""Public-event boundaries for fresh safety facts after monitoring loss."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

from host_maintenance_practice import (
    cmp,
    effect,
    observe,
    perform,
    refresh_phase,
    start_practice,
    status,
    stop_monitor,
)
from host_maintenance_catalog import PAYLOADS
from readiness_model import stamp
from test_host_maintenance_review import record_entry

SAFETY_CHECKS = ("HM01", "HM02", "HM03", "HM04", "HM07")


def monitor_ref(session, target):
    return session.ref(
        next(
            action["id"]
            for action in session.actions.values()
            if action["action"] == "monitor" and action["scope"]["target"] == target
        )
    )


def report_late_loss(session, target, loss, supplied):
    """Retain a known actual stop discovered after an already recorded action."""
    ref = monitor_ref(session, target)
    latest = session.action_state(ref)["latest"]
    returned = deepcopy(latest["returned"])
    returned["terminal_state"] = "failed"
    report = session.append(
        "action-progress",
        dict(
            action_ref=ref,
            previous_report_ref=session.ref(latest["id"]),
            reported_at=supplied.isoformat(),
            ended_at=loss.isoformat(),
            outcome="failed",
            returned=returned,
            effects=deepcopy(latest["effects"]),
            operation_match=cmp(),
            details="Synthetic late discovery of the original monitor stop",
            evidence_refs=["Synthetic authoritative actual stop time"],
        ),
        "synthetic",
        supplied,
    )
    session.append(
        "monitor-status",
        dict(
            monitor_ref=ref,
            observed_at=loss.isoformat(),
            collector_state="stopped",
            latest_sample=None,
            evidence_refs=["Synthetic late collector observation"],
        ),
        "synthetic",
        supplied,
    )
    return report


def record_activate(session, receipt, started, outcome="succeeded"):
    """Record the supplied execution against its exact existing review."""
    scope = deepcopy(session.resolve_ref(receipt)["scope"])
    ended = started + timedelta(seconds=1) if outcome == "succeeded" else None
    effects = []
    if ended:
        effects.append(effect("host-mode", scope["selected_host_id"], "Up", ended))
        if session.plan["engine"]:
            effects.append(
                effect("local-ha", scope["selected_host_id"], "false", ended)
            )
    return session.append(
        "action",
        dict(
            action="activate",
            receipt_ref=receipt,
            scope=scope,
            request_id="synthetic-return-boundary-request",
            started_at=started.isoformat(),
            ended_at=ended.isoformat() if ended else None,
            outcome=outcome,
            returned=dict(
                native_operation_id="synthetic-return-boundary-operation",
                host_id=scope["selected_host_id"],
                vm_id=None,
                boot_id=None,
                terminal_state="Up" if ended else None,
            ),
            effects=effects,
            details="Synthetic actual Activate; qualification is independently derived",
            evidence_refs=["Synthetic native execution report"],
        ),
        "synthetic",
        ended or started,
    )


def recollect(session, collected, omit=None):
    return [
        observe(session, check, collected) for check in SAFETY_CHECKS if check != omit
    ]


def enter_maintenance(session, at):
    for target in ("test", "manager"):
        perform(session, "monitor", at, target=target, outcome="partial")
    observe(session, "HM06", at)
    for target in ("test", "manager"):
        status(session, target, at + timedelta(seconds=10))
    entry, end = record_entry(session, at + timedelta(seconds=20))
    facts_at = refresh_phase(session, "maintenance", end + timedelta(seconds=1))
    return entry, facts_at


class ReturnLossTests(unittest.TestCase):
    topology = "standalone"

    @classmethod
    def setUpClass(cls):
        session, at = start_practice(
            cls.topology, datetime(2026, 1, 1, tzinfo=timezone.utc)
        )
        cls.unmonitored, cls.monitor_at = deepcopy(session), at
        cls.entry, cls.facts_at = enter_maintenance(session, at)
        cls.base = session
        cls.loss_at = cls.facts_at + timedelta(seconds=10)

    def test_pre_loss_safety_facts_cannot_review_activate(self):
        for target in ("test", "manager"):
            with self.subTest(target=target):
                session = deepcopy(self.base)
                original = {
                    check: deepcopy(session.current(check)) for check in SAFETY_CHECKS
                }
                self.assertTrue(session.qualified(self.entry))
                stop_monitor(session, target, self.loss_at)
                now = self.loss_at + timedelta(seconds=1)
                self.assertEqual(
                    {check: session.current(check) for check in SAFETY_CHECKS},
                    original,
                )
                with self.assertRaises(ValueError):
                    session.review(
                        "activate", session.scope_for("activate"), now, "synthetic"
                    )

    def test_one_pre_loss_or_equal_constituent_blocks_four_fresh_safety_facts(self):
        for target in ("test", "manager"):
            for omitted in SAFETY_CHECKS:
                for equal in (False, True):
                    with self.subTest(target=target, old_check=omitted, equal=equal):
                        session = deepcopy(self.base)
                        stop_monitor(session, target, self.loss_at)
                        if equal:
                            observe(session, omitted, self.loss_at)
                        fresh = self.loss_at + timedelta(seconds=1)
                        recollect(session, fresh, omit=omitted)
                        self.assertLessEqual(
                            stamp(session.current(omitted)["observed_at"]), self.loss_at
                        )
                        self.assertTrue(
                            all(
                                stamp(session.current(check)["observed_at"])
                                > self.loss_at
                                for check in SAFETY_CHECKS
                                if check != omitted
                            )
                        )
                        with self.assertRaises(ValueError):
                            session.review(
                                "activate",
                                session.scope_for("activate"),
                                fresh,
                                "synthetic",
                            )

    def test_fresh_facts_and_new_review_allow_return_without_erasing_failed_coverage(
        self,
    ):
        for target in ("test", "manager"):
            with self.subTest(target=target):
                session = deepcopy(self.base)
                old_facts = {
                    check: deepcopy(session.current(check)) for check in SAFETY_CHECKS
                }
                old_review = session.review(
                    "activate",
                    session.scope_for("activate"),
                    self.facts_at + timedelta(seconds=1),
                    "synthetic",
                )
                stop_monitor(session, target, self.loss_at)
                self.assertEqual(session.action_refs("activate"), [])
                recollect(session, self.loss_at + timedelta(seconds=1))
                reviewed = self.loss_at + timedelta(seconds=2)
                receipt = session.review(
                    "activate", session.scope_for("activate"), reviewed, "synthetic"
                )
                frozen = session.resolve_ref(receipt)["prerequisite_refs"]
                self.assertNotEqual(receipt, old_review)
                self.assertEqual(
                    frozen,
                    [
                        session.ref(session.current(check)["id"])
                        for check in SAFETY_CHECKS
                    ],
                )
                self.assertTrue(
                    all(
                        stamp(session.resolve_ref(ref)["observed_at"]) > self.loss_at
                        for ref in frozen
                    )
                )
                activated = record_activate(
                    session, receipt, reviewed + timedelta(seconds=1)
                )
                self.assertTrue(session.qualified(activated))
                returned = reviewed + timedelta(seconds=3)
                refresh_phase(session, "returned", returned)
                result = session.summary(returned)
                self.assertFalse(result["satisfied"])
                self.assertFalse(result["complete"])
                self.assertIn(
                    "Returned; continuity evidence incomplete", result["label"]
                )
                self.assertNotEqual(
                    session.result("HM14", now=returned)["status"], "PASS"
                )
                self.assertNotEqual(
                    session.result("HM15", now=returned)["status"], "PASS"
                )
                self.assertEqual(session.action_refs("activate"), [activated])
                self.assertEqual(session.action_refs("enter"), [self.entry])
                self.assertEqual(session.action_refs("file-probe"), [])
                self.assertEqual(session.action_refs("endpoint-probe"), [])
                self.assertEqual(
                    session.action_state(monitor_ref(session, target))["outcome"],
                    "failed",
                )
                for old in old_facts.values():
                    self.assertEqual(session.resolve_ref(session.ref(old["id"])), old)

    def test_old_review_is_not_renewed_by_fresh_current_facts_after_loss(self):
        for target in ("test", "manager"):
            with self.subTest(target=target):
                session = deepcopy(self.base)
                receipt = session.review(
                    "activate",
                    session.scope_for("activate"),
                    self.facts_at + timedelta(seconds=1),
                    "synthetic",
                )
                frozen = deepcopy(session.resolve_ref(receipt)["prerequisite_refs"])
                stop_monitor(session, target, self.loss_at)
                recollect(session, self.loss_at + timedelta(seconds=1))
                started = self.loss_at + timedelta(seconds=2)
                self.assertEqual(
                    session.gate("activate", session.scope_for("activate"), started), []
                )
                actual = record_activate(session, receipt, started, outcome="partial")
                self.assertFalse(session.valid_at_start(session.resolve_ref(actual)))
                self.assertEqual(
                    session.resolve_ref(receipt)["prerequisite_refs"], frozen
                )
                self.assertNotEqual(
                    frozen,
                    [
                        session.ref(session.current(check)["id"])
                        for check in SAFETY_CHECKS
                    ],
                )

    def test_late_known_loss_at_or_before_activate_start_invalidates_frozen_facts(self):
        for target in ("test", "manager"):
            for offset in (-1, 0):
                with self.subTest(target=target, loss_offset=offset):
                    session = deepcopy(self.base)
                    receipt = session.review(
                        "activate",
                        session.scope_for("activate"),
                        self.facts_at + timedelta(seconds=1),
                        "synthetic",
                    )
                    frozen = deepcopy(session.resolve_ref(receipt))
                    started = self.loss_at
                    actual = record_activate(session, receipt, started)
                    self.assertTrue(session.qualified(actual))
                    report_late_loss(
                        session,
                        target,
                        started + timedelta(seconds=offset),
                        started + timedelta(seconds=3),
                    )
                    self.assertFalse(
                        session.valid_at_start(session.resolve_ref(actual))
                    )
                    self.assertFalse(session.qualified(actual))
                    self.assertEqual(session.resolve_ref(receipt), frozen)
                    self.assertEqual(
                        session.host_states[session.plan["selected_host_id"]], "Up"
                    )

    def test_future_healthy_rows_cannot_repair_an_already_disqualified_start(self):
        for target in ("test", "manager"):
            with self.subTest(target=target):
                session = deepcopy(self.base)
                receipt = session.review(
                    "activate",
                    session.scope_for("activate"),
                    self.facts_at + timedelta(seconds=1),
                    "synthetic",
                )
                frozen = deepcopy(session.resolve_ref(receipt))
                started = self.loss_at
                actual = record_activate(session, receipt, started, outcome="partial")
                self.assertTrue(session.valid_at_start(session.resolve_ref(actual)))
                report_late_loss(
                    session,
                    target,
                    started - timedelta(seconds=1),
                    started + timedelta(seconds=2),
                )
                self.assertFalse(session.valid_at_start(session.resolve_ref(actual)))
                fresh = started + timedelta(seconds=3)
                recollect(session, fresh)
                self.assertFalse(session.valid_at_start(session.resolve_ref(actual)))
                self.assertEqual(session.resolve_ref(receipt), frozen)
                self.assertEqual(session.action_refs("activate"), [actual])
                with self.assertRaises(ValueError):
                    session.review(
                        "activate", session.scope_for("activate"), fresh, "synthetic"
                    )

    def test_loss_strictly_after_activate_start_preserves_that_start(self):
        for target in ("test", "manager"):
            with self.subTest(target=target):
                session = deepcopy(self.base)
                receipt = session.review(
                    "activate",
                    session.scope_for("activate"),
                    self.facts_at + timedelta(seconds=1),
                    "synthetic",
                )
                started = self.loss_at
                actual = record_activate(session, receipt, started)
                original = deepcopy(session.resolve_ref(actual))
                self.assertTrue(session.qualified(actual))
                report_late_loss(
                    session,
                    target,
                    started + timedelta(seconds=2),
                    started + timedelta(seconds=3),
                )
                self.assertTrue(session.valid_at_start(session.resolve_ref(actual)))
                self.assertTrue(session.qualified(actual))
                self.assertEqual(session.resolve_ref(actual), original)
                self.assertEqual(
                    session.action_state(monitor_ref(session, target))["outcome"],
                    "failed",
                )

    def test_second_monitor_loss_requires_recollection_after_latest_loss(self):
        for first in ("test", "manager"):
            with self.subTest(first_monitor=first):
                session = deepcopy(self.base)
                second = "manager" if first == "test" else "test"
                stop_monitor(session, first, self.loss_at)
                recollect(session, self.loss_at + timedelta(seconds=1))
                original = session.review(
                    "activate",
                    session.scope_for("activate"),
                    self.loss_at + timedelta(seconds=2),
                    "synthetic",
                )
                second_loss = self.loss_at + timedelta(seconds=3)
                stop_monitor(session, second, second_loss)
                with self.assertRaises(ValueError):
                    session.review(
                        "activate",
                        session.scope_for("activate"),
                        second_loss + timedelta(seconds=1),
                        "synthetic",
                    )
                fresh = second_loss + timedelta(seconds=2)
                recollect(session, fresh)
                replacement = session.review(
                    "activate", session.scope_for("activate"), fresh, "synthetic"
                )
                self.assertNotEqual(replacement, original)
                self.assertEqual(session.action_refs("activate"), [])

    def test_known_stop_before_cap_preserves_facts_collected_after_that_stop(self):
        for target in ("test", "manager"):
            with self.subTest(target=target):
                session = deepcopy(self.unmonitored)
                plan = {key: deepcopy(session.plan[key]) for key in PAYLOADS["plan"]}
                protocol = next(
                    row for row in plan["protocols"] if row["target"] == target
                )
                protocol["protocol"].update(max_samples=40, max_duration_ms=39000)
                session.append("plan", plan, "synthetic", self.monitor_at)
                refresh_phase(session, "baseline", self.monitor_at)
                observe(session, "HM05", self.monitor_at)
                enter_maintenance(session, self.monitor_at)
                deadline = session.monitor_deadline(monitor_ref(session, target))
                self.assertEqual(deadline, self.monitor_at + timedelta(seconds=39))
                stopped = self.monitor_at + timedelta(seconds=36)
                stop_monitor(session, target, stopped)
                collected = self.monitor_at + timedelta(seconds=37)
                recollect(session, collected)
                reviewed = self.monitor_at + timedelta(seconds=38)
                receipt = session.review(
                    "activate", session.scope_for("activate"), reviewed, "synthetic"
                )
                frozen = deepcopy(session.resolve_ref(receipt))
                started = self.monitor_at + timedelta(seconds=40)
                actual = record_activate(session, receipt, started)
                self.assertTrue(
                    session.valid_at_start(session.resolve_ref(actual)),
                    "An already stopped monitor has no second loss at its unused cap",
                )
                self.assertTrue(session.qualified(actual))
                self.assertEqual(session.resolve_ref(receipt), frozen)
                self.assertEqual(
                    session.action_state(monitor_ref(session, target))["ended_at"],
                    stopped.isoformat(),
                )

    def test_expired_cap_cannot_be_extended_by_later_monitor_end_after_start(self):
        for target in ("test", "manager"):
            with self.subTest(target=target):
                session = deepcopy(self.unmonitored)
                plan = {key: deepcopy(session.plan[key]) for key in PAYLOADS["plan"]}
                protocol = next(
                    row for row in plan["protocols"] if row["target"] == target
                )
                protocol["protocol"].update(max_samples=40, max_duration_ms=39000)
                session.append("plan", plan, "synthetic", self.monitor_at)
                refresh_phase(session, "baseline", self.monitor_at)
                observe(session, "HM05", self.monitor_at)
                enter_maintenance(session, self.monitor_at)
                deadline = session.monitor_deadline(monitor_ref(session, target))
                self.assertEqual(deadline, self.monitor_at + timedelta(seconds=39))
                collected = deadline - timedelta(seconds=1)
                recollect(session, collected)
                receipt = session.review(
                    "activate", session.scope_for("activate"), collected, "synthetic"
                )
                started = deadline + timedelta(seconds=1)
                actual = record_activate(session, receipt, started, outcome="partial")
                self.assertFalse(session.valid_at_start(session.resolve_ref(actual)))
                report_late_loss(
                    session,
                    target,
                    started + timedelta(seconds=1),
                    started + timedelta(seconds=2),
                )
                self.assertFalse(session.valid_at_start(session.resolve_ref(actual)))
                self.assertEqual(
                    session.action_state(monitor_ref(session, target))["ended_at"],
                    (started + timedelta(seconds=1)).isoformat(),
                )


class SHEReturnLossTests(ReturnLossTests):
    topology = "she"


if __name__ == "__main__":
    unittest.main()
