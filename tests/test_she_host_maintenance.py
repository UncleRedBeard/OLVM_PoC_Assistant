"""Task 26 continuation, bounded SHE accounting, and per-client maintenance evidence."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

from host_maintenance_catalog import SHE_RULESET, RULESET
from host_maintenance_model import HostMaintenanceSession
from host_maintenance_practice import observe, stop_monitor, values
from host_maintenance_records import check_bounds
from host_maintenance_ui import HostMaintenanceWorkbook, wholly_synthetic
from live_migration_practice import complete_practice
from readiness_model import stamp
from test_host_maintenance_return import (
    SAFETY_CHECKS,
    record_activate,
    report_late_loss,
)
from test_standalone_host_maintenance_guide import scenario, button


class BudgetTests(TestCase):
    def test_only_original_seed_has_its_own_allowance(self):
        data = dict(
            schema=8,
            base={"history": [{}] * 1000, "host_checks": [{}] * 6},
            host_maintenance=dict(ruleset=SHE_RULESET, history=[{}] * 1000),
        )
        self.assertEqual(check_bounds(data)["observations"], 1000)
        for section in ("base", "host_maintenance"):
            with self.subTest(section=section):
                invalid = deepcopy(data)
                invalid[section]["history"].append({})
                with self.assertRaisesRegex(ValueError, "observations limit"):
                    check_bounds(invalid)
        data["host_maintenance"]["ruleset"] = RULESET
        with self.assertRaisesRegex(ValueError, "observations limit"):
            check_bounds(data)
        data["host_maintenance"]["ruleset"] = SHE_RULESET
        data["host_maintenance"]["refresh"] = {"host_checks": [{}]}
        with self.assertRaisesRegex(ValueError, "observations limit"):
            check_bounds(data)

    def test_nested_practice_origin(self):
        for origin in ("administrator", "administrator-supplied", "synthetic"):
            record = {"origin": "synthetic", "record": {"events": [{"origin": origin}]}}
            self.assertEqual(wholly_synthetic(record), origin == "synthetic")
        self.assertFalse(wholly_synthetic({}))

    def test_each_named_reading_and_sample_counts(self):
        data = dict(
            schema=8,
            base={},
            host_maintenance=dict(
                ruleset=SHE_RULESET,
                events=[
                    dict(
                        kind="observe",
                        payload=dict(check="HM04", values=dict(host01={}, host02={})),
                    ),
                    dict(kind="monitor-status", payload=dict(latest_sample={})),
                ],
            ),
        )
        self.assertEqual(check_bounds(data)["observations"], 5)


class SheMaintenanceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        seed, at = complete_practice(
            "she", datetime(2026, 10, 1, tzinfo=timezone.utc), source_index=1
        )
        cls.seed, cls.at = seed, at
        cls.full = HostMaintenanceSession.from_migration(seed, at)
        assert cls.full.she_guide
        cls.end = scenario(cls.full, at)
        review = next(
            r for r in cls.full.receipts.values() if r["action"] == "activate"
        )
        cls.before_activate = cls.full.historical_view(review["seq"] - 1)
        cls.loss = stamp(review["at"]) - timedelta(milliseconds=400)

    def test_assessment_reads_storage_without_serializing_or_editing_history(self):
        s = deepcopy(self.full)
        original = s.to_dict()
        storage = s.upstream
        rows = storage.base.observations
        # Only these three derived fields may change during the upstream check.
        rows["E02|placement"]["values"].update(
            dc_state="Uninitialized", storage_pending=True
        )
        rows["E03|host02"]["values"]["status"] = "Maintenance"
        rows["E05|host02"]["values"]["local_maintenance"] = True
        before = deepcopy(rows)
        with patch.object(
            type(storage), "to_dict", side_effect=AssertionError("full storage copy")
        ):
            self.assertFalse(storage.upstream_gaps(self.end, "host02"))
            self.assertTrue(storage.upstream_gaps(self.end))
            self.assertEqual(rows, before)
            # Re-evaluate the unmodified practice run, including its frozen starts.
            self.assertTrue(deepcopy(self.full).summary(self.end)["satisfied"])
        self.assertEqual(s.to_dict(), original)

    def test_prefix_edits_and_rejected_appends_cannot_change_retained_evidence(self):
        s = deepcopy(self.full)
        seq = len(s.events)
        original = s.to_dict()
        prefix = s.historical_view(seq)
        self.assertEqual(prefix.to_dict(), original)
        prefix.upstream.observations.clear()
        prefix.seed.upstream.observations.clear()
        prefix._data["base"]["record_id"] = "changed"
        self.assertTrue(s.upstream.observations)
        self.assertTrue(s.seed.upstream.observations)
        self.assertTrue(s.summary(self.end)["satisfied"])
        self.assertEqual(s.to_dict(), original)
        for session in (s, s.seed, s.template):
            with self.subTest(owner=session.owner):
                before = session.to_dict()
                with self.assertRaises(ValueError):
                    session.append("cycle", {}, "synthetic", self.end)
                self.assertEqual(before, session.to_dict())
        self.assertEqual(s.to_dict(), original)
        self.assertTrue(s.summary(self.end)["satisfied"])

    def test_same_guest_and_manager_with_distinct_ha_readers(self):
        s = self.full
        self.assertTrue(s.summary(self.end)["satisfied"])
        self.assertEqual(s.binding()["host_id"], s.plan["peer_host_id"])
        for action in ("enter", "activate"):
            self.assertEqual(len(s.action_refs(action)), 1)
        self.assertFalse(s.action_refs("migrate-test"))
        rows = [r for r in s.events.values() if r.get("check") == "HM04"]
        self.assertTrue(
            any(
                r["values"]["host01"]["client_fqdn"]
                == r["values"]["host02"]["client_fqdn"]
                for r in rows
            )
        )
        final = rows[-1]["values"]
        self.assertTrue(
            all(
                final[role]["owner"] == "host01"
                and final[role]["healthy_current"]
                and not final[role]["local_maintenance"]
                for role in ("host01", "host02")
            )
        )
        self.assertIn(
            "Maintenance", [r["values"]["host02"]["portal_state"] for r in rows]
        )

    def test_reporter_time_against_known_and_late_monitor_loss(self):
        now = self.loss + timedelta(milliseconds=100)
        for role in ("host01", "host02"):
            for delta in (-1, 0, 1):
                for late in (False, True):
                    with self.subTest(role=role, delta=delta, late=late):
                        s = deepcopy(self.before_activate)
                        if not late:
                            stop_monitor(s, "manager", self.loss)
                        for check in SAFETY_CHECKS:
                            facts = values(s, check, now)
                            if check == "HM04":
                                facts[role]["collected_at"] = (
                                    self.loss + timedelta(milliseconds=delta)
                                ).isoformat()
                            observe(s, check, now, facts)
                        if not late and delta <= 0:
                            with self.assertRaisesRegex(ValueError, "loss"):
                                s.review(
                                    "activate",
                                    s.scope_for("activate"),
                                    now,
                                    "synthetic",
                                )
                            continue
                        receipt = s.review(
                            "activate", s.scope_for("activate"), now, "synthetic"
                        )
                        if late:
                            start = now + timedelta(milliseconds=200)
                            ref = record_activate(s, receipt, start)
                            report_late_loss(
                                s, "manager", self.loss, start + timedelta(seconds=2)
                            )
                            self.assertEqual(
                                s.valid_at_start(s.resolve_ref(ref)), delta > 0
                            )

    def test_wall_clock_and_opt_in_practice_controls(self):
        later = self.at + timedelta(days=3)
        with TemporaryDirectory() as tmp:
            directory = Path(tmp).resolve()
            source = directory / "seed.json"
            source.write_text(json.dumps(self.seed.to_dict()))
            ui = HostMaintenanceWorkbook(directory, None, lambda: later)

            def click(label):
                button(ui.view, label).click()

            ui.import_path.value = str(source)
            click("Open record")
            click("Continue qualified schema7 preview")
            self.assertIsNone(ui.session)
            self.assertIn("LM01", ui.message.value)
            ui.preview["data"]["live_migration"]["events"][-1][
                "origin"
            ] = "administrator"
            click("Practice on saved timeline")
            self.assertIn("wholly synthetic", ui.message.value)
            self.assertIsNone(ui.session)
            click("Open record")
            click("Practice on saved timeline")
            self.assertTrue(ui.session.she_guide)
            self.assertTrue(ui.origin.disabled)
            original = ui.evidence_time()
            ui.practice_time.value = (original - timedelta(seconds=1)).isoformat()
            click("Apply practice time")
            self.assertEqual(ui.evidence_time(), original)
            ui.practice_time.value = (original + timedelta(seconds=1)).isoformat()
            click("Apply practice time")
            self.assertEqual(ui.evidence_time(), original + timedelta(seconds=1))
            ui.practice_time.value = (later + timedelta(seconds=1)).isoformat()
            click("Apply practice time")
            self.assertIn("future", ui.message.value)
            self.assertEqual(ui.evidence_time(), original + timedelta(seconds=1))
            raw = ui.session.to_dict()
            bad = directory / "malformed.json"
            bad.write_text('{"schema":')
            ui.import_path.value = str(bad)
            click("Open record")
            self.assertEqual(ui.session.to_dict(), raw)
            self.assertEqual(ui.clock(), later)
