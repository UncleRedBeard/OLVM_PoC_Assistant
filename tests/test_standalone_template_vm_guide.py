"""Drive the standalone template and guest forms on the same Task 19 notebook."""

from copy import deepcopy
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

import test_standalone_storage_network_guide as storage
from test_standalone_guide import command_texts
import standalone_template_vm_guide as guide
from template_vm_catalog import EFFECTS
from template_vm_practice import binding, comparison, practice_plan, values


def enter(form, value):
    """Enter actual widget values, including the optional and repeatable fields."""
    if form.reference_kind is not None:
        form.reference_kind.value = (
            "Source decision" if isinstance(value, str) else "Earlier TV02 reference"
        )
        enter(
            form.reference_text if isinstance(value, str) else form.reference_ref, value
        )
    elif form.optional is not None:
        form.optional.value = value is None
        if value is not None:
            enter(form.inner, value)
    elif isinstance(value, dict):
        for key, item in value.items():
            enter(form.children[key], item)
    elif isinstance(value, list):
        add, remove = form.view.children[-1].children
        for _ in range(len(value) - len(form.items)):
            add.click()
        for _ in range(len(form.items) - len(value)):
            remove.click()
        for child, item in zip(form.items, value, strict=True):
            enter(child, item)
    else:
        form.control.value = value


class StandaloneGuestTests(TestCase):
    def setUp(self):
        self.upstream = storage.StandaloneNfsTests()
        self.upstream.setUp()
        self.addCleanup(self.upstream.doCleanups)

    def click(self, label):
        self.upstream.enroll.click(self.tv.view, label)

    def event(self, kind, data):
        tv = self.tv
        tv.event_kind.value = kind
        enter(tv.event_forms[kind], data)
        self.assertEqual(tv.event_forms[kind].value(), data)
        before = len(tv.session.events)
        self.click("Record native event")
        self.assertEqual(len(tv.session.events), before + 1, (kind, tv.message.value))
        return tv.session.ref(next(reversed(tv.session.events)))

    def check(self, code, expected="PASS", **overrides):
        tv = self.tv
        tv.check.value = code
        self.assertIn(code, tv.observation_box.children[0].value)
        at = self.upstream.tick()
        row = values(tv.session, code, self.upstream.enroll.at)
        row.update(overrides)
        enter(tv.observation_form, row)
        tv.reviewer.value = "Practice admin"
        tv.rationale.value = "Compared the portal or command with the selected plan"
        tv.evidence.value = "Local synthetic evidence for " + code
        tv.observed_at.value = at
        self.click("Record observation")
        latest = tv.session.current(
            code, row.get("endpoint_id") or row.get("question_id")
        )
        self.assertIsNotNone(latest, (code, tv.message.value))
        self.assertEqual(latest["observed_at"], at, (code, tv.message.value))
        self.assertEqual(
            tv.session.assess(latest, self.upstream.enroll.at)[0], expected, code
        )
        return tv.session.ref(latest["id"])

    def review(self, action, request, recovery=None):
        tv = self.tv
        tv.action.value = action
        tv.request.value = request
        tv.recovery.value = recovery
        tv.review_reviewer.value = "Practice admin"
        tv.review_rationale.value = "Reviewed the exact operation and current evidence"
        self.click("Refresh prerequisite status")
        self.click("Record prerequisite review")
        self.assertTrue(
            tv.reviewed_steps.value, (action, tv.message.value, tv.review_gate.value)
        )
        return next(reversed(tv.session.receipts.values()))

    def operation(self, action, request, recovery=None, partial=False):
        tv = self.tv
        r = self.review(action, request, recovery)
        paths = (
            ["/var/tmp/olvm-poc." + request + "/probe.txt"]
            if action == "guest-file-probe"
            else []
        )
        temp = action == "import-template"
        returned = dict(
            template_id="synthetic-template",
            template_version="1",
            vm_id=None if temp else "synthetic-test-vm",
            disk_ids=["synthetic-template-disk" if temp else "synthetic-vm-disk"],
            nic_ids=[] if temp else ["synthetic-nic"],
            task_ids=["task-" + request],
            file_paths=paths,
        )
        endpoint = action == "guest-connectivity-probe"
        effect = dict(
            kind=EFFECTS[action],
            observed_at=self.upstream.tick(),
            object_ids=[
                (
                    "endpoint01"
                    if endpoint
                    else ("synthetic-template" if temp else "synthetic-test-vm")
                )
            ],
            evidence_refs=["Synthetic effect"],
        )
        payload = dict(
            action=action,
            receipt_ref=tv.session.ref(r["id"]),
            plan_ref=r["plan_ref"],
            binding_ref=r["binding_ref"],
            scope=r["scope"],
            request_id=request,
            started_at=r["at"],
            ended_at=self.upstream.tick(),
            outcome="succeeded",
            effects=[effect],
            returned=returned,
            details="Synthetic native outcome",
            evidence_refs=["Practice task"],
        )
        if not partial:
            result = self.event("action", payload)
            self.assertFalse(tv.reviewed_steps.value)
            return result
        ongoing = deepcopy(payload)
        ongoing.update(
            outcome="partial",
            ended_at=None,
            effects=[
                dict(
                    kind="transfer-started",
                    observed_at=effect["observed_at"],
                    object_ids=[],
                    evidence_refs=["Practice task"],
                )
            ],
        )
        ongoing["returned"].update(template_id=None, template_version=None, disk_ids=[])
        original = self.event("action", ongoing)
        self.assertFalse(tv.reviewed_steps.value)
        self.event(
            "action-progress",
            dict(
                action_ref=original,
                previous_report_ref=original,
                operation_match=comparison("Same original Manager task"),
                outcome="succeeded",
                ended_at=payload["ended_at"],
                effects=ongoing["effects"] + [effect],
                returned=returned,
                details="Original task finished",
                evidence_refs=["Practice task"],
            ),
        )
        self.assertEqual(len(tv.session.actions), 1)
        return original

    def bind(self, stage, action):
        tv = self.tv
        return self.event(
            "bind",
            dict(
                binding=binding(tv.session, stage),
                plan_ref=tv.session.plan_ref,
                action_refs=[action],
                evidence_refs=["Synthetic inventory"],
                reviewer="Practice admin",
                rationale="Read native identities",
                effective_at=self.upstream.tick(),
            ),
        )

    def exercise(self, book):
        self.tv = tv = book.tv
        tv.clock = lambda: self.upstream.enroll.at
        original = deepcopy(book.sn.session.to_dict())
        book.tabs.selected_index = 4
        self.click("Continue Storage and networks")
        self.assertIsNotNone(tv.session, tv.message.value)
        self.assertEqual(tv.session.to_dict()["base"], original)
        self.assertFalse(tv.session.events)
        self.assertEqual(tv.origin.value, "synthetic")
        p = practice_plan(tv.session)
        p["guest"]["endpoints"][0].update(
            method="qualified-service", port=443, expected="HTTPS HEAD returns HTTP 200"
        )
        p["artifact"]["staging_path"] = "/srv/poc/" + p["artifact"]["filename"]
        self.assertEqual(tv.plan_form.children["context"].value(), p["context"])
        enter(tv.plan_form, p)
        tv.plan_effect.value = self.upstream.tick()
        self.click("Record qualified plan")
        self.assertEqual(tv.session.plan, p, tv.message.value)
        tv.cycle_name.value = "Standalone guest"
        tv.cycle_start.value = self.upstream.tick()
        tv.cycle_expiry.value = (
            self.upstream.enroll.at + timedelta(minutes=4)
        ).isoformat()
        tv.cycle_reviewer.value = "Practice admin"
        tv.cycle_rationale.value = "Current evidence throughout the exercise"
        self.click("Open fresh cycle")
        self.assertIsNotNone(tv.session.cycle, tv.message.value)
        failed = self.check("TV01", "FAIL", observed_digest="f" * 64)
        self.check("TV02")
        tv.action.value = "import-template"
        tv.request.value = p["import_request_id"]
        tv.review_reviewer.value, tv.review_rationale.value = (
            "Practice admin",
            "Checking the gate",
        )
        self.click("Record prerequisite review")
        self.assertFalse(tv.session.receipts)
        self.assertFalse(tv.reviewed_steps.value)
        self.click("Refresh prerequisite status")
        self.assertIn("TV01", tv.review_gate.value)
        good = self.check("TV01")
        tv.stages.selected_index = 1
        imp = self.operation("import-template", p["import_request_id"], partial=True)
        self.assertIn(failed["id"], tv.history.value)
        self.assertNotEqual(failed, good)
        self.bind(1, imp)
        self.check("TV03")
        tv.stages.selected_index = 2
        create = self.operation("create-test-vm", p["vm_request_id"])
        self.bind(2, create)
        self.check("TV04")
        tv.stages.selected_index = 3
        start = self.operation("start-test-vm", "boot-guest")
        self.bind(3, start)
        self.check("TV05")
        self.check("TV06")
        file_action = self.operation("guest-file-probe", "first-marker")
        self.check("TV07", "FAIL", read_ok=False)
        tv.issue_subject.value = file_action
        tv.issue_check.value = "TV07"
        tv.issue_expected.value, tv.issue_observed.value = (
            "Readable marker",
            "Read failed",
        )
        tv.issue_impact.value, tv.issue_owner.value = (
            "Guest storage unverified",
            "Practice admin",
        )
        tv.issue_evidence.value = "Practice read error"
        self.click("Record issue")
        issue = tv.session.ref(next(reversed(tv.session.issues)))
        recovery = self.operation("guest-file-probe", "new-marker", file_action)
        recheck = self.check("TV07")
        correction = self.event(
            "correction",
            dict(
                issue_ref=issue,
                action_ref=recovery,
                attempted_at=self.upstream.tick(),
                result="succeeded",
                decision="New private path and observed read",
                evidence_refs=["Practice retest"],
            ),
        )
        self.event(
            "resolve",
            dict(
                issue_ref=issue,
                correction_ref=correction,
                recheck_refs=[recheck],
                reviewer="Practice admin",
                rationale="Verified fresh recovery",
            ),
        )
        self.check("TV08")
        self.check("TV09")
        self.operation("guest-connectivity-probe", "service-check")
        response = "200 192.0.2.80 192.0.2.101"
        self.check(
            "TV10",
            attempts=1,
            successes=1,
            response=response,
            comparison=comparison(p["guest"]["endpoints"][0]["expected"], response),
        )
        tv.stages.selected_index = 4
        result = tv.session.summary(tv.clock())
        self.assertTrue(result["satisfied"], result)
        self.assertIn("Practice only", tv.status.value)
        with TemporaryDirectory() as directory:
            tv.directory = Path(directory).resolve()
            self.click("Save new record")
            (record,) = tv.directory.glob("*.json")
            saved = json.loads(record.read_text())
            self.assertEqual(saved, tv.session.to_dict())
            self.click("Export HTML")
            (report,) = tv.directory.glob("*.html")
            for token in (
                failed["id"],
                recheck["id"],
                issue["id"],
                "Practice only",
                "endpoint01",
            ):
                self.assertIn(token, report.read_text())
            tv.path.value = str(record)
            self.click("Open / preview record")
            self.assertTrue(tv.session.needs_cycle)
            self.assertEqual(tv.session.to_dict()["base"], original)
            self.assertEqual(
                tv.session.to_dict()["template_vm"]["events"][:-1],
                saved["template_vm"]["events"],
            )
            self.assertFalse(tv.session.summary(tv.clock())["satisfied"])

    def test_task19_to_running_guest_in_same_main_notebook(self):
        book, _ = self.upstream.verified_storage_and_networks()
        self.exercise(book)

    def test_guide_blocks_fields_and_marker(self):
        for check in guide.STEPS:
            markup = guide.observation(check)
            self.assertIn("Example only", markup)
            self.assertIn("Field in New observation", markup)
            for block in command_texts(markup):
                subprocess.run(["bash", "-n"], input=block, text=True, check=True)
        self.assertEqual(
            sha256(b"OLVM PoC storage check\n").hexdigest(),
            "3cbb49387d3ad08654866095b395410d6d767a62625e1331cf9f4635a744ac33",
        )
        for block in [guide.MARKER, guide.HTTPS, guide.ICMP]:
            subprocess.run(["bash", "-n"], input=block, text=True, check=True)
        self.assertIn("set -e -o pipefail -C", guide.MARKER)


class GuestEvidenceBoundaryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        from template_vm_practice import start_practice, complete_practice, observe

        cls.prefix, cls.at = start_practice()
        observe(cls.prefix, "TV01", cls.at)
        observe(cls.prefix, "TV02", cls.at)
        cls.complete, cls.complete_at = complete_practice("standalone")

    def pane(self, session, at):
        from template_vm_ui import TemplateVMWorkbook

        self.now = at
        tv = TemplateVMWorkbook(Path("."), None, lambda: self.now)
        tv.install(deepcopy(session))
        return tv

    def click(self, tv, label):
        storage.enrollment.StandaloneGuideTests.click(self, tv.view, label)

    def digest_row(self, tv, collected, ok):
        tv.check.value = "TV01"
        data = values(tv.session, "TV01", self.now)
        if not ok:
            data["observed_digest"] = "e" * 64
        enter(tv.observation_form, data)
        tv.observed_at.value = collected.isoformat()
        tv.reviewer.value, tv.rationale.value, tv.evidence.value = (
            "SC",
            "Staging check",
            "Practice manifest",
        )
        before = len(tv.session.events)
        self.click(tv, "Record observation")
        self.assertEqual(len(tv.session.events), before + 1, tv.message.value)

    def review_import(self, tv):
        tv.action.value = "import-template"
        tv.request.value = tv.session.plan["import_request_id"]
        tv.review_reviewer.value, tv.review_rationale.value = (
            "SC",
            "Compared exact archive",
        )
        self.click(tv, "Record prerequisite review")
        self.assertIn(
            "Compute → Templates → Import", tv.reviewed_steps.value, tv.message.value
        )
        return tv.session.ref(next(reversed(tv.session.receipts)))

    def test_reviewed_import_actual_start_and_late_digest(self):
        from template_vm_practice import observe
        from template_vm_records import validate_payload

        for when, supplied_late, eligible in (
            (-1, False, False),
            (0, True, False),
            (-1, True, False),
            (1, True, True),
        ):
            with self.subTest(when=when, supplied_late=supplied_late):
                tv = self.pane(self.prefix, self.at)
                receipt = self.review_import(tv)
                start = self.at + timedelta(seconds=3)
                bad_at = start + timedelta(seconds=when)
                if not supplied_late:
                    self.now = bad_at
                    self.digest_row(tv, bad_at, False)
                    self.assertFalse(tv.reviewed_steps.value)
                self.now = start
                action = next(
                    a
                    for a in self.complete.actions.values()
                    if a["action"] == "import-template"
                )
                payload = {
                    k: deepcopy(v)
                    for k, v in action.items()
                    if k not in ("id", "origin", "at", "sequence", "kind")
                }
                payload.update(
                    receipt_ref=receipt,
                    scope=tv.session.scope_for("import-template"),
                    plan_ref=tv.session.plan_ref,
                    started_at=start.isoformat(),
                    ended_at=start.isoformat(),
                )
                payload["effects"][0]["observed_at"] = start.isoformat()
                tv.event_kind.value = "action"
                enter(tv.event_forms["action"], payload)
                self.click(tv, "Record native event")
                self.assertEqual(len(tv.session.actions), 1, tv.message.value)
                observed_action = tv.session.ref(next(iter(tv.session.actions)))
                self.now = start + timedelta(seconds=5)
                self.digest_row(tv, self.now, True)
                if supplied_late:
                    self.now += timedelta(seconds=1)
                    self.digest_row(tv, bad_at, False)
                self.assertEqual(tv.session.result("TV01", now=self.now)[0], "PASS")
                self.assertEqual(tv.session.eligible(observed_action), eligible)
                tv.session.bind(binding(tv.session, 1), "synthetic", self.now)
                observe(tv.session, "TV03", self.now)
                self.assertEqual(
                    tv.session.result("TV03", now=self.now)[0] == "PASS", eligible
                )
                tv.action.value = "create-test-vm"
                self.click(tv, "Refresh prerequisite status")
                self.assertEqual(
                    "Current prerequisites permit" in tv.review_gate.value, eligible
                )
                replay = validate_payload(tv.session.to_dict(), self.now)
                self.assertEqual(replay.to_dict(), tv.session.to_dict())
                self.assertEqual(replay.eligible(observed_action), eligible)

    def test_unused_review_requires_new_review_after_replacing_bad_archive(self):
        tv = self.pane(self.prefix, self.at)
        old = self.review_import(tv)
        self.now += timedelta(seconds=1)
        self.digest_row(tv, self.now, False)
        self.now += timedelta(seconds=1)
        self.digest_row(tv, self.now, True)
        self.click(tv, "Refresh prerequisite status")
        self.assertFalse(tv.reviewed_steps.value)
        tv.plan_form.children["import_request_id"].control.value = "corrected-import"
        tv.plan_effect.value = self.now.isoformat()
        self.click(tv, "Record qualified plan")
        self.assertNotEqual(old, self.review_import(tv))
        self.assertEqual(len(tv.session.receipts), 2)
        self.assertFalse(tv.session.actions)

    def test_missing_boot_evidence_can_be_recollected_in_visible_fields(self):
        for check in ("TV02", "TV04"):
            with self.subTest(check=check):
                tv = self.pane(self.complete, self.complete_at)
                tv.session.observe(
                    check,
                    None,
                    self.now.isoformat(),
                    "synthetic",
                    self.now,
                    outcome="unavailable",
                )
                tv.action.value = "start-test-vm"
                self.click(tv, "Refresh prerequisite status")
                self.assertIn("Current " + check + " required", tv.review_gate.value)
                self.assertFalse(tv.reviewed_steps.value)
                tv.check.value = check
                enter(tv.observation_form, values(tv.session, check, self.now))
                tv.observed_at.value = self.now.isoformat()
                tv.reviewer.value, tv.rationale.value, tv.evidence.value = (
                    "SC",
                    "Fresh native collection",
                    "New portal reference",
                )
                self.click(tv, "Record observation")
                self.assertEqual(
                    tv.session.result(check, now=self.now)[0], "PASS", tv.message.value
                )
                self.click(tv, "Refresh prerequisite status")
                self.assertNotIn("Current " + check + " required", tv.review_gate.value)

    def test_service_counts_and_route_for_numeric_named_and_ipv6_endpoints(self):
        s = deepcopy(self.complete)
        ep = s.plan["guest"]["endpoints"][0]
        ep.update(method="qualified-service", port=443)
        row = deepcopy(s.current("TV10"))
        v = row["values"]
        v.update(
            method="qualified-service",
            port=443,
            attempts=1,
            successes=0,
            response="HTTP 000",
        )
        self.assertFalse(s.compare(row)[0])
        v["successes"] = 2
        self.assertFalse(s.compare(row)[0])
        v.update(successes=1, response="HTTP 200")
        self.assertTrue(s.compare(row)[0])
        route = v["route"]
        nic = s.current("TV08")["values"]
        nic["routes"] = [route]
        route["destination"] = "198.51.100.0/24"
        self.assertFalse(s.compare(row)[0])
        question = s.plan["guest"]["dns_questions"][0]
        question["expected_answers"].append("198.51.100.80")
        self.assertTrue(s.compare(row)[0])
        v["destination"] = ep["destination"] = "192.0.2.80"
        self.assertFalse(s.compare(row)[0])
        route["destination"] = "0.0.0.0/0"
        self.assertTrue(s.compare(row)[0])
        ep.update(family="ipv6", destination="service.example.test")
        v.update(destination=ep["destination"], source_address="2001:db8::12")
        route.update(family="ipv6", destination="::/0", gateway="2001:db8::1")
        nic["addresses"].append("2001:db8::12/64")
        s.plan["guest"]["dns_questions"].append(
            dict(
                id="dns02",
                name=ep["destination"],
                type="AAAA",
                expected_answers=["2001:db8::80"],
            )
        )
        self.assertTrue(s.compare(row)[0])
        route["destination"] = "2001:db8:1::/64"
        self.assertFalse(s.compare(row)[0])

    def test_service_observation_through_widgets_keeps_failed_probe(self):
        from unittest.mock import patch
        import template_vm_practice as practice

        def service_plan(session):
            plan = practice_plan(session)
            plan["guest"]["endpoints"][0].update(
                method="qualified-service",
                port=443,
                expected="HTTPS HEAD returns HTTP 200",
            )
            return plan

        with patch.object(practice, "practice_plan", service_plan):
            session, at = practice.complete_practice("standalone")
        tv = self.pane(session, at)
        tv.check.value = "TV10"
        tv.reviewer.value, tv.rationale.value, tv.evidence.value = (
            "SC",
            "Checked service result",
            "Service log",
        )
        row = values(session, "TV10", at)
        for count, response in [(0, "HTTP 000"), (1, "HTTP 200")]:
            self.now += timedelta(seconds=1)
            row.update(
                attempts=1,
                successes=count,
                response=response,
                comparison=comparison("HTTPS HEAD returns HTTP 200", response),
            )
            enter(tv.observation_form, row)
            tv.observed_at.value = self.now.isoformat()
            self.click(tv, "Record observation")
            self.assertNotEqual(
                tv.session.result("TV10", "endpoint01", self.now)[0], "PASS"
            )
            self.assertTrue(tv.session.history_blockers(self.now))
            self.assertFalse(tv.session.summary(self.now)["satisfied"])

    def test_scoped_unavailable_then_fresh_reading_keeps_peer(self):
        from unittest.mock import patch
        import template_vm_practice as practice

        def two_peers(session):
            p = practice_plan(session)
            guest = p["guest"]
            guest["dns_questions"].append(
                dict(guest["dns_questions"][0], id="dns02", name="other.example.test")
            )
            guest["endpoints"].append(
                dict(
                    guest["endpoints"][0],
                    id="endpoint02",
                    name="Other endpoint",
                    destination="other.example.test",
                )
            )
            return p

        with patch.object(practice, "practice_plan", two_peers):
            session, at = practice.complete_practice("standalone")
        for check, ids in (
            ("TV09", ("dns01", "dns02")),
            ("TV10", ("endpoint01", "endpoint02")),
        ):
            with self.subTest(check=check):
                tv = self.pane(session, at)
                tv.check.value = check
                tv.check_scope.value = ids[1]
                previous = tv.session.current(check, ids[1])
                peer = tv.session.current(check, ids[0])
                tv.observed_at.value = at.isoformat()
                tv.outcome.value = "unavailable"
                tv.check_scope.value = ids[0]
                self.assertEqual(tv.check_scope.value, ids[1])
                tv.reviewer.value, tv.rationale.value, tv.evidence.value = (
                    "Admin",
                    "Currently unavailable",
                    "Practice evidence",
                )
                self.click(tv, "Record observation")
                latest = tv.session.current(check, ids[1])
                self.assertNotEqual(latest["id"], previous["id"], tv.message.value)
                self.assertEqual(latest["obligation_id"], ids[1])
                self.assertNotEqual(tv.session.result(check, ids[1], at)[0], "PASS")
                self.assertEqual(tv.session.current(check, ids[0]), peer)
                self.assertEqual(tv.session.result(check, ids[0], at)[0], "PASS")
                self.assertFalse(tv.session.summary(at)["satisfied"])
                tv.outcome.value = "observed"
                enter(tv.observation_form, previous["values"])
                tv.observed_at.value = at.isoformat()
                self.click(tv, "Record observation")
                self.assertEqual(
                    tv.session.result(check, ids[1], at)[0], "PASS", tv.message.value
                )
                self.assertIn(latest["id"], tv.history.value)

    def test_legacy_import_history_replays_then_uses_current_rules(self):
        from unittest.mock import patch
        from template_vm_catalog import RULESET, STANDALONE_RULESET
        from template_vm_model import TemplateVMSession
        from template_vm_practice import observe
        from template_vm_records import from_dict, validate_payload

        legacy = deepcopy(self.prefix)
        legacy.current_rules = False
        legacy._data["template_vm"]["ruleset"] = RULESET
        at = self.at
        with patch.object(TemplateVMSession, "apply_current_rules", lambda self: None):
            request = legacy.plan["import_request_id"]
            receipt = legacy.review(
                "import-template",
                legacy.scope_for("import-template"),
                request,
                "synthetic",
                at,
            )
            bad = values(legacy, "TV01", at)
            bad.update(observed_digest="f" * 64)
            at += timedelta(seconds=1)
            observe(legacy, "TV01", at, bad)
            at += timedelta(seconds=1)
            old = next(
                a
                for a in self.complete.actions.values()
                if a["action"] == "import-template"
            )
            payload = {
                k: deepcopy(v)
                for k, v in old.items()
                if k not in {"id", "origin", "at", "sequence", "kind"}
            }
            payload.update(
                receipt_ref=receipt,
                plan_ref=legacy.plan_ref,
                scope=legacy.scope_for("import-template"),
                started_at=at.isoformat(),
                ended_at=at.isoformat(),
            )
            payload["effects"][0]["observed_at"] = at.isoformat()
            action = legacy.record_action(payload, "synthetic", at)
            at += timedelta(seconds=1)
            observe(legacy, "TV01", at)
            legacy.bind(binding(legacy, 1), "synthetic", at)
            observe(legacy, "TV03", at)
            legacy.review(
                "create-test-vm",
                legacy.scope_for("create-test-vm"),
                legacy.plan["vm_request_id"],
                "synthetic",
                at,
            )
        raw = legacy.to_dict()
        self.assertTrue(validate_payload(raw, at, historical=True).eligible(action))
        self.assertFalse(validate_payload(raw, at).eligible(action))
        opened = from_dict(raw, at, "synthetic")
        upgraded = opened.to_dict()
        ext = upgraded["template_vm"]
        self.assertEqual(ext["ruleset"], STANDALONE_RULESET)
        self.assertEqual(ext["legacy_events"], len(raw["template_vm"]["events"]))
        self.assertEqual(ext["events"][:-1], raw["template_vm"]["events"])
        self.assertFalse(validate_payload(upgraded, at).eligible(action))
        corrupt = deepcopy(raw)
        corrupt["template_vm"]["events"][-1]["payload"]["prerequisite_refs"] = []
        with self.assertRaises(ValueError):
            validate_payload(corrupt, at)
        ext["legacy_events"] = len(ext["events"]) + 1
        with self.assertRaises(ValueError):
            validate_payload(upgraded, at)

    def test_embedded_migration_preserves_legacy_certificate(self):
        from unittest.mock import patch
        import template_vm_practice as practice
        from template_vm_catalog import RULESET
        from template_vm_model import TemplateVMSession
        from template_vm_records import validate_payload as validate_template
        from live_migration_model import LiveMigrationSession
        from live_migration_records import validate_payload as validate_migration

        original = practice.start_practice

        def legacy_start(topology, now):
            seed, at = original(topology, now)
            seed.current_rules = False
            seed._data["template_vm"]["ruleset"] = RULESET
            return seed, at

        bad_route = dict(practice.route(), destination="198.51.100.0/24")
        with patch.object(practice, "start_practice", legacy_start), patch.object(
            practice, "route", return_value=bad_route
        ), patch.object(TemplateVMSession, "apply_current_rules", lambda self: None):
            seed, at = practice.complete_practice("standalone")
            self.assertTrue(seed.summary(at)["satisfied"])
            archived = LiveMigrationSession.from_template(seed, at).to_dict()
        self.assertEqual(validate_migration(archived, at).to_dict(), archived)
        candidate = validate_template(seed.to_dict(), at)
        self.assertNotEqual(candidate.result("TV10", "endpoint01", at)[0], "PASS")
        with self.assertRaisesRegex(ValueError, "TV11"):
            LiveMigrationSession.from_template(candidate, at)
