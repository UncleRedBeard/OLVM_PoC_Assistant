"""Regression traces for retained lineage, evidence horizons and scoped recovery."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from live_migration_practice import (
    start_practice,
    complete_practice,
    observe,
    perform,
    values,
    comparison,
)
from live_migration_records import validate_payload
from readiness_model import stamp

NOW = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)


class BoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.complete, cls.at = complete_practice("standalone", NOW)
        cls.start, cls.start_at = start_practice("standalone", NOW)

    def test_alias_and_rollback_of_known_same_owner_history_rejected(self):
        known = self.complete
        data = known.to_dict()
        move = known.migration()
        data["live_migration"]["events"] = [
            e for e in data["live_migration"]["events"] if e["seq"] < move["seq"] - 1
        ]
        monitor = next(
            e for e in data["live_migration"]["events"] if e["kind"] == "action"
        )
        old, new = monitor["id"], move["id"]

        def replace(value):
            if isinstance(value, dict):
                return {k: replace(v) for k, v in value.items()}
            if isinstance(value, list):
                return [replace(v) for v in value]
            return new if value == old else value

        aliased = validate_payload(replace(data), self.at)
        with self.assertRaisesRegex(ValueError, "history|prefix"):
            aliased.retain_attempt_history([known])
        rolled = known.to_dict()
        rolled["live_migration"]["events"] = rolled["live_migration"]["events"][
            : move["seq"]
        ]
        earlier = validate_payload(rolled, self.at)
        with self.assertRaisesRegex(ValueError, "history|prefix"):
            earlier.retain_attempt_history([known])

    def test_unavailable_guest_rows_supersede_old_pass_and_replay(self):
        for check in ("LM07", "LM08", "LM09", "LM10"):
            with self.subTest(check=check):
                s = deepcopy(self.complete)
                at = self.at + timedelta(seconds=1)
                endpoint = (
                    s.seed.plan["guest"]["endpoints"][0]["id"]
                    if check == "LM10"
                    else None
                )
                row = s.current(check, endpoint)
                payload = {
                    k: deepcopy(v)
                    for k, v in row.items()
                    if k not in ("id", "seq", "kind", "at", "origin")
                }
                payload.update(
                    values=None, outcome="unavailable", observed_at=at.isoformat()
                )
                ref = s.append("observe", payload, "synthetic", at)
                self.assertEqual(s.current(check, endpoint)["id"], ref["id"])
                self.assertEqual(s.result(check, endpoint, at)[0], "UNKNOWN")
                self.assertFalse(s.summary(at)["satisfied"])
                replay = validate_payload(s.to_dict(), at)
                self.assertEqual(replay.current(check, endpoint)["id"], ref["id"])
                self.assertFalse(replay.summary(at)["satisfied"])

    def test_review_cannot_outlive_inherited_guest_evidence(self):
        s = deepcopy(self.start)
        expiry = stamp(s.seed.horizon())
        at = expiry - timedelta(seconds=1)
        s.begin_cycle(
            "baseline",
            at,
            stamp(s.upstream.horizon()) - timedelta(seconds=1),
            "synthetic",
        )
        for check in ("LM01", "LM02", "LM03", "LM04"):
            observe(s, check, at)
        receipt = s.review("monitor", s.scope_for("monitor"), at, "synthetic")
        self.assertEqual(s.resolve_ref(receipt)["expires_at"], expiry.isoformat())
        payload = {
            k: deepcopy(v)
            for k, v in s.resolve_ref(receipt).items()
            if k not in ("id", "seq", "kind", "at", "origin")
        }
        payload["expires_at"] = s.horizon()
        with self.assertRaisesRegex(ValueError, "expiry"):
            s.append("review", payload, "synthetic", at)

    def test_monitor_cannot_move_to_peer_before_migration_or_third_host(self):
        for target in ("third-host", self.start.plan["destination_host_id"]):
            s = deepcopy(self.start)
            at = self.start_at
            monitor = perform(s, "monitor", at, outcome="partial")
            action = s.resolve_ref(monitor)
            later = at + timedelta(seconds=1)
            p = {
                k: deepcopy(action[k])
                for k in (
                    "effects",
                    "returned",
                    "details",
                    "evidence_refs",
                    "ended_at",
                    "outcome",
                )
            }
            p["effects"] = [
                dict(
                    kind="placement",
                    resource_id=s.seed.binding["vm_id"],
                    value=target,
                    effective_at=later.isoformat(),
                    observed_at=later.isoformat(),
                    evidence_refs=["Synthetic"],
                )
            ]
            p.update(
                action_ref=monitor,
                previous_report_ref=monitor,
                reported_at=later.isoformat(),
                operation_match=comparison("Same monitor"),
            )
            s.append("action-progress", p, "synthetic", later)
            self.assertFalse(s.active_monitor(monitor, later))
            s.begin_cycle("baseline", later, later + timedelta(minutes=1), "synthetic")
            for c in ("LM01", "LM02", "LM03", "LM04", "LM05"):
                observe(s, c, later)
            self.assertTrue(s.gate("migrate", s.scope_for("migrate"), later))

    def test_probe_cannot_change_host(self):
        s = deepcopy(self.complete)
        at = self.at
        probe = next(a for a in s.actions.values() if a["action"] == "file-probe")
        ref = s.ref(probe["id"])
        p = {
            k: deepcopy(probe[k])
            for k in (
                "effects",
                "returned",
                "details",
                "evidence_refs",
                "ended_at",
                "outcome",
            )
        }
        p["effects"] = [
            dict(
                kind="placement",
                resource_id=probe["scope"]["vm_id"],
                value=s.plan["source_host_id"],
                effective_at=probe["started_at"],
                observed_at=probe["started_at"],
                evidence_refs=["Synthetic"],
            )
        ]
        p.update(
            action_ref=ref,
            previous_report_ref=ref,
            reported_at=at.isoformat(),
            operation_match=comparison("Same probe"),
        )
        s.append("action-progress", p, "synthetic", at)
        self.assertFalse(s.eligible(ref))

    def test_probe_recovery_cannot_exempt_unrelated_subject(self):
        for unrelated in ("migrate", "LM07"):
            s = deepcopy(self.complete)
            at = self.at
            bad = deepcopy(s.current("LM08")["values"])
            bad["storage_probe_values"]["observed_digest"] = "f" * 64
            observe(s, "LM08", at, bad)
            old = bad["probe_ref"]
            other = s.ref(
                s.migration()["id"]
                if unrelated == "migrate"
                else s.current("LM07")["id"]
            )
            issue = s.append(
                "issue",
                dict(
                    subject_refs=[old, other],
                    blocking=True,
                    summary="Probe and unrelated problem",
                    evidence_refs=["Synthetic"],
                ),
                "synthetic",
                at,
            )
            correction = s.append(
                "correction",
                dict(
                    issue_ref=issue,
                    action_refs=[],
                    description="Read-only check",
                    evidence_refs=["Synthetic"],
                ),
                "synthetic",
                at,
            )
            recovery = dict(action_ref=old, issue_ref=issue, correction_ref=correction)
            scope = s.scope_for("file-probe", artifact="new-recovery.txt")
            self.assertFalse(s.recovery_valid(recovery, "file-probe", scope))
            with self.assertRaisesRegex(ValueError, "blocked"):
                s.review("file-probe", scope, at, "synthetic", recovery)

    def test_seed_certificate_contains_real_resolved_preparation_issue(self):
        import storage_network_practice
        from template_vm_practice import complete_practice as template_practice
        from live_migration_adapters import seed_certificate

        original = storage_network_practice.fill_synthetic_stage
        done = []

        def filled(b, at):
            original(b, at)
            if b.stage == "storage-attach" and b.target == "host02" and not done:
                issue = b.record_issue(
                    "storage-attach|P04|host02|vm-data|prepare",
                    "Expected access",
                    "Transient failure",
                    "Synthetic owner",
                    "Synthetic reference",
                    "synthetic",
                    at,
                )
                attempt = dict(
                    proposed_reference="Synthetic",
                    decision="approved",
                    actual_action="Read-only recheck",
                    start=at.isoformat(),
                    end=at.isoformat(),
                    result="successful",
                    changed_dependencies="None",
                )
                b.correct_issue(
                    issue, "Synthetic correction", "synthetic", at, attempt=attempt
                )
                original(b, at)
                b.resolve_issue(issue, at)
                done.append(issue)

        with patch.object(storage_network_practice, "fill_synthetic_stage", filled):
            seed, at = template_practice("standalone", NOW)
        preparation = seed.base.base.b
        self.assertTrue(done)
        self.assertTrue(seed.summary(at)["satisfied"])
        issue = preparation.issues[0]
        expected = {issue["id"]} | {t["id"] for t in issue["transitions"]}
        refs = seed_certificate(seed, at)["dependency_refs"]
        actual = {
            r["id"] for r in refs if r["owner"] == preparation.to_dict()["record_id"]
        }
        self.assertTrue(expected <= actual, expected - actual)

    def test_actual_monitor_started_after_receipt_expiry_stays_unqualified(self):
        s = deepcopy(self.start)
        at = self.start_at
        receipt = s.review("monitor", s.scope_for("monitor"), at, "synthetic")
        late = stamp(s.resolve_ref(receipt)["expires_at"]) + timedelta(seconds=1)
        scope = s.scope_for("monitor")
        ref = s.append(
            "action",
            dict(
                action="monitor",
                receipt_ref=receipt,
                scope=scope,
                request_id="expired-start",
                started_at=late.isoformat(),
                ended_at=None,
                outcome="partial",
                effects=[],
                returned=dict(
                    native_operation_id="monitor-late",
                    vm_id=scope["vm_id"],
                    host_id=scope["host_id"],
                    boot_id=scope["boot_id"],
                ),
                details="Actual late start retained",
                evidence_refs=["Synthetic"],
            ),
            "synthetic",
            late,
        )
        self.assertFalse(s.eligible(ref, ongoing=True))
        self.assertEqual(s.resolve_ref(ref)["started_at"], late.isoformat())

    def test_fresh_source_adapter_probes_do_not_depend_on_expired_seed_guest_cycle(
        self,
    ):
        s = deepcopy(self.start)
        at = stamp(s.seed.horizon()) + timedelta(seconds=1)
        s.begin_cycle("baseline", at, at + timedelta(minutes=3), "synthetic")
        for check in ("LM01", "LM02", "LM03", "LM07", "LM09"):
            observe(s, check, at)
        perform(s, "file-probe", at, artifact="fresh-source.txt")
        at += timedelta(seconds=1)
        observe(s, "LM08", at)
        for ep in s.seed.plan["guest"]["endpoints"]:
            at += timedelta(seconds=1)
            perform(s, "endpoint-probe", at, endpoint=ep["id"])
            at += timedelta(seconds=1)
            observe(s, "LM10", at, endpoint=ep["id"])
        guest_refs = [
            s.ref(r["id"])
            for r in s.observations.values()
            if r["cycle_ref"] == s.cycle_ref
            and r["check"] in ("LM07", "LM08", "LM09", "LM10")
        ]
        observe(
            s,
            "LM04",
            at,
            dict(
                guest_refs=guest_refs,
                identity=comparison("Fresh source identity"),
                boot_id=s.seed.binding["boot_id"],
            ),
        )
        self.assertEqual(s.result("LM04", now=at)[0], "PASS")
        self.assertGreater(stamp(s.review_horizon("monitor")), at)
        monitor = perform(s, "monitor", at, outcome="partial")
        observe(s, "LM05", at)
        self.assertTrue(s.active_monitor(monitor, at))
        self.assertTrue(s.gate("migrate", s.scope_for("migrate"), at))
        self.assertFalse(
            s.gate("migrate", s.scope_for("migrate"), at + timedelta(milliseconds=10))
        )

    def test_reboot_or_guest_loss_cannot_be_healed_by_current_passing_rows(self):
        for kind, value in (("boot", "new-boot"), ("guest", "lost")):
            s = deepcopy(self.complete)
            at = self.at
            move = s.migration()
            ref = s.ref(move["id"])
            p = {
                k: deepcopy(move[k])
                for k in (
                    "effects",
                    "returned",
                    "details",
                    "evidence_refs",
                    "ended_at",
                    "outcome",
                )
            }
            p["effects"].append(
                dict(
                    kind=kind,
                    resource_id=move["scope"]["vm_id"],
                    value=value,
                    effective_at=move["ended_at"],
                    observed_at=move["ended_at"],
                    evidence_refs=["Synthetic"],
                )
            )
            p.update(
                action_ref=ref,
                previous_report_ref=ref,
                reported_at=at.isoformat(),
                operation_match=comparison("Same migration"),
            )
            s.append("action-progress", p, "synthetic", at)
            s.begin_cycle("destination", at, at + timedelta(minutes=1), "synthetic")
            for c in ("LM01", "LM02", "LM03", "LM06", "LM07", "LM09"):
                observe(s, c, at)
            self.assertTrue(s.continuity_broken)
            self.assertFalse(s.summary(at)["satisfied"])

    def test_repeated_history_is_not_counted_as_current_rows(self):
        s = deepcopy(self.start)
        for _ in range(60):
            observe(s, "LM02", self.start_at)
        s.projection_bounds()
        self.assertEqual(
            len([r for r in s.observations.values() if r["check"] == "LM02"]), 61
        )

    def test_unavailable_endpoint_subject_is_independent_and_owner_scope_blocks_all(
        self,
    ):
        import template_vm_practice
        from live_migration_model import LiveMigrationSession
        from live_migration_practice import practice_plan

        original = template_vm_practice.practice_plan

        def two_endpoints(base):
            plan = original(base)
            extra = deepcopy(plan["guest"]["endpoints"][0])
            extra["id"] = "endpoint02"
            plan["guest"]["endpoints"].append(extra)
            return plan

        with patch.object(template_vm_practice, "practice_plan", two_endpoints):
            seed, at = template_vm_practice.complete_practice("standalone", NOW)
        s = LiveMigrationSession.from_template(seed, at)
        s.append("plan", practice_plan(s), "synthetic", at)
        s.begin_cycle("baseline", at, at + timedelta(minutes=2), "synthetic")
        for c in ("LM01", "LM02", "LM03", "LM07", "LM09"):
            observe(s, c, at)
        refs = {}
        for ep in s.seed.plan["guest"]["endpoints"]:
            at += timedelta(seconds=1)
            refs[ep["id"]] = perform(s, "endpoint-probe", at, endpoint=ep["id"])
            at += timedelta(seconds=1)
            observe(s, "LM10", at, endpoint=ep["id"])
        row = s.current("LM10", "endpoint01")
        p = {
            k: deepcopy(v)
            for k, v in row.items()
            if k not in ("id", "seq", "kind", "at", "origin")
        }
        p.update(
            values=None,
            outcome="unavailable",
            subject=refs["endpoint01"],
            observed_at=at.isoformat(),
        )
        s.append("observe", p, "synthetic", at)
        self.assertEqual(s.result("LM10", "endpoint01", at)[0], "UNKNOWN")
        self.assertEqual(s.result("LM10", "endpoint02", at)[0], "PASS")
        p["subject"] = s.ref(s.owner)
        s.append("observe", p, "synthetic", at)
        self.assertEqual(s.result("LM10", "endpoint02", at)[0], "UNKNOWN")

    def test_monitor_late_source_corroboration_preserves_qualified_migration(self):
        s = deepcopy(self.complete)
        at = self.at
        monitor = next(a for a in s.actions.values() if a["action"] == "monitor")
        ref = s.ref(monitor["id"])
        move = s.migration()
        old = s.operation_state(ref)["report"]
        p = {
            k: deepcopy(old[k])
            for k in (
                "effects",
                "returned",
                "details",
                "evidence_refs",
                "ended_at",
                "outcome",
            )
        }
        p["effects"] = [
            dict(
                kind="placement",
                resource_id=move["scope"]["vm_id"],
                value=host,
                effective_at=instant,
                observed_at=instant,
                evidence_refs=["Synthetic corroboration"],
            )
            for host, instant in (
                (move["scope"]["host_id"], monitor["started_at"]),
                (move["scope"]["destination_host_id"], move["ended_at"]),
            )
        ]
        p.update(
            action_ref=ref,
            previous_report_ref=s.ref(old["id"]),
            reported_at=at.isoformat(),
            operation_match=comparison("Same monitor"),
        )
        s.append("action-progress", p, "synthetic", at)
        self.assertTrue(s.eligible(ref))
        self.assertTrue(s.eligible(s.ref(move["id"])))
        self.assertTrue(s.summary(at)["satisfied"], s.summary(at)["blockers"])

    def test_no_plan_unreviewed_attempt_still_binds_immutable_vm_lineage(self):
        from live_migration_model import LiveMigrationSession
        from template_vm_records import validate_payload as seed_validate

        s = LiveMigrationSession.from_template(self.start.seed, self.start_at)
        scope = deepcopy(self.start.scope_for("migrate"))
        scope["protocol_ref"] = None
        s.append(
            "action",
            dict(
                action="migrate",
                receipt_ref=None,
                scope=scope,
                request_id="unreviewed",
                started_at=self.start_at.isoformat(),
                ended_at=None,
                outcome="unknown",
                effects=[],
                returned=dict(
                    native_operation_id=None, vm_id=None, host_id=None, boot_id=None
                ),
                details="Actual unreviewed attempt",
                evidence_refs=["Synthetic"],
            ),
            "synthetic",
            self.start_at,
        )
        original = s.seed.to_dict()
        owner = original["record_id"]

        def rename(v):
            if isinstance(v, dict):
                return {k: rename(x) for k, x in v.items()}
            if isinstance(v, list):
                return [rename(x) for x in v]
            return "new-seed-owner" if v == owner else v

        seed = seed_validate(rename(original), self.start_at)
        with self.assertRaisesRegex(ValueError, "lineage"):
            LiveMigrationSession.from_template(seed, self.start_at, retained=[s])
