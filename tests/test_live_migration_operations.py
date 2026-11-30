"""Native-operation chronology, one-attempt limits and late dependency changes."""

from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from live_migration_practice import start_practice, perform, observe, comparison

NOW = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)


class OperationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, cls.at = start_practice("standalone", NOW)
        perform(cls.base, "monitor", cls.at, outcome="partial")
        observe(cls.base, "LM05", cls.at)

    def partial(self):
        s = deepcopy(self.base)
        at = self.at + timedelta(seconds=2)
        ref = perform(s, "migrate", at, outcome="partial")
        return s, ref, at

    def final_payload(self, s, ref, start):
        action = s.resolve_ref(ref)
        scope = action["scope"]
        end = start + timedelta(seconds=2)
        return dict(
            action_ref=ref,
            previous_report_ref=s.ref(s.operation_state(ref)["latest"]["id"]),
            reported_at=end.isoformat(),
            ended_at=end.isoformat(),
            outcome="succeeded",
            operation_match=comparison("Same exact VM/boot/direction/task/start"),
            effects=[
                dict(
                    kind="placement",
                    effective_at=start.isoformat(),
                    observed_at=start.isoformat(),
                    resource_id=scope["vm_id"],
                    value=scope["host_id"],
                    evidence_refs=["Synthetic source"],
                ),
                dict(
                    kind="placement",
                    effective_at=end.isoformat(),
                    observed_at=end.isoformat(),
                    resource_id=scope["vm_id"],
                    value=scope["destination_host_id"],
                    evidence_refs=["Synthetic destination"],
                ),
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

    def test_partial_source_to_terminal_peer_and_wrong_identity_neighbors(self):
        for field in (None, "vm_id", "boot_id", "native_operation_id", "host_id"):
            s, ref, start = self.partial()
            p = self.final_payload(s, ref, start)
            if field:
                p["returned"][field] = "wrong"
            s.append("action-progress", p, "synthetic", start + timedelta(seconds=2))
            self.assertEqual(s.eligible(ref), field is None)
            if field is None:
                self.assertEqual(s.placement, s.plan["destination_host_id"])

    def test_partial_returned_host_is_null_and_rejection_transactional(self):
        s, ref, start = self.partial()
        old = s.to_dict()
        p = self.final_payload(s, ref, start)
        p.update(outcome="partial", ended_at=None)
        with self.assertRaisesRegex(ValueError, "null"):
            s.append("action-progress", p, "synthetic", start + timedelta(seconds=2))
        self.assertEqual(s.to_dict(), old)

    def test_valid_late_final_preserves_start_but_does_not_refresh_current(self):
        s, ref, start = self.partial()
        p = self.final_payload(s, ref, start)
        late = self.at + timedelta(minutes=6)
        p["reported_at"] = late.isoformat()
        s.append("action-progress", p, "synthetic", late)
        self.assertTrue(s.eligible(ref))
        self.assertFalse(s.summary(late)["satisfied"])

    def test_terminal_end_conflict_is_retained_unqualified(self):
        s, ref, start = self.partial()
        p = self.final_payload(s, ref, start)
        end = start + timedelta(seconds=2)
        latest = s.append("action-progress", p, "synthetic", end)
        p.update(
            previous_report_ref=latest,
            ended_at=(end + timedelta(seconds=1)).isoformat(),
            reported_at=(end + timedelta(seconds=1)).isoformat(),
        )
        s.append("action-progress", p, "synthetic", end + timedelta(seconds=1))
        self.assertFalse(s.eligible(ref))
        self.assertTrue(s.operation_state(ref)["conflicts"])

    def test_failed_cancelled_unknown_and_unreviewed_attempts_all_consume_limit(self):
        for outcome in ("failed", "cancelled", "unknown", "succeeded"):
            s, ref, start = self.partial()
            p = self.final_payload(s, ref, start)
            p["outcome"] = outcome
            if outcome == "unknown":
                p["returned"]["host_id"] = None
            s.append("action-progress", p, "synthetic", start + timedelta(seconds=2))
            self.assertTrue(
                any(
                    "consumed" in gap
                    for gap in s.gate(
                        "migrate", s.scope_for("migrate"), start + timedelta(seconds=3)
                    )
                )
            )

    def test_equal_unknown_and_late_upstream_effects_preserve_historical_distinction(
        self,
    ):
        from readiness_model import stamp

        for offset in (None, 0, 1):
            s = deepcopy(self.base)
            a = next(
                a for a in s.seed.actions.values() if a["action"] == "start-test-vm"
            )
            original = stamp(a["started_at"])
            effective = (
                None
                if offset is None
                else (original + timedelta(seconds=offset)).isoformat()
            )
            upstream = deepcopy(s.upstream)
            later = self.at + timedelta(seconds=4)
            upstream.invalidate(
                ["SN02"],
                effective,
                "Synthetic late disclosed change",
                "synthetic",
                later,
            )
            from live_migration_adapters import ancestry_gaps

            gaps = ancestry_gaps(s.seed, upstream, self.at, s.ancestry_contexts)
            self.assertEqual(bool(gaps), offset in (None, 0), gaps)
            before = s.to_dict()
            s.append(
                "upstream-refresh",
                dict(record=upstream.to_dict()),
                "synthetic",
                later,
            )
            saved = s.to_dict()
            self.assertEqual(saved["base"], before["base"])
            self.assertEqual(
                saved["live_migration"]["events"][:-1],
                before["live_migration"]["events"],
            )
            self.assertEqual(bool(s.ancestry_blockers), offset in (None, 0))
            # These older full-snapshot bytes still exceed the original aggregate cap.
            from live_migration_records import check_bounds

            saved["live_migration"]["events"][-1]["payload"] = dict(
                record=upstream.to_dict()
            )
            with self.assertRaisesRegex(ValueError, "Aggregate observations"):
                check_bounds(saved)

    def test_stopped_monitor_blocks_migration_review(self):
        s = deepcopy(self.base)
        action = next(a for a in s.actions.values() if a["action"] == "monitor")
        ref = s.ref(action["id"])
        end = self.at + timedelta(seconds=1)
        p = {
            k: deepcopy(action[k])
            for k in ("effects", "returned", "details", "evidence_refs")
        }
        p.update(
            action_ref=ref,
            previous_report_ref=ref,
            reported_at=end.isoformat(),
            ended_at=end.isoformat(),
            outcome="succeeded",
            operation_match=comparison("Same monitor"),
        )
        s.append("action-progress", p, "synthetic", end)
        with self.assertRaisesRegex(ValueError, "monitor"):
            s.review("migrate", s.scope_for("migrate"), end, "synthetic")

    def test_peer_direction_for_both_topologies(self):
        from live_migration_practice import complete_practice

        for topology in ("standalone", "she"):
            s, at = complete_practice(topology, NOW, source_index=1)
            self.assertEqual(s.plan["source_host_id"], s.plan["context"]["host_ids"][1])
            self.assertTrue(s.summary(at)["satisfied"], s.summary(at)["blockers"])

    def test_narrow_failed_probe_recovery_retains_original_outcome(self):
        from live_migration_practice import complete_practice, values

        s, at = complete_practice("standalone", NOW)
        bad = deepcopy(s.current("LM08")["values"])
        bad["storage_probe_values"]["observed_digest"] = "f" * 64
        observe(s, "LM08", at, bad)
        old = bad["probe_ref"]
        issue = s.append(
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
        correction = s.append(
            "correction",
            dict(
                issue_ref=issue,
                action_refs=[],
                description="Read-only evidence/mapping checked before a new unique probe.",
                evidence_refs=["Synthetic"],
            ),
            "synthetic",
            at,
        )
        scope = s.scope_for("file-probe", artifact="corrected.txt")
        recovery = dict(action_ref=old, issue_ref=issue, correction_ref=correction)
        receipt = s.review("file-probe", scope, at, "synthetic", recovery)
        action = dict(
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
        )
        new = s.append("action", action, "synthetic", at)
        fresh = at + timedelta(seconds=1)
        ref = observe(s, "LM08", fresh)
        s.append(
            "resolve",
            dict(
                issue_ref=issue,
                correction_ref=correction,
                recheck_refs=[ref],
                rationale="Fresh scoped probe passed.",
            ),
            "synthetic",
            fresh,
        )
        self.assertTrue(s.summary(fresh)["satisfied"], s.summary(fresh)["blockers"])
        self.assertFalse(s.eligible(old))
        self.assertTrue(s.eligible(new))

    def test_later_monitor_failure_keeps_migration_start_qualification(self):
        s, ref, start = self.partial()
        p = self.final_payload(s, ref, start)
        end = start + timedelta(seconds=2)
        s.append("action-progress", p, "synthetic", end)
        monitor = next(a for a in s.actions.values() if a["action"] == "monitor")
        mref = s.ref(monitor["id"])
        stop = end + timedelta(seconds=2)
        report = {
            k: deepcopy(monitor[k])
            for k in ("effects", "returned", "details", "evidence_refs")
        }
        report.update(
            action_ref=mref,
            previous_report_ref=mref,
            reported_at=stop.isoformat(),
            ended_at=stop.isoformat(),
            outcome="failed",
            operation_match=comparison("Same monitor"),
        )
        s.append("action-progress", report, "synthetic", stop)
        self.assertTrue(
            s.eligible(ref),
            "Later collection failure must not invent invalid start prerequisites",
        )
        self.assertFalse(s.summary(stop)["satisfied"])
