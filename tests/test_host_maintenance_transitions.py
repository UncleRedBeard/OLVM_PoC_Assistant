"""Both-topology transition, child attribution and normal-return boundaries."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from host_maintenance_catalog import PAYLOADS
from host_maintenance_practice import (
    start_practice,
    perform,
    observe,
    status,
    stop_monitor,
    refresh_phase,
    effect,
    cmp,
)
from test_host_maintenance_review import record_entry


class TransitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ready = {}
        cls.entered = {}
        for topology in ("standalone", "she"):
            s, at = start_practice(topology, datetime(2026, 1, 1, tzinfo=timezone.utc))
            for target in ("test", "manager"):
                perform(s, "monitor", at, target=target, outcome="partial")
            observe(s, "HM06", at)
            for target in ("test", "manager"):
                status(s, target, at + timedelta(seconds=10))
            cls.ready[topology] = s, at
            entered = deepcopy(s)
            entry, end = record_entry(entered, at + timedelta(seconds=20))
            refresh_phase(entered, "maintenance", end + timedelta(seconds=1))
            cls.entered[topology] = entered, entry, end

    def test_capacity_and_eligibility_fail_closed_for_both_topologies(self):
        for topology, (source, at) in self.ready.items():
            for field in ("capacity", "eligibility", "path", "source_qualification"):
                with self.subTest(topology=topology, field=field):
                    s = deepcopy(source)
                    values = deepcopy(s.current("HM03")["values"])
                    values[field]["result"] = "mismatch"
                    observe(s, "HM03", at + timedelta(seconds=11), values)
                    with self.assertRaises(ValueError):
                        s.review(
                            "enter",
                            s.scope_for("enter"),
                            at + timedelta(seconds=12),
                            "synthetic",
                        )

    def test_failed_or_unknown_child_prevents_normal_maintenance_phase(self):
        for topology, (source, at) in self.ready.items():
            for outcome in ("failed", "unknown"):
                with self.subTest(topology=topology, outcome=outcome):
                    s = deepcopy(source)
                    start = at + timedelta(seconds=20)
                    entry = perform(s, "enter", start, duration=2)
                    vm = next(iter(s.expected_movers(s.resolve_ref(entry)).values()))
                    end = start + timedelta(seconds=2)
                    s.append(
                        "evacuation-report",
                        dict(
                            entry_ref=entry,
                            previous_report_ref=None,
                            vm_id=vm["vm_id"],
                            native_operation_id="uncertain-child",
                            started_at=start.isoformat(),
                            ended_at=end.isoformat() if outcome == "failed" else None,
                            outcome=outcome,
                            terminal_host_id=None,
                            boot_id=vm["boot_id"],
                            effects=[],
                            operation_match=cmp(),
                            evidence_refs=["Synthetic unresolved evacuation"],
                        ),
                        "synthetic",
                        end,
                    )
                    self.assertFalse(s.qualified(entry))
                    self.assertFalse(s.normal_return_allowed(end))
                    with self.assertRaises(ValueError):
                        s.begin_cycle(
                            "maintenance",
                            end + timedelta(seconds=1),
                            end + timedelta(minutes=2),
                            "synthetic",
                        )

    def test_partial_entry_and_children_resolve_as_same_executions(self):
        for topology, (source, at) in self.ready.items():
            with self.subTest(topology=topology):
                s = deepcopy(source)
                start = at + timedelta(seconds=20)
                entry = perform(s, "enter", start, outcome="partial")
                original = s.resolve_ref(entry)
                partials = []
                for vm in s.expected_movers(original).values():
                    payload = dict(
                        entry_ref=entry,
                        previous_report_ref=None,
                        vm_id=vm["vm_id"],
                        native_operation_id="child-" + vm["role"],
                        started_at=start.isoformat(),
                        ended_at=None,
                        outcome="partial",
                        terminal_host_id=None,
                        boot_id=vm["boot_id"],
                        effects=[],
                        operation_match=cmp(),
                        evidence_refs=["Initial placement remains in inventory"],
                    )
                    ref = s.append("evacuation-report", payload, "synthetic", start)
                    partials.append((ref, payload))
                self.assertFalse(s.qualified(entry))
                end = start + timedelta(seconds=2)
                for ref, payload in partials:
                    update = deepcopy(payload)
                    update.update(
                        previous_report_ref=ref,
                        ended_at=end.isoformat(),
                        outcome="succeeded",
                        terminal_host_id=s.plan["peer_host_id"],
                        effects=[
                            effect(
                                "placement",
                                payload["vm_id"],
                                s.plan["peer_host_id"],
                                end,
                            )
                        ],
                    )
                    s.append("evacuation-report", update, "synthetic", end)
                returned = deepcopy(original["returned"])
                returned["terminal_state"] = "Maintenance"
                effects = [
                    effect("host-mode", s.plan["selected_host_id"], "Maintenance", end)
                ]
                if s.plan["engine"]:
                    effects.append(
                        effect("local-ha", s.plan["selected_host_id"], "true", end)
                    )
                s.append(
                    "action-progress",
                    dict(
                        action_ref=entry,
                        previous_report_ref=entry,
                        reported_at=end.isoformat(),
                        ended_at=end.isoformat(),
                        outcome="succeeded",
                        returned=returned,
                        effects=effects,
                        operation_match=cmp(),
                        details="Same original execution",
                        evidence_refs=["Synthetic final report"],
                    ),
                    "synthetic",
                    end,
                )
                self.assertTrue(s.qualified(entry))
                self.assertEqual(len(s.action_refs("enter")), 1)
                self.assertEqual(s.action_refs("migrate-test"), [])
                self.assertTrue(
                    all(s.positions[vm] == s.plan["peer_host_id"] for vm in s.positions)
                )

    def test_conflicting_terminal_end_is_retained_and_blocks_qualification(self):
        for topology, (source, entry, end) in self.entered.items():
            with self.subTest(topology=topology):
                s = deepcopy(source)
                old = s.resolve_ref(entry)
                returned = deepcopy(old["returned"])
                s.append(
                    "action-progress",
                    dict(
                        action_ref=entry,
                        previous_report_ref=entry,
                        reported_at=(end + timedelta(seconds=2)).isoformat(),
                        ended_at=(end + timedelta(seconds=1)).isoformat(),
                        outcome="succeeded",
                        returned=returned,
                        effects=deepcopy(old["effects"]),
                        operation_match=cmp(),
                        details="Contradictory actual end",
                        evidence_refs=["Retained conflicting evidence"],
                    ),
                    "synthetic",
                    end + timedelta(seconds=2),
                )
                state = s.action_state(entry)
                self.assertTrue(state["conflicts"])
                self.assertNotEqual(
                    state["latest"]["ended_at"], state["report"]["ended_at"]
                )
                self.assertFalse(s.qualified(entry))

    def test_late_unknown_equal_before_after_change_preserves_actual_start_rule(self):
        for topology, (source, entry, end) in self.entered.items():
            start = source.resolve_ref(entry)["started_at"]
            from readiness_model import stamp

            for offset, expected in ((None, False), (-1, False), (0, False), (1, True)):
                with self.subTest(topology=topology, offset=offset):
                    s = deepcopy(source)
                    s.append(
                        "change",
                        dict(
                            targets=[s.plan_ref],
                            effective_at=(
                                None
                                if offset is None
                                else (
                                    stamp(start) + timedelta(seconds=offset)
                                ).isoformat()
                            ),
                            reason="Late prerequisite change",
                            evidence_refs=["Synthetic effective time"],
                        ),
                        "synthetic",
                        end + timedelta(seconds=2),
                    )
                    self.assertEqual(s.valid_at_start(s.resolve_ref(entry)), expected)
                    self.assertTrue(s.needs_cycle)

    def test_unknown_loss_timing_does_not_authorize_normal_return(self):
        for topology, (source, entry, end) in self.entered.items():
            with self.subTest(topology=topology):
                s = deepcopy(source)
                status(s, "test", end + timedelta(seconds=2), "unknown")
                self.assertFalse(s.normal_return_allowed(end + timedelta(seconds=3)))
                self.assertFalse(s.qualified(entry))

    def test_expired_observation_budget_allows_only_narrow_normal_return(self):
        for topology, (source, entry, end) in self.entered.items():
            with self.subTest(topology=topology):
                s = deepcopy(source)
                deadline = max(s.monitor_deadline(r) for r in s.action_refs("monitor"))
                now = deadline + timedelta(seconds=1)
                self.assertTrue(s.normal_return_allowed(now))
                self.assertTrue(s.history_blockers(now))
                self.assertFalse(
                    s.history_blockers(
                        now, action="activate", projection="normal-return"
                    )
                )

    def test_actual_manager_loss_blocks_even_with_known_monitor_only_loss(self):
        for topology, (source, entry, end) in self.entered.items():
            with self.subTest(topology=topology):
                s = deepcopy(source)
                at = end + timedelta(seconds=2)
                stop_monitor(s, "test", at)
                at = refresh_phase(s, "maintenance", at + timedelta(seconds=1))
                values = deepcopy(s.current("HM04")["values"])
                values["manager"]["result"] = "mismatch"
                observe(s, "HM04", at, values)
                with self.assertRaises(ValueError):
                    s.review("activate", s.scope_for("activate"), at, "synthetic")


if __name__ == "__main__":
    unittest.main()
