"""Two-host SHE migration from a retained guest, with independent HA observations."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

from live_migration_catalog import SHE_RULESET, coverage_result
from live_migration_model import LiveMigrationSession
from live_migration_practice import (
    seed_practice,
    practice_plan,
    values,
    observe,
    observer_facts,
)
from live_migration_records import validate_payload
from standalone_live_migration_guide import observation, action_steps
from test_standalone_live_migration_guide import Walkthrough, fill


class SheWalkthrough(Walkthrough):
    """Drive each failed check, the blocked review, and the corrected readings."""

    def protocol(self):
        return dict(
            interval_ms=2000, max_samples=6, max_duration_ms=12000, uncertainty_ms=10
        )

    def review(self, action, expected=True, endpoint=None):
        ref = super().review(action, expected, endpoint)
        if expected and action == "monitor":
            assert "nohup" in self.ui.reviewed_steps.value
            assert "independent Oracle Linux observer" in self.ui.reviewed_steps.value
        return ref

    def series(self, monitor, started, first, missing=False):
        self.ui.selector.value = "LM11"
        form = self.ui.forms["observe/LM11"].children["values"]
        form.optional.value = False
        fill(
            form.inner.children["observer"],
            observer_facts(self.ui.session, self.at, True),
        )
        return super().series(monitor, started, first, missing)

    def observe(self, check, endpoint=None, update=None):
        s = self.ui.session
        if s.cycle["phase"] == "baseline" and update is None:
            facts = values(s, check, self.at, endpoint)
            if check == "LM01":
                wrong = dict(
                    facts["host02"], client_fqdn=facts["host01"]["client_fqdn"]
                )
                assert super().observe(check, update={"host02": wrong}) == "FAIL"
                self.review("monitor", False)
                self.tick(0.1)
            if check == "LM02":
                host_facts = deepcopy(facts["host_facts"])
                dest = next(
                    h
                    for h in host_facts
                    if h["host_id"] == s.plan["destination_host_id"]
                )
                dest["available_memory_bytes"] = facts["guest_memory_bytes"] - 1
                assert (
                    super().observe(check, update={"host_facts": host_facts}) == "FAIL"
                )
                self.review("monitor", False)
                self.tick(0.1)
        return super().observe(check, endpoint, update)


class SHEMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        seed, cls.at = seed_practice(
            "she", datetime(2026, 11, 28, 8, tzinfo=timezone.utc), source_index=1
        )
        cls.session = LiveMigrationSession.from_template(seed, cls.at)
        cls.session.append("plan", practice_plan(cls.session), "synthetic", cls.at)
        cls.session.begin_cycle(
            "baseline", cls.at, cls.at + timedelta(minutes=4), "synthetic"
        )
        for check in ("LM01", "LM02", "LM03", "LM04"):
            observe(cls.session, check, cls.at)

    def test_manager_owner_identity_and_both_reporters(self):
        s = self.session
        row = s.current("LM01")
        self.assertEqual(s._data["live_migration"]["ruleset"], SHE_RULESET)
        self.assertTrue(s.compare(row)[0])
        for role in ("host01", "host02"):
            for key, value in (
                (
                    "client_fqdn",
                    row["values"]["host02" if role == "host01" else "host01"][
                        "client_fqdn"
                    ],
                ),
                ("manager_vm_id", s.plan["vm_id"]),
                ("engine_domain_id", s.plan["context"]["data_domain_id"]),
                (
                    "owner",
                    "host02" if row["values"][role]["owner"] == "host01" else "host01",
                ),
                ("portal_state", "Maintenance"),
                ("global_maintenance", True),
                ("local_maintenance", True),
                ("healthy_current", False),
                ("collected_at", (self.at - timedelta(seconds=1)).isoformat()),
            ):
                with self.subTest(role=role, key=key):
                    bad = deepcopy(row)
                    bad["values"][role][key] = value
                    self.assertFalse(s.compare(bad)[0])

    def test_manager_guest_and_site_capacity_boundaries(self):
        s = self.session
        row = deepcopy(s.current("LM02"))
        v = row["values"]
        tv = s.seed.current("TV02")["values"]
        for role, fact in zip(("host01", "host02"), v["host_facts"], strict=True):
            host = fact["host_id"]
            incoming = (
                v["guest_memory_bytes"] if host != s.plan["source_host_id"] else 0
            )
            standby = v["manager_memory_bytes"] if role != tv["manager_owner"] else 0
            fact["available_memory_bytes"] = incoming + standby + fact["reserve_bytes"]
            self.assertTrue(s.compare(row)[0])
            fact["available_memory_bytes"] -= 1
            self.assertFalse(s.compare(row)[0])
            fact["available_memory_bytes"] += 1

    def test_engine_vm_cannot_be_selected_and_phase_inputs_match(self):
        s = deepcopy(self.session)
        plan = practice_plan(s)
        for key, bad in (
            ("vm_id", plan["context"]["she_engine_vm_id"]),
            ("source_host_id", plan["destination_host_id"]),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                s.append("plan", dict(plan, **{key: bad}), "synthetic", self.at)
        path = deepcopy(s.current("LM03"))
        path["values"]["direction_checks"][0]["peer_ip"] = "192.0.2.200"
        self.assertFalse(s.compare(path)[0])

    def test_reference_roles_and_worked_commands_in_gui_text(self):
        s = self.session
        health = observation(s, "LM01")
        self.assertNotIn("On the standalone Manager", health)
        self.assertEqual(health.count("sudo hosted-engine --vm-status"), 2)
        self.assertIn("Manager VM", health)
        self.assertIn("lsblk", observation(s, "LM07"))
        migrate = action_steps(s, "migrate", s.scope_for("migrate"))
        self.assertIn(s.plan["destination_host_id"], migrate)
        self.assertIn("Select Destination Host", migrate)
        monitor = action_steps(s, "monitor", s.scope_for("monitor"))
        self.assertIn("independent Oracle Linux observer", monitor)
        self.assertIn("ping -4", monitor)

    def test_effective_host_times_at_start_and_current_review(self):
        from live_migration_practice import perform

        base = deepcopy(self.session)
        at = self.at
        sec = timedelta(seconds=1)
        perform(base, "monitor", at, outcome="partial")
        observe(base, "LM05", at + sec)
        move = perform(base, "migrate", at + 3 * sec, duration=2)
        self.assertTrue(base.eligible(move))
        for check in ("LM01", "LM02", "LM03"):

            def member(facts):
                return (
                    facts["host02"]
                    if check == "LM01"
                    else (
                        facts["host_facts"][1]
                        if check == "LM02"
                        else facts["direction_checks"][1]
                    )
                )

            time_key = "collected_at" if check == "LM01" else "observed_at"

            def adverse(facts):
                item = member(facts)
                if check == "LM01":
                    item["healthy_current"] = False
                elif check == "LM02":
                    item["state"] = "Maintenance"
                else:
                    item["path"]["result"] = "mismatch"

            for offset in (-1, 0, 1):
                with self.subTest(check=check, offset=offset):
                    s = deepcopy(base)
                    late = at + 6 * sec
                    facts = values(s, check, late)
                    adverse(facts)
                    member(facts)[time_key] = (at + (3 + offset) * sec).isoformat()
                    observe(s, check, late, facts)
                    self.assertEqual(s.eligible(move), offset > 0)
            s = deepcopy(self.session)
            facts = values(s, check, at + sec)
            adverse(facts)
            observe(s, check, at + sec, facts)
            for index in range(3):
                later = at + (index + 2) * sec
                facts = values(s, check, later)
                member(facts)[time_key] = (at + index * sec).isoformat()
                observe(s, check, later, facts)
                self.assertEqual(s.result(check, now=later)[0] == "PASS", index == 2)

    def test_corroboration_compares_dns_and_ip_identity(self):
        from live_migration_operations import conflicting_host_reading, timed_host_facts

        start = self.at + timedelta(seconds=2)
        for check in ("LM01", "LM03"):
            original = deepcopy(self.session.current(check))
            if check == "LM03":
                for index, item in enumerate(original["values"]["direction_checks"]):
                    item["local_ip"] = f"2001:db8::{1 + index}"
                    item["peer_ip"] = f"2001:db8::{2 - index}"
            for offset in (-1, 0, 1):
                late = deepcopy(original)
                if check == "LM01":
                    item = late["values"]["host02"]
                    item["client_fqdn"] = item["client_fqdn"].upper() + "."
                    field = "collected_at"
                    key = "host02"
                else:
                    from ipaddress import ip_address

                    item = late["values"]["direction_checks"][1]
                    for field in ("local_ip", "peer_ip"):
                        item[field] = ip_address(item[field]).exploded.upper()
                    key = (item["from_host"], item["to_host"])
                    field = "observed_at"
                item[field] = (start + timedelta(seconds=offset)).isoformat()
                raw = deepcopy(late)
                with self.subTest(check=check, offset=offset):
                    self.assertFalse(conflicting_host_reading(late, original, start))
                    self.assertEqual(
                        timed_host_facts(original)[key][1],
                        timed_host_facts(late)[key][1],
                    )
                    self.assertEqual(late, raw)
                    if check == "LM01":
                        item["client_fqdn"] = "different.example.test"
                    else:
                        item["peer_ip"] = "2001:db8::3"
                    self.assertEqual(
                        conflicting_host_reading(late, original, start), offset <= 0
                    )

    def test_late_copy_of_before_start_reading_preserves_qualified_move(self):
        from live_migration_practice import perform

        s = deepcopy(self.session)
        at = self.at
        sec = timedelta(seconds=1)
        perform(s, "monitor", at, outcome="partial")
        observe(s, "LM05", at + sec)
        move = perform(s, "migrate", at + 3 * sec, duration=2)
        original = s.current("LM01")
        payload = next(
            e["payload"]
            for e in s.to_dict()["live_migration"]["events"]
            if e["id"] == original["id"]
        )
        for offset in (0, 3, 4):
            for contradicted in (False, True):
                with self.subTest(outer=offset, contradicted=contradicted):
                    trial = deepcopy(s)
                    later = deepcopy(payload)
                    later["observed_at"] = (at + offset * sec).isoformat()
                    host = later["values"]["host02"]
                    host["client_fqdn"] = host["client_fqdn"].upper() + "."
                    host["healthy_current"] = not contradicted
                    trial.append("observe", later, "synthetic", at + 6 * sec)
                    self.assertEqual(trial.eligible(move), not contradicted)

    def test_she_replies_must_arrive_by_slot_and_footer(self):
        from live_migration_practice import perform

        s = deepcopy(self.session)
        start = self.at
        sec = timedelta(seconds=1)
        perform(s, "monitor", start, outcome="partial")
        data = values(s, "LM05", start + sec)
        data["first_sample"]["latency_ms"] = 1100
        observe(s, "LM05", start + sec, data)
        self.assertNotEqual(s.result("LM05", now=start + sec)[0], "PASS")
        samples = [
            dict(
                index=i + 1,
                scheduled_at=(start + i * sec).isoformat(),
                observed_at=(start + i * sec).isoformat(),
                result="success",
                latency_ms=1,
            )
            for i in range(5)
        ]
        footer = start + 4 * sec + timedelta(milliseconds=40)
        for latency, passed in ((1, True), (40, True), (41, False), (65000, False)):
            samples[-1]["latency_ms"] = latency
            report = coverage_result(
                s.plan["observation_protocol"],
                start,
                footer,
                samples,
                start + sec,
                start + 2 * sec,
                check_responses=True,
            )
            self.assertEqual(report["covered"], passed)

    def test_long_monitor_budget_and_foreign_observer(self):
        from live_migration_practice import perform

        s = deepcopy(self.session)
        used, cap, reserve = s.monitor_budget()
        s.plan["observation_protocol"]["max_samples"] = cap - used - reserve + 1
        self.assertTrue(
            any(
                "Observation budget" in gap
                for gap in s.gate("monitor", s.scope_for("monitor"), self.at)
            )
        )
        s.plan["observation_protocol"]["max_samples"] = min(60, cap - used - reserve)
        perform(s, "monitor", self.at, outcome="partial")
        at = self.at + timedelta(seconds=1)
        data = values(s, "LM05", at)
        data["observer"]["source_address"] = data["observer"]["guest_address"]
        observe(s, "LM05", at, data)
        self.assertNotEqual(s.result("LM05", now=at)[0], "PASS")

    def test_exact_saved_preview_to_current_result_and_reopen(self):
        from host_maintenance_ui import PoCWorkbook
        from template_vm_records import save_record
        from live_migration_records import report_html

        with TemporaryDirectory() as directory:
            d = Path(directory).resolve()
            source = save_record(self.session.seed, d)
            book = PoCWorkbook(d)
            book.lm.directory = d / "migration"
            book.lm.directory.mkdir()
            walk = SheWalkthrough(book, self.at)
            book.lm.import_path.value = str(source)
            walk.click("Open record")
            walk.click("Continue qualified schema6 preview")
            self.assertIsNotNone(book.lm.session, book.lm.message.value)
            kept = walk.exercise()
            final = validate_payload(kept, walk.at)
            self.assertEqual(kept["base"], self.session.seed.to_dict())
            self.assertEqual(final.placement, final.plan["destination_host_id"])
            self.assertEqual(
                final.current("LM06")["values"]["boot_id"],
                self.session.seed.binding["boot_id"],
            )
            self.assertEqual(final.result("LM01", now=walk.at)[0], "PASS")
            self.assertIn("Hosted Engine observations", report_html(final, walk.at))
