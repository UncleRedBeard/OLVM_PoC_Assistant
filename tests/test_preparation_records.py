"""Adversarial persistence and lifecycle contracts for Checkpoint B."""

import copy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from preparation_model import synthetic_preparation, fill_synthetic_stage
from preparation_records import (
    validate_payload,
    from_dict,
    read_payload,
    report_html,
    historical_record,
)

NOW = datetime(2026, 11, 18, 18, tzinfo=timezone.utc)


class RecordTests(unittest.TestCase):
    def test_round_trip_both_topologies_and_immutable_reopen(self):
        for topology in ("standalone", "she"):
            original = synthetic_preparation(topology, NOW).to_dict()
            opened = from_dict(original, NOW + timedelta(minutes=1))
            self.assertEqual(original["observations"], opened.observations)
            self.assertFalse(opened.summary(NOW + timedelta(minutes=1))["ready"])
            validate_payload(opened.to_dict())

    def test_unknown_duplicate_nonfinite_depth_and_boolean_rejected(self):
        original = synthetic_preparation("standalone", NOW).to_dict()
        for mutate in (
            lambda d: d.update(extra=True),
            lambda d: d.update(revision=True),
            lambda d: d.update(source_snapshot_id="unknown"),
            lambda d: d["cycle"].update(expiry="999999-01-01"),
            lambda d: d.update(schema=3.0),
        ):
            data = copy.deepcopy(original)
            mutate(data)
            with self.assertRaises(ValueError):
                validate_payload(data)
        with tempfile.TemporaryDirectory(
            dir=str(Path(tempfile.gettempdir()).resolve())
        ) as tmp:
            path = Path(tmp) / "bad.json"
            for content in ('{"a":1,"a":2}', '{"a":1e999}', "[" * 26 + "0" + "]" * 26):
                path.write_text(content)
                with self.assertRaises(ValueError):
                    read_payload(path)
            path.write_text("{}")
            link = Path(tmp) / "link.json"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                read_payload(link)

    def test_references_applicability_and_history_origins(self):
        s = synthetic_preparation("standalone", NOW)
        original = s.to_dict()
        for mutate in (
            lambda d: d["obligations"][0].update(due=True),
            lambda d: next(iter(d["observations"].values()))["binding"].update(
                snapshot_id="missing"
            ),
            lambda d: next(iter(d["observations"].values())).update(issue_id="missing"),
        ):
            data = copy.deepcopy(original)
            mutate(data)
            with self.assertRaises(ValueError):
                validate_payload(data)
        p03 = next(k for k in s.observations if "|P03|" in k)
        s.observations[p03]["values"]["receipt_id"] = s.observations[p03]["id"]
        with self.assertRaises(ValueError):
            validate_payload(s.to_dict())

    def test_html_escaped_and_historical_import_not_migration(self):
        s = synthetic_preparation("standalone", NOW)
        next(iter(s.observations.values()))["rationale"] = "<script>alert(1)</script>"
        html = report_html(s, NOW)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("Mandatory storage obligations", html)
        old = historical_record(s.baseline["record"])
        self.assertEqual(2, old["data"]["schema"])
        self.assertIn("Historical", old["label"])

    def test_initial_she_requires_peer_host_current_infrastructure(self):
        s = synthetic_preparation("she", NOW)
        del s._data["current_a"]["observations"]["R03|host02|"]
        self.assertFalse(s.summary(NOW)["ready"])

    def test_open_issue_blocks_action_and_resolution_needs_recheck(self):
        s = synthetic_preparation("standalone", NOW)
        key = next(iter(s.required()))
        issue = s.record_issue(
            key, "Qualified kernel", "Mismatch", "SC", "S05", "synthetic", now=NOW
        )
        self.assertFalse(s.summary(NOW)["ready"])
        with self.assertRaises(ValueError):
            s.resolve_issue(issue, now=NOW)
        with self.assertRaises(ValueError):
            s.record_action(
                "completed",
                NOW.isoformat(),
                NOW.isoformat(),
                "engine",
                "Observed",
                "synthetic",
                NOW,
            )

    def test_complete_paths_and_independent_host_storage(self):
        for topology in ("standalone", "she"):
            s = synthetic_preparation(topology, NOW)
            now = NOW
            stages = [(s.stage, s.target, "")]
            stages += [
                ("host-enroll", h, "")
                for h in (
                    ("host01", "host02") if topology == "standalone" else ("host02",)
                )
            ]
            stages += [("storage-attach", "host01", "vm-data")]
            for stage, host, resource in stages:
                s.select_stage(
                    stage,
                    host,
                    resource,
                    (
                        "additional SHE"
                        if topology == "she" and stage == "host-enroll"
                        else "ordinary KVM"
                    ),
                )
                fill_synthetic_stage(s, now)
                self.assertTrue(s.summary(now)["ready"], s.summary(now)["blockers"])
                s.record_action(
                    "completed",
                    now.isoformat(),
                    now.isoformat(),
                    "Synthetic identity",
                    "Synthetic successful action",
                    "synthetic",
                    now,
                )
                now += timedelta(minutes=1)
            self.assertFalse(s.summary(now)["storage_complete"])
            s.select_stage("host-storage-complete", "host01")
            fill_synthetic_stage(s, now)
            self.assertTrue(s.summary(now)["ready"], s.summary(now)["blockers"])
            self.assertFalse(s.summary(now)["storage_complete"])
            s.select_stage("host-storage-complete", "host02")
            fill_synthetic_stage(s, now)
            self.assertTrue(s.summary(now)["storage_complete"])
            validate_payload(s.to_dict())


if __name__ == "__main__":
    unittest.main()


class RegressionTests(unittest.TestCase):
    def test_cycle_extension_cannot_revive_old_observations(self):
        s = synthetic_preparation("standalone", NOW)
        later = NOW + timedelta(days=5)
        s.begin_cycle(
            s.cycle["id"],
            __import__("readiness_model").stamp(s.cycle["start"]),
            later + timedelta(days=1),
        )
        self.assertFalse(s.summary(later)["ready"])

    def test_old_precheck_and_unreviewed_warning_cannot_pass(self):
        s = synthetic_preparation("standalone", NOW)
        key = next(k for k in s.required() if "|P03|" in k)
        o = s.observations[key]
        o["values"]["run_start"] = o["values"]["run_end"] = (
            NOW - timedelta(days=2)
        ).isoformat()
        self.assertEqual("BLOCKED", s.result(key, NOW)[0])
        s = synthetic_preparation("standalone", NOW)
        s.observations[key]["values"]["findings"][0].update(
            severity="WARN", disposition=""
        )
        self.assertEqual("BLOCKED", s.result(key, NOW)[0])

    def test_manifest_cannot_disable_required_first_she_firewalld(self):
        s = synthetic_preparation("she", NOW)
        p = copy.deepcopy(s.profiles)
        p["host01"]["services"] = [{"name": "firewalld", "expected": "inactive"}]
        s.configure(s.plan, p, NOW)
        fill_synthetic_stage(s, NOW)
        self.assertFalse(s.summary(NOW)["ready"])

    def test_forged_completed_receipt_and_nested_a_chronology_rejected(self):
        s = synthetic_preparation("standalone", NOW)
        s.record_action(
            "completed",
            NOW.isoformat(),
            NOW.isoformat(),
            "Synthetic engine",
            "Synthetic outcome",
            "synthetic",
            NOW,
        )
        data = s.to_dict()
        next(o for o in data["observations"].values() if "|P01|" in o["key"])["values"][
            "running_kernel"
        ] = "wrong"
        with self.assertRaises(ValueError):
            validate_payload(data)
        data = synthetic_preparation("standalone", NOW).to_dict()
        next(iter(data["current_a"]["observations"].values()))["interpreted_at"] = (
            NOW - timedelta(days=1)
        ).isoformat()
        with self.assertRaises(ValueError):
            validate_payload(data)
        data = synthetic_preparation("standalone", NOW).to_dict()
        data["snapshots"][0]["source_catalog"]["qualification_findings"] = []
        with self.assertRaises(ValueError):
            validate_payload(data)

    def test_structured_failed_then_successful_corrections_and_stale_resolution(self):
        s = synthetic_preparation("standalone", NOW)
        key = next(iter(s.required()))
        issue = s.record_issue(
            key,
            "Qualified kernel",
            "Wrong boot",
            "SC",
            "S05",
            "synthetic",
            NOW,
            impact="Blocks Engine setup",
        )
        attempt = {
            "proposed_reference": "Synthetic console correction",
            "decision": "approved",
            "actual_action": "Synthetic reboot",
            "start": NOW.isoformat(),
            "end": NOW.isoformat(),
            "result": "failed",
            "changed_dependencies": "Kernel and boot evidence",
        }
        s.correct_issue(
            issue, "Failed reboot attempt", "synthetic", NOW, attempt=attempt
        )
        with self.assertRaises(ValueError):
            s.resolve_issue(issue, NOW)
        attempt["result"] = "successful"
        s.correct_issue(issue, "Boot corrected", "synthetic", NOW, attempt=attempt)
        fill_synthetic_stage(s, NOW)
        s.resolve_issue(issue, NOW)
        self.assertEqual("Resolved", s.issue_state(s.issues[0], NOW))
        validate_payload(s.to_dict())
        resolved_history = copy.deepcopy(s.issues[0]["transitions"])
        s.resolve_issue(issue, NOW)
        self.assertEqual(resolved_history, s.issues[0]["transitions"])
        validate_payload(s.to_dict())
        reopened = from_dict(s.to_dict(), NOW + timedelta(minutes=1))
        self.assertIn(
            "Awaiting recheck",
            reopened.issue_state(reopened.issues[0], NOW + timedelta(minutes=1)),
        )
        later = NOW + timedelta(minutes=2)
        with self.assertRaises(ValueError):
            reopened.resolve_issue(issue, later)
        reopened.begin_cycle("Recheck", later, later + timedelta(hours=1))
        fill_synthetic_stage(reopened, later)
        reopened.resolve_issue(issue, later)
        self.assertEqual(resolved_history, reopened.issues[0]["transitions"])
        validate_payload(reopened.to_dict())

    def test_limits_reject_without_mutating_active_state(self):
        s = synthetic_preparation("standalone", NOW)
        while len(s._data["snapshots"]) < 100:
            s._snapshot(NOW)
        before = copy.deepcopy(s._data)
        with self.assertRaises(ValueError):
            s.set_source("other", "other", NOW)
        self.assertEqual(before, s._data)
        s = synthetic_preparation("standalone", NOW)
        key = next(iter(s.required()))
        issue = s.record_issue(
            key, "Expected", "Observed", "SC", "S05", "synthetic", NOW
        )
        transition = s.issues[0]["transitions"][0]
        s.issues[0]["transitions"] = [copy.deepcopy(transition) for _ in range(500)]
        before = copy.deepcopy(s._data)
        with self.assertRaises(ValueError):
            s.record_issue(key, "Expected", "Observed", "SC", "S05", "synthetic", NOW)
        self.assertEqual(before, s._data)
        s = synthetic_preparation("standalone", NOW)
        o = next(iter(s._data["current_a"]["observations"].values()))
        s._data["current_a"]["history"] = [copy.deepcopy(o) for _ in range(1000)]
        before = copy.deepcopy(s._data)
        obs = s.observations[key]
        with self.assertRaises(ValueError):
            s.submit(
                key,
                obs["values"],
                NOW.isoformat(),
                "synthetic",
                "PASS",
                "SC",
                "Recheck",
                NOW,
            )
        self.assertEqual(before, s._data)

    def test_mixed_history_origin_cannot_become_real_ready(self):
        s = synthetic_preparation("standalone", NOW)
        next(iter(s._data["baseline"]["record"]["observations"].values()))[
            "origin"
        ] = "administrator-supplied"
        self.assertIn("Mixed", s.summary(NOW)["state"])
        self.assertFalse(s.summary(NOW)["ready"])


class ProtocolTests(unittest.TestCase):
    def test_protocol_specific_fields_and_existing_fc_domain(self):
        for protocol, field in [
            ("NFS", "server_export"),
            ("iSCSI", "target_iqn"),
            ("FC", "hba_wwpn"),
        ]:
            s = synthetic_preparation("she", NOW, protocol)
            prep = next(k for k in s.required() if "|P04|" in k)
            self.assertIn(field, s.observations[prep]["values"])
            self.assertTrue(s.summary(NOW)["ready"], s.summary(NOW)["blockers"])
            s.record_action(
                "completed",
                NOW.isoformat(),
                NOW.isoformat(),
                "Synthetic Engine",
                "Synthetic deployment",
                "synthetic",
                NOW,
            )
            later = NOW + timedelta(minutes=1)
            s.select_stage("host-enroll", "host02", role="additional SHE")
            fill_synthetic_stage(s, later)
            self.assertTrue(s.summary(later)["ready"], s.summary(later)["blockers"])
            self.assertNotIn(
                "appliance",
                s.observations[next(k for k in s.required() if "|P01|" in k)]["values"],
            )
            p02 = next(k for k in s.required() if "|P02|" in k)
            s.observations[p02]["values"]["engine_domain"] = "wrong-domain"
            self.assertEqual("FAIL", s.result(p02, later)[0])

    def test_partial_attachment_is_unresolved_not_deferred(self):
        s = synthetic_preparation("she", NOW)
        s.record_action(
            "partial",
            NOW.isoformat(),
            NOW.isoformat(),
            "Uncertain Engine",
            "Synthetic partial deployment",
            "synthetic",
            NOW,
        )
        engine = [
            o
            for o in s.obligations(NOW)
            if o["host"] == "host01" and o["resource"] == "engine-storage"
        ]
        self.assertTrue(all(o["due"] for o in engine))
        self.assertTrue(all(o["state"] != "Not due yet" for o in engine))


class BoundaryTests(unittest.TestCase):
    def test_update_a_history_limit_is_transactional(self):
        from preparation_model import restore_a

        s = synthetic_preparation("standalone", NOW)
        key = next(iter(s.required()))
        o = s.observations[key]
        s.submit(
            key,
            o["values"],
            NOW.isoformat(),
            "synthetic",
            "PASS",
            "SC",
            "Fresh recheck",
            NOW,
        )
        a = restore_a(s._data["current_a"])
        a.history = [
            copy.deepcopy(next(iter(a.observations.values()))) for _ in range(1000)
        ]
        original = copy.deepcopy(s._data)
        with self.assertRaises(ValueError):
            s.update_a(a, NOW)
        self.assertEqual(original, s._data)

    def test_actual_serialized_size_checked_before_file_write(self):
        import json
        from preparation_records import save_record, MAX_BYTES
        from preparation_model import identifier

        s = synthetic_preparation("standalone", NOW)
        o = next(iter(s.observations.values()))
        for _ in range(700):
            h = copy.deepcopy(o)
            h["id"] = identifier()
            h["reviewer"] = "r" * 2000
            h["rationale"] = "x" * 2000
            s.history.append(h)
        # Add rows until pretty encoding exceeds the bound while compact remains valid.
        while (
            len(json.dumps(s.to_dict(), indent=2, ensure_ascii=False).encode())
            <= MAX_BYTES
        ):
            h = copy.deepcopy(s.history[0])
            h["id"] = identifier()
            s.history.append(h)
        validate_payload(s.to_dict())
        with tempfile.TemporaryDirectory(
            dir=str(Path(tempfile.gettempdir()).resolve())
        ) as tmp:
            with self.assertRaises(ValueError):
                save_record(s, Path(tmp))
            self.assertEqual([], list(Path(tmp).iterdir()))


class EvidenceBoundaryTests(unittest.TestCase):
    def test_submission_keeps_collection_time_and_stronger_physical_boundary(self):
        s = synthetic_preparation("standalone", NOW)
        key = next(iter(s.required()))
        values = copy.deepcopy(s.observations[key]["values"])
        values["running_kernel"] = "wrong"
        s.submit(
            key,
            values,
            NOW.isoformat(),
            "synthetic",
            "PASS",
            "SC",
            "Observed before typing",
            NOW + timedelta(seconds=20),
        )
        self.assertEqual("FAIL", s.result(key, NOW + timedelta(seconds=20))[0])
        s.invalidate(NOW + timedelta(seconds=30))
        boundary = s._data["invalidated_at"]
        values["running_kernel"] = "another wrong value"
        s.submit(
            key,
            values,
            NOW.isoformat(),
            "synthetic",
            "PASS",
            "SC",
            "Old evidence after actual change",
            NOW + timedelta(seconds=40),
        )
        self.assertEqual(boundary, s._data["invalidated_at"])
        self.assertEqual("STALE", s.result(key, NOW + timedelta(seconds=40))[0])


class CycleBoundaryTests(unittest.TestCase):
    def test_extending_cycle_never_lowers_a_later_physical_boundary(self):
        from readiness_model import stamp

        s = synthetic_preparation("standalone", NOW)
        key = next(iter(s.required()))
        o = copy.deepcopy(s.observations[key])
        s.invalidate(NOW + timedelta(seconds=10))
        boundary = s._data["invalidated_at"]
        s.begin_cycle(
            s.cycle["id"],
            stamp(s.cycle["start"]),
            stamp(s.cycle["expiry"]) + timedelta(hours=1),
        )
        s.submit(
            key,
            o["values"],
            NOW.isoformat(),
            "synthetic",
            "PASS",
            "SC",
            "Old observation",
            NOW + timedelta(seconds=15),
        )
        self.assertEqual(boundary, s._data["invalidated_at"])
        self.assertEqual("STALE", s.result(key, NOW + timedelta(seconds=15))[0])
