"""Independent regressions for reported effects, chronology and retained lineage."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

from host_maintenance_catalog import PAYLOADS
from host_maintenance_model import HostMaintenanceSession
from host_maintenance_practice import (
    cmp,
    effect,
    observe,
    perform,
    refresh_phase,
    start_practice,
    status,
)
from live_migration_records import validate_payload as validate_migration


def payload_of(event, kind):
    return {key: deepcopy(event[key]) for key in PAYLOADS[kind]}


def record_entry(session, start, extra_effects=(), outcome="succeeded"):
    """Record real public reviews/reports, including the exact expected child."""
    scope = session.scope_for("enter")
    receipt = session.review("enter", scope, start, "synthetic")
    end = start + timedelta(seconds=2)
    effects = deepcopy(list(extra_effects))
    if outcome == "succeeded":
        effects.append(
            effect("host-mode", scope["selected_host_id"], "Maintenance", end)
        )
        if session.plan["engine"]:
            effects.append(effect("local-ha", scope["selected_host_id"], "true", end))
    ref = session.append(
        "action",
        dict(
            action="enter",
            receipt_ref=receipt,
            scope=scope,
            request_id="review-regression-entry",
            started_at=start.isoformat(),
            ended_at=end.isoformat(),
            outcome=outcome,
            returned=dict(
                native_operation_id="review-regression-entry-operation",
                host_id=scope["selected_host_id"],
                vm_id=None,
                boot_id=None,
                terminal_state="Maintenance" if outcome == "succeeded" else "Up",
            ),
            effects=effects,
            details="Synthetic actual native report, independently qualified",
            evidence_refs=["Synthetic report"],
        ),
        "synthetic",
        end,
    )
    if outcome == "succeeded":
        for vm_id, workload in session.expected_movers(
            session.resolve_ref(ref)
        ).items():
            session.append(
                "evacuation-report",
                dict(
                    entry_ref=ref,
                    previous_report_ref=None,
                    vm_id=vm_id,
                    native_operation_id="review-regression-child-" + workload["role"],
                    started_at=start.isoformat(),
                    ended_at=end.isoformat(),
                    outcome="succeeded",
                    terminal_host_id=scope["peer_host_id"],
                    boot_id=workload["boot_id"],
                    effects=[effect("placement", vm_id, scope["peer_host_id"], end)],
                    operation_match=cmp(),
                    evidence_refs=["Synthetic attributed child"],
                ),
                "synthetic",
                end,
            )
    return ref, end


def record_probe(session, start, effects):
    scope = session.scope_for("file-probe", artifact="review-regression-artifact")
    receipt = session.review("file-probe", scope, start, "synthetic")
    end = start + timedelta(seconds=2)
    return session.append(
        "action",
        dict(
            action="file-probe",
            receipt_ref=receipt,
            scope=scope,
            request_id="review-regression-probe",
            started_at=start.isoformat(),
            ended_at=end.isoformat(),
            outcome="succeeded",
            returned=dict(
                native_operation_id="review-regression-probe-operation",
                host_id=scope["source_host_id"],
                vm_id=scope["vm_id"],
                boot_id=scope["boot_id"],
                terminal_state="completed",
            ),
            effects=deepcopy(effects),
            details="Synthetic probe report with actual effects retained",
            evidence_refs=["Synthetic report"],
        ),
        "synthetic",
        end,
    )


class IndependentReviewTests(unittest.TestCase):
    topology = "standalone"

    @classmethod
    def setUpClass(cls):
        cls.base, cls.at = start_practice(
            cls.topology, datetime(2026, 1, 1, tzinfo=timezone.utc)
        )
        for target in ("test", "manager"):
            perform(cls.base, "monitor", cls.at, target=target, outcome="partial")
        observe(cls.base, "HM06", cls.at)
        for target in ("test", "manager"):
            status(cls.base, target, cls.at + timedelta(seconds=10))
        cls.start = cls.at + timedelta(seconds=20)

        cls.entered = deepcopy(cls.base)
        cls.entry_ref, cls.end = record_entry(cls.entered, cls.start)
        if not cls.entered.qualified(cls.entry_ref):
            raise AssertionError("Ordinary positive entry fixture must qualify.")

        cls.failed = deepcopy(cls.base)
        cls.failed_ref, _ = record_entry(cls.failed, cls.start, outcome="failed")

        cls.probe_base = deepcopy(cls.base)
        for check in ("HM09", "HM10"):
            observe(cls.probe_base, check, cls.at + timedelta(seconds=11))

    def test_initial_same_instant_contradiction_never_qualifies_entry(self):
        session = deepcopy(self.base)
        selected = session.plan["selected_host_id"]
        contradictory = effect("host-mode", selected, "Up", self.end)
        ref, _ = record_entry(session, self.start, [contradictory])

        self.assertTrue(session.valid_at_start(session.resolve_ref(ref)))
        state = session.action_state(ref)
        self.assertEqual(state["outcome"], "succeeded")
        self.assertEqual(
            len(state["reports"][0]["effects"]), 2 + int(bool(session.plan["engine"]))
        )
        self.assertFalse(
            session.qualified(ref),
            "Contradictory initial effects must not become a qualified terminal result",
        )

    def test_entry_cannot_hide_a_peer_maintenance_cycle_inside_its_effects(self):
        session = deepcopy(self.base)
        peer = session.plan["peer_host_id"]
        extra = [
            effect("host-mode", peer, "Maintenance", self.start + timedelta(seconds=1)),
            effect("host-mode", peer, "Up", self.end),
        ]
        ref, _ = record_entry(session, self.start, extra)

        self.assertTrue(session.valid_at_start(session.resolve_ref(ref)))
        self.assertEqual(session.host_states[peer], "Up")
        self.assertEqual(
            len(session.action_state(ref)["reports"][0]["effects"]),
            3 + int(bool(session.plan["engine"])),
        )
        self.assertFalse(
            session.qualified(ref),
            "A healthy final peer state does not authorize its extra native mutation",
        )

    def test_file_probe_with_no_native_mutation_remains_qualified(self):
        session = deepcopy(self.probe_base)
        ref = record_probe(session, self.start, [])
        self.assertTrue(session.qualified(ref))

    def test_file_probe_cannot_disguise_host_or_ha_mutations(self):
        cases = (
            ("host-mode", self.base.plan["selected_host_id"], "Maintenance", "Up"),
            ("local-ha", self.base.plan["peer_host_id"], "true", "false"),
            ("global-ha", self.base.plan["context"]["engine_id"], "true", "false"),
        )
        for kind, resource, changed, restored in cases:
            with self.subTest(effect=kind):
                session = deepcopy(self.probe_base)
                effects = [
                    effect(kind, resource, changed, self.start + timedelta(seconds=1)),
                    effect(kind, resource, restored, self.end),
                ]
                ref = record_probe(session, self.start, effects)

                self.assertTrue(session.valid_at_start(session.resolve_ref(ref)))
                self.assertEqual(session.action_state(ref)["outcome"], "succeeded")
                self.assertEqual(session.resolve_ref(ref)["effects"], effects)
                self.assertFalse(
                    session.qualified(ref),
                    "A file probe cannot authorize a host or HA mutation",
                )

    def test_late_baseline_inventory_does_not_undo_later_observed_evacuation(self):
        session = deepcopy(self.entered)
        old_inventory = payload_of(self.base.current("HM02"), "observe")
        prior_position = deepcopy(session.positions)
        prior_generation = session.generation
        self.assertFalse(session.continuity_broken)

        ref = session.append(
            "observe", old_inventory, "synthetic", self.end + timedelta(seconds=1)
        )

        self.assertEqual(session.positions, prior_position)
        self.assertEqual(session.generation, prior_generation)
        self.assertFalse(session.continuity_broken)
        self.assertEqual(
            session.assess(session.resolve_ref(ref), self.end + timedelta(seconds=1))[
                "status"
            ],
            "STALE",
        )
        self.assertEqual(session.resolve_ref(ref)["values"], old_inventory["values"])

    def test_fresh_healthy_inventory_does_not_erase_failed_entry(self):
        session = deepcopy(self.failed)
        old_report = deepcopy(session.resolve_ref(self.failed_ref))
        healthy = payload_of(self.base.current("HM02"), "observe")
        after = self.end + timedelta(seconds=1)
        healthy["observed_at"] = after.isoformat()
        session.append("observe", healthy, "synthetic", after)

        self.assertEqual(session.resolve_ref(self.failed_ref), old_report)
        self.assertEqual(session.action_state(self.failed_ref)["outcome"], "failed")
        self.assertFalse(session.qualified(self.failed_ref))
        with self.assertRaises(ValueError):
            session.begin_cycle(
                "maintenance", after, after + timedelta(minutes=1), "synthetic"
            )

    def test_retained_failed_attempt_prevents_new_empty_envelope(self):
        before = self.failed.to_dict()
        with self.assertRaisesRegex(ValueError, "attempt"):
            HostMaintenanceSession.from_migration(
                self.failed.seed,
                self.end + timedelta(seconds=1),
                retained=[self.failed],
            )
        self.assertEqual(self.failed.to_dict(), before)

    def test_new_schema7_owner_cannot_reset_same_vm_lineage_attempt(self):
        data = self.failed.seed.to_dict()
        old_owner = data["record_id"]
        new_owner = "review-regression-new-migration-owner"

        def rename_owner(value):
            if isinstance(value, dict):
                return {key: rename_owner(item) for key, item in value.items()}
            if isinstance(value, list):
                return [rename_owner(item) for item in value]
            return new_owner if value == old_owner else value

        renamed = validate_migration(rename_owner(data), self.at)
        self.assertNotEqual(renamed.owner, self.failed.seed.owner)
        self.assertEqual(
            renamed.seed.binding["vm_id"], self.failed.template.binding["vm_id"]
        )
        with self.assertRaisesRegex(ValueError, "attempt"):
            HostMaintenanceSession.from_migration(
                renamed,
                self.end + timedelta(seconds=1),
                retained=[self.failed.to_dict()],
            )


class SHEIndependentReviewTests(IndependentReviewTests):
    topology = "she"

    def test_late_old_engine_protection_does_not_undo_attributed_evacuation(self):
        session = deepcopy(self.entered)
        old = payload_of(self.base.current("HM04"), "observe")
        engine = session.plan["engine"]["vm_id"]
        self.assertEqual(session.positions[engine], session.plan["peer_host_id"])
        prior_generation = session.generation
        ref = session.append(
            "observe", old, "synthetic", self.end + timedelta(seconds=1)
        )
        self.assertEqual(session.positions[engine], session.plan["peer_host_id"])
        self.assertEqual(session.generation, prior_generation)
        self.assertFalse(session.continuity_broken)
        self.assertEqual(session.resolve_ref(ref)["values"], old["values"])


class EngineFactHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, cls.at = start_practice(
            "she", datetime(2026, 1, 1, tzinfo=timezone.utc)
        )

    def _assert_retained_engine_fact(self, field, value):
        session = deepcopy(self.base)
        healthy = deepcopy(session.current("HM04")["values"])
        changed = deepcopy(healthy)
        changed["engine"][field] = value
        failed_at = self.at + timedelta(seconds=1)
        failed = observe(session, "HM04", failed_at, changed)
        self.assertNotEqual(
            session.assess(session.resolve_ref(failed), failed_at)["status"], "PASS"
        )

        after = self.at + timedelta(seconds=2)
        fresh = observe(session, "HM04", after, healthy)
        self.assertEqual(session.current("HM04")["id"], fresh["id"])
        self.assertEqual(session.resolve_ref(failed)["values"], changed)
        self.assertTrue(
            session.continuity_broken,
            "A later original-identity report cannot erase an observed Engine break",
        )
        self.assertTrue(session.history_blockers(after))
        with self.assertRaises(ValueError):
            session.review(
                "monitor",
                session.scope_for("monitor", target="manager"),
                after,
                "synthetic",
            )

    def test_hm04_engine_reboot_remains_after_later_healthy_observation(self):
        self._assert_retained_engine_fact("boot_id", "unexpected-engine-reboot")

    def test_hm04_unplanned_engine_move_remains_after_later_healthy_observation(self):
        self._assert_retained_engine_fact("host_id", self.base.plan["peer_host_id"])


class MaintenanceReopenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entered = {}
        for topology in ("standalone", "she"):
            session, at = start_practice(
                topology, datetime(2026, 1, 1, tzinfo=timezone.utc)
            )
            for target in ("test", "manager"):
                perform(session, "monitor", at, target=target, outcome="partial")
            observe(session, "HM06", at)
            for target in ("test", "manager"):
                status(session, target, at + timedelta(seconds=10))
            entry, end = record_entry(session, at + timedelta(seconds=20))
            at = refresh_phase(session, "maintenance", end + timedelta(seconds=1))
            cls.entered[topology] = session, entry, at

    def test_reopen_in_maintenance_preserves_entry_and_requires_fresh_safety_facts(
        self,
    ):
        for topology, (source, entry, at) in self.entered.items():
            with self.subTest(topology=topology):
                session = deepcopy(source)
                historical = deepcopy(session.current("HM07"))
                entry_state = deepcopy(session.action_state(entry))
                original_seed = session.to_dict()["base"]
                reopened = at + timedelta(seconds=1)
                session.reopen("synthetic", reopened)
                self.assertEqual(session.action_state(entry), entry_state)
                self.assertEqual(session.to_dict()["base"], original_seed)
                self.assertEqual(session.current("HM07"), historical)
                self.assertEqual(session.assess(historical, reopened)["status"], "PASS")
                self.assertEqual(
                    session.result("HM04", now=reopened)["status"], "STALE"
                )
                with self.assertRaises(ValueError):
                    session.review(
                        "activate", session.scope_for("activate"), reopened, "synthetic"
                    )

                fresh = reopened + timedelta(seconds=1)
                refresh_phase(session, "maintenance", fresh)
                self.assertEqual(
                    session.gate("activate", session.scope_for("activate"), fresh), []
                )
                session.review(
                    "activate", session.scope_for("activate"), fresh, "synthetic"
                )
                self.assertEqual(session.action_refs("enter"), [entry])
                self.assertEqual(session.action_refs("activate"), [])
                self.assertEqual(
                    session.resolve_ref(session.ref(historical["id"])), historical
                )


if __name__ == "__main__":
    unittest.main()
