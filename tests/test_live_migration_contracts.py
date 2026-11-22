"""Schema7 strict protocol and immutable continuation boundaries."""

from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

NOW = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)


class ContractTests(unittest.TestCase):
    def test_monitor_schedule_rejects_missing_tail_and_preserves_losses(self):
        from live_migration_catalog import coverage_result
        from template_vm_practice import comparison

        protocol = dict(
            endpoint_id="e",
            interface="eth0",
            method="icmp",
            tool_version="qualified",
            qualification=comparison("qualified"),
            interval_ms=1000,
            max_samples=600,
            max_duration_ms=600000,
            clock="UTC",
            uncertainty_ms=0,
        )
        samples = [
            dict(
                index=i + 1,
                scheduled_at=(NOW + timedelta(seconds=i)).isoformat(),
                observed_at=(NOW + timedelta(seconds=i)).isoformat(),
                result="failure" if i == 1 else "success",
                latency_ms=None if i == 1 else 1,
            )
            for i in range(4)
        ]
        result = coverage_result(
            protocol,
            NOW,
            NOW + timedelta(seconds=3),
            samples,
            NOW + timedelta(seconds=1),
            NOW + timedelta(seconds=2),
        )
        self.assertTrue(result["covered"])
        self.assertEqual(result["failures"], 1)
        self.assertFalse(
            coverage_result(
                protocol,
                NOW,
                NOW + timedelta(seconds=3),
                samples[:-1],
                NOW + timedelta(seconds=1),
                NOW + timedelta(seconds=2),
            )["covered"]
        )

    def test_partial_source_terminal_peer_is_not_identity_conflict(self):
        from live_migration_operations import report_conflict
        from template_vm_practice import comparison

        old = dict(
            outcome="partial",
            ended_at=None,
            returned=dict(
                native_operation_id="M", vm_id="V", host_id=None, boot_id="B"
            ),
            effects=[],
        )
        new = deepcopy(old)
        new.update(
            outcome="succeeded",
            ended_at=NOW.isoformat(),
            operation_match=comparison("same operation"),
        )
        new["returned"]["host_id"] = "H2"
        self.assertEqual(report_conflict(old, new), "")
        conflicting = deepcopy(new)
        conflicting["returned"]["boot_id"] = "other"
        self.assertTrue(report_conflict(old, conflicting))

    def test_initial_report_rejects_conflicting_and_unplanned_placement(self):
        from live_migration_operations import placement_conflict

        def effect(host, second):
            at = (NOW + timedelta(seconds=second)).isoformat()
            return dict(
                kind="placement",
                effective_at=at,
                observed_at=at,
                resource_id="V",
                value=host,
                evidence_refs=["Synthetic"],
            )

        action = dict(
            action="migrate",
            scope=dict(vm_id="V", host_id="H1", destination_host_id="H2"),
            started_at=NOW.isoformat(),
        )
        report = dict(
            ended_at=(NOW + timedelta(seconds=4)).isoformat(),
            returned=dict(host_id="H2"),
            effects=[effect("H1", 4), effect("H2", 4)],
        )
        self.assertTrue(placement_conflict(action, report))
        report["effects"] = [effect("H3", 3), effect("H2", 4)]
        self.assertTrue(placement_conflict(action, report))
        report["effects"] = [effect("H2", 4), effect("H1", 0)]
        self.assertEqual(placement_conflict(action, report), "")
