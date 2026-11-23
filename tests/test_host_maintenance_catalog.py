"""Closed schema8 contracts preserve native identities and bounded monitors."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

AT = "2026-11-22T12:00:00+00:00"
REF = dict(owner="maintenance", id="monitor")
SAMPLE = dict(index=1, scheduled_at=AT, observed_at=AT, result="success", latency_ms=1)


def event(kind, payload):
    return dict(
        id="event", seq=1, kind=kind, at=AT, origin="synthetic", payload=payload
    )


class CatalogTests(unittest.TestCase):
    def test_event_requires_closed_keys_and_positive_integer_sequence(self):
        from host_maintenance_catalog import validate_event

        valid = event("reopen", dict(reason="Fresh current evidence required"))
        validate_event(valid)
        missing = deepcopy(valid)
        missing.pop("origin")
        for invalid in (
            dict(valid, extra=True),
            dict(valid, seq=True),
            dict(valid, seq=0),
            dict(valid, origin="unknown"),
            missing,
        ):
            with self.assertRaises(ValueError):
                validate_event(invalid)

    def test_active_status_requires_sample_and_exact_keys(self):
        from host_maintenance_catalog import validate_event

        valid = event(
            "monitor-status",
            dict(
                monitor_ref=REF,
                observed_at=AT,
                collector_state="active",
                latest_sample=SAMPLE,
                evidence_refs=["Synthetic status"],
            ),
        )
        validate_event(valid)
        for key, value in (
            ("latest_sample", None),
            ("collector_state", "running"),
            ("extra", True),
        ):
            invalid = deepcopy(valid)
            invalid["payload"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_event(invalid)
        for state in ("stopped", "unknown"):
            stopped = deepcopy(valid)
            stopped["payload"].update(collector_state=state, latest_sample=None)
            validate_event(stopped)

    def test_sample_cannot_use_bool_index_nonfinite_latency_or_future_collection(self):
        from host_maintenance_catalog import validate_event

        for update in (
            dict(index=True),
            dict(latency_ms=float("inf")),
            dict(observed_at="2026-11-22T12:00:01+00:00"),
        ):
            sample = dict(SAMPLE, **update)
            invalid = event(
                "monitor-status",
                dict(
                    monitor_ref=REF,
                    observed_at=AT,
                    collector_state="active",
                    latest_sample=sample,
                    evidence_refs=["Synthetic status"],
                ),
            )
            with self.subTest(update=update), self.assertRaises(ValueError):
                validate_event(invalid)

    def test_inventory_rejects_duplicate_workload_and_mismatched_containing_host(self):
        from host_maintenance_catalog import INVENTORY, validate

        comparison = dict(
            expected="two hosts",
            observed="two hosts",
            result="match",
            reviewer="operator",
            rationale="Synthetic",
            evidence_refs=["Synthetic inventory"],
        )
        workload = dict(
            role="test", vm_id="test", boot_id="boot", host_id="h1", state="Up"
        )
        valid = dict(
            hosts=[
                dict(host_id="h1", state="Up", boot_id="b1", workloads=[workload]),
                dict(host_id="h2", state="Up", boot_id="b2", workloads=[]),
            ],
            complete=comparison,
            spm_host_id="h1",
        )
        validate(valid, INVENTORY)
        wrong_host = deepcopy(valid)
        wrong_host["hosts"][0]["workloads"][0]["host_id"] = "h2"
        duplicate = deepcopy(valid)
        duplicate["hosts"][0]["workloads"].append(deepcopy(workload))
        for invalid in (wrong_host, duplicate):
            with self.assertRaises(ValueError):
                validate(invalid, INVENTORY)

    def test_manager_target_rejects_credentials_and_non_https(self):
        from host_maintenance_catalog import MANAGER_TARGET, validate

        comparison = dict(
            expected="engine",
            observed="engine",
            result="match",
            reviewer="operator",
            rationale="Qualified endpoint",
            evidence_refs=["Synthetic"],
        )
        valid = dict(
            id="manager",
            url="https://engine.example.test/ovirt-engine/",
            method="qualified-service",
            qualification=comparison,
        )
        validate(valid, MANAGER_TARGET)
        for url in (
            "http://engine.example.test",
            "https://user:password@engine.example.test",
        ):
            with self.assertRaises(ValueError):
                validate(dict(valid, url=url), MANAGER_TARGET)

    def test_derived_hm15_cannot_be_supplied(self):
        from host_maintenance_catalog import CHECKS, VALUES, PAYLOADS, validate

        self.assertNotIn("HM15", CHECKS)
        self.assertNotIn("HM15", VALUES)
        with self.assertRaises(ValueError):
            validate("HM15", PAYLOADS["observe"]["check"])

    def test_status_horizon_is_separate_from_protocol_cadence(self):
        from host_maintenance_catalog import PROTOCOL_TARGET, validate

        comparison = dict(
            expected="qualified",
            observed="qualified",
            result="match",
            reviewer="operator",
            rationale="Synthetic qualification",
            evidence_refs=["Synthetic"],
        )
        protocol = dict(
            endpoint_id="manager",
            interface="independent observer",
            method="qualified-service",
            tool_version="qualified-v1",
            qualification=comparison,
            interval_ms=1000,
            max_samples=600,
            max_duration_ms=600000,
            clock="qualified clock",
            uncertainty_ms=0,
        )
        valid = dict(target="manager", protocol=protocol, status_horizon_ms=60000)
        validate(valid, PROTOCOL_TARGET)
        self.assertEqual(valid["protocol"]["interval_ms"], 1000)
        for invalid in (True, 999, 120001):
            with self.subTest(horizon=invalid), self.assertRaises(ValueError):
                validate(dict(valid, status_horizon_ms=invalid), PROTOCOL_TARGET)

    def test_mutating_reviews_require_both_status_refs_and_other_reviews_none(self):
        from host_maintenance_catalog import validate_event

        scope = dict(
            selected_host_id="h1",
            peer_host_id="h2",
            target="host",
            vm_id=None,
            boot_id=None,
            source_host_id=None,
            destination_host_id=None,
            inventory_ref=REF,
            protocol_target=None,
            disk_id=None,
            filesystem_id=None,
            endpoint_id=None,
            artifact_id=None,
        )
        payload = dict(
            action="enter",
            plan_ref=REF,
            cycle_ref=REF,
            scope=scope,
            prerequisite_refs=[REF],
            monitor_status_refs=[
                dict(owner="maintenance", id="test-status"),
                dict(owner="maintenance", id="manager-status"),
            ],
            recovery_of=None,
            reviewed_at=AT,
            expires_at="2026-11-22T12:01:00+00:00",
            reviewer="operator",
            rationale="Synthetic",
        )
        validate_event(event("review", payload))
        for refs in ([], [REF], [REF, REF]):
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                validate_event(event("review", dict(payload, monitor_status_refs=refs)))
        with self.assertRaises(ValueError):
            validate_event(event("review", dict(payload, action="activate")))
        validate_event(
            event("review", dict(payload, action="activate", monitor_status_refs=[]))
        )

    def test_unavailable_observations_cannot_smuggle_supplied_values(self):
        from host_maintenance_catalog import validate_event

        payload = dict(
            check="HM05",
            subject_ref=REF,
            plan_ref=REF,
            cycle_ref=REF,
            observed_at=AT,
            method="guest-cli",
            reviewer="operator",
            rationale="Unavailable guest",
            outcome="unavailable",
            values=None,
            dependency_refs=[],
            evidence_refs=["Synthetic"],
        )
        validate_event(event("observe", payload))
        with self.assertRaises(ValueError):
            validate_event(
                event(
                    "observe",
                    dict(payload, values=dict(identity_ref=REF, guest_refs=[REF])),
                )
            )
        with self.assertRaises(ValueError):
            validate_event(event("observe", dict(payload, outcome="observed")))


if __name__ == "__main__":
    unittest.main()
