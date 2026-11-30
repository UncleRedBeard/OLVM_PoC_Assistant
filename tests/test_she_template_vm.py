"""Two-host SHE evidence on the OVA-to-guest handoff."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from hashlib import sha256
import subprocess
import tempfile
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

from live_migration_adapters import historical_dependencies, reference_inventory
from storage_network_practice import observe as observe_storage
from she_template_vm import validate_guest_plan
from standalone_template_vm_guide import action_steps, staging_help
from template_vm_catalog import SHE_RULESET, MARKER_SHA256
from template_vm_model import TemplateVMSession
from template_vm_practice import complete_practice
from template_vm_records import validate_payload


class SheGuestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guest, cls.at = complete_practice(
            "she", datetime(2026, 11, 28, 10, tzinfo=timezone.utc)
        )

    def test_each_reporter_matches_its_host_and_the_post_probe_window(self):
        s = self.guest
        self.assertEqual(s._data["template_vm"]["ruleset"], SHE_RULESET)
        row = s.current("TV10", "endpoint01")
        self.assertTrue(s.compare(row)[0])
        for field, value in (
            ("client_fqdn", row["values"]["host01"]["client_fqdn"]),
            (
                "owner",
                "host02" if row["values"]["host01"]["owner"] == "host01" else "host01",
            ),
            ("portal_state", "Maintenance"),
            ("manager_vm_id", s.binding["vm_id"]),
            ("engine_domain_id", s.plan["context"]["data_domain_id"]),
            ("healthy_current", False),
            ("local_maintenance", True),
            ("global_maintenance", True),
            (
                "collected_at",
                (
                    datetime.fromisoformat(row["values"]["ended_at"])
                    - timedelta(seconds=1)
                ).isoformat(),
            ),
            (
                "collected_at",
                (
                    datetime.fromisoformat(row["observed_at"]) + timedelta(seconds=1)
                ).isoformat(),
            ),
        ):
            with self.subTest(field=field, value=value):
                bad = deepcopy(row)
                bad["values"]["host02"][field] = value
                self.assertFalse(s.compare(bad)[0])

    def test_engine_and_template_objects_stay_distinct(self):
        s = self.guest
        for check, key, wrong in (
            ("TV03", "profile_id", s.plan["context"]["network_id"]),
            ("TV03", "network_id", s.plan["context"]["vnic_profile_id"]),
            ("TV03", "template_id", s.plan["context"]["she_engine_vm_id"]),
            ("TV05", "vm_id", s.plan["context"]["she_engine_vm_id"]),
        ):
            with self.subTest(check=check, key=key):
                row = deepcopy(s.current(check))
                row["values"][key] = wrong
                self.assertFalse(s.compare(row)[0])
        plan = deepcopy(s.plan)
        plan["guest"]["hostname"] = (
            next(
                t["fqdn"] for t in s.base.base.plan["targets"] if t["id"] == "engine-vm"
            ).upper()
            + "."
        )
        with self.assertRaisesRegex(ValueError, "distinct"):
            deepcopy(s).configure(plan, "synthetic", self.at)

    def test_owner_and_peer_memory_at_failover_boundary(self):
        s = deepcopy(self.guest)
        row = deepcopy(s.current("TV02"))
        v = row["values"]
        hosts = s.plan["context"]["host_ids"]
        s.plan["sizing"]["memory_bytes"] = 8 * 1024**3
        manager = 16 * 1024**3
        s.base.base.b.observations["she-first-deploy|P01|host01||software"]["values"][
            "guest_ram"
        ] = 16
        for owner, peer in ((0, 1), (1, 0)):
            role = ("host01", "host02")[owner]
            s.base.observations["SN04"]["values"].update(
                host01_owner=role, host02_owner=role
            )
            v.update(manager_owner=role, manager_memory_bytes=manager)
            required = {h: 8 * 1024**3 for h in hosts}
            v["capacity"].update(
                host_required_memory_bytes=required,
                host_available_memory_bytes=required.copy(),
            )
            self.assertFalse(s.compare(row)[0])
            required[hosts[peer]] += manager
            self.assertFalse(s.compare(row)[0])
            v["capacity"]["host_available_memory_bytes"] = required.copy()
            self.assertTrue(s.compare(row)[0])
            required[hosts[peer]] -= 1
            self.assertFalse(s.compare(row)[0])
            required[hosts[peer]] += 1
            v["manager_memory_bytes"] -= 1
            self.assertFalse(s.compare(row)[0])

    def test_collapsed_opposite_and_transitional_status_labels(self):
        s = self.guest
        row = deepcopy(s.current("TV02"))
        for stopped, running, valid in (
            ("Down", "Down", False),
            ("Up", "Down", False),
            ("Powering down", "Up", False),
            ("Down", "Powering up", False),
            ("Stopped", "Running", True),
            ("Powered Off", "Powered On", True),
        ):
            row["values"].update(stopped_label=stopped, running_label=running)
            with self.subTest(stopped=stopped, running=running):
                self.assertEqual(s.compare(row)[0], valid)

    def test_protected_addresses_on_shared_and_isolated_networks(self):
        s = deepcopy(self.guest)
        g = s.plan["guest"]
        protected = [
            s.base.base.choices[k]
            for k in ("engine_address", "host01_address", "host02_address")
        ]
        for addr in protected:
            g["addressing"]["cidrs"] = [addr + "/24"]
            with self.assertRaisesRegex(ValueError, "conflicts"):
                validate_guest_plan(s.plan, s.base)
        addr = protected[0]
        g["addressing"] = dict(
            mode="dhcp",
            cidrs=[],
            dhcp_constraints=dict(allowed_cidrs=["192.0.2.0/24"], reserved_ip=addr),
        )
        with self.assertRaisesRegex(ValueError, "conflicts"):
            validate_guest_plan(s.plan, s.base)
        g["addressing"]["dhcp_constraints"]["reserved_ip"] = None
        validate_guest_plan(s.plan, s.base)
        row = deepcopy(s.current("TV08"))
        self.assertTrue(s.compare(row)[0])
        row["values"]["addresses"] = [addr + "/24"]
        self.assertFalse(s.compare(row)[0])
        g["network_isolation"] = dict(
            vm_network_id=s.plan["context"]["network_id"],
            management_network=s.base.base.choices["network"],
            guest_routing_domain="guest-vrf",
            management_routing_domain="infra-vrf",
            reviewer="network owner",
            evidence_ref="separate test routing tables",
        )
        validate_guest_plan(s.plan, s.base)
        self.assertTrue(s.compare(row)[0])
        g["network_isolation"]["guest_routing_domain"] = "INFRA-VRF"
        with self.assertRaisesRegex(ValueError, "routing domains"):
            validate_guest_plan(s.plan, s.base)

    def test_guest_filesystem_maps_a_real_block_device_or_alias(self):
        s = self.guest
        row = deepcopy(s.current("TV06"))
        for changes, valid in (
            (dict(device="/dev/null"), False),
            (dict(filesystem_type="devtmpfs"), False),
            (dict(device_is_block=False), False),
            (dict(mount_maj_min="0:2"), False),
            (dict(device="/dev/mapper/ol-root"), True),
        ):
            candidate = deepcopy(row)
            candidate["values"].update(changes)
            with self.subTest(changes=changes):
                self.assertEqual(s.compare(candidate)[0], valid)

    def test_independently_qualified_worked_and_custom_marker(self):
        s = deepcopy(self.guest)
        row = deepcopy(s.current("TV07"))
        marker = s.plan["guest"]["marker"]
        self.assertEqual(MARKER_SHA256, sha256(b"OLVM PoC storage check\n").hexdigest())
        row["values"].update(expected_digest="0" * 64, observed_digest="0" * 64)
        self.assertFalse(s.compare(row)[0])
        marker["expected_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "worked-marker"):
            validate_guest_plan(s.plan, s.base)
        expected = sha256(b"a different test marker").hexdigest()
        marker.update(kind="qualified-custom", expected_sha256=expected)
        with self.assertRaisesRegex(ValueError, "independent"):
            validate_guest_plan(s.plan, s.base)
        marker["qualification_ref"] = "Owner-supplied test vector and trusted digest"
        validate_guest_plan(s.plan, s.base)
        row["values"].update(expected_digest=expected, observed_digest=expected)
        self.assertTrue(s.compare(row)[0])
        custom_help = action_steps("guest-file-probe", s.plan, {})
        self.assertIn("<pre ", custom_help)
        self.assertIn(expected, custom_help)
        self.assertIn("source_digest=", custom_help)

    def test_shell_instructions_are_rendered_and_guard_empty_paths(self):
        from html import unescape
        import re

        markup = staging_help()
        blocks = [
            unescape(x) for x in re.findall(r"<code[^>]*>(.*?)</code>", markup, re.S)
        ]
        self.assertEqual(len(blocks), 3)
        for block in blocks:
            subprocess.run(["bash", "-n"], input=block, text=True, check=True)
        acl = blocks[-1]
        result = subprocess.run(
            ["bash", "-c", acl],
            input="\nfile.ova\nowner\n",
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Importer can traverse", result.stdout)
        self.assertIn('"u:$uid:--x"', acl)
        self.assertIn('"u:$uid:r--"', acl)

    def test_storage_reconciliation_replays_suffix_and_rejects_substitution(self):
        s = deepcopy(self.guest)
        original = s.base.to_dict()
        storage = deepcopy(s.base)
        later = self.at + timedelta(seconds=1)
        observe_storage(storage, "SN08", later)
        s.reconcile(storage, "synthetic", later)
        data = s.to_dict()
        payload = data["template_vm"]["events"][-1]["payload"]
        self.assertEqual(
            payload["events"], storage._data["storage_networking"]["events"][-1:]
        )
        self.assertEqual(data["base"], original)
        self.assertEqual(
            validate_payload(data, later).base.to_dict(), storage.to_dict()
        )
        self.assertEqual(
            reference_inventory(data)[
                (storage._data["record_id"], payload["events"][0]["id"])
            ],
            payload["events"][0],
        )
        self.assertEqual(
            historical_dependencies(s), historical_dependencies(self.guest)
        )
        for field in ("previous_digest", "new_digest"):
            corrupted = deepcopy(data)
            corrupted["template_vm"]["events"][-1]["payload"][field] = "0" * 64
            with self.subTest(field=field), self.assertRaisesRegex(
                ValueError, "continuation"
            ):
                validate_payload(corrupted, later)
        unrelated = deepcopy(storage)
        unrelated._data["record_id"] = "other-owner"
        with self.assertRaisesRegex(ValueError, "continuation"):
            s.reconcile(unrelated, "synthetic", later)
        self.assertEqual(s.to_dict(), data)

    def test_storage_reopen_has_a_dated_collection_boundary(self):
        s = deepcopy(self.guest)
        at = self.at + timedelta(seconds=1)
        storage = deepcopy(s.base)
        storage.reopen("synthetic", at)
        s.reconcile(storage, "synthetic", at)
        change = s.changes[-1]
        self.assertEqual(change["effective_at"], at.isoformat())
        self.assertEqual(change["collect_after"], at.isoformat())
        self.assertEqual(s.result("TV02", now=at)[0], "STALE")

    def test_saved_storage_can_start_without_repeating_native_actions(self):
        s = TemplateVMSession.from_storage(self.guest.base, self.at)
        self.assertEqual(s.base.to_dict(), self.guest.base.to_dict())
        self.assertEqual(len(s.actions), 0)
        self.assertTrue(s.she_walkthrough)

    def test_saved_storage_button_renders_the_plan_and_reconciliation_controls(self):
        import json
        from template_vm_ui import TemplateVMWorkbook

        def buttons(widget):
            if hasattr(widget, "click"):
                yield widget.description, widget
            for child in getattr(widget, "children", ()):
                yield from buttons(child)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "storage.json"
            path.write_text(json.dumps(self.guest.base.to_dict()))
            ui = TemplateVMWorkbook(directory, None, clock=lambda: self.at)
            ui.path.value = str(path)
            dict(buttons(ui.view))["Open / preview record"].click()
            self.assertIsNotNone(ui.historical, ui.message.value)
            dict(buttons(ui.view))["Continue saved storage record"].click()
            controls = dict(buttons(ui.view))
            self.assertIn("Record qualified plan", controls, ui.message.value)
            self.assertIn("Reconcile Storage and networks", controls)
            ui.session.configure(deepcopy(self.guest.plan), "synthetic", self.at)
            ui.refresh()
            self.assertEqual(
                ui.endpoint.value, self.guest.plan["guest"]["endpoints"][0]["id"]
            )
            self.assertEqual(
                ui.plan_form.value()["guest"]["marker"]["expected_sha256"],
                MARKER_SHA256,
            )
            recorded = ui.session
            dict(buttons(ui.view))["Continue saved storage record"].click()
            self.assertIs(ui.session, recorded)
            self.assertEqual(ui.session.plan, self.guest.plan)
            saved = Path(directory) / "guest.json"
            saved.write_text(json.dumps(recorded.to_dict()))
            dict(buttons(ui.view))["Open / preview record"].click()
            self.assertIsNotNone(ui.historical)
            ui.path.value = str(saved.resolve())
            dict(buttons(ui.view))["Open / preview record"].click()
            self.assertTrue(ui.historical is None, ui.message.value)
            reopened = ui.session
            dict(buttons(ui.view))["Continue saved storage record"].click()
            self.assertIs(ui.session, reopened)
            invalid = Path(directory) / "invalid.json"
            invalid.write_text("{")
            original = path.read_text()
            for changed_path in (True, False):
                path.write_text(original)
                ui.path.value = str(path)
                dict(buttons(ui.view))["Open / preview record"].click()
                if changed_path:
                    ui.path.value = str(invalid)
                    dict(buttons(ui.view))["Continue saved storage record"].click()
                    self.assertIs(ui.session, reopened)
                else:
                    path.write_text("{")
                dict(buttons(ui.view))["Open / preview record"].click()
                dict(buttons(ui.view))["Continue saved storage record"].click()
                self.assertIs(ui.session, reopened)
