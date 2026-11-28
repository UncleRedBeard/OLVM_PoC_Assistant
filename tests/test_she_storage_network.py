"""Prospective SHE storage, HA window and continuation boundaries."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from deployment_model import (
    preparation_digest,
    preparation_updates,
    updated_preparation,
)
from storage_network_catalog import CHECKS, P04_KEYS, SHE_HA_FIELDS
from storage_network_practice import effects, start_practice, values
from storage_network_records import validate_payload
from template_vm_records import counts


class SheStorageNetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blank, cls.start = start_practice(
            "she", datetime(2026, 11, 25, 10, tzinfo=timezone.utc)
        )
        cls.attached = deepcopy(cls.blank)
        s = cls.attached
        receipt = s.capture_review(
            "domain-create", "host01", "SC", "Allocated", "synthetic", cls.start
        )
        end = cls.start + timedelta(seconds=1)
        s.record_action(
            "domain-create",
            "host01",
            receipt,
            cls.start.isoformat(),
            end.isoformat(),
            "completed",
            effects(end, attached=True),
            "Admin",
            "Single domain",
            "synthetic",
            end,
        )
        for key in ("SN01", *P04_KEYS, *CHECKS[1:]):
            cls.observe(s, key, 2)

    @classmethod
    def observe(cls, s, key, seconds, **fields):
        at = cls.start + timedelta(seconds=seconds)
        val = values(s, key, at)
        val.update(fields)
        return s.submit(
            key,
            val,
            at.isoformat(),
            "synthetic",
            "Admin",
            "Readback",
            "Synthetic site",
            at,
        )

    def window(self, s, seconds=6, **fields):
        supplied = dict(
            host01_state="Maintenance",
            cause="maintenance",
            affected_hosts=["host01"],
            sequence_ref="Host01 task",
            exit_condition="Up",
            maintenance_ref=s.plan["mappings"]["host01"]["maintenance_ref"],
            maintenance_observed_at=(self.start + timedelta(seconds=4)).isoformat(),
            host01_owner="host02",
            host02_owner="host02",
            host01_local_maintenance=True,
        )
        self.observe(s, "SN04", seconds, **dict(supplied, **fields))

    def test_pre_entry_and_maintenance_ha_reads(self):
        when = self.start + timedelta(seconds=7)
        for fields in (
            {},
            {"host01_owner": "host01"},
            {"host02_global_maintenance": True},
            {"host01_engine_domain_id": "vm-data"},
            {"host02_eligible_capacity": False},
            {"host02_client_fqdn": "host01.example.test"},
        ):
            with self.subTest(fields=fields):
                s = deepcopy(self.attached)
                self.window(s, **fields)
                self.assertEqual(
                    bool(s.gate("host-network-apply", "host01", when)), bool(fields)
                )

    def test_pre_entry_invalidation_and_per_reporter_refresh(self):
        s = deepcopy(self.attached)
        change = self.start + timedelta(seconds=3)
        s.invalidate(
            ["SN04"],
            change.isoformat(),
            "Peer eligibility changed",
            "synthetic",
            change,
        )
        self.window(s)
        self.assertFalse(s.transient("host01", self.start + timedelta(seconds=6)))
        s = deepcopy(self.attached)
        self.window(s)
        loss = self.start + timedelta(seconds=8)
        s.invalidate(["SN04"], loss.isoformat(), "HA readback lost", "synthetic", loss)
        self.window(
            s, 10, host02_ha_time=(self.start + timedelta(seconds=6)).isoformat()
        )
        self.assertFalse(s.transient("host01", self.start + timedelta(seconds=10)))
        self.window(s, 11)
        self.assertTrue(s.transient("host01", self.start + timedelta(seconds=11)))

    def test_late_peer_report_uses_its_own_time_at_actual_start(self):
        def t(seconds):
            return self.start + timedelta(seconds=seconds)

        for offset in (8, 9, 10):
            with self.subTest(offset=offset):
                s = deepcopy(self.attached)
                self.window(s)
                receipt = s.capture_review(
                    "host-network-apply",
                    "host01",
                    "SC",
                    "Reviewed both hosts",
                    "synthetic",
                    t(7),
                )
                event = s.record_action(
                    "host-network-apply",
                    "host01",
                    receipt,
                    t(9).isoformat(),
                    t(12).isoformat(),
                    "completed",
                    effects(t(12), network=True),
                    "Admin",
                    "Host mapped",
                    "synthetic",
                    t(12),
                )
                self.assertTrue(s.qualified(s.actions[event]))
                self.window(
                    s,
                    16,
                    host01_ha_time=t(15).isoformat(),
                    host02_ha_time=t(offset).isoformat(),
                    host02_eligible_capacity=False,
                )
                self.assertEqual(s.qualified(s.actions[event]), offset > 9)
                self.assertEqual(s.actions[event]["outcome"], "completed")

    def test_existing_domain_retains_named_clients_and_ha_fields(self):
        s = deepcopy(self.attached)
        at = self.start + timedelta(seconds=3)
        plan = deepcopy(s.plan)
        plan["storage"]["mode"] = "existing"
        s.configure(plan, "synthetic", at)
        self.observe(s, "P04|host02|prepare", 4)
        row = s.observations["P04|host02|prepare"]
        self.assertEqual(
            row["expected"]["client_fqdn"], s.plan["hosts"]["host02"]["fqdn"]
        )
        self.assertEqual(
            s.result("P04|host02|prepare", at + timedelta(seconds=1))[0], "PASS"
        )
        without = {
            k: v for k, v in values(s, "SN04", at).items() if k not in SHE_HA_FIELDS
        }
        with self.assertRaisesRegex(ValueError, "SN04 fields"):
            s.submit(
                "SN04",
                without,
                at.isoformat(),
                "synthetic",
                "SC",
                "Recheck",
                "Portal",
                at + timedelta(seconds=2),
            )

    def test_reopen_notice_identifies_json_and_fresh_cycle(self):
        from storage_network_ui import PoCWorkbook
        from test_standalone_guide import StandaloneGuideTests

        with TemporaryDirectory() as directory:
            panel = PoCWorkbook(Path(directory).resolve()).sn
            click = StandaloneGuideTests().click
            panel.install(deepcopy(self.attached))
            click(panel.view, "Save new record")
            saved = Path(panel.path.value)
            self.assertTrue(saved.is_file(), panel.message.value)
            click(panel.view, "Export HTML")
            self.assertIn("Exported", panel.message.value)
            panel.path.value = str(saved)
            click(panel.view, "Open / preview record")
            self.assertIn(str(saved), panel.message.value)
            self.assertIn("Begin fresh cycle", panel.message.value)
            self.assertNotIn("Exported", panel.message.value)
            self.assertTrue(panel.session.needs_cycle)
            original = json.loads(saved.read_bytes())["storage_networking"]["events"]
            self.assertEqual(
                panel.session.to_dict()["storage_networking"]["events"][:-1], original
            )

    def test_engine_export_and_usable_capacity(self):
        at = self.start + timedelta(seconds=3)
        for path in (
            "/engine",
            "/engine/",
            "//engine",
            "/engine/.",
            "/engine/subdir",
            "/data/../engine",
        ):
            with self.subTest(path=path):
                s = deepcopy(self.blank)
                plan = deepcopy(s.plan)
                plan["storage"]["export"] = path
                s.configure(plan, "synthetic", at)
                self.assertTrue(s.backing_gaps(at))
        s = deepcopy(self.attached)
        for host in ("host01", "host02"):
            s = deepcopy(self.attached)
            key = f"P04|{host}|prepare"
            budget = int(s.base.b.nfs_budget(at)["required_gib"])
            self.observe(s, key, 3, capacity=budget - 1)
            self.assertEqual(s.result(key, at)[0], "FAIL")
            self.observe(s, key, 4, capacity=budget)
            self.assertEqual(s.result(key, at + timedelta(seconds=1))[0], "PASS")

    def test_she_vm_network_creation_preserves_cluster_and_route(self):
        at = self.start + timedelta(seconds=4)
        for required, default_route in ((False, False), (True, False), (False, True)):
            with self.subTest(required=required, default_route=default_route):
                s = deepcopy(self.attached)
                plan = deepcopy(s.plan)
                plan["network"].update(
                    mode="new",
                    network_id="",
                    required=required,
                    default_route=default_route,
                )
                plan["profile"].update(mode="new", profile_id="", network_id="")
                for mapping in plan["mappings"].values():
                    mapping["network_id"] = ""
                s.configure(plan, "synthetic", at)
                for key in ("SN01", *P04_KEYS, "SN02", "SN03", "SN04"):
                    self.observe(s, key, 5)
                when = self.start + timedelta(seconds=6)
                if required or default_route:
                    with self.assertRaisesRegex(ValueError, "optional VM network"):
                        s.capture_review(
                            "network-define",
                            "host01",
                            "SC",
                            "Network review",
                            "synthetic",
                            when,
                        )
                else:
                    self.assertTrue(
                        s.capture_review(
                            "network-define",
                            "host01",
                            "SC",
                            "Network review",
                            "synthetic",
                            when,
                        )
                    )

    def test_reconcile_keeps_latest_current_and_earliest_history_boundary(self):
        s = deepcopy(self.blank)
        d = deepcopy(s.base)
        original = deepcopy(d.choices)
        t1, t2, t3 = [self.start + timedelta(seconds=n) for n in (1, 2, 3)]
        d.configure_choices(dict(original, cluster_id="other"), "synthetic", t1)
        d.configure_choices(original, "synthetic", t3)
        s.reconcile(d, "synthetic", t3)
        self.assertEqual(s.boundaries["SN07"], t3.isoformat())
        self.assertEqual(s.changes[-1]["effective_at"], t1.isoformat())
        s.submit(
            "SN07",
            values(s, "SN07", t2),
            t2.isoformat(),
            "synthetic",
            "Admin",
            "Pre-change",
            "Portal",
            t3,
        )
        self.assertEqual(s.result("SN07", t3)[0], "STALE")
        self.assertEqual(validate_payload(s.to_dict(), t3).base.to_dict(), d.to_dict())
        b = deepcopy(d.b)
        b.invalidate(t2)
        b.invalidate(t3)
        d.sync_b(b, "synthetic", t3)
        s.reconcile(d, "synthetic", t3)
        self.assertIsNone(s.changes[-1]["effective_at"])

    def test_preparation_delta_order_and_history_budget(self):
        before = {
            "target": "host01",
            "stage": "A",
            "observations": {"key": {"id": "old"}},
            "history": [],
        }
        after = {
            "target": "host02",
            "stage": "B",
            "observations": {"key": {"id": "new"}},
            "history": [{"id": "old"}, {"id": "second"}],
        }
        updates = preparation_updates(before, after)
        self.assertEqual(
            updates,
            preparation_updates(
                json.loads(json.dumps(before, sort_keys=True)),
                json.loads(json.dumps(after, sort_keys=True)),
            ),
        )
        payload = dict(
            previous=preparation_digest(before),
            result=preparation_digest(after),
            updates=updates,
        )
        self.assertEqual(updated_preparation(before, payload), after)
        self.assertEqual(
            counts({"events": [dict(kind="preparation", payload=payload)]})[
                "observations"
            ],
            2,
        )
        with self.assertRaisesRegex(ValueError, "bound result"):
            updated_preparation(before, dict(payload, result="wrong"))
        for invalid in ([], "", ["history", []], None):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(
                ValueError, "field path"
            ):
                counts(
                    {
                        "events": [
                            dict(
                                kind="preparation",
                                payload=dict(
                                    payload, updates=[dict(path=invalid, value=[])]
                                ),
                            )
                        ]
                    }
                )
