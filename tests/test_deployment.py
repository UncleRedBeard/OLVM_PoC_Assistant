"""Deployment outcomes are not readiness; receipts and host evidence are independent."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import importlib.util
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from preparation_model import synthetic_preparation
from deployment_practice import practice_choices

NOW = datetime(2026, 11, 19, 13, tzinfo=timezone.utc)


class DeploymentTests(unittest.TestCase):
    def model(self, topology="standalone"):
        self.assertIsNotNone(
            importlib.util.find_spec("deployment_model"), "Deployment model is required"
        )
        from deployment_model import DeploymentSession

        s = DeploymentSession.from_b(synthetic_preparation(topology, NOW), now=NOW)
        if topology == "standalone":
            s.configure_choices(practice_choices(), "synthetic", NOW)
        return s

    def test_deployment_cycle_expiry_blocks_review(self):
        s = self.model()
        s.begin_cycle("short", NOW, NOW + timedelta(seconds=5), "synthetic", NOW)
        with self.assertRaises(ValueError):
            s.capture_review(
                "standalone-setup",
                "engine",
                "SC",
                "Practice",
                "synthetic",
                NOW + timedelta(seconds=6),
            )

    def test_failure_issue_allows_reviewed_recovery_after_correction(self):
        s = self.model()
        r = s.capture_review(
            "standalone-setup", "engine", "SC", "Practice", "synthetic", NOW
        )
        s.record_action(
            "standalone-setup",
            "engine",
            r,
            "failed",
            NOW.isoformat(),
            NOW.isoformat(),
            "engine",
            "Actual failed setup",
            "synthetic",
            NOW,
        )
        issue = s.record_issue(
            ["E01|engine"],
            "Working Engine",
            "Setup failure",
            "SC",
            "Blocked",
            "Synthetic",
            "synthetic",
            NOW,
        )
        with self.assertRaises(ValueError):
            s.capture_review(
                "standalone-setup", "engine", "SC", "Retry", "synthetic", NOW
            )
        s.correct(
            issue,
            "engine",
            NOW.isoformat(),
            NOW.isoformat(),
            "completed",
            "Corrected prerequisite cause",
            "synthetic",
            NOW,
        )
        with self.assertRaises(ValueError):
            s.capture_review(
                "standalone-setup",
                "engine",
                "SC",
                "Old readiness must not qualify retry",
                "synthetic",
                NOW,
            )
        from deployment_practice import refresh_preparation

        refresh_preparation(s, "engine-deploy", "engine", NOW)
        r2 = s.capture_review(
            "standalone-setup",
            "engine",
            "SC",
            "Reviewed corrected cause for retry",
            "synthetic",
            NOW,
        )
        s.record_action(
            "standalone-setup",
            "engine",
            r2,
            "completed",
            NOW.isoformat(),
            NOW.isoformat(),
            "engine",
            "Successful retry",
            "synthetic",
            NOW,
        )
        self.assertTrue(s.actions[-1]["qualified"])
        self.assertEqual("failed", s.actions[0]["outcome"])
        self.assertFalse(s.summary(NOW)["verified"])

    def test_new_placement_is_separate_action_and_invalidates_b(self):
        from deployment_practice import complete_practice, observe_practice

        s, at = complete_practice("standalone", NOW)
        s.configure_choices(dict(s.choices, placement_mode="new"), "synthetic", at)
        observe_practice(s, "E01|engine", at)
        r = s.capture_review(
            "placement-configure",
            "placement",
            "SC",
            "New intended placement",
            "synthetic",
            at,
        )
        before = len(s.b.actions)
        revision = s.b.revision
        s.record_action(
            "placement-configure",
            "placement",
            r,
            "partial",
            at.isoformat(),
            at.isoformat(),
            "sample-cluster",
            "Cluster creation partial",
            "synthetic",
            at,
        )
        self.assertEqual(before, len(s.b.actions))
        self.assertGreater(s.b.revision, revision)
        self.assertFalse(s.summary(at)["verified"])
        self.assertIn("partial", str(s.summary(at)["blockers"]))

    def test_mixed_historical_provenance_cannot_complete(self):
        from deployment_practice import complete_practice

        s, at = complete_practice("standalone", NOW)
        # A recorded identity review is evidence even after later synthetic entries.
        s.configure_choices(s.choices, "administrator-supplied", at)
        self.assertFalse(s.summary(at)["verified"])
        self.assertIn("Mixed provenance", str(s.summary(at)["blockers"]))

    def test_oversized_object_id_is_transactionally_rejected(self):
        from deployment_practice import practice_choices

        s = self.model()
        raw = s.to_dict()
        with self.assertRaises(ValueError):
            s.configure_choices(
                dict(practice_choices(), engine_id="x" * 101), "synthetic", NOW
            )
        self.assertEqual(raw, s.to_dict())

    def test_new_record_has_no_deployment_proof(self):
        s = self.model()
        self.assertFalse(s.summary(NOW)["verified"])
        self.assertEqual("NOT TESTED", s.result("E01|engine", NOW)[0])
        self.assertEqual([], s.receipts)

    def test_equal_timestamp_invalidation_disqualifies_receipt(self):
        s = self.model()
        r = s.capture_review(
            "standalone-setup", "engine", "SC", "Practice", "synthetic", NOW
        )
        s.invalidate("synthetic", NOW)
        s.record_action(
            "standalone-setup",
            "engine",
            r,
            "completed",
            NOW.isoformat(),
            NOW.isoformat(),
            "engine",
            "Actual completion",
            "synthetic",
            NOW,
        )
        self.assertFalse(s.actions[-1]["qualified"])

    def test_equal_timestamp_choice_toggle_cannot_restore_evidence(self):
        from deployment_practice import complete_practice

        s, at = complete_practice("standalone", NOW)
        before = deepcopy(s.choices)
        s.configure_choices(dict(before, engine_address="192.0.2.99"), "synthetic", at)
        s.configure_choices(before, "synthetic", at)
        self.assertEqual("STALE", s.result("E01|engine", at)[0])

    def test_resolution_binds_latest_correction_and_exact_recheck(self):
        from deployment_practice import complete_practice, practice_values

        s, at = complete_practice("standalone", NOW)
        key = "E03|host02"
        issue = s.record_issue(
            [key], "Up", "Unhealthy", "SC", "Blocked", "native status", "synthetic", at
        )

        def correction_and_recheck(t):
            s.correct(
                issue,
                "host02",
                t.isoformat(),
                t.isoformat(),
                "completed",
                "Corrected native config",
                "synthetic",
                t,
            )
            row = s.observations[key]
            s.submit(
                key,
                practice_values(s, key),
                t.isoformat(),
                row["action_id"],
                "synthetic",
                "PASS",
                "SC",
                "Fresh recheck",
                "native portal",
                t,
                issue_id=issue,
            )

        correction_and_recheck(at)
        first = s.resolve(issue, "synthetic", at)
        self.assertEqual(first, s.resolve(issue, "synthetic", at))
        correction_and_recheck(at + timedelta(seconds=1))
        self.assertNotEqual(
            "Resolved", s.issue_state(s.issues[0], at + timedelta(seconds=1))
        )
        self.assertNotEqual(
            first, s.resolve(issue, "synthetic", at + timedelta(seconds=1))
        )

    def test_completed_action_after_expiry_preserves_valid_start_receipt(self):
        s = self.model()
        r = s.capture_review(
            "standalone-setup", "engine", "SC", "Qualified practice", "synthetic", NOW
        )
        expiry = datetime.fromisoformat(s.b.cycle["expiry"])
        s.record_action(
            "standalone-setup",
            "engine",
            r,
            "completed",
            NOW.isoformat(),
            (expiry + timedelta(minutes=1)).isoformat(),
            "engine.example.test",
            "Native setup completed",
            "synthetic",
            expiry + timedelta(minutes=2),
        )
        self.assertTrue(s.actions[-1]["qualified"])
        self.assertEqual("completed", s.actions[-1]["outcome"])
        self.assertFalse(s.summary(expiry + timedelta(minutes=2))["verified"])
        self.assertEqual(1, len(s.b.actions))

    def test_expired_before_start_is_truthfully_unqualified(self):
        s = self.model()
        r = s.capture_review(
            "standalone-setup", "engine", "SC", "Practice", "synthetic", NOW
        )
        late = datetime.fromisoformat(s.b.cycle["expiry"]) + timedelta(seconds=1)
        s.record_action(
            "standalone-setup",
            "engine",
            r,
            "completed",
            late.isoformat(),
            late.isoformat(),
            "engine.example.test",
            "Actual outcome",
            "synthetic",
            late,
        )
        self.assertFalse(s.actions[-1]["qualified"])
        self.assertEqual("completed", s.actions[-1]["outcome"])
        self.assertEqual([], s.b.actions)

    def test_missing_receipt_does_not_invent_readiness(self):
        s = self.model()
        s.record_action(
            "standalone-setup",
            "engine",
            "",
            "uncertain",
            NOW.isoformat(),
            NOW.isoformat(),
            "engine.example.test",
            "Connection lost",
            "synthetic",
            NOW,
        )
        self.assertFalse(s.actions[-1]["qualified"])
        self.assertIn("uncertain", str(s.summary(NOW)["blockers"]))

    def test_invalid_action_mutation_is_atomic(self):
        s = self.model()
        before = s.to_dict()
        with self.assertRaises(ValueError):
            s.record_action(
                "first-she",
                "host01",
                "",
                "completed",
                NOW.isoformat(),
                NOW.isoformat(),
                "host01",
                "Wrong topology",
                "synthetic",
                NOW,
            )
        self.assertEqual(before, s.to_dict())

    def test_receipt_is_immutable_after_source_record_changes(self):
        s = self.model()
        r = s.capture_review(
            "standalone-setup", "engine", "SC", "Practice", "synthetic", NOW
        )
        original = s.receipts[0]["snapshot"].b.to_dict()
        s.b.invalidate(NOW + timedelta(seconds=1))
        self.assertEqual(original, s.receipts[0]["snapshot"].b.to_dict())
        self.assertEqual(r, s.receipts[0]["id"])

    def test_complete_paths_remain_practice_and_later_work_pending(self):
        from deployment_practice import complete_practice

        for topology in ("standalone", "she"):
            s, at = complete_practice(topology, NOW)
            self.assertTrue(s.summary(at)["verified"], s.summary(at)["blockers"])
            self.assertIn("Practice only", s.summary(at)["state"])
            self.assertIn("VM networking", s.summary(at)["pending"])
            self.assertEqual(3 if topology == "standalone" else 2, len(s.b.actions))

    def test_wrong_second_host_blocks_without_refreshing_peer(self):
        from deployment_practice import complete_practice

        s, at = complete_practice("standalone", NOW)
        peer = deepcopy(s.observations["E03|host01"])
        row = s.observations["E03|host02"]
        bad = dict(row["values"], fqdn="wrong.example.test")
        s.submit(
            "E03|host02",
            bad,
            at.isoformat(),
            row["action_id"],
            "synthetic",
            "PASS",
            "SC",
            "Wrong host supplied",
            "native portal",
            at,
        )
        self.assertEqual("FAIL", s.result("E03|host02", at)[0])
        self.assertEqual(peer, s.observations["E03|host01"])
        self.assertFalse(s.summary(at)["verified"])

    def test_she_peer_does_not_require_local_running_engine(self):
        from deployment_practice import complete_practice

        s, at = complete_practice("she", NOW)
        self.assertEqual("host01", s.observations["E05|host02"]["values"]["owner"])
        self.assertEqual("PASS", s.result("E05|host02", at)[0])

    def test_reopen_requires_new_cycle_and_observations(self):
        from deployment_practice import complete_practice

        s, at = complete_practice("standalone", NOW)
        old = deepcopy(s.observations)
        s.reopen(at + timedelta(seconds=1))
        self.assertFalse(s.summary(at + timedelta(seconds=1))["verified"])
        self.assertEqual(old, s.observations)
        s.begin_cycle(
            "next",
            at + timedelta(seconds=2),
            at + timedelta(hours=1),
            "synthetic",
            at + timedelta(seconds=2),
        )
        self.assertEqual("STALE", s.result("E01|engine", at + timedelta(seconds=2))[0])

    def test_effective_preparation_change_qualifies_at_actual_start(self):
        from deployment_records import validate_payload

        for topology in ("standalone", "she"):
            for changed_second, expected in ((1, False), (2, False), (3, True)):
                with self.subTest(topology=topology, changed_second=changed_second):
                    s = self.model(topology)
                    action, target = (
                        ("standalone-setup", "engine")
                        if topology == "standalone"
                        else ("first-she", "host01")
                    )
                    receipt = s.capture_review(
                        action, target, "SC", "Ready", "synthetic", NOW
                    )
                    b = deepcopy(s.b)
                    b.invalidate(NOW + timedelta(seconds=changed_second))
                    s.sync_b(b, "synthetic", NOW + timedelta(seconds=4))
                    end = NOW + timedelta(seconds=5)
                    s.record_action(
                        action,
                        target,
                        receipt,
                        "completed",
                        (NOW + timedelta(seconds=2)).isoformat(),
                        end.isoformat(),
                        target,
                        "Actual delayed report",
                        "synthetic",
                        end,
                    )
                    self.assertEqual(expected, s.actions[-1]["qualified"])
                    self.assertEqual("completed", s.actions[-1]["outcome"])
                    self.assertEqual(int(expected), len(s.b.actions))
                    replay = validate_payload(s.to_dict(), end)
                    self.assertEqual(expected, replay.actions[-1]["qualified"])
                    self.assertFalse(replay.summary(end)["verified"])

    def test_unchanged_preparation_reconciliation_preserves_review(self):
        s = self.model()
        receipt = s.capture_review(
            "standalone-setup", "engine", "SC", "Ready", "synthetic", NOW
        )
        s.sync_b(deepcopy(s.b), "synthetic", NOW + timedelta(seconds=1))
        at = NOW + timedelta(seconds=2)
        s.record_action(
            "standalone-setup",
            "engine",
            receipt,
            "completed",
            at.isoformat(),
            at.isoformat(),
            "engine",
            "Actual outcome",
            "synthetic",
            at,
        )
        self.assertTrue(s.actions[-1]["qualified"])

    def test_repeated_equal_time_preparation_invalidation_stales_evidence(self):
        from deployment_practice import complete_practice, observe_practice
        from deployment_catalog import bindings

        for topology in ("standalone", "she"):
            with self.subTest(topology=topology):
                s, at = complete_practice(topology, NOW)
                b = deepcopy(s.b)
                b.invalidate(at)
                s.sync_b(b, "synthetic", at)
                for key in bindings(s.plan):
                    observe_practice(s, key, at)
                before = deepcopy(s.observations)
                revision = s.b.revision
                b = deepcopy(s.b)
                b.invalidate(at)
                s.sync_b(b, "synthetic", at)
                self.assertEqual(revision + 1, s.b.revision)
                self.assertEqual(before, s.observations)
                self.assertTrue(
                    all(s.result(key, at)[0] == "STALE" for key in bindings(s.plan))
                )
                self.assertFalse(s.summary(at)["verified"])

    def test_reconciliation_preserves_unchanged_peer_but_tracks_cycle_identity(self):
        from deployment_practice import complete_practice

        s, at = complete_practice("standalone", NOW)
        before = deepcopy(s.observations)
        s.sync_b(deepcopy(s.b), "synthetic", at)
        self.assertTrue(s.summary(at)["verified"])
        self.assertEqual(before, s.observations)
        b = deepcopy(s.b)
        b.begin_cycle("replacement", at, at + timedelta(hours=1))
        s.sync_b(b, "synthetic", at)
        self.assertTrue(all(s.result(key, at)[0] == "STALE" for key in before))

    def test_changed_current_a_revision_propagates_without_b_revision_change(self):
        from deployment_practice import complete_practice
        from preparation_model import restore_a

        s, at = complete_practice("standalone", NOW)
        b = deepcopy(s.b)
        a = restore_a(b._data["current_a"])
        a.begin_cycle("new-a-review", at, at + timedelta(hours=1))
        b.update_a(a, at)
        self.assertEqual(b.revision, s.b.revision)
        s.sync_b(b, "synthetic", at)
        self.assertFalse(s.summary(at)["verified"])
        self.assertTrue(all(s.result(key, at)[0] == "STALE" for key in s.observations))

    def test_unchanged_observation_recollection_preserves_pre_action_review(self):
        s = self.model()
        r = s.capture_review(
            "standalone-setup", "engine", "SC", "Ready", "synthetic", NOW
        )
        b = deepcopy(s.b)
        row = next(iter(b.observations.values()))
        at = NOW + timedelta(seconds=1)
        b.submit(
            row["key"],
            row["values"],
            at.isoformat(),
            "synthetic",
            "PASS",
            "SC",
            "Unchanged recollection",
            now=at,
        )
        s.sync_b(b, "synthetic", at)
        start = NOW + timedelta(seconds=2)
        s.record_action(
            "standalone-setup",
            "engine",
            r,
            "completed",
            start.isoformat(),
            start.isoformat(),
            "engine",
            "Actual outcome",
            "synthetic",
            start,
        )
        self.assertTrue(s.actions[-1]["qualified"])

    def test_profile_change_after_start_keeps_historical_qualification(self):
        from deployment_records import validate_payload

        s = self.model()
        r = s.capture_review(
            "standalone-setup", "engine", "SC", "Ready", "synthetic", NOW
        )
        b = deepcopy(s.b)
        profiles = deepcopy(b.profiles)
        profiles["engine"]["qualification"] = "Changed profile after start"
        b.configure(b.plan, profiles, NOW + timedelta(seconds=3))
        s.sync_b(b, "synthetic", NOW + timedelta(seconds=4))
        end = NOW + timedelta(seconds=5)
        s.record_action(
            "standalone-setup",
            "engine",
            r,
            "completed",
            (NOW + timedelta(seconds=2)).isoformat(),
            end.isoformat(),
            "engine",
            "Actual outcome",
            "synthetic",
            end,
        )
        self.assertTrue(s.actions[-1]["qualified"])
        self.assertEqual(1, len(s.b.actions))
        replay = validate_payload(s.to_dict(), end)
        self.assertTrue(replay.actions[-1]["qualified"])
        self.assertFalse(replay.summary(end)["verified"])

    def test_changed_fact_uses_observed_time_not_old_physical_boundary(self):
        from preparation_model import fill_synthetic_stage
        from deployment_model import DeploymentSession

        for second, expected in ((1, False), (3, True)):
            with self.subTest(observed_second=second):
                b = synthetic_preparation("standalone", NOW)
                b.invalidate(NOW)
                fill_synthetic_stage(b, NOW)
                s = DeploymentSession.from_b(b, NOW)
                s.configure_choices(practice_choices(), "synthetic", NOW)
                r = s.capture_review(
                    "standalone-setup", "engine", "SC", "Ready", "synthetic", NOW
                )
                b = deepcopy(s.b)
                row = next(
                    o for o in b.observations.values() if "architecture" in o["values"]
                )
                values = dict(row["values"], architecture="wrong architecture")
                b.submit(
                    row["key"],
                    values,
                    (NOW + timedelta(seconds=second)).isoformat(),
                    "synthetic",
                    "FAIL",
                    "SC",
                    "Contradictory observed fact",
                    now=NOW + timedelta(seconds=4),
                )
                self.assertEqual(NOW.isoformat(), b._data["invalidated_at"])
                s.sync_b(b, "synthetic", NOW + timedelta(seconds=4))
                end = NOW + timedelta(seconds=5)
                s.record_action(
                    "standalone-setup",
                    "engine",
                    r,
                    "completed",
                    (NOW + timedelta(seconds=2)).isoformat(),
                    end.isoformat(),
                    "engine",
                    "Actual outcome",
                    "synthetic",
                    end,
                )
                self.assertEqual(expected, s.actions[-1]["qualified"])

    def test_late_cycle_entry_uses_effective_start(self):
        s = self.model()
        r = s.capture_review(
            "standalone-setup", "engine", "SC", "Ready", "synthetic", NOW
        )
        s.begin_cycle(
            "new",
            NOW + timedelta(seconds=1),
            NOW + timedelta(hours=1),
            "synthetic",
            NOW + timedelta(seconds=3),
        )
        end = NOW + timedelta(seconds=4)
        s.record_action(
            "standalone-setup",
            "engine",
            r,
            "completed",
            (NOW + timedelta(seconds=2)).isoformat(),
            end.isoformat(),
            "engine",
            "Actual outcome",
            "synthetic",
            end,
        )
        self.assertFalse(s.actions[-1]["qualified"])
        self.assertEqual([], s.b.actions)

    def test_delayed_reconciliation_retains_intermediate_changes(self):
        for kind in ("profile", "facts", "invalidation", "invalidation-then-profile"):
            with self.subTest(kind=kind):
                s = self.model()
                r = s.capture_review(
                    "standalone-setup", "engine", "SC", "Ready", "synthetic", NOW
                )
                b = deepcopy(s.b)
                if kind == "profile":
                    profiles = deepcopy(b.profiles)
                    b.configure(
                        b.plan,
                        {
                            **profiles,
                            "engine": {
                                **profiles["engine"],
                                "qualification": "changed",
                            },
                        },
                        NOW + timedelta(seconds=1),
                    )
                    b.configure(b.plan, profiles, NOW + timedelta(seconds=3))
                elif kind == "facts":
                    row = next(
                        o
                        for o in b.observations.values()
                        if "architecture" in o["values"]
                    )
                    for second, values in (
                        (1, dict(row["values"], architecture="wrong")),
                        (3, row["values"]),
                    ):
                        b.submit(
                            row["key"],
                            values,
                            (NOW + timedelta(seconds=second)).isoformat(),
                            "synthetic",
                            "PASS",
                            "SC",
                            "Changed facts",
                            now=NOW + timedelta(seconds=second),
                        )
                else:
                    b.invalidate(NOW + timedelta(seconds=1))
                    if kind == "invalidation-then-profile":
                        profiles = deepcopy(b.profiles)
                        profiles["engine"]["qualification"] = "Later profile change"
                        b.configure(b.plan, profiles, NOW + timedelta(seconds=3))
                    else:
                        b.invalidate(NOW + timedelta(seconds=3))
                s.sync_b(b, "synthetic", NOW + timedelta(seconds=4))
                end = NOW + timedelta(seconds=5)
                s.record_action(
                    "standalone-setup",
                    "engine",
                    r,
                    "completed",
                    (NOW + timedelta(seconds=2)).isoformat(),
                    end.isoformat(),
                    "engine",
                    "Actual outcome",
                    "synthetic",
                    end,
                )
                self.assertFalse(s.actions[-1]["qualified"])
                self.assertEqual([], s.b.actions)

    def test_new_cycle_does_not_hide_an_additional_pre_start_invalidation(self):
        from preparation_records import from_dict as reopen_b

        s = self.model()
        r = s.capture_review(
            "standalone-setup", "engine", "SC", "Ready", "synthetic", NOW
        )
        b = reopen_b(s.b.to_dict(), NOW + timedelta(seconds=3))
        s.sync_b(b, "synthetic", NOW + timedelta(seconds=3))
        b = deepcopy(s.b)
        b.invalidate(NOW + timedelta(seconds=1))
        b.begin_cycle("fresh", NOW + timedelta(seconds=4), NOW + timedelta(hours=1))
        s.sync_b(b, "synthetic", NOW + timedelta(seconds=5))
        end = NOW + timedelta(seconds=6)
        s.record_action(
            "standalone-setup",
            "engine",
            r,
            "completed",
            (NOW + timedelta(seconds=2)).isoformat(),
            end.isoformat(),
            "engine",
            "Actual delayed outcome",
            "synthetic",
            end,
        )
        self.assertFalse(s.actions[-1]["qualified"])
        self.assertEqual([], s.b.actions)


if __name__ == "__main__":
    unittest.main()
