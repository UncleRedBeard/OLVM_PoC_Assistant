"""Native start qualification and sequence-specific cumulative reports."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from test_template_vm import NOW
import unittest
from readiness_model import stamp
from template_vm_practice import complete_practice, observe, perform
from template_vm_records import validate_payload


class OperationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from template_vm_practice import complete_practice

        cls.fixture = complete_practice("standalone", NOW)

    def sample(self):
        return deepcopy(self.fixture)

    def test_missing_receipt_cannot_be_laundered_by_matching_guest(self):
        from template_vm_records import validate_payload

        for kind, check in (
            ("start-test-vm", "TV05"),
            ("guest-file-probe", "TV07"),
            ("guest-connectivity-probe", "TV10"),
        ):
            with self.subTest(kind=kind):
                s, at = self.sample()
                data = s.to_dict()
                action = next(
                    e
                    for e in data["template_vm"]["events"]
                    if e["kind"] == "action" and e["payload"]["action"] == kind
                )
                action["payload"]["receipt_ref"] = None
                # Keep matching actual facts, but omit later dependent actions/reviews.
                cutoff = next(
                    e["sequence"]
                    for e in data["template_vm"]["events"]
                    if e["kind"] == "observe" and e["payload"]["check"] == check
                )
                data["template_vm"]["events"] = data["template_vm"]["events"][:cutoff]
                r = validate_payload(data, at)
                self.assertEqual(r.result(check, now=at)[0], "UNQUALIFIED")
                self.assertFalse(r.summary(at)["satisfied"])

    def test_late_before_equal_and_unknown_invalidation_disqualifies_start(self):
        for kind in ("start-test-vm", "guest-file-probe", "guest-connectivity-probe"):
            for timing in ("before", "equal", "unknown", "after"):
                with self.subTest(kind=kind, timing=timing):
                    s, at = self.sample()
                    a = next(a for a in s.actions.values() if a["action"] == kind)
                    plan = deepcopy(s.plan)
                    if kind == "start-test-vm":
                        plan["guest"]["expected_initialization_status"] = "different"
                    elif kind == "guest-file-probe":
                        plan["guest"]["probe_bytes"] = 32
                    else:
                        plan["guest"]["endpoints"][0][
                            "expected"
                        ] = "Different acceptance"
                    when = (
                        None
                        if timing == "unknown"
                        else (
                            stamp(a["started_at"])
                            + timedelta(
                                seconds={"before": -1, "equal": 0, "after": 1}[timing]
                            )
                        ).isoformat()
                    )
                    s.configure(plan, "synthetic", at + timedelta(seconds=2), when)
                    self.assertEqual(s.eligible(s.ref(a["id"])), timing == "after")
                    if timing != "after":
                        self.assertTrue(s.history_blockers(at + timedelta(seconds=2)))

    def test_identical_terminal_progress_is_corroboration(self):
        from template_vm_practice import comparison

        s, at = self.sample()
        a = next(iter(s.actions.values()))
        p = {
            k: deepcopy(a[k])
            for k in (
                "outcome",
                "ended_at",
                "effects",
                "returned",
                "details",
                "evidence_refs",
            )
        }
        p.update(
            action_ref=s.ref(a["id"]),
            previous_report_ref=s.ref(a["id"]),
            operation_match=comparison("Same operation"),
        )
        s.progress(p, "synthetic", at)
        self.assertTrue(s.eligible(s.ref(a["id"])))
        self.assertTrue(s.summary(at)["satisfied"], s.summary(at)["blockers"])
        self.assertEqual(len(s.actions), 5)

    def test_terminal_conflict_and_bad_attribution_block(self):
        from template_vm_practice import comparison

        for mutation in ("failure", "task", "comparison"):
            s, at = self.sample()
            a = next(iter(s.actions.values()))
            p = {
                k: deepcopy(a[k])
                for k in (
                    "outcome",
                    "ended_at",
                    "effects",
                    "returned",
                    "details",
                    "evidence_refs",
                )
            }
            p.update(
                action_ref=s.ref(a["id"]),
                previous_report_ref=s.ref(a["id"]),
                operation_match=comparison("Same operation"),
            )
            if mutation == "failure":
                p["outcome"] = "failed"
            elif mutation == "task":
                p["returned"]["task_ids"] = ["other-task"]
            else:
                p["operation_match"]["result"] = "unverified"
            s.progress(p, "synthetic", at)
            self.assertFalse(s.eligible(s.ref(a["id"])))
            self.assertFalse(s.summary(at)["satisfied"])
            self.assertEqual(
                s.operation_state(s.ref(a["id"]))["report"]["outcome"], "succeeded"
            )


if __name__ == "__main__":
    unittest.main()


class ProgressRecoveryTests(unittest.TestCase):
    setUpClass = classmethod(OperationTests.setUpClass.__func__)
    sample = OperationTests.sample

    def prefix(self, action, include=True):
        from template_vm_records import validate_payload

        s, at = self.sample()
        data = s.to_dict()
        event = next(
            e
            for e in data["template_vm"]["events"]
            if e["kind"] == "action" and e["payload"]["action"] == action
        )
        data["template_vm"]["events"] = data["template_vm"]["events"][
            : event["sequence"] - (0 if include else 2)
        ]
        return validate_payload(data, at), at, event

    def test_partial_final_preserves_one_execution_and_old_postcheck(self):
        from template_vm_records import validate_payload
        from template_vm_practice import comparison, binding, observe

        s, at = self.sample()
        data = s.to_dict()
        a = next(
            e
            for e in data["template_vm"]["events"]
            if e["kind"] == "action" and e["payload"]["action"] == "import-template"
        )
        final = deepcopy(a["payload"])
        data["template_vm"]["events"] = data["template_vm"]["events"][: a["sequence"]]
        a["payload"].update(outcome="partial", ended_at=None)
        a["payload"]["effects"] = [
            dict(
                kind="transfer-started",
                observed_at=at.isoformat(),
                object_ids=["task-" + a["payload"]["request_id"]],
                evidence_refs=["Synthetic transfer"],
            )
        ]
        a["payload"]["returned"].update(
            template_id=None, template_version=None, disk_ids=[]
        )
        s = validate_payload(data, at)
        s.bind(binding(s, 1), "synthetic", at)
        observe(s, "TV03", at)
        old = s.current("TV03")["id"]
        self.assertEqual(s.result("TV03", now=at)[0], "UNQUALIFIED")
        final["effects"] = deepcopy(a["payload"]["effects"]) + final["effects"]
        progress = {
            k: deepcopy(final[k])
            for k in (
                "outcome",
                "ended_at",
                "effects",
                "returned",
                "details",
                "evidence_refs",
            )
        }
        progress.update(
            action_ref=s.ref(a["id"]),
            previous_report_ref=s.ref(a["id"]),
            operation_match=comparison("Same original task and request"),
        )
        s.progress(progress, "synthetic", at)
        self.assertEqual(len(s.actions), 1)
        self.assertTrue(s.eligible(s.ref(a["id"])))
        self.assertEqual(s.assess(s.events[old], at)[0], "UNQUALIFIED")
        observe(s, "TV03", at)
        self.assertEqual(s.result("TV03", now=at)[0], "PASS")
        self.assertTrue(
            any(
                "consumes" in gap
                for gap in s.gate("import-template", s.scope_for("import-template"), at)
            )
        )

    def test_unknown_to_final_and_late_actual_end(self):
        from template_vm_records import validate_payload
        from template_vm_practice import comparison

        s, at = self.sample()
        data = s.to_dict()
        a = next(e for e in data["template_vm"]["events"] if e["kind"] == "action")
        final = deepcopy(a["payload"])
        data["template_vm"]["events"] = data["template_vm"]["events"][: a["sequence"]]
        a["at"] = (at + timedelta(seconds=3)).isoformat()
        a["payload"].update(
            outcome="unknown",
            ended_at=None,
            effects=[
                dict(
                    kind="unknown",
                    observed_at=None,
                    object_ids=[],
                    evidence_refs=["Unknown result"],
                )
            ],
        )
        a["payload"]["returned"].update(
            template_id=None, template_version=None, disk_ids=[]
        )
        s = validate_payload(data, at + timedelta(seconds=3))
        p = {
            k: deepcopy(final[k])
            for k in (
                "outcome",
                "ended_at",
                "effects",
                "returned",
                "details",
                "evidence_refs",
            )
        }
        p.update(
            action_ref=s.ref(a["id"]),
            previous_report_ref=s.ref(a["id"]),
            operation_match=comparison("Same operation"),
        )
        s.progress(p, "synthetic", at + timedelta(seconds=4))
        self.assertTrue(s.eligible(s.ref(a["id"])))
        self.assertLess(stamp(p["ended_at"]), stamp(a["at"]))

    def test_expiry_start_is_unqualified(self):
        for kind in ("start-test-vm", "guest-file-probe", "guest-connectivity-probe"):
            s, at, event = self.prefix(kind)
            action = s.actions[event["id"]]
            receipt = s.receipts[action["receipt_ref"]["id"]]
            candidate = deepcopy(action)
            candidate["started_at"] = receipt["expiry"]
            with self.subTest(kind=kind):
                self.assertFalse(s.valid_at_start(candidate))

    def test_full_fresh_probe_recovery_and_reopen_gap(self):
        from template_vm_practice import perform, observe

        s, at, _ = self.prefix("guest-file-probe", False)
        old = perform(s, "guest-file-probe", at, outcome="failed")
        issue = s.record_issue(
            old,
            "TV07",
            "Small write/read",
            "Failed result",
            "Blocks guest check",
            "Synthetic SC",
            True,
            ["Synthetic failure"],
            "synthetic",
            at,
        )
        fresh = perform(
            s,
            "guest-file-probe",
            at,
            request_id="new-probe",
            recovery_of=old,
            file_path="/var/tmp/olvm-poc.new/probe.txt",
        )
        check = observe(s, "TV07", at)
        correction = s.correct(
            issue,
            fresh,
            at.isoformat(),
            "succeeded",
            "New private file probe",
            ["Synthetic correction"],
            "synthetic",
            at,
        )
        s.resolve(
            issue,
            correction,
            [check],
            "Synthetic reviewer",
            "Fresh bound recheck",
            "synthetic",
            at,
        )
        self.assertTrue(s.probe_recovered(s.actions[old["id"]], at))
        self.assertFalse(s.eligible(old))
        self.assertEqual(s.history_blockers(at), [])
        s.reopen("synthetic", at)
        self.assertFalse(s.probe_recovered(s.actions[old["id"]], at))
        self.assertTrue(s.history_blockers(at))

    def test_unknown_end_cannot_be_recovered(self):
        from template_vm_records import validate_payload

        s, at, event = self.prefix("guest-file-probe")
        data = s.to_dict()
        a = data["template_vm"]["events"][-1]
        a["payload"].update(outcome="unknown", ended_at=None)
        s = validate_payload(data, at)
        ref = s.ref(a["id"])
        s.record_issue(
            ref,
            "TV07",
            "known end",
            "unknown",
            "block",
            "SC",
            True,
            ["evidence"],
            "synthetic",
            at,
        )
        with self.assertRaisesRegex(ValueError, "ended"):
            s.review(
                "guest-file-probe",
                s.scope_for("guest-file-probe"),
                "recovery",
                "synthetic",
                at,
                ref,
            )

    def test_existing_template_inspection_without_fabricated_import(self):
        from template_vm_practice import start_practice, observe, binding, perform

        s, at = start_practice("standalone", NOW)
        for c in ("TV01", "TV02"):
            observe(s, c, at)
        s.bind(binding(s, 1), "synthetic", at)
        scope = s.scope_for("inspect-existing")
        receipt = s.review(
            "inspect-existing", scope, "inspect-template", "synthetic", at
        )
        payload = dict(
            action="inspect-existing",
            receipt_ref=receipt,
            plan_ref=s.plan_ref,
            binding_ref=s.binding_ref,
            scope=scope,
            request_id="inspect-template",
            started_at=at.isoformat(),
            ended_at=at.isoformat(),
            outcome="succeeded",
            effects=[
                dict(
                    kind="inspection-only",
                    observed_at=at.isoformat(),
                    object_ids=["synthetic-template"],
                    evidence_refs=["Independent existing template evidence"],
                )
            ],
            returned=dict(
                template_id="synthetic-template",
                template_version="1",
                vm_id=None,
                disk_ids=["synthetic-template-disk"],
                nic_ids=[],
                task_ids=[],
                file_paths=[],
            ),
            details="Qualified independently existing template inspection",
            evidence_refs=["Synthetic read-only inspection"],
        )
        s.record_action(payload, "synthetic", at)
        observe(s, "TV03", at)
        self.assertEqual(s.result("TV03", now=at)[0], "PASS")
        self.assertFalse(
            any(a["action"] == "import-template" for a in s.actions.values())
        )
        perform(s, "create-test-vm", at)
        self.assertEqual(len(s.actions), 2)
        self.assertFalse(s.summary(at)["satisfied"])

    def test_unqualified_import_cannot_be_laundered_by_inspection(self):
        from template_vm_records import validate_payload
        from template_vm_practice import binding

        s, at, event = self.prefix("import-template")
        data = s.to_dict()
        data["template_vm"]["events"][-1]["payload"]["receipt_ref"] = None
        s = validate_payload(data, at)
        s.bind(binding(s, 1), "synthetic", at)
        with self.assertRaisesRegex(ValueError, "Unqualified"):
            s.review(
                "inspect-existing",
                s.scope_for("inspect-existing"),
                "inspection",
                "synthetic",
                at,
            )

    def test_endpoint_a_probe_cannot_satisfy_endpoint_b(self):
        from template_vm_practice import observe

        s, at = self.sample()
        plan = deepcopy(s.plan)
        second = deepcopy(plan["guest"]["endpoints"][0])
        second["id"] = "endpoint02"
        plan["guest"]["endpoints"].append(second)
        s.configure(plan, "synthetic", at)
        for c in ("TV08", "TV09"):
            observe(s, c, at)
        v = deepcopy(s.current("TV10")["values"])
        v["endpoint_id"] = "endpoint02"
        original = next(
            a for a in s.actions.values() if a["action"] == "guest-connectivity-probe"
        )
        refs = [s.ref(s.current(c)["id"]) for c in ("TV08", "TV09")] + [
            s.ref(original["id"])
        ]
        s.observe("TV10", v, at.isoformat(), "synthetic", at, prerequisite_refs=refs)
        self.assertEqual(s.result("TV10", "endpoint02", at)[0], "UNQUALIFIED")

    def test_progress_forward_owner_and_future_times_reject_transactionally(self):
        from template_vm_practice import comparison

        for mutation in ("owner", "future", "previous"):
            s, at = self.sample()
            a = next(iter(s.actions.values()))
            old = s.to_dict()
            p = {
                k: deepcopy(a[k])
                for k in (
                    "outcome",
                    "ended_at",
                    "effects",
                    "returned",
                    "details",
                    "evidence_refs",
                )
            }
            p.update(
                action_ref=s.ref(a["id"]),
                previous_report_ref=s.ref(a["id"]),
                operation_match=comparison("Same operation"),
            )
            if mutation == "owner":
                p["action_ref"]["owner"] = "wrong-owner"
            elif mutation == "future":
                p["ended_at"] = (at + timedelta(seconds=1)).isoformat()
            else:
                p["previous_report_ref"]["id"] = "future-report"
            with self.assertRaises(ValueError):
                s.progress(p, "synthetic", at)
            self.assertEqual(s.to_dict(), old)

    def test_every_file_probe_uses_a_new_private_directory_and_file(self):
        from template_vm_practice import perform, observe

        for file in (
            "/var/tmp/olvm-poc.synthetic/probe.txt",
            "/var/tmp/olvm-poc.synthetic/new-name.txt",
        ):
            s, at = self.sample()
            at += timedelta(seconds=1)
            new = perform(
                s,
                "guest-file-probe",
                at,
                request_id="duplicate-path-probe",
                file_path=file,
            )
            observe(s, "TV07", at)
            self.assertFalse(s.eligible(new))
            self.assertEqual(s.result("TV07", now=at)[0], "UNQUALIFIED")

    def test_distinct_new_private_directory_is_eligible(self):
        from template_vm_practice import perform, observe

        s, at = self.sample()
        original = next(
            a for a in s.actions.values() if a["action"] == "guest-file-probe"
        )
        at += timedelta(seconds=1)
        new = perform(
            s,
            "guest-file-probe",
            at,
            request_id="fresh-second-probe",
            file_path="/var/tmp/olvm-poc.second/probe.txt",
        )
        observe(s, "TV07", at)
        self.assertTrue(s.eligible(new))
        self.assertTrue(s.eligible(s.ref(original["id"])))
        self.assertEqual(s.result("TV07", now=at)[0], "PASS")

    def test_operation_unavailable_before_its_original_sequence(self):
        s, at = self.sample()
        action = next(iter(s.actions.values()))
        self.assertFalse(s.eligible(s.ref(action["id"]), action["sequence"] - 1))

    def test_reopen_and_new_cycle_preserve_recorded_historical_start_eligibility(self):
        s, at = self.sample()
        action = next(a for a in s.actions.values() if a["action"] == "start-test-vm")
        ref = s.ref(action["id"])
        self.assertTrue(s.eligible(ref))
        s.reopen("synthetic", at)
        self.assertTrue(s.eligible(ref))
        s.begin_cycle("new cycle", at, at + timedelta(minutes=5), "synthetic", at)
        self.assertTrue(s.eligible(ref))
        self.assertEqual(s.result("TV05", now=at)[0], "STALE")


class ObservedProbeFailureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture, cls.at = complete_practice(
            "standalone", datetime(2026, 11, 20, 12, tzinfo=timezone.utc)
        )

    def fail_probe(self, check, field, value):
        s = deepcopy(self.fixture)
        original = deepcopy(s.current(check)["values"])
        failed = deepcopy(original)
        failed[field] = value
        observe(s, check, self.at + timedelta(seconds=1), failed)
        self.assertEqual(s.result(check, now=self.at + timedelta(seconds=1))[0], "FAIL")
        return s, original

    def test_matching_later_observation_cannot_erase_known_probe_failure(self):
        for check, field, value in (
            ("TV07", "observed_digest", "f" * 64),
            ("TV07", "write_ok", False),
            ("TV07", "read_ok", False),
            ("TV10", "successes", 0),
        ):
            with self.subTest(check=check, field=field):
                s, original = self.fail_probe(check, field, value)
                observe(s, check, self.at + timedelta(seconds=2), original)
                self.assertEqual(
                    s.result(check, now=self.at + timedelta(seconds=2))[0],
                    "UNQUALIFIED",
                )
                self.assertTrue(s.history_blockers(self.at + timedelta(seconds=2)))
                self.assertFalse(s.summary(self.at + timedelta(seconds=2))["satisfied"])

    def test_known_failure_survives_plan_cycle_and_detached_replay(self):
        s, _ = self.fail_probe("TV07", "read_ok", False)
        at = self.at + timedelta(seconds=2)
        plan = deepcopy(s.plan)
        plan["rationale"] = "Reviewed unchanged intent, new label"
        s.configure(plan, "synthetic", at)
        s.begin_cycle("A new label", at, at + timedelta(minutes=5), "synthetic", at)
        replay = validate_payload(s.to_dict(), at)
        self.assertTrue(replay.history_blockers(at))
        self.assertTrue(
            replay.eligible(
                next(
                    replay.ref(a["id"])
                    for a in replay.actions.values()
                    if a["action"] == "guest-file-probe"
                )
            )
        )

    def test_reported_success_observed_failure_uses_complete_recovery_chain(self):
        s, _ = self.fail_probe("TV07", "read_ok", False)
        at = self.at + timedelta(seconds=1)
        original = next(
            s.ref(a["id"])
            for a in s.actions.values()
            if a["action"] == "guest-file-probe"
        )
        self.assertTrue(s.eligible(original))
        self.assertTrue(s.history_blockers(at))
        issue = s.record_issue(
            original,
            "TV07",
            "Readable exact bytes",
            "Read failed",
            "Blocks guest storage",
            "Synthetic SC",
            True,
            ["Synthetic failure"],
            "synthetic",
            at,
        )
        at += timedelta(seconds=1)
        new = perform(
            s,
            "guest-file-probe",
            at,
            request_id="fresh-after-observed-failure",
            recovery_of=original,
            file_path="/var/tmp/olvm-poc.observed-recovery/probe.txt",
        )
        recheck = observe(s, "TV07", at)
        self.assertTrue(s.history_blockers(at))
        correction = s.correct(
            issue,
            new,
            at.isoformat(),
            "succeeded",
            "Fresh probe and artifact",
            ["Synthetic correction"],
            "synthetic",
            at,
        )
        s.resolve(
            issue,
            correction,
            [recheck],
            "Synthetic reviewer",
            "Fresh exact recovery",
            "synthetic",
            at,
        )
        self.assertEqual(s.history_blockers(at), [])
        self.assertTrue(s.eligible(original))
        self.assertTrue(s.summary(at)["satisfied"])
        s.reopen("synthetic", at)
        self.assertTrue(s.history_blockers(at))

    def test_changed_current_intent_does_not_invent_historical_failure(self):
        s = deepcopy(self.fixture)
        at = self.at + timedelta(seconds=1)
        original = deepcopy(s.current("TV10"))
        plan = deepcopy(s.plan)
        plan["guest"]["endpoints"][0]["expected"] = "New untested criterion"
        s.configure(plan, "synthetic", at)
        self.assertEqual(s.result("TV10", now=at)[0], "STALE")
        self.assertEqual(s.history_blockers(at), [])
        fields = (
            "check",
            "subject",
            "plan_ref",
            "cycle_ref",
            "binding_ref",
            "upstream_refs",
            "prerequisite_refs",
            "observed_at",
            "method",
            "reviewer",
            "rationale",
            "outcome",
            "values",
            "evidence_refs",
        )
        s.append(
            "observe",
            {k: original[k] for k in fields},
            "synthetic",
            at + timedelta(seconds=1),
        )
        self.assertEqual(s.history_blockers(at + timedelta(seconds=1)), [])

    def test_failed_endpoint_recovers_only_its_exact_obligation(self):
        s = deepcopy(self.fixture)
        at = self.at + timedelta(seconds=1)
        plan = deepcopy(s.plan)
        second = deepcopy(plan["guest"]["endpoints"][0])
        second["id"] = "endpoint02"
        plan["guest"]["endpoints"].append(second)
        s.configure(plan, "synthetic", at)
        for check in ("TV08", "TV09", "TV10"):
            observe(s, check, at)
        bad = deepcopy(s.current("TV10", "endpoint01")["values"])
        bad["successes"] = 0
        observe(s, "TV10", at, bad)
        original = next(
            s.ref(a["id"])
            for a in s.actions.values()
            if a["action"] == "guest-connectivity-probe"
        )
        self.assertTrue(s.eligible(original))
        self.assertTrue(s.history_blockers(at))
        issue = s.record_issue(
            original,
            "TV10",
            "All intended replies",
            "No replies",
            "Blocks endpoint",
            "Synthetic SC",
            True,
            ["Synthetic failure"],
            "synthetic",
            at,
        )
        with self.assertRaisesRegex(ValueError, "exact original obligation"):
            s.review(
                "guest-connectivity-probe",
                s.scope_for("guest-connectivity-probe", "endpoint02"),
                "wrong-endpoint-recovery",
                "synthetic",
                at,
                original,
            )
        new = perform(
            s,
            "guest-connectivity-probe",
            at,
            "endpoint01",
            request_id="matching-endpoint-recovery",
            recovery_of=original,
        )
        check = observe(s, "TV10", at, obligation="endpoint01")
        correction = s.correct(
            issue,
            new,
            at.isoformat(),
            "succeeded",
            "Fresh matching endpoint probe",
            ["Synthetic correction"],
            "synthetic",
            at,
        )
        s.resolve(
            issue,
            correction,
            [check],
            "Synthetic reviewer",
            "Fresh endpoint evidence",
            "synthetic",
            at,
        )
        self.assertEqual(s.history_blockers(at), [])
        self.assertEqual(s.result("TV10", "endpoint02", at)[0], "MISSING")
        perform(s, "guest-connectivity-probe", at, "endpoint02")
        observe(s, "TV10", at, obligation="endpoint02")
        self.assertTrue(s.summary(at)["satisfied"])

    def test_explicit_action_subject_wins_over_reference_order(self):
        for prepend in (True, False):
            with self.subTest(prepend=prepend):
                s = deepcopy(self.fixture)
                at = self.at
                original = next(
                    s.ref(a["id"])
                    for a in s.actions.values()
                    if a["action"] == "guest-connectivity-probe"
                )
                second = perform(
                    s,
                    "guest-connectivity-probe",
                    at,
                    "endpoint01",
                    request_id="same-time-second-endpoint",
                )
                observed = observe(s, "TV10", at)
                row = deepcopy(s.events[observed["id"]])
                fields = (
                    "check",
                    "subject",
                    "plan_ref",
                    "cycle_ref",
                    "binding_ref",
                    "upstream_refs",
                    "prerequisite_refs",
                    "observed_at",
                    "method",
                    "reviewer",
                    "rationale",
                    "outcome",
                    "values",
                    "evidence_refs",
                )
                payload = {k: row[k] for k in fields}
                payload["values"]["successes"] = 0
                payload["subject"] = second
                payload["prerequisite_refs"] = (
                    ([original] + payload["prerequisite_refs"])
                    if prepend
                    else (payload["prerequisite_refs"] + [original])
                )
                s.append("observe", payload, "synthetic", at)
                self.assertIn(second["id"], s.probe_failures)
                self.assertNotIn(original["id"], s.probe_failures)
                observe(s, "TV10", at)
                self.assertEqual(s.result("TV10", now=at)[0], "UNQUALIFIED")
                s.record_issue(
                    original,
                    "TV10",
                    "All replies",
                    "No replies",
                    "Blocks endpoint",
                    "SC",
                    True,
                    ["evidence"],
                    "synthetic",
                    at,
                )
                with self.assertRaisesRegex(ValueError, "failed probe"):
                    s.review(
                        "guest-connectivity-probe",
                        s.scope_for("guest-connectivity-probe", "endpoint01"),
                        "wrong-recovery",
                        "synthetic",
                        at,
                        original,
                    )

    def test_ambiguous_binding_subject_is_rejected_without_changing_history(self):
        s = deepcopy(self.fixture)
        at = self.at
        original = next(
            s.ref(a["id"])
            for a in s.actions.values()
            if a["action"] == "guest-connectivity-probe"
        )
        perform(
            s,
            "guest-connectivity-probe",
            at,
            "endpoint01",
            request_id="another-same-time-endpoint",
        )
        observed = observe(s, "TV10", at)
        row = deepcopy(s.events[observed["id"]])
        fields = (
            "check",
            "subject",
            "plan_ref",
            "cycle_ref",
            "binding_ref",
            "upstream_refs",
            "prerequisite_refs",
            "observed_at",
            "method",
            "reviewer",
            "rationale",
            "outcome",
            "values",
            "evidence_refs",
        )
        payload = {k: row[k] for k in fields}
        payload["values"]["successes"] = 0
        payload["prerequisite_refs"].insert(0, original)
        before = s.to_dict()
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            s.append("observe", payload, "synthetic", at)
        self.assertEqual(s.to_dict(), before)

    def test_action_and_its_progress_are_one_operation_dependency(self):
        from template_vm_practice import comparison

        s = deepcopy(self.fixture)
        at = self.at
        action = next(
            a for a in s.actions.values() if a["action"] == "guest-connectivity-probe"
        )
        p = {
            k: deepcopy(action[k])
            for k in (
                "outcome",
                "ended_at",
                "effects",
                "returned",
                "details",
                "evidence_refs",
            )
        }
        p.update(
            action_ref=s.ref(action["id"]),
            previous_report_ref=s.ref(action["id"]),
            operation_match=comparison("Same original operation"),
        )
        progress = s.progress(p, "synthetic", at)
        ref = observe(s, "TV10", at)
        self.assertIn(progress, s.events[ref["id"]]["prerequisite_refs"])
        self.assertEqual(s.result("TV10", now=at)[0], "PASS")
