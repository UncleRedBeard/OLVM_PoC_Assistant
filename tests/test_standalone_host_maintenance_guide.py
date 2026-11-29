"""Exercise the already-clear route through notebook widgets using synthetic observations."""

import json
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_standalone_live_migration_guide import button
from test_standalone_template_vm_guide import enter
import host_maintenance_practice as practice
from host_maintenance_ui import HostMaintenanceWorkbook
from live_migration_practice import complete_practice as migration_practice
from readiness_model import stamp


def fill(form, value):
    if form.value() == value:
        return
    if form.qualification_kind:
        form.qualification_kind.value = (
            "Earlier evidence" if isinstance(value, dict) else "Source catalogue"
        )
        if isinstance(value, dict):
            fill(form.qualification_ref, value)
        else:
            form.qualification_source.value = value
    elif form.delegate:
        enter(form.delegate, value)
    elif form.optional is not None:
        form.optional.value = value is None
        if value is not None:
            fill(form.inner, value)
    elif form.children:
        for key, child in form.children.items():
            fill(child, value[key])
    elif hasattr(form.schema, "item_schema"):
        add, remove = form.view.children[2].children
        for _ in range(abs(len(form.items) - len(value))):
            (add if len(form.items) < len(value) else remove).click()
        for child, item in zip(form.items, value, strict=True):
            fill(child, item)
    else:
        form.control.value = value


def sample(start, index, interval, result="success"):
    row = practice.sample(start, index, result)
    at = (start + timedelta(milliseconds=(index - 1) * interval)).isoformat()
    row.update(scheduled_at=at, observed_at=None if result == "missing" else at)
    return row


def scenario(s, at, gap=False):
    """Build the evidence a human supplies. Each event is later entered through its real form."""
    plan = practice.practice_plan(s, "already-clear", engine_selected=not s.she_guide)
    for row in plan["protocols"]:
        row["protocol"].update(
            interval_ms=2000, max_samples=120, max_duration_ms=240000, uncertainty_ms=10
        )
    s.append("plan", plan, "synthetic", at)
    s.begin_cycle("baseline", at, at + timedelta(minutes=4), "synthetic")
    practice.observe(s, "HM01", at)
    bad = practice.inventory(s)
    bad["complete"].update(
        observed="Additional pinned Down VM on selected host", result="mismatch"
    )
    practice.observe(s, "HM02", at, bad)
    assert s.result("HM02", now=at)["status"] != "PASS"
    at += timedelta(seconds=1)
    for check in ("HM02", "HM03", "HM04", "HM09", "HM10", "HM12"):
        if check == "HM04" and s.she_guide:
            bad_ha = practice.values(s, check, at)
            bad_ha["host02"]["client_fqdn"] = bad_ha["host01"]["client_fqdn"]
            practice.observe(s, check, at, bad_ha)
            assert s.result(check, now=at)["status"] != "PASS"
            at += timedelta(seconds=1)
        practice.observe(s, check, at)
    at += timedelta(seconds=1)
    practice.perform(s, "file-probe", at, artifact="baseline.txt")
    at += timedelta(seconds=1)
    practice.observe(s, "HM11", at)
    for ep in s.template.plan["guest"]["endpoints"]:
        at += timedelta(seconds=1)
        practice.perform(s, "endpoint-probe", at, endpoint=ep["id"])
        at += timedelta(seconds=1)
        practice.observe(s, "HM13", at, endpoint=ep["id"])
    practice.observe(s, "HM05", at)
    at += timedelta(seconds=1)
    for target in ("test", "manager"):
        practice.perform(s, "monitor", at, target=target, outcome="partial")
    start = at
    at += timedelta(seconds=1)
    practice.observe(s, "HM06", at)
    for target in ("test", "manager"):
        act = practice.action(s, "monitor", target)
        s.append(
            "monitor-status",
            dict(
                monitor_ref=s.ref(act["id"]),
                observed_at=at.isoformat(),
                collector_state="active",
                latest_sample=sample(start, 1, 2000),
                evidence_refs=["Original synthetic collector"],
            ),
            "synthetic",
            at,
        )
    at += timedelta(seconds=1)
    practice.perform(s, "enter", at, duration=2)
    at = practice.refresh_phase(s, "maintenance", at + timedelta(seconds=3))
    premature = practice.inventory(s)
    next(h for h in premature["hosts"] if h["host_id"] == plan["selected_host_id"])[
        "state"
    ] = "Up"
    practice.observe(s, "HM02", at, premature)
    assert s.result("HM02", now=at)["status"] != "PASS"
    at += timedelta(seconds=1)
    practice.observe(s, "HM02", at)
    practice.observe(s, "HM07", at)
    at += timedelta(seconds=1)
    practice.perform(s, "activate", at, duration=1)
    at = practice.refresh_phase(s, "returned", at + timedelta(seconds=2), guest=True)
    cutoff = at
    coverage = []
    for target in ("test", "manager"):
        act = practice.action(s, "monitor", target)
        # Keep one final slot past the postreturn observation cutoff.
        end = start + timedelta(
            seconds=2 * (int((at - start).total_seconds()) // 2 + 1)
        )
        end += timedelta(milliseconds=100)
        practice.stop_monitor(s, target, end, "succeeded")
        rows = [
            sample(
                start,
                i + 1,
                2000,
                "missing" if gap and target == "manager" and i == 3 else "success",
            )
            for i in range(int((end - start).total_seconds() / 2) + 1)
        ]
        coverage.append(
            dict(
                target=target,
                action_ref=s.ref(act["id"]),
                samples=rows,
                ended_at=end.isoformat(),
                comparison=practice.cmp(),
                limitations="Practice only. Intervals between observed slots remain unknown.",
            )
        )
    refs = [
        s.ref(s.current(code)["id"])
        for code in ("HM08", "HM09", "HM10", "HM11", "HM12")
    ] + [
        s.ref(s.current("HM13", ep["id"])["id"])
        for ep in s.template.plan["guest"]["endpoints"]
        if ep["required"]
    ]
    practice.observe(
        s,
        "HM14",
        end,
        dict(coverage=coverage, postreturn_refs=refs, cutoff_at=cutoff.isoformat()),
    )
    return end


class Walkthrough:
    def __init__(self, ui, at, saved_timeline=False):
        self.ui = ui
        self.at = at
        self.saved_timeline = saved_timeline
        if not saved_timeline:
            self.ui.clock = lambda: self.at
        self.trace = []

    def click(self, label):
        control = button(self.ui.view, label)
        assert control, label
        control.click()

    def open(self, path):
        ui = self.ui
        ui.import_path.value = str(path)
        self.click("Open record")
        assert ui.preview and not ui.session, ui.message.value
        self.click("Continue qualified schema7 preview")
        if self.saved_timeline:
            assert ui.session is None and "LM01" in ui.message.value, ui.message.value
            self.click("Practice on saved timeline")
            assert ui.origin.disabled and ui.evidence_time() == self.at
        assert ui.session, ui.message.value
        assert ui.forms["plan"].value()["route"] == "already-clear"

    def replay(self, shadow):
        ui = self.ui
        for row in shadow.events.values():
            self.at = stamp(row["at"])
            if self.saved_timeline and self.at != ui.evidence_time():
                ui.practice_time.value = row["at"]
                self.click("Apply practice time")
                assert ui.evidence_time() == self.at, ui.message.value
            kind = row["kind"]
            group = kind
            label = "Record " + kind
            if kind == "observe":
                check = row["check"]
                ui.selector.value = check
                if check in ("HM11", "HM13"):
                    markup = ui.observation_box.children[0].value
                    assert ("HM10" if check == "HM11" else "HM12") in markup
                    assert (
                        "TV06" not in markup
                        and "TV08" not in markup
                        and "TV10" not in markup
                    )
                group = "observe/" + check
                label = "Record " + group
            if kind == "review":
                scope = row["scope"]
                ui.action_selector.value = row["action"]
                if scope["protocol_target"]:
                    ui.target_selector.value = scope["protocol_target"]
                ui.endpoint.value = scope["endpoint_id"] or ""
                ui.artifact.value = scope["artifact_id"] or ""
                self.click("Prepare review draft")
                assert ui.forms[group].value()["scope"] == scope, (
                    row["action"],
                    ui.message.value,
                )
            if kind in ("action", "monitor-status", "action-progress"):
                ui.event_selector.value = kind
                ref = (
                    row.get("receipt_ref")
                    or row.get("monitor_ref")
                    or row.get("action_ref")
                )
                ui.report_source.value = ref["id"]
                self.click("Prepare actual report draft")
            form = ui.forms[group]
            for key, child in form.children.items():
                val = row[key]
                if kind == "observe" and key == "values" and row["check"] == "HM14":
                    val = deepcopy(val)
                    for series in val["coverage"]:
                        ui.sample_logs[series["target"]].value = "\n".join(
                            map(json.dumps, series["samples"])
                        )
                        series["samples"] = (
                            child.inner.children["coverage"]
                            .items[0]
                            .children["samples"]
                            .value()
                        )
                    label = "Record HM14 using pasted samples"
                if kind == "observe" and key == "values" and row["check"] == "HM01":
                    val = {
                        k: v
                        for k, v in val.items()
                        if k not in ("seed_certificate", "upstream_ref")
                    }
                fill(child, val)
            before = len(ui.session.events)
            with patch("host_maintenance_model.identifier", return_value=row["id"]):
                self.click(label)
            assert len(ui.session.events) == before + 1, (label, ui.message.value)
            actual = next(reversed(ui.session.events.values()))
            assert actual == row, (label, actual["id"])
            if (
                kind == "observe"
                and row["check"] == "HM02"
                and ui.session.result("HM02", now=self.at)["status"] != "PASS"
            ):
                ui.action_selector.value = (
                    "activate"
                    if ui.session.cycle["phase"] == "maintenance"
                    else "enter"
                )
                self.click("Prepare review draft")
                self.click("Show reviewed steps")
                assert not ui.reviewed_steps.value and "review" not in ui.dirty
            if kind == "observe" and row["check"] == "HM06" and ui.session.strict_clear:
                t = stamp(row["values"]["monitors"][0]["first_sample"]["observed_at"])
                assert not ui.session.first_responses_received(t)
                assert not ui.session.first_responses_received(self.at)
                assert ui.session.first_responses_received(
                    self.at + timedelta(seconds=1)
                )
            if kind == "review":
                self.click("Show reviewed steps")
                assert "Review expires at" in ui.reviewed_steps.value, (
                    row["action"],
                    ui.message.value,
                )
                if row["action"] in ("enter", "activate"):
                    assert "Management →" in ui.reviewed_steps.value
                if row["action"] == "monitor":
                    assert "monitor.py" in ui.reviewed_steps.value
            self.trace.append(
                (kind, row.get("check") or row.get("action"), actual["id"])
            )

    def finish(self):
        ui = self.ui
        self.click("Save JSON")
        self.click("Export HTML")
        path = next(ui.directory.glob("poc-*.json"))
        raw = json.loads(path.read_bytes())
        assert len(list(ui.directory.glob("poc-*.html"))) == 1
        ui.import_path.value = str(path)
        self.click("Open record")
        assert (
            len(ui.session.events) == len(raw["host_maintenance"]["events"]) + 1
        ), ui.message.value
        assert ui.session.needs_cycle
        return path


class StandaloneMaintenanceTests(TestCase):
    def test_widget_handoff_from_generated_record(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp).resolve()
            seed, at = migration_practice(
                "standalone", datetime(2026, 10, 1, tzinfo=timezone.utc)
            )
            source = directory / "seed.json"
            source.write_text(json.dumps(seed.to_dict()))
            walk = Walkthrough(HostMaintenanceWorkbook(directory, None), at)
            walk.open(source)
            shadow = deepcopy(walk.ui.session)
            end = scenario(shadow, at)
            walk.replay(shadow)
            self.assertEqual(walk.ui.session.result("HM14", now=end)["status"], "PASS")
            path = walk.finish()
            self.assertEqual(json.loads(path.read_bytes())["base"], seed.to_dict())

    def test_final_endpoint_cannot_fill_a_missing_manager_sample(self):
        from host_maintenance_model import HostMaintenanceSession

        seed, at = migration_practice(
            "standalone", datetime(2026, 10, 1, tzinfo=timezone.utc)
        )
        s = HostMaintenanceSession.from_migration(seed, at)
        end = scenario(s, at, gap=True)
        required = next(
            e for e in s.template.plan["guest"]["endpoints"] if e["required"]
        )
        self.assertEqual(s.result("HM13", required["id"], end)["status"], "PASS")
        self.assertNotEqual(s.result("HM14", now=end)["status"], "PASS")

    def test_reverse_standalone_preserves_existing_route(self):
        from host_maintenance_model import HostMaintenanceSession

        seed, at = migration_practice(
            "standalone", datetime(2026, 10, 1, tzinfo=timezone.utc), source_index=1
        )
        with TemporaryDirectory() as tmp:
            ui = HostMaintenanceWorkbook(Path(tmp).resolve(), None, lambda: at)
            ui.install(HostMaintenanceSession.from_migration(seed, at))
            self.assertFalse(ui.clear_route)
            self.assertEqual(ui.plan_value()["selected_host_id"], seed.placement)
            self.assertEqual(len(ui.observation_box.children), 1)


class MaintenanceEvidenceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        from host_maintenance_model import HostMaintenanceSession

        seed, at = migration_practice(
            "standalone", datetime(2026, 10, 1, tzinfo=timezone.utc)
        )
        cls.full = HostMaintenanceSession.from_migration(seed, at)
        cls.end = scenario(cls.full, at)

    def prefix(self, row):
        return deepcopy(self.full.historical_view(row["seq"] - 1))

    def test_returned_checks_require_returned_probes(self):
        for check in ("HM11", "HM13"):
            with self.subTest(check=check):
                rows = [r for r in self.full.events.values() if r.get("check") == check]
                first, last = rows[0], rows[-1]
                s = self.prefix(last)
                at = stamp(last["observed_at"])
                v = deepcopy(first["values"])
                practice.observe(s, check, at, v)
                self.assertNotEqual(
                    s.result(check, v.get("endpoint_id"), at)["status"], "PASS"
                )

    def test_phase_cannot_start_during_host_operation(self):
        for phase, action in (("maintenance", "enter"), ("returned", "activate")):
            with self.subTest(phase=phase):
                row = next(
                    r
                    for r in self.full.events.values()
                    if r["kind"] == "cycle" and r["phase"] == phase
                )
                s = self.prefix(row)
                ended = stamp(s.action_state(s.action_refs(action)[0])["ended_at"])
                for start in (ended, ended - timedelta(milliseconds=1)):
                    payload = {
                        k: row[k]
                        for k in (
                            "plan_ref",
                            "phase",
                            "upstream_ref",
                            "expires_at",
                            "generation",
                        )
                    }
                    payload["started_at"] = start.isoformat()
                    with self.assertRaisesRegex(ValueError, "terminal"):
                        s.append("cycle", payload, "synthetic", stamp(row["at"]))

    def test_response_must_arrive_by_collection_and_before_entry(self):
        first = next(r for r in self.full.events.values() if r.get("check") == "HM06")
        at = stamp(first["observed_at"])
        for target in ("test", "manager"):
            with self.subTest(target=target):
                s = self.prefix(first)
                v = deepcopy(first["values"])
                m = next(m for m in v["monitors"] if m["target"] == target)
                m["first_sample"]["latency_ms"] = 1100
                practice.observe(s, "HM06", at, v)
                self.assertEqual(s.result("HM06", now=at)["status"], "FAIL")
                self.assertFalse(
                    s.first_responses_received(at + timedelta(milliseconds=110))
                )
                self.assertFalse(
                    s.first_responses_received(at + timedelta(milliseconds=111))
                )

    def test_wrong_guest_interface_blocks_monitor_review(self):
        r = next(r for r in self.full.receipts.values() if r["action"] == "monitor")
        s = self.prefix(r)
        s.protocol_for("test")["protocol"]["interface"] = "unrelated77"
        with self.assertRaisesRegex(ValueError, "interface"):
            s.review("monitor", r["scope"], stamp(r["reviewed_at"]), "synthetic")

    def test_footer_cannot_claim_unfinished_reply(self):
        row = self.full.current("HM14")
        for target in ("test", "manager"):
            with self.subTest(target=target):
                s = self.prefix(row)
                v = deepcopy(row["values"])
                series = next(c for c in v["coverage"] if c["target"] == target)
                series["samples"][-1]["latency_ms"] = 90000
                practice.observe(s, "HM14", self.end, v)
                self.assertEqual(s.result("HM14", now=self.end)["status"], "FAIL")

    def test_guest_disk_and_endpoint_remain_bound(self):
        original = self.full.current("HM10")
        value = deepcopy(original["values"])
        value["storage_values"]["filesystem_uuid"] = "different-volume"
        self.assertFalse(self.full.comparison(dict(original, values=value))[0])
        value = deepcopy(original["values"])
        value["storage_values"]["device"] = "/dev/mapper/reviewed-alias"
        self.assertTrue(self.full.comparison(dict(original, values=value))[0])
        ep = next(
            e for e in self.full.template.plan["guest"]["endpoints"] if e["required"]
        )
        row = self.full.current("HM13", ep["id"])
        value = deepcopy(row["values"])
        value["endpoint_values"]["successes"] = 0
        self.assertFalse(self.full.comparison(dict(row, values=value))[0])

    def test_hm06_collection_and_active_status_must_precede_entry(self):
        review = next(r for r in self.full.receipts.values() if r["action"] == "enter")
        now = stamp(review["reviewed_at"])
        for target in ("test", "manager"):
            with self.subTest(target=target):
                s = self.prefix(review)
                first = s.current("HM06")
                practice.observe(s, "HM06", now, deepcopy(first["values"]))
                self.assertFalse(s.first_responses_received(now))
                self.assertFalse(
                    s.first_responses_received(now + timedelta(milliseconds=10))
                )
                with self.assertRaisesRegex(ValueError, "before entry"):
                    s.review("enter", s.scope_for("enter"), now, "synthetic")
                s = self.prefix(review)
                act = practice.action(s, "monitor", target)
                payload = dict(
                    monitor_ref=s.ref(act["id"]),
                    observed_at=now.isoformat(),
                    collector_state="active",
                    latest_sample=sample(stamp(act["started_at"]), 2, 2000),
                    evidence_refs=["Synthetic active reading"],
                )
                payload["latest_sample"]["latency_ms"] = 90000
                s.append("monitor-status", payload, "synthetic", now)
                self.assertFalse(s.monitor_available(s.ref(act["id"]), now))
                with self.assertRaisesRegex(ValueError, "active status"):
                    s.review("enter", s.scope_for("enter"), now, "synthetic")

    def test_hm10_real_device_field_accepts_alias_and_rejects_null(self):
        original = self.full.current("HM10")
        at = stamp(original["observed_at"])
        with TemporaryDirectory() as tmp:
            ui = HostMaintenanceWorkbook(Path(tmp).resolve(), None, lambda: at)
            ui.install(self.prefix(original))
            ui.selector.value = "HM10"
            self.assertIn("MAJ:MIN", ui.observation_box.children[0].value)
            self.assertIn("-b", ui.observation_box.children[0].value)
            history = []
            for device, status in (
                (original["values"]["storage_values"]["device"], "PASS"),
                ("/dev/null", "FAIL"),
                ("/dev/mapper/qualified-volume", "PASS"),
            ):
                form = ui.forms["observe/HM10"]
                for key in (
                    "observed_at",
                    "method",
                    "reviewer",
                    "rationale",
                    "evidence_refs",
                ):
                    fill(form.children[key], original[key])
                fill(form.children["values"], original["values"])
                field = (
                    form.children["values"]
                    .inner.children["storage_values"]
                    .children["device"]
                    .control
                )
                field.value = device
                before = len(ui.session.events)
                button(ui.observation_box, "Record observe/HM10").click()
                self.assertEqual(len(ui.session.events), before + 1, ui.message.value)
                result = ui.session.result("HM10", now=at)
                self.assertEqual(result["status"], status, result)
                history.append(result["ref"])
            self.assertEqual(
                [
                    ui.session.resolve_ref(ref)["values"]["storage_values"]["device"]
                    for ref in history
                ],
                [
                    original["values"]["storage_values"]["device"],
                    "/dev/null",
                    "/dev/mapper/qualified-volume",
                ],
            )
