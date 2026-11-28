"""Exercise the new-domain route through the actual notebook controls."""

from copy import deepcopy
from datetime import timedelta
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

import test_standalone_guide as enrollment
import standalone_storage_network_guide as guide
from storage_network_catalog import affected, CHECKS, P04_KEYS
from storage_network_practice import start_practice, observe, values as simulated_values

EXPORT = "nfs01.example.test:/exports/olvm-vm-data"


def fill(editor, values):
    for key, value in values.items():
        if editor.schema[key] is list:
            value = "\n".join(value)
        if editor.schema[key] == "vlan":
            value = str(value) if value is not None else "untagged"
        editor.controls[key].value = value


class StandaloneNfsTests(TestCase):
    def setUp(self):
        self.enroll = enrollment.StandaloneGuideTests()
        self.enroll.setUp()
        self.addCleanup(self.enroll.doCleanups)
        for name in (
            "storage_network_model",
            "storage_network_ui",
            "storage_network_records",
        ):
            clock = patch.object(import_module(name), "utcnow", lambda: self.enroll.at)
            clock.start()
            self.addCleanup(clock.stop)

    def tick(self):
        self.enroll.at += timedelta(seconds=1)
        return self.enroll.at.isoformat()

    def click(self, label):
        self.enroll.click(self.sn.view, label)
        self.assertFalse(self.sn._dirty, (label, self.sn.message.value))

    def observe(self, key, **changed):
        sn = self.sn
        sn.check.value = key
        now = self.tick()
        values = simulated_values(sn.session, key, self.enroll.at)
        if key.startswith("P04|"):
            values["host_identity"] = key.split("|")[1] + ".example.test"
        if key == "SN04" and sn.session.she_host_walkthrough():
            if changed.get("cause") == "maintenance":
                (selected,) = changed["affected_hosts"]
                self.owner = "host02" if selected == "host01" else "host01"
                values[selected + "_local_maintenance"] = True
            values.update(host01_owner=self.owner, host02_owner=self.owner)
        values.update(changed)
        fill(sn.evidence_fields, values)
        sn.reviewer.value, sn.rationale.value, sn.method.value = (
            "SC",
            "Practice",
            "Synthetic console",
        )
        sn.observed_at.value = now
        sn.action_reference.value = next(
            (
                a["id"]
                for a in reversed(list(sn.session.actions.values()))
                if key in affected(a["action"], a["host"])
            ),
            "",
        )
        sn.outcome.value = "PASS"
        self.click("Record observation")
        self.assertEqual(sn.session.observations[key]["observed_at"], now)
        return sn.session.result(key)[0]

    def action(self, action, host, **ids):
        sn = self.sn
        sn.action.value, sn.host.value = action, host
        self.assertEqual(
            sn.session.gate(action, host),
            [],
            (action, host, sn.session.gate(action, host)),
        )
        sn.review_name.value, sn.review_reason.value = (
            "SC",
            "Practice prerequisites and verified recovery",
        )
        self.click("Capture prerequisite review")
        receipt = sn.receipt.value
        self.assertIn(receipt, sn.session.receipts)
        self.assertIn(
            "Current timing/dependency qualification: True", sn.receipt_summary.value
        )
        instruction = {
            "domain-create": "New Domain",
            "network-define": "Networks → New",
            "host-network-apply": "Setup Host Networks",
        }[action]
        self.assertIn(instruction, sn.receipt_summary.value)
        sn.start_time.value, sn.end_time.value = self.tick(), self.tick()
        sn.operator.value, sn.details.value = (
            "Operator",
            "Simulated native task and observed effects",
        )
        sn.action_outcome.value = "completed"
        for name, value in ids.items():
            getattr(sn, name).value = value
        for role in (
            ("created", "attached", "active")
            if action == "domain-create"
            else ("network",)
        ):
            fill(
                sn.effect_fields[role],
                dict(
                    state="observed",
                    at=sn.end_time.value,
                    reference="Synthetic Tasks event",
                ),
            )
        self.click("Record actual native outcome")
        self.assertEqual(list(sn.session.actions.values())[-1]["receipt_id"], receipt)

    def practice_panel(self):
        book = self.enroll.main_workbook()
        s, _ = start_practice("standalone", self.enroll.at - timedelta(minutes=1))
        self.sn = book.sn
        self.sn.install(s)
        self.sn.origin.value = "synthetic"
        return book

    def capture(self):
        self.sn.review_name.value = "SC"
        self.sn.review_reason.value = "Site-qualified prerequisites"
        self.click("Capture prerequisite review")
        return self.sn.receipt.value

    def test_instruction_visibility_follows_drafts_expiry_and_late_reporting(self):
        book = self.practice_panel()
        sn = self.sn
        receipt = self.capture()
        self.assertIn("New Domain", sn.receipt_summary.value)
        sn.plan_fields["storage"].controls["export"].value = "/other"
        self.assertNotIn("New Domain", sn.receipt_summary.value)
        self.enroll.click(sn.view, "Refresh assessment")
        self.assertIn("qualification: False", sn.receipt_summary.value)
        self.click("Discard unfinished edits")
        fresh = self.capture()
        self.assertNotEqual(fresh, receipt)
        self.assertIn("New Domain", sn.receipt_summary.value)
        book.a.cycle_name.value = "Upstream draft"
        self.assertNotIn("New Domain", sn.receipt_summary.value)
        self.assertIn(fresh, sn.session.receipts)
        # Use a separate settled practice session to report a real past interval after expiry.
        self.practice_panel()
        sn = self.sn
        receipt = self.capture()
        start, end = self.tick(), self.tick()
        self.enroll.at += timedelta(days=7)
        self.enroll.click(sn.view, "Refresh assessment")
        self.assertNotIn("New Domain", sn.receipt_summary.value)
        sn.start_time.value, sn.end_time.value = start, end
        sn.operator.value, sn.details.value = (
            "Admin",
            "Partial native outcome reported later",
        )
        sn.action_outcome.value = "partial"
        self.click("Record actual native outcome")
        action = list(sn.session.actions.values())[-1]
        self.assertEqual(
            (action["receipt_id"], action["outcome"], action["start"]),
            (receipt, "partial", start),
        )

    def test_precreate_named_client_export_and_capacity_boundaries(self):
        book = self.practice_panel()
        sn, b = book.sn, book.b
        source = sn.session.base.b
        key = "storage-attach|P04|host02|vm-data|prepare"
        budget = int(
            source._data["current_a"]["observations"]["R16|plan|vm-data"]["values"][
                "required_gib"
            ]
        )
        for change, expected in [
            ({"host_identity": "host01.example.test"}, "FAIL"),
            ({"host_identity": "host02.example.test 192.0.2.12"}, "FAIL"),
            ({"capacity": str(budget - 1)}, "FAIL"),
            (
                {
                    "capacity": str(budget),
                    "host_identity": "HOST02.EXAMPLE.TEST.",
                    "server_export": "STORAGE.EXAMPLE.TEST.:/data",
                },
                "PASS",
            ),
        ]:
            with self.subTest(change=change):
                candidate = deepcopy(source)
                candidate.select_stage("storage-attach", "host02", "vm-data")
                b.commit_candidate(candidate)
                b.check.value = key
                for field, value in change.items():
                    b.entries[field].control.value = value
                b.metadata["observed_at"].control.value = self.enroll.at.isoformat()
                b.record.click()
                row = b.session.observations[key]
                self.assertEqual(b.session.result(key)[0], expected, b.message.value)
                self.assertEqual(row["client_fqdn"], "host02.example.test")
                self.assertTrue(any(r["key"] == key for r in b.session.history))
        # Keep the rest of the qualified deployment constant to isolate the create gate.
        for value, capacity, eligible in [
            ("STORAGE.EXAMPLE.TEST.:/data", budget, True),
            ("storage.example.test:/Data", budget, False),
            ("other.example.test:/data", budget, False),
            ("storage.example.test:/data", budget - 1, False),
        ]:
            candidate = deepcopy(sn.session)
            row = candidate.base.b.observations[key]
            row["values"].update(server_export=value, capacity=capacity)
            sn.install(candidate)
            gaps = sn.session.gate("domain-create", "host01")
            self.assertEqual(not gaps, eligible, gaps)
            sn.review_name.value, sn.review_reason.value = (
                "SC",
                "Compare qualified budgets",
            )
            self.enroll.click(sn.view, "Capture prerequisite review")
            self.assertEqual(
                "New Domain" in sn.receipt_summary.value, eligible, sn.message.value
            )
            self.assertEqual(row["values"]["server_export"], value)
        candidate.base.b._data["current_a"]["observations"]["R16|plan|vm-data"][
            "values"
        ]["required_gib"] = "unknown"
        self.assertTrue(
            any("R16" in gap for gap in candidate.gate("domain-create", "host01"))
        )

    def test_completed_storage_receipt_replays_after_larger_later_r16_budget(self):
        from preparation_records import validate_payload
        from preparation_model import restore_a

        self.practice_panel()
        b = deepcopy(self.sn.session.base.b)
        b.select_stage("storage-attach", "host02", "vm-data")
        key = "storage-attach|P04|host02|vm-data|prepare"
        at = self.enroll.at
        pre_action = deepcopy(b)
        b.record_action(
            "completed",
            at.isoformat(),
            at.isoformat(),
            "Practice domain",
            "Practice storage task",
            "synthetic",
            at,
        )
        original = deepcopy(b.observations[key]["r16_budget"])
        current = restore_a(b._data["current_a"])
        at += timedelta(minutes=1)
        r16 = "R16|plan|vm-data"
        values = deepcopy(current.observations[r16]["values"])
        values.update(required_gib="101", capacity_gib="120")
        current.submit(
            r16,
            values,
            at.isoformat(),
            "synthetic",
            "PASS",
            "SC",
            "Revised allocation",
            now=at,
        )
        b.update_a(current, at)
        self.assertEqual(b.observations[key]["r16_budget"], original)
        self.assertEqual(b.nfs_budget(at)["required_gib"], "101")
        validate_payload(b.to_dict())
        self.assertLess(b.observations[key]["values"]["capacity"], 101)
        pre_action.update_a(current, at)
        self.assertEqual(pre_action.result(key, at)[0], "FAIL")

    def test_existing_objects_and_current_maintenance_on_review_controls(self):
        self.practice_panel()
        sn = self.sn
        s, at = sn.session, self.enroll.at
        for key in ("SN01", *P04_KEYS):
            observe(s, key, at)
        s.existing_state(
            "Inspected current domain", "Synthetic existing state", "synthetic", at
        )
        for key in CHECKS:
            observe(s, key, at)
        sn.install(s)
        sn.action.value = "network-define"
        sn.review_name.value, sn.review_reason.value = "SC", "Inspect existing network"
        self.enroll.click(sn.view, "Capture prerequisite review")
        self.assertIn("Inspect the existing network", sn.message.value)
        self.assertNotIn("Networks → New", sn.receipt_summary.value)
        self.click("Discard unfinished edits")
        sn.action.value = "profile-configure"
        self.capture()
        self.assertIn("matching profile → Edit", sn.receipt_summary.value)
        self.assertNotIn("choose New", sn.receipt_summary.value)
        s = sn.session
        plan = deepcopy(s.plan)
        plan["network"].update(required=True, mode="new")
        s.configure(plan, "synthetic", at)
        for key in ("SN05", "SN06", "SN07", "SN08", "SN09", "SN10"):
            observe(s, key, at)
        sn.install(s)
        self.observe(
            "SN04",
            host01_state="NonOperational",
            cause="new-required-network",
            affected_hosts=["host01"],
            sequence_ref="Current qualified sequence",
            exit_condition="Return Up",
            maintenance_ref=plan["mappings"]["host01"]["maintenance_ref"],
            maintenance_observed_at=at.isoformat(),
            network_id=plan["network"]["network_id"],
        )
        sn.action.value = "host-network-apply"
        self.assertTrue(sn.session.transient("host01", self.enroll.at))
        sn.review_name.value, sn.review_reason.value = "SC", "Review current host state"
        self.enroll.click(sn.view, "Capture prerequisite review")
        self.assertIn("freshly verify current Maintenance", sn.message.value)
        self.assertNotIn("Setup Host Networks", sn.receipt_summary.value)

        self.click("Discard unfinished edits")
        self.observe(
            "SN04",
            host01_state="Maintenance",
            cause="maintenance",
            affected_hosts=["host01"],
            sequence_ref="Current Maintenance",
            exit_condition="Return Up",
            maintenance_ref=plan["mappings"]["host01"]["maintenance_ref"],
            maintenance_observed_at=self.enroll.at.isoformat(),
        )
        sn.issue_keys.value = ("SN08",)
        sn.issue_expected.value, sn.issue_observed.value = (
            "VLAN 120",
            "host02 reports 121",
        )
        sn.issue_owner.value, sn.issue_impact.value = "Admin", "Wrong VLAN"
        self.click("Open bound issue")
        sn.recovery_issue.value = list(sn.session.issues)[-1]
        sn.review_name.value, sn.review_reason.value = (
            "SC",
            "Attempt host01 change using peer issue",
        )
        self.enroll.click(sn.view, "Capture prerequisite review")
        self.assertIn("affecting this action and host", sn.message.value)
        self.assertNotIn("Setup Host Networks", sn.receipt_summary.value)

    def verified_storage_and_networks(self):
        book, recheck = self.enroll.two_hosts_up(EXPORT)
        b, d, self.sn = book.b, book.d, book.sn
        sn = self.sn
        saved_actions = deepcopy(d.session.actions)
        for host in ("host01", "host02"):
            self.enroll.supply_a(book.a, host, through_widgets=True)
        self.enroll.click(b.view, "Refresh current A dependencies")
        for host in ("host01", "host02"):
            b.stage.value = ("storage-attach", host, "vm-data")
            equivalent = "NFS01.EXAMPLE.TEST.:/exports/olvm-vm-data"
            r16 = b.session._data["current_a"]["observations"]["R16|plan|vm-data"]
            self.enroll.supply_b(
                b,
                (
                    {
                        "server_export": equivalent,
                        "capacity": int(r16["values"]["required_gib"]),
                    }
                    if host == "host02"
                    else None
                ),
            )
        self.enroll.click(d.forms, "Reconcile preparation")
        recheck()
        self.assertEqual(d.session.actions, saved_actions)
        self.assertTrue(d.session.summary()["verified"])
        self.enroll.click(sn.view, "Continue current deployment")
        self.assertIsNotNone(sn.session, sn.message.value)
        sn.origin.value = "synthetic"
        return self.map_storage_and_networks(book, equivalent, r16)

    def map_storage_and_networks(self, book, equivalent, r16):
        sn = self.sn
        fields = sn.plan_fields
        fill(
            fields["storage"],
            dict(
                name="poc-data",
                server="nfs01.example.test",
                export="/exports/olvm-vm-data",
                allocation_ref="Synthetic owner allocation",
                unused_authorized=True,
            ),
        )
        fill(
            fields["network"],
            dict(name="poc-vm", vlan=120, physical_ref="Synthetic switch ports"),
        )
        fill(fields["profile"], dict(policy_ref="Synthetic standard VM access"))
        fill(
            fields["qualification"],
            dict(
                build_ref="Qualified synthetic build",
                storage_ref="Synthetic NFS procedure",
                network_ref="Synthetic network procedure",
                recovery_owner="Synthetic console owner",
            ),
        )
        for host, nic in (("host01", "enp2s0"), ("host02", "enp3s0")):
            fill(
                fields[host],
                dict(
                    nic=nic,
                    vlan=120,
                    addressing="none",
                    management_interface="ovirtmgmt",
                    management_route="dev ovirtmgmt",
                    procedure_ref="Synthetic console " + host,
                    maintenance_ref="Synthetic maintenance " + host,
                    engine_capacity_ref="Synthetic capacity",
                    hba_assignment="N/A – NFS",
                ),
            )
        fields["storage"].controls["export"].value = "/wrong"
        self.enroll.click(sn.view, "Record qualified plan")
        self.assertIsNone(sn.session.plan)
        self.assertIn("assigned in Checkpoint A", sn.message.value)
        fields["storage"].controls["export"].value = "/exports/olvm-vm-data"
        self.click("Record qualified plan")
        host02_prep = sn.session.base.b.observations[
            "storage-attach|P04|host02|vm-data|prepare"
        ]
        self.assertEqual(host02_prep["values"]["server_export"], equivalent)
        self.assertEqual(host02_prep["r16_budget"]["observed_at"], r16["observed_at"])
        self.action("domain-create", "host01", domain_id="sample-domain")
        fill(sn.plan_fields["storage"], {"domain_id": "sample-domain"})
        self.click("Record qualified plan")
        for key in (
            "SN01",
            "P04|host01|prepare",
            "P04|host01|access",
            "SN02",
            "P04|host02|prepare",
            "SN04",
        ):
            self.assertEqual(self.observe(key), "PASS", (key, sn.session.result(key)))
        self.assertEqual(sn.session.result("P04|host02|access")[0], "MISSING")
        self.assertEqual(sn.session.result("SN02")[0], "PASS")
        self.assertFalse(sn.session.summary()["satisfied"])
        self.assertTrue(sn.session.gate("network-define", "host01"))
        host01_ref = sn.session.observations["SN02"]["id"]
        self.assertEqual(
            self.observe("P04|host02|access", host_identity="host01.example.test"),
            "FAIL",
        )
        peer_ref = sn.session.observations["P04|host02|access"]["id"]
        self.assertEqual(self.observe("SN03"), "BLOCKED")
        self.assertEqual(sn.session.result("SN02")[0], "PASS")
        self.assertEqual(sn.session.observations["SN02"]["id"], host01_ref)
        for key in ("P04|host02|access", "SN03"):
            self.assertEqual(self.observe(key), "PASS")
        self.action(
            "network-define",
            "host01",
            network_id="sample-network",
            profile_id="sample-auto-profile",
        )
        self.assertIn(peer_ref, [r["id"] for r in sn.session.history])
        self.assertTrue(
            any(
                "Inspect the existing network" in gap
                for gap in sn.session.gate("network-define", "host01")
            )
        )
        for group in ("network", "profile", "host01", "host02"):
            fill(sn.plan_fields[group], {"network_id": "sample-network"})
        fill(sn.plan_fields["profile"], {"profile_id": "sample-auto-profile"})
        self.click("Record qualified plan")
        self.assertNotEqual(sn.session.result("SN02")[0], "PASS")
        self.assertNotEqual(sn.session.result("SN03")[0], "PASS")
        for key in (
            "P04|host01|access",
            "SN02",
            "P04|host02|access",
            "SN03",
            "SN04",
            "SN05",
            "SN06",
            "SN09",
            "SN10",
        ):
            self.assertEqual(self.observe(key), "PASS", (key, sn.session.result(key)))
        for host, storage, mapping, safety in (
            ("host01", "SN02", "SN07", "SN09"),
            ("host02", "SN03", "SN08", "SN10"),
        ):
            self.assertTrue(sn.session.gate("host-network-apply", host))
            self.tick()
            self.observe(
                "SN04",
                cause="maintenance",
                affected_hosts=[host],
                sequence_ref="Synthetic Maintenance event",
                exit_condition="Selected host Up",
                maintenance_ref="Synthetic maintenance " + host,
                maintenance_observed_at=self.enroll.at.isoformat(),
                **{host + "_state": "Maintenance"},
            )
            if sn.session.she_host_walkthrough():
                self.assertTrue(sn.session.transient(host, self.enroll.at))
                for h in ("host01", "host02"):
                    bad = deepcopy(sn.session)
                    bad.observations["SN04"]["values"][h + "_owner"] = host
                    self.assertTrue(bad.gate("host-network-apply", host))
            self.action("host-network-apply", host)
            for key in (f"P04|{host}|access", storage, "SN04"):
                self.assertEqual(
                    self.observe(key), "PASS", (key, sn.session.result(key))
                )
            if host == "host02":
                self.assertEqual(self.observe(mapping, vlan=121), "FAIL")
                wrong_id = sn.session.observations[mapping]["id"]
                self.assertEqual(sn.session.result("SN07")[0], "PASS")
                self.assertFalse(sn.session.summary()["satisfied"])
                sn.issue_keys.value = (mapping,)
                sn.issue_expected.value, sn.issue_observed.value = (
                    "VLAN 120",
                    "VLAN 121",
                )
                sn.issue_owner.value, sn.issue_impact.value = (
                    "Switch owner",
                    "Incorrect tag",
                )
                self.click("Open bound issue")
                issue_id = list(sn.session.issues)[-1]
                self.assertEqual(self.observe(safety), "PASS")
                sn.action.value, sn.host.value = "host-network-apply", host
                sn.recovery_issue.value = issue_id
                pre_review = sn.accordion.children[2].children[2].value
                self.assertIn("To prepare the selected host", pre_review)
                self.click("Discard unfinished edits")
                self.tick()
                self.observe(
                    "SN04",
                    cause="maintenance",
                    affected_hosts=[host],
                    sequence_ref="Recovery maintenance",
                    exit_condition="Return Up",
                    maintenance_ref="Synthetic maintenance " + host,
                    maintenance_observed_at=self.enroll.at.isoformat(),
                    host02_state="Maintenance",
                )
                sn.recovery_issue.value = issue_id
                recovery = self.capture()
                self.assertEqual(
                    sn.session.receipts[recovery]["recovery_issue"], issue_id
                )
                self.assertIn("Setup Host Networks", sn.receipt_summary.value)
                sn.recovery_issue.value = ""
                self.assertNotIn("Setup Host Networks", sn.receipt_summary.value)
                self.click("Discard unfinished edits")
                self.assertEqual(self.observe("SN04"), "PASS")
                self.assertEqual(
                    (sn.correction_start.value, sn.correction_end.value), ("", "")
                )
                self.assertIn(
                    "Begin fresh cycle records the start",
                    sn.accordion.children[4].children[2].value,
                )
                sn.issue_id.value = issue_id
                self.enroll.click(sn.view, "Record correction attempt")
                self.assertFalse(sn.session.issues[issue_id]["corrections"])
                sn.correction_start.value, sn.correction_end.value = (
                    self.tick(),
                    self.tick(),
                )
                sn.correction_outcome.value = "completed"
                sn.correction_details.value = "Site owner corrected the synthetic source mapping and supplied a fresh independent readback"
                self.tick()  # The administrator reports the observed interval later.
                self.click("Record correction attempt")
            self.assertEqual(self.observe(mapping), "PASS")
            self.assertEqual(self.observe(safety), "PASS")
        sn.resolution_issue_id.value = issue_id
        sn.resolution_rationale.value = "Fresh host02 observations match"
        sn.recheck_refs.value = sn.session.observations["SN08"]["id"]
        self.click("Resolve with fresh rechecks")
        result = sn.session.summary()
        self.assertTrue(result["satisfied"], result["blockers"])
        self.assertFalse(result["complete"])
        self.assertIn("Practice only", result["state"])
        self.assertIn(wrong_id, [r["id"] for r in sn.session.history])
        self.assertEqual(len(sn.session.actions), 4)
        return book, wrong_id

    def test_task18_handoff_to_verified_storage_and_networks(self):
        book, wrong_id = self.verified_storage_and_networks()
        sn = book.sn
        with TemporaryDirectory() as folder:
            sn.directory = Path(folder).resolve()
            self.click("Save new record")
            self.assertTrue(sn.path.value.endswith(".json"), sn.message.value)
            record = Path(sn.path.value)
            self.assertEqual(json.loads(record.read_text()), sn.session.to_dict())
            self.click("Export HTML")
            self.assertTrue(sn.path.value.endswith(".html"), sn.message.value)
            html = Path(sn.path.value).read_text()
            for token in ("Practice only", wrong_id, "SN08", "sample-auto-profile"):
                self.assertIn(token, html)
            sn.path.value = str(record)
            self.click("Open / preview record")
            self.assertIn(wrong_id, [r["id"] for r in sn.session.history])
            self.assertFalse(sn.session.summary()["satisfied"])

    def test_copyable_commands_target_and_field_guidance(self):
        plan = self.enroll.fixture.plan
        self.assertTrue(guide.applies(plan))
        for host in ("host01", "host02"):
            html = guide.evidence(plan, f"P04|{host}|access")
            self.assertIn(host + ".example.test", html)
            self.assertIn(guide.MOUNT, enrollment.command_texts(html))
            self.assertIn("vers=", html)
        self.assertIn("id 120", guide.evidence(plan, "SN08"))
        self.assertIn("Attach", guide.action_card("network-define", "host01"))
        for protocol in ("FC", "iSCSI"):
            self.assertFalse(
                guide.applies(
                    {**plan, "resources": [{"id": "vm-data", "protocol": protocol}]}
                )
            )
        self.assertTrue(guide.applies({**plan, "topology": "she"}))
