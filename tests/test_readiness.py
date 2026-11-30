"""Synthetic behavioral checks for Checkpoint A; no target execution."""

import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from readiness_model import (
    Session,
    synthetic_session,
    load_session,
    save_session,
    report_html,
)

NOW = datetime(2026, 11, 18, 18, 0, tzinfo=timezone.utc)


class ReadinessTests(unittest.TestCase):
    def test_both_topologies_are_practice_only_when_complete(self):
        for topology in ("standalone", "she"):
            s = synthetic_session(topology, NOW)
            self.assertEqual(
                s.summary(NOW)["state"],
                "Practice only — would be ready for native preparation",
            )
            self.assertFalse(s.summary(NOW)["gaps"])

    def test_missing_host_and_storage_do_not_pass(self):
        s = synthetic_session("she", NOW)
        key = next(k for k in s.observations if k.startswith("R17|host02|vm-data"))
        del s.observations[key]
        self.assertIn(key, [x[0] for x in s.summary(NOW)["gaps"]])
        self.assertNotIn("would be ready", s.summary(NOW)["state"])

    def test_role_mismatch_overrides_manual_pass(self):
        s = synthetic_session("standalone", NOW)
        obs = s.observations["R05|engine|"]
        obs["values"]["os_version"] = "9.6"
        self.assertEqual(s.result("R05|engine|", NOW)[0], "FAIL")
        self.assertEqual(s.result("R05|host01|", NOW)[0], "PASS")

    def test_reopen_and_new_cycle_do_not_refresh_observations(self):
        s = synthetic_session("standalone", NOW)
        with tempfile.TemporaryDirectory() as tmp:
            path = save_session(s, Path(tmp))
            restored = load_session(path, NOW)
            self.assertEqual(restored.result("R05|host01|", NOW)[0], "STALE")
            restored.begin_cycle("new", NOW, NOW + timedelta(hours=1))
            self.assertEqual(restored.result("R05|host01|", NOW)[0], "STALE")

    def test_future_and_expired_evidence_cannot_pass(self):
        s = synthetic_session("standalone", NOW)
        s.observations["R05|host01|"]["observed_at"] = (
            NOW + timedelta(minutes=5)
        ).isoformat()
        self.assertEqual(s.result("R05|host01|", NOW)[0], "BLOCKED")
        self.assertNotIn("would be ready", s.summary(NOW + timedelta(days=2))["state"])

    def test_reopened_cycle_and_changed_plan_have_separate_time_boundaries(self):
        s = Session.from_dict(synthetic_session("she", NOW).to_dict(), NOW)
        plan = copy.deepcopy(s.plan)
        plan["profile"]["qualification"] = "Updated qualification reference"
        changed = NOW + timedelta(seconds=12)
        s.configure(plan, changed)
        start = NOW + timedelta(seconds=5)
        s.begin_cycle("Resumed checks", start, NOW + timedelta(hours=1))
        key = "R01|plan|"
        old = s.observations[key]
        for observed, expected in [(start, "STALE"), (changed, "PASS")]:
            s.submit(
                key,
                old["values"],
                observed.isoformat(),
                old["origin"],
                "PASS",
                "Practice reviewer",
                "Checked the current plan",
                changed,
            )
            self.assertEqual(s.result(key, changed)[0], expected)

    def test_topology_round_trip_never_resurrects_evidence(self):
        s = synthetic_session("standalone", NOW)
        old = copy.deepcopy(s.plan)
        s.configure(synthetic_session("she", NOW).plan)
        s.configure(old)
        self.assertEqual(s.result("R05|host01|", NOW)[0], "STALE")

    def test_mixed_origin_cannot_establish_readiness(self):
        s = synthetic_session("standalone", NOW)
        s.observations["R05|host01|"]["origin"] = "administrator-supplied"
        self.assertNotIn("would be ready", s.summary(NOW)["state"])
        self.assertIn("Mixed", s.summary(NOW)["state"])

    def test_html_escapes_all_supplied_values(self):
        s = synthetic_session("standalone", NOW)
        s.observations["R05|host01|"]["rationale"] = "<script>bad()</script>"
        html = report_html(s, NOW)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("Practice only", html)
        self.assertIn("P04", html)

    def test_strict_imports_and_binding_checks(self):
        s = synthetic_session("she", NOW)
        payload = s.to_dict()
        bad = []
        x = copy.deepcopy(payload)
        x["schema"] = True
        bad.append(x)
        x = copy.deepcopy(payload)
        x["plan"]["targets"][1]["id"] = "host01"
        bad.append(x)
        x = copy.deepcopy(payload)
        x["observations"]["R17|host02|vm-data"]["target"] = "host01"
        bad.append(x)
        x = copy.deepcopy(payload)
        x["observations"]["R05|host01|"]["origin"] = "unknown"
        bad.append(x)
        for value in bad:
            with self.subTest(value=str(value)[:80]), self.assertRaises(ValueError):
                Session.from_dict(value)


class AdditionalReadinessTests(unittest.TestCase):
    def test_changed_facts_invalidate_peers_but_allow_collection_delay(self):
        s = synthetic_session("standalone", NOW)
        old = copy.deepcopy(s.observations["R05|host01|"])
        old["values"]["os_version"] = "9.4"
        s.submit(
            "R05|host01|",
            old["values"],
            (NOW + timedelta(minutes=1)).isoformat(),
            "synthetic",
            "PASS",
            "Reviewer",
            "Collected earlier",
            (NOW + timedelta(minutes=2)),
        )
        self.assertEqual(s.result("R05|host01|", NOW + timedelta(minutes=2))[0], "FAIL")
        self.assertEqual(
            s.result("R17|host01|vm-data", NOW + timedelta(minutes=2))[0], "STALE"
        )
        revision = s.revision
        s.submit(
            "R05|host01|",
            old["values"],
            (NOW + timedelta(minutes=2)).isoformat(),
            "synthetic",
            "PASS",
            "Reviewer",
            "Recollected",
            NOW + timedelta(minutes=2),
        )
        self.assertEqual(s.revision, revision)

    def test_history_preserves_old_identity_and_profile(self):
        s = synthetic_session("she", NOW)
        old = s.plan["targets"][0]["inventory_id"]
        plan = copy.deepcopy(s.plan)
        plan["targets"][0]["inventory_id"] = "replacement"
        s.configure(plan, NOW)
        self.assertIn(old, json.dumps(s.to_dict()))
        self.assertIn(old, report_html(s, NOW))

    def test_reinterpretation_after_reopen_cannot_refresh_old_evidence(self):
        s = Session.from_dict(
            synthetic_session("standalone", NOW).to_dict(), NOW + timedelta(minutes=1)
        )
        for key, obs in list(s.observations.items()):
            s.submit(
                key,
                obs["values"],
                obs["observed_at"],
                obs["origin"],
                "PASS",
                obs["reviewer"],
                obs["rationale"],
                NOW + timedelta(minutes=2),
            )
        self.assertNotIn(
            "would be ready", s.summary(NOW + timedelta(minutes=2))["state"]
        )
        with self.assertRaises(ValueError):
            s.begin_cycle("new", NOW, NOW + timedelta(hours=2))
        s.begin_cycle("new", NOW + timedelta(minutes=1), NOW + timedelta(hours=2))
        for key, obs in list(s.observations.items()):
            s.submit(
                key,
                obs["values"],
                obs["observed_at"],
                obs["origin"],
                "PASS",
                obs["reviewer"],
                obs["rationale"],
                NOW + timedelta(minutes=2),
            )
        self.assertNotIn(
            "would be ready", s.summary(NOW + timedelta(minutes=2))["state"]
        )

    def test_optional_fields_follow_role_and_protocol(self):
        s = synthetic_session("she", NOW)
        s.observations["R13|host01|"]["values"]["ipv6"] = "unknown"
        s.observations["R22|host01|engine-storage"]["values"]["fresh_lun"] = "unknown"
        self.assertEqual(s.result("R13|host01|", NOW)[0], "PASS")
        self.assertEqual(s.result("R22|host01|engine-storage", NOW)[0], "PASS")
        s = synthetic_session("standalone", NOW)
        s.observations["R13|engine|"]["values"]["ipv6"] = "unknown"
        self.assertEqual(s.result("R13|engine|", NOW)[0], "BLOCKED")

    def test_conflicting_profile_cannot_be_manually_approved(self):
        for change in (
            "oldbuild",
            "kernel",
            "crossmajor",
            "fips",
            "nested",
            "disk",
            "dns",
            "space",
        ):
            s = synthetic_session("she", NOW)
            if change == "oldbuild":
                s.plan["profile"]["engine_build"] = "4.5.5-1.64"
            elif change == "kernel":
                s.plan["targets"][0].update(os_major="8", kernel="UEK R8")
            elif change == "crossmajor":
                s.plan["profile"]["guest_os"] = "8"
            elif change == "fips":
                s.plan["profile"]["security"] = "FIPS"
            elif change == "nested":
                s.observations["R06|host01|"]["values"]["physical"] = "no"
            elif change == "disk":
                s.observations["R22|host01|engine-storage"]["values"][
                    "capacity_gib"
                ] = "73"
            elif change == "dns":
                s.observations["R09|host01|"]["values"]["reverse_ok"] = "no"
            elif change == "space":
                s.observations["R23|host01|"]["values"]["free_gib"] = "4"
            with self.subTest(change=change):
                self.assertNotIn("would be ready", s.summary(NOW)["state"])

    def test_malformed_types_dates_json_and_size_raise_controlled_error(self):
        base = synthetic_session("standalone", NOW).to_dict()
        for field, value in [
            ("check", []),
            ("target", {}),
            ("resource", None),
            ("observed_at", "0001-01-01T00:00:00+23:59"),
            ("observed_at", "2026-11-18T12:00:00"),
        ]:
            payload = copy.deepcopy(base)
            payload["observations"]["R05|host01|"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                Session.from_dict(payload, NOW)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            for raw in (
                '{"schema":2,"schema":2}',
                '{"schema":NaN}',
                "[" * 2000,
                "x" * (4 * 1024 * 1024 + 1),
            ):
                path.write_text(raw)
                with self.assertRaises(ValueError):
                    load_session(path, NOW)


class ReadinessWidgetTests(unittest.TestCase):
    def setUp(self):
        from readiness_ui import ReadinessWorkbook

        self.directory = Path(tempfile.mkdtemp(prefix="olvm-readiness-ui-"))
        self.book = ReadinessWorkbook(self.directory)
        self.book.topology.value = "standalone"
        self.book.sample.click()

    def test_navigation_retains_drafts_and_save_export_are_blocked(self):
        b = self.book
        first = b.check.value
        field = next(iter(b.fields.values()))
        field.value = "no"
        self.assertIn(first, b._drafts)
        b.group.value = "Operating system and capacity"
        b.group.value = "Plan, identity and access"
        b.check.value = first
        self.assertEqual(next(iter(b.fields.values())).value, "no")
        b.save_button.click()
        self.assertIn("record or discard", b.message.value)
        b.export_button.click()
        self.assertFalse(list(self.directory.glob("*.html")))
        self.assertNotIn("would be ready", b.status.value)
        b.discard.click()
        self.assertFalse(b._drafts)

    def test_bad_and_legacy_import_preserve_active_record(self):
        from dataclasses import asdict
        from poc_workbook import Record, SAMPLE

        b = self.book
        active = b.session
        for schema in ("bad", "legacy"):
            path = self.directory / (
                "poc-1234567890a" + ("b" if schema == "bad" else "c") + ".json"
            )
            data = (
                {"schema": 999}
                if schema == "bad"
                else {
                    "schema": 1,
                    "record": asdict(
                        Record("standalone", "KVM host01", "synthetic", SAMPLE)
                    ),
                }
            )
            path.write_text(json.dumps(data))
            b.refresh_files(path.name)
            b.reload_button.click()
            self.assertIs(b.session, active)
        self.assertIn("historical preview", b.message.value)

    def test_widget_save_reopen_stale_and_both_topologies(self):
        b = self.book
        self.assertIn("Dedicated Engine node", b.diagram.value)
        b.topology.value = "she"
        b.sample.click()
        self.assertIn("Engine VM (SHE)", b.diagram.value)
        self.assertIn("would be ready", b.status.value)
        b.save_button.click()
        name = b.files.value
        self.assertTrue(name)
        b.reload_button.click()
        self.assertNotIn("would be ready", b.status.value)
        self.assertIn("stale", b.message.value)
        b.export_button.click()
        self.assertTrue(list(self.directory.glob("*.html")))

    def test_cycle_start_collected_after_reopen_before_draft_entry(self):
        b = self.book
        b.save_button.click()
        opened = datetime.now(timezone.utc)
        with patch("readiness_model.utcnow", return_value=opened):
            b.reload_button.click()
        self.assertTrue(b.session.needs_new_cycle)
        with patch("readiness_ui.utcnow", return_value=opened + timedelta(seconds=12)):
            b.cycle_name.value = "Resumed checks"
            b.cycle_expiry.value = (opened + timedelta(hours=1)).isoformat()
            b.cycle_start.value = (opened - timedelta(seconds=1)).isoformat()
            b.start_cycle.click()
            self.assertTrue(b.session.needs_new_cycle)
            self.assertIn("at or after", b.message.value)
            b.cycle_start.value = (opened + timedelta(seconds=5)).isoformat()
            b.start_cycle.click()
        self.assertFalse(b.session.needs_new_cycle, b.message.value)
        self.assertFalse(b._cycle_dirty)
        self.assertEqual(
            b.session.result("R01|plan|", opened + timedelta(seconds=13))[0], "STALE"
        )

    def test_later_record_points_to_its_own_tab_and_preserves_checkpoint_a(self):
        b = self.book
        active = b.session
        path = self.directory / "poc-1234567890aa.json"
        path.write_text(json.dumps({"schema": 8}))
        b.refresh_files(path.name)
        b.reload_button.click()
        self.assertIs(b.session, active)
        self.assertIn("Host maintenance", b.message.value)
        self.assertIn(str(path), b.message.value)

    def test_apply_unchanged_upcoming_cycle_after_reopen(self):
        b = self.book
        opened = datetime.now(timezone.utc)
        start = opened + timedelta(seconds=5)
        b.cycle_name.value = "Planned restart"
        b.cycle_start.value = start.isoformat()
        b.cycle_expiry.value = (opened + timedelta(hours=1)).isoformat()
        b.start_cycle.click()
        b.save_button.click()
        with patch("readiness_model.utcnow", return_value=opened):
            b.reload_button.click()
        self.assertTrue(b.session.needs_new_cycle)
        previous_revision = b.session.revision
        previous_reading = copy.deepcopy(b.session.observations[b.check.value])
        b.start_cycle.click()
        self.assertFalse(b.session.needs_new_cycle, b.message.value)
        self.assertEqual(b.session.revision, previous_revision + 1)
        self.assertEqual(b.session.result(b.check.value, start)[0], "STALE")
        observed = start + timedelta(seconds=1)
        b.observed_at.value = observed.isoformat()
        with patch("readiness_model.utcnow", return_value=observed):
            b.submit.click()
        self.assertEqual(
            b.session.result(b.check.value, observed)[0], "PASS", b.message.value
        )
        self.assertIn(previous_reading, b.session.history)


class CollectionFlowTests(unittest.TestCase):
    def test_new_binding_draft_keeps_completed_peer_and_editing_plan_updates_detail(
        self,
    ):
        from readiness_ui import ReadinessWorkbook

        b = ReadinessWorkbook(Path(tempfile.mkdtemp(prefix="olvm-flow-")))
        b.topology.value = "standalone"
        b.sample.click()
        del b.session.observations["R02|plan|"]
        b.check.value = "R02|plan|"
        b.fields["qualification"].value = "New qualification evidence"
        self.assertEqual(b.session.result("R01|plan|")[0], "PASS")
        b.discard.click()
        b.sample.click()
        b.check.value = "R01|plan|"
        self.assertIn("<b>PASS</b>", b.detail_result.value)
        b.node_fields["host01"]["fqdn"].value = "changed.example.test"
        self.assertIn("STALE", b.detail_result.value)

    def test_cycle_edits_block_save_scenario_and_reopen_until_applied(self):
        from readiness_ui import ReadinessWorkbook

        b = ReadinessWorkbook(Path(tempfile.mkdtemp(prefix="olvm-cycle-")))
        b.topology.value = "she"
        b.sample.click()
        b.cycle_name.value = "Changed cycle"
        self.assertTrue(b._cycle_dirty)
        self.assertNotIn("would be ready", b.status.value)
        b.save_button.click()
        self.assertFalse(list(b.session_dir.glob("*.json")))
        b.sample.click()
        self.assertEqual(b.cycle_name.value, "Changed cycle")
        b.start_cycle.click()
        self.assertFalse(b._cycle_dirty)
        self.assertNotIn("would be ready", b.status.value)


class HostnameTests(unittest.TestCase):
    def test_terminal_dot_does_not_create_a_distinct_host(self):
        s = synthetic_session("standalone", NOW)
        plan = copy.deepcopy(s.plan)
        plan["targets"][1]["fqdn"] = "same.example.test"
        plan["targets"][2]["fqdn"] = "SAME.example.test."
        with self.assertRaises(ValueError):
            s.configure(plan, NOW)
        for topology, key in [("standalone", "R09|engine|"), ("she", "R21|engine-vm|")]:
            session = synthetic_session(topology, NOW)
            observation = session.observations[key]
            observation["values"]["fqdn"] = observation["values"]["fqdn"].upper() + "."
            self.assertEqual(session.result(key, NOW)[0], "PASS")

    def test_architecture_required_for_engine_and_each_host(self):
        for topology in ("standalone", "she"):
            session = synthetic_session(topology, NOW)
            for key in [k for k in session.bindings() if k.startswith("R05|")]:
                for architecture, expected in [
                    ("unknown", "BLOCKED"),
                    ("aarch64", "FAIL"),
                    ("i686", "FAIL"),
                ]:
                    with self.subTest(
                        topology=topology, key=key, architecture=architecture
                    ):
                        session.observations[key]["values"][
                            "architecture"
                        ] = architecture
                        self.assertEqual(session.result(key, NOW)[0], expected)
                        self.assertNotIn(
                            "would be ready", session.summary(NOW)["state"]
                        )
                session.observations[key]["values"]["architecture"] = "x86_64"

    def test_invalid_dns_labels_and_ip_literals_are_rejected(self):
        s = synthetic_session("standalone", NOW)
        for fqdn in (
            "engine..example",
            "engine.-invalid.example",
            "192.0.2.10",
            "192.0.2.10.",
            "engine.example..",
            "-engine.example",
            "engine." + "a" * 64,
        ):
            plan = copy.deepcopy(s.plan)
            plan["targets"][0]["fqdn"] = fqdn
            with self.subTest(fqdn=fqdn), self.assertRaises(ValueError):
                s.configure(plan, NOW)
        plan = copy.deepcopy(s.plan)
        plan["targets"][0]["fqdn"] = "engine.corp.internal"
        s.configure(plan, NOW)
        self.assertEqual(s.plan["targets"][0]["fqdn"], "engine.corp.internal")


if __name__ == "__main__":
    unittest.main()
