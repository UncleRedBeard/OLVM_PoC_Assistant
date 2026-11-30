"""Accepted refresh and SHE edge cases requested by the Task15 review."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

from deployment_model import DeploymentSession
from deployment_practice import practice_choices, observe_practice, refresh_preparation
from preparation_model import synthetic_preparation, fill_synthetic_stage
from storage_network_model import StorageNetworkSession
from storage_network_catalog import CHECKS, P04_KEYS
from storage_network_practice import practice_plan as storage_plan
from storage_network_practice import observe as storage_observe
from template_vm_practice import complete_practice as template_practice
from live_migration_model import LiveMigrationSession
from live_migration_records import check_bounds, validate_payload
from live_migration_practice import (
    practice_plan,
    start_practice,
    complete_practice,
    perform,
    observe,
    comparison,
)
from readiness_model import stamp

NOW = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)


def prepared_standalone_storage():
    """Collect each needed stage once; preserve every event and snapshot.

    Host enrollment and pre-attachment checks precede native actions. Actual
    deployment and domain access evidence still follows the relevant actions.
    This is a new legitimate history, not a shortened copy of a large record.
    """
    preparation = synthetic_preparation("standalone", NOW)
    deployment = DeploymentSession.from_b(preparation, NOW)
    deployment.configure_choices(practice_choices(), "synthetic", NOW)
    at = NOW
    for action, target in (
        ("standalone-setup", "engine"),
        ("host-enroll", "host01"),
        ("host-enroll", "host02"),
    ):
        if action == "host-enroll":
            refresh_preparation(deployment, "host-enroll", target, at)
        receipt = deployment.capture_review(
            action, target, "Synthetic reviewer", "Practice only", "synthetic", at
        )
        end = at + timedelta(seconds=1)
        deployment.record_action(
            action,
            target,
            receipt,
            "completed",
            at.isoformat(),
            end.isoformat(),
            "Synthetic " + target,
            "Practice only",
            "synthetic",
            end,
        )
        at = end + timedelta(seconds=1)
        keys = (
            ["E01|engine", "E02|placement"] if target == "engine" else ["E03|" + target]
        )
        for key in keys:
            observe_practice(deployment, key, at)
    preparation = deepcopy(deployment.b)
    for host in ("host01", "host02"):
        preparation.select_stage("storage-attach", host, "vm-data")
        fill_synthetic_stage(preparation, at)
    deployment.sync_b(preparation, "synthetic", at)
    for key in ("E01|engine", "E02|placement", "E03|host01", "E03|host02"):
        observe_practice(deployment, key, at)
    if not deployment.summary(at)["verified"]:
        raise AssertionError(deployment.summary(at)["blockers"])
    plan = storage_plan(deployment)
    plan["storage"]["mode"] = "existing"
    storage = StorageNetworkSession.from_deployment(deployment, at)
    storage.configure(plan, "synthetic", at)
    for key in ("SN01", *P04_KEYS):
        storage_observe(storage, key, at)
    storage.existing_state(
        "Synthetic qualified existing-state inspection",
        "Practice without fabricated creation",
        "synthetic",
        at,
    )
    for key in CHECKS:
        if key != "SN01":
            storage_observe(storage, key, at)
    if not storage.summary(at)["satisfied"]:
        raise AssertionError(storage.summary(at)["blockers"])
    return storage, at


class UpstreamRefreshEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        storage, at = prepared_standalone_storage()
        # Replace only the fixture's storage factory. All schema6 operations,
        # summaries, certificates and schema7 replay use real implementations.
        with patch(
            "template_vm_practice.complete_storage_practice",
            return_value=(storage, at),
        ):
            cls.seed, cls.at = template_practice("standalone", NOW)

    def test_storage_suffix_replays_with_exact_owner_history_and_counts(self):
        from live_migration_adapters import reference_inventory
        from live_migration_records import counts
        from storage_network_model import digest

        session = LiveMigrationSession.from_template(self.seed, self.at)
        before = session.to_dict()
        storage = deepcopy(session.upstream)
        previous = storage.to_dict()
        storage.invalidate(["SN02"], None, "Practice change", "synthetic", self.at)
        incoming = storage.to_dict()
        owner_collision = deepcopy(incoming)
        owner_collision["storage_networking"]["events"][-1]["id"] = self.seed.owner
        with self.assertRaisesRegex(ValueError, "collides"):
            session.append(
                "upstream-refresh", dict(record=owner_collision), "synthetic", self.at
            )
        self.assertEqual(session.to_dict(), before)
        last = incoming["storage_networking"]["events"][-1]
        session.append("upstream-refresh", dict(record=incoming), "synthetic", self.at)
        saved = session.to_dict()
        payload = saved["live_migration"]["events"][-1]["payload"]
        self.assertEqual(
            payload,
            dict(
                events=[last],
                previous_digest=digest(previous),
                new_digest=digest(incoming),
            ),
        )
        self.assertEqual(counts(saved)["events"] - counts(before)["events"], 2)
        self.assertEqual(counts(saved)["observations"], counts(before)["observations"])
        inventory = reference_inventory(saved)
        self.assertEqual(inventory[(incoming["record_id"], last["id"])], last)
        self.assertNotIn((session.owner, last["id"]), inventory)
        replay = validate_payload(saved, self.at)
        self.assertEqual(replay.to_dict(), saved)
        self.assertEqual(replay.upstream.to_dict(), incoming)
        self.assertTrue(replay.needs_cycle)
        # The original representation still replays without rewriting saved bytes.
        historical = deepcopy(saved)
        historical["live_migration"]["events"][-1]["payload"] = dict(record=incoming)
        replay = validate_payload(historical, self.at)
        self.assertEqual(replay.to_dict(), historical)
        self.assertEqual(replay.upstream.to_dict(), incoming)
        for key in ("previous_digest", "new_digest"):
            altered = deepcopy(saved)
            altered["live_migration"]["events"][-1]["payload"][key] = "0" * 64
            with self.assertRaisesRegex(ValueError, "exact storage"):
                validate_payload(altered, self.at)
        for mutate in (
            lambda d: d.update(record_id="other-owner"),
            lambda d: d["storage_networking"]["events"].pop(0),
            lambda d: d["storage_networking"]["events"][0].update(origin="changed"),
        ):
            changed = deepcopy(incoming)
            mutate(changed)
            with self.assertRaises(ValueError):
                session.append(
                    "upstream-refresh", dict(record=changed), "synthetic", self.at
                )
            self.assertEqual(session.to_dict(), saved)

    def test_accepted_refresh_retains_history_and_distinguishes_effect_time(self):
        self.assertTrue(self.seed.summary(self.at)["satisfied"])
        original_seed = self.seed.to_dict()
        original_upstream = self.seed.base.to_dict()
        original_events = original_upstream["storage_networking"]["events"]
        start = next(
            a for a in self.seed.actions.values() if a["action"] == "start-test-vm"
        )
        for offset in (None, -1, 0, 1):
            with self.subTest(effective_offset_seconds=offset):
                session = LiveMigrationSession.from_template(self.seed, self.at)
                session.append("plan", practice_plan(session), "synthetic", self.at)
                session.begin_cycle(
                    "baseline", self.at, self.at + timedelta(minutes=5), "synthetic"
                )
                for check in ("LM01", "LM02", "LM03", "LM04"):
                    observe(session, check, self.at)
                self.assertEqual(session.result("LM01", now=self.at)[0], "PASS")
                upstream = deepcopy(session.upstream)
                supplied = self.at + timedelta(seconds=4)
                effective = (
                    None
                    if offset is None
                    else (
                        stamp(start["started_at"]) + timedelta(seconds=offset)
                    ).isoformat()
                )
                upstream.invalidate(
                    ["SN02"],
                    effective,
                    "Synthetic disclosed change",
                    "synthetic",
                    supplied,
                )
                ref = session.append(
                    "upstream-refresh",
                    dict(record=upstream.to_dict()),
                    "synthetic",
                    supplied,
                )
                self.assertEqual(session.upstream_ref, ref)
                self.assertEqual(session.upstream.to_dict(), upstream.to_dict())
                self.assertEqual(
                    upstream.to_dict()["storage_networking"]["events"][
                        : len(original_events)
                    ],
                    original_events,
                )
                self.assertTrue(session.needs_cycle)
                self.assertNotEqual(session.result("LM01", now=supplied)[0], "PASS")
                self.assertEqual(bool(session.ancestry_blockers), offset != 1)
                self.assertFalse(session.summary(supplied)["satisfied"])
                self.assertEqual(session.to_dict()["base"], original_seed)
                check_bounds(session.to_dict())
                replay = validate_payload(session.to_dict(), supplied)
                self.assertEqual(replay.to_dict(), session.to_dict())
                self.assertEqual(replay.ancestry_blockers, session.ancestry_blockers)
                self.assertEqual(replay.upstream_ref, ref)
                self.assertEqual(replay.upstream.to_dict(), upstream.to_dict())
                self.assertTrue(replay.needs_cycle)
                self.assertEqual(replay.summary(supplied), session.summary(supplied))

    def test_later_refresh_accepts_current_rechecks_without_rewriting_seed(self):
        session = LiveMigrationSession.from_template(self.seed, self.at)
        session.append("plan", practice_plan(session), "synthetic", self.at)
        before = session.to_dict()["base"]
        upstream = deepcopy(session.upstream)
        changed = self.at + timedelta(seconds=1)
        fresh = self.at + timedelta(seconds=4)
        upstream.invalidate(
            ["SN02"],
            changed.isoformat(),
            "Synthetic later change",
            "synthetic",
            changed,
        )
        storage_observe(upstream, "SN02", fresh)
        self.assertTrue(upstream.summary(fresh)["satisfied"])
        session.append(
            "upstream-refresh", dict(record=upstream.to_dict()), "synthetic", fresh
        )
        self.assertFalse(session.ancestry_blockers)
        self.assertTrue(session.needs_cycle)
        session.begin_cycle(
            "baseline", fresh, fresh + timedelta(minutes=4), "synthetic"
        )
        for check in ("LM01", "LM02", "LM03"):
            observe(session, check, fresh)
            self.assertEqual(session.result(check, now=fresh)[0], "PASS")
        observe(session, "LM04", fresh)
        self.assertNotEqual(session.result("LM04", now=fresh)[0], "PASS")
        with self.assertRaisesRegex(ValueError, "LM04"):
            session.review("monitor", session.scope_for("monitor"), fresh, "synthetic")
        fresh = fresh_source_guest_set(session, fresh)
        self.assertEqual(session.result("LM04", now=fresh)[0], "PASS")
        self.assertFalse(session.gate("monitor", session.scope_for("monitor"), fresh))
        self.assertFalse(session.needs_cycle)
        self.assertEqual(session.to_dict()["base"], before)
        self.assertEqual(session.upstream.to_dict(), upstream.to_dict())
        self.assertFalse(
            session.summary(fresh)["satisfied"], "No migration or monitor was invented."
        )
        replay = validate_payload(session.to_dict(), fresh)
        self.assertEqual(replay.to_dict(), session.to_dict())
        for check in ("LM01", "LM02", "LM03", "LM04"):
            self.assertEqual(replay.result(check, now=fresh)[0], "PASS")

    def test_later_refresh_preserves_qualified_pre_refresh_migration(self):
        with patch(
            "live_migration_practice.seed_practice", return_value=(self.seed, self.at)
        ):
            session, at = complete_practice("standalone", NOW)
        migration_ref = session.ref(session.migration()["id"])
        before = session.to_dict()
        self.assertTrue(session.eligible(migration_ref))
        upstream = deepcopy(session.upstream)
        changed = at + timedelta(seconds=1)
        fresh = at + timedelta(seconds=2)
        upstream.invalidate(
            ["SN02"],
            changed.isoformat(),
            "Synthetic later change",
            "synthetic",
            changed,
        )
        storage_observe(upstream, "SN02", fresh)
        session.append(
            "upstream-refresh", dict(record=upstream.to_dict()), "synthetic", fresh
        )
        self.assertTrue(session.eligible(migration_ref))
        self.assertEqual(session.to_dict()["base"], before["base"])
        self.assertEqual(
            session.to_dict()["live_migration"]["events"][:-1],
            before["live_migration"]["events"],
        )
        self.assertFalse(
            session.summary(fresh)["satisfied"],
            "Current destination must be rechecked.",
        )
        self.assertTrue(
            validate_payload(session.to_dict(), fresh).eligible(migration_ref)
        )

    def test_reopen_requires_fresh_source_but_unchanged_cycle_keeps_original_horizon(
        self,
    ):
        for topology in ("standalone", "she"):
            with self.subTest(topology=topology):
                session, at = start_practice(topology, NOW)
                if session.she_walkthrough:
                    # Reserve room for the second source collection in this rehearsal.
                    plan = practice_plan(session)
                    plan["observation_protocol"].update(
                        max_samples=12, max_duration_ms=12000
                    )
                    session.append("plan", plan, "synthetic", at)
                seed = session.seed.to_dict()
                later = at + timedelta(seconds=1)
                session.begin_cycle(
                    "baseline", later, later + timedelta(minutes=4), "synthetic"
                )
                for check in ("LM01", "LM02", "LM03", "LM04"):
                    observe(session, check, later)
                self.assertEqual(session.result("LM04", now=later)[0], "PASS")
                self.assertLessEqual(
                    stamp(session.review_horizon("monitor")),
                    stamp(session.seed.horizon()),
                )
                session.reopen("synthetic", later)
                session.begin_cycle(
                    "baseline", later, later + timedelta(minutes=4), "synthetic"
                )
                for check in ("LM01", "LM02", "LM03", "LM04"):
                    observe(session, check, later)
                self.assertEqual(session.result("LM04", now=later)[0], "STALE")
                with self.assertRaisesRegex(ValueError, "LM04"):
                    session.review(
                        "monitor", session.scope_for("monitor"), later, "synthetic"
                    )
                later = fresh_source_guest_set(session, later)
                self.assertEqual(session.result("LM04", now=later)[0], "PASS")
                self.assertFalse(
                    session.gate("monitor", session.scope_for("monitor"), later)
                )
                self.assertEqual(session.seed.to_dict(), seed)
                self.assertEqual(
                    validate_payload(session.to_dict(), later).result(
                        "LM04", now=later
                    )[0],
                    "PASS",
                )


def fresh_source_guest_set(session, at):
    """Simulate new source observations and distinct reviewed probe executions."""
    for check in ("LM07", "LM09"):
        observe(session, check, at)
    perform(session, "file-probe", at, artifact="fresh-source.txt")
    at += timedelta(seconds=1)
    observe(session, "LM08", at)
    for endpoint in session.seed.plan["guest"]["endpoints"]:
        at += timedelta(seconds=1)
        perform(session, "endpoint-probe", at, endpoint=endpoint["id"])
        at += timedelta(seconds=1)
        observe(session, "LM10", at, endpoint=endpoint["id"])
    refs = [
        session.ref(row["id"])
        for row in session.observations.values()
        if row["cycle_ref"] == session.cycle_ref
        and row["check"] in ("LM07", "LM08", "LM09", "LM10")
    ]
    observe(
        session,
        "LM04",
        at,
        dict(
            guest_refs=refs,
            identity=comparison("Fresh source identity"),
            boot_id=session.seed.binding["boot_id"],
        ),
    )
    return at


def final_migration_report(session, ref, start):
    action = session.resolve_ref(ref)
    scope = action["scope"]
    end = start + timedelta(seconds=2)
    return dict(
        action_ref=ref,
        previous_report_ref=session.ref(session.operation_state(ref)["latest"]["id"]),
        reported_at=end.isoformat(),
        ended_at=end.isoformat(),
        outcome="succeeded",
        operation_match=comparison("Same exact VM/boot/direction/task/start"),
        effects=[
            dict(
                kind="placement",
                effective_at=at.isoformat(),
                observed_at=at.isoformat(),
                resource_id=scope["vm_id"],
                value=host,
                evidence_refs=["Synthetic placement"],
            )
            for at, host in (
                (start, scope["host_id"]),
                (end, scope["destination_host_id"]),
            )
        ],
        returned=dict(
            native_operation_id=action["returned"]["native_operation_id"],
            vm_id=scope["vm_id"],
            host_id=scope["destination_host_id"],
            boot_id=scope["boot_id"],
        ),
        details="Synthetic final",
        evidence_refs=["Synthetic"],
    )


class SHEReviewEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, cls.at = start_practice("she", NOW)
        perform(cls.base, "monitor", cls.at, outcome="partial")
        observe(cls.base, "LM05", cls.at + timedelta(seconds=1))

    def partial(self):
        session = deepcopy(self.base)
        start = self.at + timedelta(seconds=2)
        ref = perform(session, "migrate", start, outcome="partial")
        return session, ref, start

    def test_she_partial_source_final_peer_and_identity_conflicts(self):
        for field in (None, "vm_id", "boot_id", "native_operation_id", "host_id"):
            with self.subTest(conflicting_returned_field=field):
                session, ref, start = self.partial()
                action_before = deepcopy(session.resolve_ref(ref))
                seed_before = session.seed.to_dict()
                payload = final_migration_report(session, ref, start)
                if field:
                    payload["returned"][field] = "wrong"
                end = start + timedelta(seconds=2)
                session.append("action-progress", payload, "synthetic", end)
                self.assertEqual(session.eligible(ref), field is None)
                self.assertEqual(session.resolve_ref(ref), action_before)
                self.assertEqual(session.seed.to_dict(), seed_before)
                self.assertEqual(
                    len(
                        [
                            a
                            for a in session.actions.values()
                            if a["action"] == "migrate"
                        ]
                    ),
                    1,
                )
                self.assertFalse(session.summary(end)["satisfied"])
                if field is None:
                    self.assertEqual(
                        session.placement, session.plan["destination_host_id"]
                    )
                    self.assertTrue(session.needs_cycle)
                replay = validate_payload(session.to_dict(), end)
                self.assertEqual(replay.eligible(ref), field is None)
                self.assertEqual(replay.to_dict(), session.to_dict())

    def test_she_terminal_report_conflict_stays_unqualified(self):
        session, ref, start = self.partial()
        payload = final_migration_report(session, ref, start)
        end = start + timedelta(seconds=2)
        latest = session.append("action-progress", payload, "synthetic", end)
        self.assertTrue(session.eligible(ref))
        payload.update(
            previous_report_ref=latest,
            ended_at=(end + timedelta(seconds=1)).isoformat(),
            reported_at=(end + timedelta(seconds=1)).isoformat(),
        )
        later = end + timedelta(seconds=1)
        session.append("action-progress", payload, "synthetic", later)
        self.assertFalse(session.eligible(ref))
        self.assertTrue(session.operation_state(ref)["conflicts"])
        self.assertFalse(validate_payload(session.to_dict(), later).eligible(ref))

    def test_she_interruptions_and_missing_coverage_are_distinct(self):
        for result in ("failure", "missing"):
            with self.subTest(sample=result):
                session, at = complete_practice("she", NOW, sample_results={3: result})
                summary = session.summary(at)
                self.assertEqual(
                    summary["satisfied"], result == "failure", summary["blockers"]
                )
                self.assertFalse(summary["complete"])
                self.assertIn("Practice only", summary["state"])
                if result == "failure":
                    self.assertIn("interruptions", summary["state"])
                self.assertEqual(
                    validate_payload(session.to_dict(), at).summary(at), summary
                )

    def test_she_scoped_probe_recovery_preserves_failed_probe(self):
        session, at = complete_practice("she", NOW)
        bad = deepcopy(session.current("LM08")["values"])
        bad["storage_probe_values"]["observed_digest"] = "f" * 64
        observe(session, "LM08", at, bad)
        old = bad["probe_ref"]
        migration = next(
            a for a in session.actions.values() if a["action"] == "migrate"
        )
        migration_ref = session.ref(migration["id"])
        issue = session.append(
            "issue",
            dict(
                subject_refs=[old],
                blocking=True,
                summary="Failed readback",
                evidence_refs=["Synthetic"],
            ),
            "synthetic",
            at,
        )
        correction = session.append(
            "correction",
            dict(
                issue_ref=issue,
                action_refs=[],
                description="Read-only mapping checked before a new unique probe.",
                evidence_refs=["Synthetic"],
            ),
            "synthetic",
            at,
        )
        scope = session.scope_for("file-probe", artifact="corrected.txt")
        recovery = dict(action_ref=old, issue_ref=issue, correction_ref=correction)
        receipt = session.review("file-probe", scope, at, "synthetic", recovery)
        new = session.append(
            "action",
            dict(
                action="file-probe",
                receipt_ref=receipt,
                scope=scope,
                request_id="fresh-recovery",
                started_at=at.isoformat(),
                ended_at=at.isoformat(),
                outcome="succeeded",
                effects=[],
                returned=dict(
                    native_operation_id="corrected-probe",
                    vm_id=scope["vm_id"],
                    host_id=scope["host_id"],
                    boot_id=scope["boot_id"],
                ),
                details="Synthetic",
                evidence_refs=["Synthetic"],
            ),
            "synthetic",
            at,
        )
        fresh = at + timedelta(seconds=1)
        recheck = observe(session, "LM08", fresh)
        session.append(
            "resolve",
            dict(
                issue_ref=issue,
                correction_ref=correction,
                recheck_refs=[recheck],
                rationale="Fresh scoped probe passed.",
            ),
            "synthetic",
            fresh,
        )
        self.assertTrue(
            session.summary(fresh)["satisfied"], session.summary(fresh)["blockers"]
        )
        self.assertFalse(session.eligible(old))
        self.assertTrue(session.eligible(new))
        self.assertTrue(session.eligible(migration_ref))
        replay = validate_payload(session.to_dict(), fresh)
        self.assertEqual(replay.to_dict(), session.to_dict())
        self.assertFalse(replay.eligible(old))
        self.assertTrue(replay.eligible(new))
