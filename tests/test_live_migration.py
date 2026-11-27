"""Migration evidence is derived from exact retained ancestry and actual outcomes."""

from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
NOW = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)


class MigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from template_vm_practice import complete_practice

        cls.seeds = {t: complete_practice(t, NOW) for t in ("standalone", "she")}

    def test_seed_is_frozen_and_certificate_recomputed(self):
        from live_migration_model import LiveMigrationSession
        from live_migration_adapters import seed_certificate

        for seed, at in self.seeds.values():
            old = seed.to_dict()
            s = LiveMigrationSession.from_template(seed, at)
            self.assertEqual(s.to_dict()["base"], old)
            self.assertEqual(s.certificate, seed_certificate(seed, at))
            self.assertEqual(s.to_dict()["live_migration"]["events"], [])
            self.assertEqual(s.certificate["evaluated_at"], at.isoformat())
            self.assertLessEqual(len(s.certificate["dependency_refs"]), 100)
            self.assertNotIn(seed.ref(seed.owner), s.certificate["dependency_refs"])
            self.assertFalse(s.summary(at)["satisfied"])
            self.assertIn("Practice only", s.summary(at)["provenance"])

    def test_stale_seed_cannot_create_action_capable_continuation(self):
        from live_migration_model import LiveMigrationSession

        seed, at = self.seeds["standalone"]
        with self.assertRaises(ValueError):
            LiveMigrationSession.from_template(seed, at + timedelta(days=1))

    def test_both_topologies_complete_with_unchanged_seed(self):
        from live_migration_practice import complete_practice

        for topology in self.seeds:
            s, at = complete_practice(topology, NOW)
            result = s.summary(at)
            self.assertTrue(result["satisfied"], result["blockers"])
            self.assertFalse(result["complete"])
            self.assertIn("Practice only", result["state"])
            self.assertEqual(s.to_dict()["base"], s.seed.to_dict())
            self.assertEqual(
                len([a for a in s.actions.values() if a["action"] == "migrate"]), 1
            )

    def test_known_lineage_attempt_cannot_reset_with_new_seed_owner(self):
        from live_migration_practice import complete_practice
        from live_migration_model import LiveMigrationSession
        from template_vm_records import validate_payload

        s, at = complete_practice("standalone", NOW)
        data = s.seed.to_dict()
        old = data["record_id"]
        new = "new-seed-owner"

        def replace(v):
            if isinstance(v, dict):
                return {
                    k: (new if k in ("owner", "record_id") and x == old else replace(x))
                    for k, x in v.items()
                }
            if isinstance(v, list):
                return [replace(x) for x in v]
            return new if v == old else v

        seed = validate_payload(replace(data), at)
        with self.assertRaisesRegex(ValueError, "lineage"):
            LiveMigrationSession.from_template(seed, at, retained=[s])

    def test_sampling_failure_remains_complete_but_missing_tail_does_not(self):
        from live_migration_practice import complete_practice

        for missing in (False, True):
            s, at = complete_practice(
                "standalone",
                NOW,
                sample_results={3: "missing" if missing else "failure"},
            )
            result = s.summary(at)
            self.assertEqual(result["satisfied"], not missing, result["blockers"])
            if not missing:
                self.assertIn("interruptions", result["state"])

    def test_failed_probe_cannot_be_promoted_by_later_good_observation(self):
        from live_migration_practice import complete_practice, observe

        s, at = complete_practice("standalone", NOW)
        original = deepcopy(s.current("LM08")["values"])
        bad = deepcopy(original)
        bad["storage_probe_values"]["observed_digest"] = "f" * 64
        observe(s, "LM08", at, bad)
        observe(s, "LM08", at, original)
        self.assertEqual(s.result("LM08", now=at)[0], "FAIL")
        self.assertFalse(s.summary(at)["satisfied"])

    def test_actual_start_detects_new_failed_capacity_and_issue(self):
        from live_migration_practice import start_practice, perform, observe, comparison

        for issue in (False, True):
            s, at = start_practice("standalone", NOW)
            perform(s, "monitor", at, outcome="partial")
            observe(s, "LM05", at)
            scope = s.scope_for("migrate")
            receipt = s.review(
                "migrate", scope, at + timedelta(milliseconds=10), "synthetic"
            )
            later = at + timedelta(seconds=1)
            if issue:
                s.append(
                    "issue",
                    dict(
                        subject_refs=[s.ref(s.current("LM02")["id"])],
                        blocking=True,
                        summary="Capacity changed",
                        evidence_refs=["Synthetic"],
                    ),
                    "synthetic",
                    later,
                )
            else:
                v = deepcopy(s.current("LM02")["values"])
                v["capacity"]["result"] = "mismatch"
                observe(s, "LM02", later, v)
            payload = dict(
                action="migrate",
                receipt_ref=receipt,
                scope=scope,
                request_id="late-start",
                started_at=later.isoformat(),
                ended_at=(later + timedelta(seconds=1)).isoformat(),
                outcome="succeeded",
                effects=[
                    dict(
                        kind="placement",
                        effective_at=(later + timedelta(seconds=1)).isoformat(),
                        observed_at=(later + timedelta(seconds=1)).isoformat(),
                        resource_id=scope["vm_id"],
                        value=scope["destination_host_id"],
                        evidence_refs=["Synthetic"],
                    )
                ],
                returned=dict(
                    native_operation_id="task",
                    vm_id=scope["vm_id"],
                    host_id=scope["destination_host_id"],
                    boot_id=scope["boot_id"],
                ),
                details="Synthetic",
                evidence_refs=["Synthetic"],
            )
            ref = s.append("action", payload, "synthetic", later + timedelta(seconds=1))
            self.assertFalse(
                s.eligible(ref),
                "New failed or blocking facts after review must disqualify actual start",
            )

    def test_reopen_cannot_erase_known_missing_sample(self):
        from live_migration_practice import complete_practice, observe

        s, at = complete_practice("standalone", NOW)
        good = deepcopy(s.current("LM11")["values"])
        bad = deepcopy(good)
        bad["samples"][1].update(result="missing", observed_at=None, latency_ms=None)
        observe(s, "LM11", at, bad)
        self.assertEqual(s.result("LM11", now=at)[0], "FAIL")
        s.reopen("synthetic", at)
        observe(s, "LM11", at, good)
        self.assertNotEqual(s.result("LM11", now=at)[0], "PASS")

    def test_late_source_corroboration_preserves_later_destination(self):
        from live_migration_practice import complete_practice, comparison

        s, at = complete_practice("standalone", NOW)
        action = s.migration()
        ref = s.ref(action["id"])
        old = s.operation_state(ref)["report"]
        payload = {
            k: deepcopy(old[k])
            for k in (
                "ended_at",
                "outcome",
                "effects",
                "returned",
                "details",
                "evidence_refs",
            )
        }
        payload["effects"].append(
            dict(
                kind="placement",
                effective_at=action["started_at"],
                observed_at=action["started_at"],
                resource_id=action["scope"]["vm_id"],
                value=action["scope"]["host_id"],
                evidence_refs=["Late source corroboration"],
            )
        )
        payload.update(
            action_ref=ref,
            previous_report_ref=ref,
            reported_at=at.isoformat(),
            operation_match=comparison("same execution"),
        )
        s.append("action-progress", payload, "synthetic", at)
        self.assertEqual(s.placement, s.plan["destination_host_id"])
        self.assertTrue(s.eligible(ref))
