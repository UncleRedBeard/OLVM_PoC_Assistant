"""Drive the actual standalone migration widgets without contacting a host."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

from live_migration_catalog import CERTIFICATE, validate
from live_migration_practice import comparison, practice_plan, seed_practice, values
from live_migration_records import validate_payload
from live_migration_ui import LiveMigrationWorkbook
from template_vm_catalog import REFS


def fill(form, fields):
    if form.value() == fields:
        return
    if form.delegate:
        from test_standalone_template_vm_guide import enter

        enter(form.delegate, fields)
    elif form.optional is not None:
        form.optional.value = fields is None
        if fields is not None:
            fill(form.inner, fields)
    elif form.children:
        for key, value in fields.items():
            fill(form.children[key], value)
    elif hasattr(form.schema, "item_schema"):
        add, remove = form.view.children[-1].children
        while len(form.items) < len(fields):
            add.click()
        while len(form.items) > len(fields):
            remove.click()
        for item, value in zip(form.items, fields, strict=True):
            fill(item, value)
    else:
        form.control.value = fields


def button(view, label):
    if getattr(view, "description", None) == label and hasattr(view, "click"):
        return view
    for child in getattr(view, "children", ()):
        found = button(child, label)
        if found:
            return found


class Walkthrough:
    def __init__(self, book, at):
        self.book = book
        self.ui = book.lm
        self.at = at
        self.ui.clock = lambda: self.at
        self.trace = []

    def click(self, label):
        found = button(self.ui.view, label)
        assert found is not None, label
        found.click()

    def record(self, label, kind):
        before = len(self.ui.session.events)
        self.click(label)
        assert len(self.ui.session.events) == before + 1, (label, self.ui.message.value)
        event = next(reversed(self.ui.session.events.values()))
        assert event["kind"] == kind
        self.trace.append((label, event["id"], event["at"]))
        return self.ui.session.ref(event["id"])

    def tick(self, seconds=1):
        self.at += timedelta(seconds=seconds)
        return self.at.isoformat()

    def observe(self, check, endpoint=None, update=None):
        ui = self.ui
        ui.selector.value = check
        data = values(ui.session, check, self.at, endpoint)
        if update:
            data.update(update)
        group = "observe/" + check
        form = ui.forms[group]
        for key in ("seed_certificate", "upstream_ref"):
            data.pop(key, None)
        for key, value in dict(
            observed_at=self.at.isoformat(),
            method=(
                "guest-cli"
                if check in ("LM04", "LM07", "LM08", "LM09", "LM10")
                else "portal"
            ),
            reviewer="Synthetic admin",
            rationale="Practice observation",
            evidence_refs=["Synthetic reading"],
        ).items():
            fill(form.children[key], value)
        fill(form.children["values"], data)
        self.record("Record " + group, "observe")
        return ui.session.result(check, endpoint, self.at)[0]

    def cycle(self, phase):
        ui = self.ui
        form = ui.forms["cycle"]
        assert form.children["plan_ref"].value() == ui.session.plan_ref
        assert form.children["phase"].value() == phase
        fill(form.children["started_at"], self.at.isoformat())
        fill(form.children["expires_at"], (self.at + timedelta(minutes=2)).isoformat())
        self.record("Record cycle", "cycle")

    def review(self, action, expected=True, endpoint=None):
        ui = self.ui
        ui.action_selector.value = action
        self.click("Prepare review draft")
        form = ui.forms["review"]
        if action == "file-probe":
            fill(form.children["scope"].children["artifact_id"], "migration-marker.txt")
        if endpoint:
            fill(form.children["scope"].children["endpoint_id"], endpoint)
        for key, item in dict(
            reviewer="Synthetic reviewer", rationale="Exact synthetic scope"
        ).items():
            fill(form.children[key], item)
        if not expected:
            before = len(ui.session.events)
            self.click("Record review")
            assert (
                len(ui.session.events) == before
                and "blocked" in ui.message.value.lower()
            ), ui.message.value
            self.click("Discard review draft")
            return
        ref = self.record("Record review", "review")
        self.click("Show reviewed steps")
        assert (
            ui.reviewed_steps.value and "expires" in ui.reviewed_steps.value
        ), ui.message.value
        return ref

    def report(self, source, action, *, progress=False, end=True, endpoint=None):
        ui = self.ui
        kind = "action-progress" if progress else "action"
        ui.event_selector.value = kind
        ui.report_source.value = source["id"]
        self.click("Prepare actual report draft")
        form = ui.forms[kind]
        s = ui.session
        scope = s.events[source["id"]]["scope"]
        native = "synthetic-" + action + (endpoint or "")
        data = dict(
            ended_at=self.at.isoformat() if end else None,
            outcome="succeeded" if end else "partial",
            details="Observed practice task",
            evidence_refs=["Practice task log"],
            effects=[],
            returned=dict(
                native_operation_id=native,
                vm_id=scope["vm_id"],
                boot_id=scope["boot_id"],
                host_id=(
                    (scope["destination_host_id"] if end else None)
                    if action == "migrate"
                    else scope["host_id"]
                ),
            ),
        )
        if action == "migrate" and end:
            data["effects"] = [
                dict(
                    kind="placement",
                    effective_at=self.at.isoformat(),
                    observed_at=self.at.isoformat(),
                    resource_id=scope["vm_id"],
                    value=scope["destination_host_id"],
                    evidence_refs=["Destination task event"],
                )
            ]
        if progress:
            data.update(
                operation_match=comparison("Same task " + native),
                reported_at=self.at.isoformat(),
            )
        else:
            data.update(started_at=self.at.isoformat(), request_id=native + "-request")
        for key, value in data.items():
            fill(form.children[key], value)
        return self.record("Record " + kind, kind)

    def series(self, monitor, started, first, missing=False):
        ui = self.ui
        count = int((self.at - started).total_seconds()) // 2 + 1
        rows = []
        for i in range(count):
            instant = (started + timedelta(seconds=2 * i)).isoformat()
            result = (
                "failure" if i == 2 else "missing" if i == 3 and missing else "success"
            )
            rows.append(
                dict(
                    index=i + 1,
                    scheduled_at=instant,
                    observed_at=instant if result != "missing" else None,
                    result=result,
                    latency_ms=1.0 if result == "success" else None,
                )
            )
        assert rows[0] == first
        ui.selector.value = "LM11"
        form = ui.forms["observe/LM11"]
        for key, item in dict(
            observed_at=self.at.isoformat(),
            method="guest-cli",
            reviewer="Practice admin",
            rationale="Clock comparison",
            evidence_refs=["Synthetic guest log"],
        ).items():
            fill(form.children[key], item)
        form.children["values"].optional.value = False
        inner = form.children["values"].inner
        for key, item in dict(
            monitor_ref=monitor,
            ended_at=self.at.isoformat(),
            coverage=comparison("Clocks aligned"),
            limitations="Fictional sampled ICMP exchanges only",
        ).items():
            fill(inner.children[key], item)
        ui.sample_log.value = "\n".join(json.dumps(row) for row in rows)
        self.record("Record LM11 using pasted samples", "observe")
        return ui.session.result("LM11", now=self.at)[0]

    def protocol(self):
        return dict(
            interval_ms=2000, max_samples=60, max_duration_ms=120000, uncertainty_ms=10
        )

    def exercise(self):
        ui = self.ui
        p = practice_plan(ui.session)
        p["observation_protocol"].update(self.protocol())
        fill(ui.forms["plan"], p)
        self.record("Record plan", "plan")
        self.cycle("baseline")
        assert self.observe("LM01") == "PASS"
        host = values(ui.session, "LM02", self.at)["host_facts"][0]
        assert self.observe("LM02", update={"host_facts": [host]}) == "FAIL"
        self.review("monitor", False)
        self.tick()
        for code in ("LM02", "LM03", "LM04"):
            assert self.observe(code) == "PASS", code
        self.click("Show reviewed steps")
        assert not ui.reviewed_steps.value
        monitor = self.report(self.review("monitor"), "monitor", end=False)
        started = self.at
        self.tick(0.01)
        assert self.observe("LM05") == "PASS"
        first = ui.session.current("LM05")["values"]["first_sample"]
        self.tick(2)
        move = self.report(self.review("migrate"), "migrate", end=False)
        self.tick(2)
        self.report(move, "migrate", progress=True)
        self.tick()
        self.cycle("destination")
        for code in ("LM01", "LM02", "LM03"):
            assert self.observe(code) == "PASS", code
        # Fork only the synthetic in-memory evidence for the adverse boot case.
        main = ui.session
        other = LiveMigrationWorkbook(ui.directory, None, ui.clock)
        other.install(deepcopy(main))
        self.ui = other
        assert (
            self.observe("LM06", update={"boot_id": "another-synthetic-boot"}) == "FAIL"
        )
        assert (
            other.session.continuity_broken
            and not other.session.summary(self.at)["satisfied"]
        )
        self.ui = ui
        for code in ("LM06", "LM07"):
            assert self.observe(code) == "PASS", code
        self.report(self.review("file-probe"), "file-probe")
        self.tick()
        assert self.observe("LM08") == "PASS"
        assert self.observe("LM09") == "PASS"
        for ep in ui.session.seed.plan["guest"]["endpoints"]:
            eid = ep["id"]
            self.report(
                self.review("endpoint-probe", endpoint=eid),
                "endpoint-probe",
                endpoint=eid,
            )
            self.tick()
            assert self.observe("LM10", eid) == "PASS"
        self.tick(4)
        self.report(monitor, "monitor", progress=True)
        missing = LiveMigrationWorkbook(ui.directory, None, ui.clock)
        missing.install(deepcopy(ui.session))
        self.ui = missing
        assert self.series(monitor, started, first, True) == "FAIL"
        assert not missing.session.summary(self.at)["satisfied"]
        self.ui = ui
        assert self.series(monitor, started, first) == "PASS"
        assert ui.session.summary(self.at)["satisfied"]
        self.click("Save JSON")
        self.click("Export HTML")
        records = list(ui.directory.glob("poc-*.json"))
        assert records, ui.message.value
        record = records[0]
        report = next(ui.directory.glob("poc-*.html")).read_text()
        assert "Failed exchanges: 1" in report and "Practice only" in report
        kept = ui.session.to_dict()
        ui.import_path.value = str(record)
        self.click("Open record")
        reopened = ui.session.to_dict()
        assert (
            reopened["base"] == kept["base"]
            and reopened["live_migration"]["events"][:-1]
            == kept["live_migration"]["events"]
        )
        assert ui.session.result("LM06", now=self.at)[0] == "STALE"
        return kept


class StandaloneMigrationTests(unittest.TestCase):
    def test_certificate_boundary_is_specific_and_unique(self):
        from live_migration_catalog import CERTIFICATE

        refs = [dict(owner="source", id=f"event{i}") for i in range(138)]
        validate(refs, CERTIFICATE["dependency_refs"])
        for data, schema in (
            (refs, REFS),
            (refs + [refs[0]], CERTIFICATE["dependency_refs"]),
            (refs * 19, CERTIFICATE["dependency_refs"]),
        ):
            with self.assertRaises(ValueError):
                validate(data, schema)

    def test_active_task20_guest_to_saved_migration(self):
        from host_maintenance_ui import PoCWorkbook
        from host_maintenance_model import HostMaintenanceSession

        seed, at = seed_practice(
            "standalone", datetime(2026, 11, 25, 12, tzinfo=timezone.utc)
        )
        with TemporaryDirectory() as tmp:
            book = PoCWorkbook(Path(tmp).resolve())
            book.tv.install(deepcopy(seed))
            walk = Walkthrough(book, at)
            walk.click("Continue qualified template/VM")
            self.assertIsNotNone(book.lm.session, book.lm.message.value)
            kept = walk.exercise()
            valid = validate_payload(kept, walk.at)
            self.assertEqual(
                HostMaintenanceSession.from_migration(valid, walk.at).seed.to_dict(),
                kept,
            )


class EvidenceBoundaries(unittest.TestCase):
    def test_collector_classifies_reply_failure_and_missing_tool(self):
        import ipaddress
        from types import SimpleNamespace
        from subprocess import CompletedProcess
        from standalone_migration_monitor import probe

        args = SimpleNamespace(
            method="icmp", ip=ipaddress.ip_address("192.0.2.80"), interface="ens3"
        )
        for code, output, result in [
            (0, b"time=0.345 ms", ("success", 0.345)),
            (1, b"", ("failure", None)),
            (2, b"", ("missing", None)),
        ]:
            with patch(
                "standalone_migration_monitor.subprocess.run",
                return_value=CompletedProcess([], code, output, b""),
            ) as run:
                self.assertEqual(probe(args), result)
                self.assertEqual(
                    run.call_args.args[0][-3:], ["-I", "ens3", "192.0.2.80"]
                )
        with patch(
            "standalone_migration_monitor.subprocess.run", side_effect=FileNotFoundError
        ):
            self.assertEqual(probe(args), ("missing", None))

    @classmethod
    def setUpClass(cls):
        from live_migration_practice import complete_practice

        cls.session, cls.at = complete_practice(
            "standalone", datetime(2026, 11, 25, 12, tzinfo=timezone.utc)
        )

    def test_two_independent_host_paths(self):
        s = self.session
        origin = s.current("LM03")
        self.assertTrue(s.compare(origin)[0])
        for pair in (("192.0.2.10", "192.0.2.11"), ("192.0.2.11", "192.0.2.250"), None):
            row = deepcopy(origin)
            directions = row["values"]["direction_checks"]
            if pair:
                directions[1].update(local_ip=pair[0], peer_ip=pair[1])
            else:
                directions.pop()
            self.assertFalse(s.compare(row)[0])
        for ip in ("127.0.0.1", "0.0.0.0", "224.0.0.1", "2001:db8::1"):
            row = deepcopy(origin)
            a, b = row["values"]["direction_checks"]
            a["local_ip"] = b["peer_ip"] = ip
            self.assertFalse(s.compare(row)[0])
        row = deepcopy(origin)
        a, b = row["values"]["direction_checks"]
        a.update(local_ip="2001:db8::1", peer_ip="2001:db8::2")
        b.update(local_ip="2001:0db8:0:0:0:0:0:2", peer_ip="2001:db8::1")
        self.assertTrue(s.compare(row)[0])

    def test_destination_must_reach_agreed_address_and_service(self):
        s = deepcopy(self.session)
        row = deepcopy(s.current("LM10"))
        net = s.current("LM09")["values"]["network_values"]
        wrong = dict(
            row["values"]["endpoint_values"]["route"], destination="198.51.100.0/24"
        )
        net["routes"].append(wrong)
        row["values"]["endpoint_values"]["route"] = wrong
        self.assertFalse(s.compare(row)[0])
        row = deepcopy(s.current("LM10"))
        ep = s.seed.plan["guest"]["endpoints"][0]
        ep.update(method="qualified-service", port=443)
        row["values"]["endpoint_values"].update(
            method="qualified-service", port=443, successes=0
        )
        self.assertFalse(s.compare(row)[0])

    def test_received_reply_precedes_review_including_uncertainty(self):
        s = self.session
        row = deepcopy(s.current("LM05"))
        stamp = datetime.fromisoformat(row["values"]["first_sample"]["observed_at"])
        row["values"]["first_sample"]["latency_ms"] = 900
        for ms in (0, 500, 900):
            self.assertFalse(
                s.positive_before(row, stamp + timedelta(milliseconds=ms), row["seq"])
            )
        self.assertTrue(
            s.positive_before(row, stamp + timedelta(seconds=1), row["seq"])
        )
        s = deepcopy(s)
        s.resolve_ref(row["plan_ref"])["observation_protocol"]["uncertainty_ms"] = 100
        self.assertFalse(
            s.positive_before(row, stamp + timedelta(seconds=1), row["seq"])
        )

    def test_guide_keeps_literal_endpoint_name(self):
        import standalone_live_migration_guide as guide

        s = deepcopy(self.session)
        ep = s.seed.plan["guest"]["endpoints"][0]
        ep["destination"] = "TV10-switch.example.test"
        markup = guide.action_steps(s, "endpoint-probe", {"endpoint_id": ep["id"]})
        self.assertIn("LM10 route", markup)
        self.assertIn("TV10-switch.example.test", markup)
        self.assertNotIn("LM10-switch", markup)

    def test_monitor_interface_comes_from_qualified_guest(self):
        from live_migration_practice import start_practice

        s, at = start_practice(
            "standalone", datetime(2026, 11, 25, 12, tzinfo=timezone.utc)
        )
        self.assertFalse(s.gate("monitor", s.scope_for("monitor"), at))
        s.plan["observation_protocol"]["interface"] = "some-other-nic"
        self.assertTrue(
            any(
                "interface" in msg
                for msg in s.gate("monitor", s.scope_for("monitor"), at)
            )
        )
