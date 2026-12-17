"""Exercise the administrator's blank standalone path through the main notebook."""

import json
import re
import shutil
import subprocess
import sys
import unittest
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib import import_module
from unittest.mock import patch
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "notebooks"))

import standalone_field_help as field_help
import standalone_guide as guide
from deployment_practice import practice_choices, practice_values
from preparation_model import fill_synthetic_stage, synthetic_preparation
from readiness_catalog import CHECKS
from readiness_model import empty_plan

START = datetime(2026, 11, 25, 10, tzinfo=timezone.utc)
REVIEW = ("synthetic", "PASS", "Practice reviewer", "Synthetic observation")


def command_texts(markup):
    blocks = re.findall(r"<pre\b[^>]*>.*?</pre>", markup, re.DOTALL)
    return [
        "".join(code.itertext())
        for block in blocks
        for code in ElementTree.fromstring(block).findall("code")
    ]


class StandaloneGuideTests(unittest.TestCase):
    def setUp(self):
        self.at = START
        stack = ExitStack()
        self.addCleanup(stack.close)
        modules = (
            "readiness_model",
            "readiness_ui",
            "preparation_model",
            "preparation_ui",
            "deployment_model",
            "deployment_ui",
            "deployment_records",
        )
        # Load the notebook's downstream tabs before patching clocks. Otherwise
        # their from-imports can retain this test's clock after cleanup.
        import_module("companion_ui")
        for module in [import_module(name) for name in modules]:
            stack.enter_context(patch.object(module, "utcnow", lambda: self.at))
        self.fixture = synthetic_preparation("standalone", START)

    def main_workbook(self, workspace=None):
        # Bind the real startup cell to isolated practice storage from the start.
        if workspace is None:
            isolated = TemporaryDirectory()
            self.addCleanup(isolated.cleanup)
            workspace = Path(isolated.name)
        notebooks = workspace.resolve() / "notebooks"
        notebooks.mkdir(exist_ok=True)
        shutil.copyfile(
            ROOT / "notebooks/poc_workbook.py", notebooks / "poc_workbook.py"
        )
        notebook = json.loads((ROOT / "notebooks/olvm_poc_assistant.ipynb").read_text())
        namespace = {}
        with patch("IPython.display.display") as display, patch.object(
            Path, "cwd", return_value=workspace.resolve()
        ), patch.object(sys, "path", sys.path.copy()):
            exec(
                next(
                    "".join(c["source"])
                    for c in notebook["cells"]
                    if c["cell_type"] == "code"
                ),
                namespace,
            )
        companion = namespace["companion"]
        display.assert_called_once_with(companion.view)
        self.assertIsNone(companion.book)
        companion.practice.click()
        return companion.book

    def apply_plan(self, a, nfs_identity=None):
        self.assertEqual(a.session.plan["topology"], "")
        a.topology.value = self.fixture.plan["topology"]
        for target in self.fixture.plan["targets"]:
            for name, field in a.node_fields[target["id"]].items():
                field.value = target[name]
        for name, field in a.profile_fields.items():
            field.value = self.fixture.plan["profile"][name]
        for resource in self.fixture.plan["resources"]:
            for name, field in a.resource_fields[resource["id"]].items():
                field.value = resource[name]
        if nfs_identity:
            a.resource_fields["vm-data"]["identity"].value = nfs_identity
        a.apply_plan.click()
        a.cycle_name.value = self.fixture.plan["topology"] + " practice"
        a.cycle_start.value = (START - timedelta(minutes=5)).isoformat()
        a.cycle_expiry.value = (START + timedelta(hours=1)).isoformat()
        a.start_cycle.click()
        self.assertFalse(a._dirty or a._cycle_dirty, a.message.value)

    def supply_a(self, a, role=None, *, through_widgets=False):
        for key in a.session.bindings():
            code, target, _ = key.split("|")
            if role and (code == "R04" or target not in ("plan", role)):
                continue
            values = deepcopy(
                self.fixture.baseline["record"]["observations"][key]["values"]
            )
            if code == "R10":
                values.update(
                    source="ntp.example.test",
                    synchronized="yes",
                    policy="Absolute limit 5 ms; 0.000400 s slow = 0.4 ms",
                    offset_ok="yes",
                )
            if code == "R09":
                values["fqdn"] = next(
                    t["fqdn"] for t in a.session.plan["targets"] if t["id"] == target
                )
            if role is None or through_widgets:
                a.group.value = CHECKS[code]["group"]
                a.check.value = key
                a.origin.value = "synthetic"
                for name, value in values.items():
                    a.fields[name].value = value
                a.observed_at.value = self.at.isoformat()
                a.outcome.value, a.reviewer.value, a.rationale.value = REVIEW[1:]
                a.submit.click()
            else:
                a.session.submit(key, values, self.at.isoformat(), *REVIEW)
            self.assertEqual(a.session.result(key)[0], "PASS", key)
        a._render()

    def supply_b(self, b, nfs_prepare=None):
        b.render()
        reference = deepcopy(b.session)
        fill_synthetic_stage(reference, self.at)
        keys = list(b.session.required())
        software = next(k for k in keys if "|P01|" in k)
        if b.session.target == "engine":
            b.check.value = software
            self.assertIn(
                "sudo dnf install oracle-ovirt-release-45-el8", b.guidance.value
            )
            self.assertNotIn("sudo dnf install ovirt-engine", b.guidance.value)
            self.assertLess(
                b.guidance.value.index(
                    "sudo dnf config-manager --enable synthetic-qualified-content"
                ),
                b.guidance.value.index("sudo dnf install kernel-uek-modules-extra"),
            )

        def record(key, values):
            b.check.value = key
            b.origin.value = "synthetic"
            for name, value in values.items():
                entry = b.entries[name]
                if entry.field.kind in ("packages", "services", "findings"):
                    for index, row in enumerate(value):
                        if index == len(entry.rows):
                            entry.add_row(row, True)
                        else:
                            for column, cell in row.items():
                                entry.rows[index][column].value = str(cell)
                elif entry.field.kind == "lines":
                    entry.control.value = "\n".join(value)
                else:
                    entry.control.value = (
                        value if entry.field.kind == "bool" else str(value)
                    )
            for name, entry in b.metadata.items():
                if name != "issue_id":
                    entry.control.value = (
                        self.at.isoformat()
                        if name == "observed_at"
                        else "Practice console"
                    )
            b.outcome.value = "PASS"
            b.record.click()
            self.assertTrue(key in b.session.observations, b.message.value)

        if b.session.target == "engine":
            pre = next(k for k in keys if "|P03|" in k)
            final = reference.observations[software]["values"]
            record(
                software,
                dict(
                    final,
                    packages=[],
                    installed_at="",
                    engine_install_state="not started",
                ),
            )
            self.assertNotEqual(b.session.result(software)[0], "PASS")
            self.assertNotIn("sudo dnf install ovirt-engine", b.guidance.value)
            record(pre, reference.observations[pre]["values"])
            self.assertEqual(b.session.result(pre)[0], "PASS")
            b.check.value = software
            self.assertEqual(b.guidance.value.count("sudo dnf install ovirt-engine"), 1)
            self.assertFalse(b.session.summary()["ready"])
            record(software, final)
            self.assertNotIn("sudo dnf install ovirt-engine", b.guidance.value)
            # Finalizing P01 advances the evidence revision. Reinterpret the
            # original P03 run under the current preparation review.
            b.check.value = pre
            b.entries["receipt_id"].control.value = b.session.observations[pre]["id"]
            self.assertEqual(b.metadata["observed_at"].value(), "")
            b.metadata["observed_at"].control.value = self.at.isoformat()
            b.record.click()
            self.assertEqual(b.session.result(pre)[0], "PASS", b.message.value)
            b.check.value = software
            b.record.click()
            self.assertEqual(b.session.result(software)[0], "PASS", b.message.value)
            keys = [k for k in keys if k not in (software, pre)]
        for key in keys:
            values = deepcopy(reference.observations[key]["values"])
            if b.session.stage == "storage-attach":
                if "|P01|" in key:
                    enrolled = b.session.observations[
                        key.replace(
                            "storage-attach",
                            (
                                "she-first-deploy"
                                if b.session.plan["topology"] == "she"
                                and b.session.target == "host01"
                                else "host-enroll"
                            ),
                        )
                    ]["values"]
                    for name in ("installed_at", "boot_at", "boot_id"):
                        values[name] = enrolled[name]
                    if "kernel_prepared_at" in values:
                        values["kernel_prepared_at"] = enrolled["kernel_prepared_at"]
                if "|P04|" in key:
                    values["server_export"] = values["identity"]
                    values["host_identity"] = b.session.target + ".example.test"
                    values.update(nfs_prepare or {})
            record(key, values)
        for key in b.session.required():
            self.assertEqual(
                b.session.result(key)[0], "PASS", (key, b.session.result(key))
            )
        b.render()

    def click(self, widget, label):
        candidates = [widget]
        while candidates:
            current = candidates.pop()
            if getattr(current, "description", "") == label and hasattr(
                current, "click"
            ):
                current.click()
                return
            candidates.extend(getattr(current, "children", ()))
        self.fail(f"Missing notebook control {label}")

    def set_choices(self, d, choices):
        for key, value in choices.items():
            d.choice_entries[key].control.value = value
        self.click(d.forms, "Record intended choices")
        self.assertEqual(d.session.choices, choices, d.message.value)

    def action(self, d, name, role):
        d.action_select.value = name + "|" + role
        self.assertFalse(d.session.gate(name, role))
        self.assertIn("Capture pre-action review", d.card.value)
        if name == "host-enroll":
            self.assertIn("SSH PublicKey", d.card.value)
            self.assertIn("Power Management Configuration", d.card.value)
            self.assertIn("Configure Power Management", d.card.value)
            self.assertIn("details pane", d.card.value)
            self.assertIn("/root/.ssh/authorized_keys", d.card.value)
        start = self.at.isoformat()
        d.reviewer.value, d.rationale.value = "SC", "Practice only"
        self.click(d.forms, "Capture pre-action review")
        self.assertTrue(d.session.receipts, d.message.value)
        receipt = d.session.receipts[-1]["id"]
        self.at += timedelta(seconds=1)
        d.receipt.value = receipt
        d.start_time.value, d.end_time.value = start, self.at.isoformat()
        d.identity.value, d.details.value = "Synthetic " + role, "Simulated completion"
        self.click(d.forms, "Record native outcome")
        self.assertEqual(d.session.actions[-1]["receipt_id"], receipt, d.message.value)
        self.at += timedelta(seconds=1)
        return d.session.actions[-1]["id"]

    def observe(self, d, key, action_id, **changed):
        d.evidence_key.value = key
        values = dict(practice_values(d.session, key), **changed)
        for name, value in values.items():
            entry = d.evidence_entries[name]
            entry.control.value = (
                "\n".join(value) if entry.field.kind == "lines" else value
            )
        d.observed_time.value, d.evidence_action.value = self.at.isoformat(), action_id
        d.evidence_reviewer.value, d.evidence_rationale.value = REVIEW[2:]
        d.evidence_method.value, d.evidence_outcome.value = "Practice console", "PASS"
        self.click(d.forms, "Record independent observation")
        self.assertIn(key, d.session.observations, d.message.value)
        return d.session.result(key)[0]

    def two_hosts_up(self, nfs_identity=None):
        book = self.main_workbook()
        a, b, d = book.a, book.b, book.d
        self.assertEqual(len(book.tabs.children), 7)
        self.apply_plan(a, nfs_identity)
        self.supply_a(a)
        b.create_from_a()
        self.assertTrue(b.session.baseline["accepted_at"])
        b.session.configure(b.session.plan, deepcopy(self.fixture.profiles))
        self.supply_b(b)
        d.start()
        d.origin.value = "synthetic"
        choices = practice_choices()
        choices.update(host01_id="", host02_id="", domain_id="")
        self.set_choices(d, choices)
        engine = self.action(d, "standalone-setup", "engine")
        self.assertEqual(self.observe(d, "E01|engine", engine), "PASS")
        self.assertEqual(self.observe(d, "E02|placement", engine), "PASS")
        postchecks = {"E01|engine": engine, "E02|placement": engine}

        def recheck_if_needed():
            for key, action_id in postchecks.items():
                if d.session.result(key)[0] != "PASS":
                    self.assertEqual(self.observe(d, key, action_id), "PASS")

        for host in ("host01", "host02"):
            self.supply_a(a, host)
            b.transfer_a()
            b.stage.value = ("host-enroll", host, "")
            self.assertEqual((b.session.stage, b.session.target), ("host-enroll", host))
            self.supply_b(b)
            d.reconcile()
            recheck_if_needed()
            enrolled = self.action(d, "host-enroll", host)
            choices[host + "_id"] = "sample-manager-" + host
            self.set_choices(d, choices)
            recheck_if_needed()
            if host == "host02":
                self.assertNotEqual(
                    self.observe(d, "E03|host02", enrolled, fqdn="host01.example.test"),
                    "PASS",
                )
                self.assertNotEqual(
                    self.observe(d, "E03|host02", enrolled, status="Installing"), "PASS"
                )
            self.assertEqual(self.observe(d, "E03|" + host, enrolled), "PASS")
            postchecks["E03|" + host] = enrolled
            if host == "host01":
                self.assertNotEqual(d.session.result("E03|host02")[0], "PASS")
                self.assertFalse(d.session.summary()["verified"])
        self.supply_a(a, "host02")
        b.transfer_a()
        d.reconcile()
        recheck_if_needed()
        result = d.session.summary()
        self.assertTrue(result["verified"], result["blockers"])
        self.assertIn("Practice only", result["state"])
        self.assertEqual(
            [x["action"] for x in d.session.actions],
            ["standalone-setup", "host-enroll", "host-enroll"],
        )
        self.assertFalse(any("|P04|" in k for k in b.session.observations))

        return book, recheck_if_needed

    def test_main_notebook_blank_plan_to_two_independent_up_hosts(self):
        self.two_hosts_up()

    def test_rendered_build_sheet_manual_r01_and_output_mapping(self):
        a = self.main_workbook().a
        a.topology.value = "standalone"
        sheet = next(
            w.value
            for w in a.plan_controls.children
            if "sample build sheet" in getattr(w, "value", "")
        )
        tables = ElementTree.fromstring(sheet).findall(".//table/tbody")

        def rows(body):
            return [tuple(cell.text for cell in row.findall("td")) for row in body]

        self.assertEqual(a.session.observations, {})
        self.assertFalse(a._dirty or a._cycle_dirty)
        for role, inventory, fqdn, ip in rows(tables[0]):
            fields = a.node_fields[role]
            self.assertEqual(fields["fqdn"].value, "")
            self.assertEqual(fields["inventory_id"].value, "")
            self.assertEqual(fields["os_major"].value, "unknown")
            self.assertEqual(
                ip,
                {
                    "engine": "192.0.2.10",
                    "host01": "192.0.2.11",
                    "host02": "192.0.2.12",
                }[role],
            )
            fields["inventory_id"].value = inventory
            fields["fqdn"].value = fqdn
            fields["os_major"].value = "8"
            fields["kernel"].value = "UEK R7"
        profile = dict(rows(tables[1]))
        for field in a.profile_fields.values():
            field.value = profile[field.description]
        storage = a.resource_fields["vm-data"]
        storage["identity"].value = profile["vm-data · Prepared resource identity"]
        storage["protocol"].value = profile["Storage protocol"]
        self.assertEqual(storage["target"].value, "")
        a.apply_plan.click()
        cycle = dict(rows(tables[2]))
        for control in (a.cycle_name, a.cycle_start, a.cycle_expiry):
            control.value = cycle[control.description]
        a.start_cycle.click()
        self.assertLess(datetime.fromisoformat(a.cycle_start.value), self.at)
        self.assertGreater(datetime.fromisoformat(a.cycle_expiry.value), self.at)
        self.assertIn(
            START.date().isoformat(), a.session.plan["profile"]["qualification"]
        )
        self.assertEqual(a.session.observations, {})
        a.group.value = CHECKS["R01"]["group"]
        a.check.value = "R01|plan|"
        supplied = dict(rows(tables[3]))
        a.origin.value = supplied[a.origin.description].split()[0]
        a.fields["inventory_confirmed"].value = "yes"
        a.observed_at.value = self.at.isoformat()
        a.outcome.value = supplied[a.outcome.description]
        a.reviewer.value = supplied[a.reviewer.description]
        a.rationale.value = supplied[a.rationale.description]
        a.submit.click()
        self.assertEqual(a.session.result(a.check.value)[0], "PASS", a.message.value)
        self.assertEqual(
            a.session.summary()["state"], "Practice only — readiness not established"
        )
        self.assertEqual(set(a.session.observations), {"R01|plan|"})
        # Enter literal output next, including a conflict, using the real controls.
        a.group.value = CHECKS["R05"]["group"]
        a.check.value = "R05|host01|"
        for key, value in dict(
            distro="ol", os_version="8.10", architecture="x86_64", kernel="UEK R7"
        ).items():
            a.fields[key].value = value
        a.observed_at.value = self.at.isoformat()
        a.outcome.value, a.reviewer.value, a.rationale.value = REVIEW[1:]
        a.submit.click()
        self.assertEqual(a.session.result(a.check.value)[0], "PASS")
        a.fields["os_version"].value = "9.6"
        a.submit.click()
        self.assertNotEqual(a.session.result(a.check.value)[0], "PASS")

    def test_rendered_field_maps_and_adjacent_timestamp_sources(self):
        book = self.main_workbook()
        a, b, d = book.a, book.b, book.d
        self.apply_plan(a)

        def next_to(container, control, label):
            following = container.children[container.children.index(control) + 1]
            self.assertIn(label, following.value)
            self.assertIn('<code class="language-bash"', following.value)

        next_to(a.tabs.children[0], a.cycle_expiry, "agreed observation window")
        next_to(a.tabs.children[1], a.observed_at, "actual observation time")
        for key in a.session.bindings():
            code = key[:3]
            a.group.value = CHECKS[code]["group"]
            a.check.value = key
            markup = a.evidence_controls.children[0].value
            shown = [
                td.text for td in ElementTree.fromstring(markup).findall(".//tr/td[1]")
            ]
            self.assertEqual(shown, [label for _, label, _ in CHECKS[code]["fields"]])
        b.topology.value = "standalone"
        b.load_sample()
        for check in ("P01", "P03"):
            b.check.value = next(
                key for key in b.session.required() if "|" + check + "|" in key
            )
            for key, entry in b.entries.items():
                if entry.field.kind == "time":
                    next_to(b.fields_box, entry.view, field_help.TIME_GUIDES[key][0])
        for name, note in b.standalone_notes.items():
            self.assertIn(field_help.TIME_GUIDES[name][0], note.value)
        self.assertIn("source", b.profile_box.children[1].value)
        d.load_practice()
        groups = d.forms.children[0].children
        next_to(groups[1], d.end_time, "actual action start and end")
        next_to(groups[3], d.correction_end, "actual correction start and end")
        next_to(groups[4], d.cycle_expiry, "agreed observation window")
        for key in d.evidence_key.options:
            d.evidence_key.value = key
            next_to(d.evidence_box, d.observed_time, "actual observation time")
            self.assertEqual(d.observed_time.value, "")
            labels = [
                td.text
                for td in ElementTree.fromstring(
                    d.evidence_box.children[1].value
                ).findall(".//tr/td[1]")
            ]
            self.assertEqual(
                labels, [e.field.label for e in d.evidence_entries.values()]
            )
        self.assertEqual([d.start_time.value, d.end_time.value], ["", ""])
        a.topology.value = "she"
        self.assertTrue(a.cycle_help.value and a.observation_help.value)
        self.assertFalse(
            any(
                "sample build sheet" in getattr(w, "value", "")
                for w in a.plan_controls.children
            )
        )

    def test_workstation_ssh_and_time_examples_in_local_shells(self):
        a = self.main_workbook().a
        self.apply_plan(a)
        a.group.value = CHECKS["R03"]["group"]
        shells = [shutil.which("bash"), shutil.which("zsh")]
        for role in ("engine", "host01", "host02"):
            a.check.value = "R03|" + role + "|"
            fqdn = role + ".example.test"
            blocks = command_texts(a.guidance.value)
            self.assertEqual(blocks[0], "ssh -l YOUR_LOGIN " + fqdn)
            self.assertEqual(blocks[1].splitlines()[0], "hostname -f")
            # A shell function intercepts ssh. No real client or network is used.
            script = 'ssh() { printf "%s\\n" "$@"; }\n' + blocks[0].replace(
                "YOUR_LOGIN", "practice-admin"
            )
            for shell in filter(None, shells):
                with self.subTest(shell=shell, role=role):
                    args = subprocess.check_output([shell, "-c", script], text=True)
                    self.assertEqual(args.splitlines(), ["-l", "practice-admin", fqdn])
                    utc = subprocess.check_output(
                        [shell, "-c", command_texts(a.observation_help.value)[0]],
                        text=True,
                    ).strip()
                    self.assertEqual(
                        datetime.fromisoformat(utc).utcoffset(), timedelta(0)
                    )

    def test_rendered_targets_and_qualification_stops(self):
        a = self.main_workbook().a
        self.apply_plan(a)
        a.group.value = CHECKS["R09"]["group"]
        a.check.value = "R09|host02|"
        self.assertIn("dig +short host02.example.test A", a.guidance.value)
        a.node_fields["host02"]["fqdn"].value = "new-host.example.test"
        self.assertNotIn("dig +short", a.guidance.value)
        a.apply_plan.click()
        self.assertIn("dig +short new-host.example.test A", a.guidance.value)
        a.node_fields["host02"]["fqdn"].value = "$(id).example.test"
        a.apply_plan.click()
        self.assertTrue(a._dirty)
        self.assertNotIn("dig +short", a.guidance.value)
        self.assertNotIn(
            "dig +short", guide.readiness(empty_plan("she"), "R09|host01|")
        )
        self.assertNotIn(
            "<pre", guide.readiness(empty_plan("standalone"), "R09|host01|")
        )
        s = self.fixture
        manifest_package = s.profiles["engine"]["packages"][0]
        manifest_package["name"] = "x;touch bad"
        rejected = guide.preparation(s, next(iter(s.required())))
        self.assertIn("Correct the RPM name", rejected)
        self.assertNotIn("touch bad", rejected)
        manifest_package["name"] = "ovirt-engine"
        s.plan["targets"][0].update(os_major="9", kernel="UEK R8")
        text = guide.preparation(s, next(iter(s.required())))
        self.assertIn("S04", text)
        self.assertNotIn("sudo dnf install", text)

    def test_receipt_picker_requires_new_review_time_and_preserves_original(self):
        b = self.main_workbook().b
        b.topology.value = "standalone"
        b.load_sample()
        key = next(k for k in b.session.required() if "|P03|" in k)
        b.check.value = key
        original = deepcopy(b.session.observations[key])
        original_time = original["observed_at"]
        self.at += timedelta(minutes=6)
        b.entries["receipt_id"].control.value = original["id"]
        time_field = b.metadata["observed_at"].control
        self.assertEqual(time_field.value, "")
        self.assertEqual(
            b.entries["run_start"].value(), original["values"]["run_start"]
        )
        self.assertEqual(b.entries["run_end"].value(), original["values"]["run_end"])
        count = len(b.session.history)
        b.record.click()
        self.assertEqual(b.session.observations[key], original)
        self.assertEqual(len(b.session.history), count)
        self.assertIn("observation time", b.message.value)
        b.metadata["observed_at"].control.value = self.at.isoformat()
        b.entries["reconciliation"].control.value = (
            "Rechecked package and boot receipts now."
        )
        b.record.click()
        reviewed = b.session.observations[key]
        self.assertEqual(b.session.result(key)[0], "PASS", b.message.value)
        self.assertEqual(reviewed["observed_at"], self.at.isoformat())
        self.assertEqual(reviewed["values"]["receipt_id"], original["id"])
        for name in (
            "run_start",
            "run_end",
            "tool",
            "invocation",
            "findings",
            "exit_status",
        ):
            self.assertEqual(reviewed["values"][name], original["values"][name])
        self.assertIn(original, b.session.history)
        self.assertEqual(b.metadata["observed_at"].value(), "")
        b.record.click()
        self.assertEqual(b.session.observations[key]["id"], reviewed["id"])
        # An original observation from within this window can still be entered late.
        b.entries["receipt_id"].control.value = ""
        b.metadata["observed_at"].control.value = original_time
        b.record.click()
        late = b.session.observations[key]
        self.assertNotEqual(late["id"], reviewed["id"], b.message.value)
        self.assertEqual(late["values"]["receipt_id"], "")
        self.assertEqual(late["observed_at"], original_time)

    def test_dnf_transaction_and_installed_package_field_examples(self):
        self.at = START.replace(hour=14, minute=4)
        b = self.main_workbook().b
        b.topology.value = "standalone"
        b.load_sample()
        b.profile_entries["packages"].rows[0]["architecture"].value = "noarch"
        b.profile_entries["packages"].rows[0]["source"].value = "ol8_ovirt45"
        b.profile_entries["repositories"].control.value = "ol8_ovirt45"
        b.apply_profile.click()
        b.practice_fill.click()
        key = next(k for k in b.session.required() if "|P01|" in k)
        b.check.value = key
        panel = b.fields_box.children[0].value
        self.assertIn("Install ovirt-engine-4.5.5-1.71.noarch @ol8_ovirt45", panel)
        b.entries["repositories"].control.value = "ol8_ovirt45"
        row = b.entries["packages"].rows[0]
        row["source"].value = "@ol8_ovirt45"
        b.record.click()
        self.assertIn("identity/origin", b.session.result(key)[1])
        row = b.entries["packages"].rows[0]
        for k, v in zip(
            ("name", "epoch", "version", "release", "architecture", "source"),
            ("ovirt-engine", "0", "4.5.5", "1.71", "noarch", "ol8_ovirt45"),
        ):
            row[k].value = v
        for key_name, clock in (
            ("installed_at", "14:03:12"),
            ("kernel_prepared_at", "13:42:10"),
        ):
            widgets = b.fields_box.children
            help_html = widgets[widgets.index(b.entries[key_name].view) + 1].value
            self.assertIn("LC_ALL=C TZ=UTC", help_html)
            self.assertRegex(
                help_html,
                r"End time\s+: Wed Nov 25 \d\d:\d\d:\d\d 2026 \(\d+ seconds\)",
            )
            answer = f"2026-11-25T{clock}+00:00"
            self.assertIn(answer, help_html)
            b.entries[key_name].control.value = answer
        b.record.click()
        self.assertEqual(b.session.result(key)[0], "PASS", b.session.result(key))

    def test_intended_keycloak_and_independent_observed_authentication(self):
        d = self.main_workbook().d
        d.load_practice()

        def intended_help():
            return d.forms.children[0].children[0].children[1].value

        self.assertIn("requires Keycloak", intended_help())
        field_label = d.choice_entries["auth_mode"].control.description
        self.assertEqual(field_label, "Authentication mode · Keycloak for new setup")
        self.assertIn(field_label, intended_help())
        choices = dict(d.session.choices, auth_mode="legacy AAA")
        self.set_choices(d, choices)
        self.assertTrue(
            any(
                "Keycloak" in gap
                for gap in d.session.gate("standalone-setup", "engine")
            )
        )
        self.set_choices(d, dict(choices, auth_mode="Keycloak"))
        action_id = self.action(d, "standalone-setup", "engine")
        d.evidence_key.value = "E01|engine"
        self.assertIn("legacy AAA", d.evidence_box.children[1].value)
        self.assertNotEqual(
            self.observe(d, "E01|engine", action_id, auth_mode="legacy AAA"), "PASS"
        )
        self.assertEqual(
            d.session.observations["E01|engine"]["values"]["auth_mode"], "legacy AAA"
        )

    def test_nfs_export_permissions_are_verified_per_selected_host(self):
        a = self.main_workbook().a
        self.apply_plan(a)
        resource = a.resource_fields["vm-data"]
        resource["identity"].value = "nfs01.example.test:/exports/olvm-vm-data"
        a.apply_plan.click()
        a.group.value = CHECKS["R18"]["group"]
        a.check.value = "R18|host01|vm-data"
        card = a.guidance.value
        self.assertIn("getfacl -n", card)
        self.assertIn("uid=36 gid=36 mode=770", card)
        text = "host01 192.0.2.11, /exports/olvm-vm-data rw, root_squash, UID/GID 36:36, mode 770, owner rwx, parent traversal confirmed"
        for k, v in dict(
            access_policy=text, permissions_ok="yes", exclusive="yes"
        ).items():
            a.fields[k].value = v
        a.observed_at.value = self.at.isoformat()
        a.outcome.value, a.reviewer.value, a.rationale.value = REVIEW[1:]
        a.submit.click()
        self.assertEqual(a.session.result(a.check.value)[0], "PASS", a.message.value)
        self.assertNotEqual(a.session.result("R18|host02|vm-data")[0], "PASS")
        a.fields["permissions_ok"].value = "unknown"
        a.submit.click()
        self.assertEqual(a.session.result(a.check.value)[0], "BLOCKED")
        a.fields["permissions_ok"].value = "no"
        a.submit.click()
        self.assertEqual(a.session.result(a.check.value)[0], "FAIL")
        for protocol in ("iSCSI", "FC"):
            plan = deepcopy(a.session.plan)
            plan["resources"][0]["protocol"] = protocol
            plan["resources"][0]["target"] = (
                "iqn.2026-11.test.example:storage" if protocol == "iSCSI" else ""
            )
            self.assertNotIn("getfacl", guide.readiness(plan, "R18|host01|vm-data"))

    def test_network_check_displays_copyable_command_blocks(self):
        a = self.main_workbook().a
        self.apply_plan(a)
        a.group.value = CHECKS["R12"]["group"]
        a.check.value = "R12|host01|"

        blocks = command_texts(a.guidance.value)
        self.assertIn("hostname -f\ndate --iso-8601=seconds", blocks)
        network_commands = next(group for group in blocks if "ip route show" in group)
        self.assertIn(
            "ip route show\nsudo firewall-cmd --get-active-zones\n"
            "sudo firewall-cmd --list-all-zones",
            network_commands,
        )
        probe = next(block for block in blocks if "nc -vz" in block)
        self.assertNotIn("nc -vz", network_commands)
        self.assertIn('nc -vz -w 3 "$addr" "$port"', probe.splitlines())
        self.assertLess(
            a.guidance.value.index("TCP listener only"),
            a.guidance.value.index("nc -vz"),
        )
        for literal in (
            "dev enp1s0 src 192.0.2.11",
            "Connected to 192.0.2.20:2049",
            "R09",
            "R10",
        ):
            self.assertIn(literal, a.guidance.value)
        a.fields["endpoints"].value = (
            "host01 192.0.2.11/enp1s0 → 192.0.2.20 TCP/2049, connected; other required services unresolved"
        )
        a.fields["rules_ok"].value = "yes"
        a.observed_at.value = self.at.isoformat()
        a.outcome.value, a.reviewer.value, a.rationale.value = REVIEW[1:]
        a.submit.click()
        self.assertEqual(a.session.result(a.check.value)[0], "BLOCKED")
        a.fields["endpoints"].value = (
            "host01 192.0.2.11/enp1s0 → 192.0.2.20 TCP/2049, connection refused"
        )
        a.fields["access_ok"].value = "no"
        a.submit.click()
        self.assertEqual(a.session.result(a.check.value)[0], "FAIL")
        example = "printf '%s\\n' '<address> & port'"
        self.assertEqual(command_texts(guide.commands(example)), [example])

    def test_precheck_and_separate_kernel_transaction_boundaries(self):
        s = self.fixture
        p01 = next(k for k in s.required() if "|P01|" in k)
        p03 = next(k for k in s.required() if "|P03|" in k)
        old = deepcopy(s.observations[p01]["values"])
        self.assertTrue(old["kernel_prepared_at"])
        self.assertEqual(old["engine_install_state"], "installed")
        self.assertEqual(s.result(p01)[0], "PASS")

        def time(seconds):
            return (self.at - timedelta(seconds=seconds)).isoformat()

        def submit(key, values):
            s.submit(key, values, self.at.isoformat(), *REVIEW)
            return s.result(key)[0]

        current = dict(
            old, kernel_prepared_at=time(100), boot_at=time(80), installed_at=time(30)
        )
        check = deepcopy(s.observations[p03]["values"])
        self.assertEqual(submit(p01, current), "PASS")
        self.assertEqual(submit(p03, check), "PASS")
        early = dict(check, run_start=time(95), run_end=time(90))
        self.assertEqual(submit(p03, early), "BLOCKED")
        self.assertEqual(
            submit(p01, dict(current, kernel_prepared_at=time(50))), "FAIL"
        )
        self.assertEqual(
            submit(p01, dict(current, kernel_prepared_at=time(10))), "FAIL"
        )
        self.assertEqual(submit(p01, current), "PASS")
        self.assertEqual(submit(p03, dict(check, exit_status=2)), "FAIL")
        self.assertEqual(submit(p01, dict(current, installed_at="")), "BLOCKED")
        self.assertEqual(submit(p03, check), "BLOCKED")

    def test_protocol_and_unknown_targets_select_only_applicable_observations(self):
        plan = deepcopy(self.fixture.plan)
        for protocol, expected in (
            ("NFS", "exportfs"),
            ("iSCSI", "initiatorname"),
            ("FC", "port_name"),
        ):
            plan["resources"][0]["protocol"] = protocol
            for host in ("host01", "host02"):
                with self.subTest(protocol=protocol, host=host):
                    card = guide.readiness(plan, f"R17|{host}|vm-data")
                    self.assertIn(expected, card)
                    self.assertIn(host + ".example.test", card)
                    self.assertNotIn("mkfs", card)
        book = self.main_workbook()
        book.a.topology.value = "standalone"
        book.b.create_from_a()
        self.assertNotIn("sudo dnf install", book.b.guidance.value)

    def test_synthetic_and_historical_preparation_receipts_round_trip(self):
        from deployment_model import DeploymentSession
        from deployment_records import validate_payload
        from preparation_records import validate_payload as validate_b

        b = self.fixture
        legacy = b.to_dict()
        p01 = next(k for k in b.required() if "|P01|" in k)
        for field in ("kernel_prepared_at", "engine_install_state"):
            legacy["observations"][p01]["values"].pop(field)
        old = validate_b(legacy)
        self.assertEqual(old.to_dict(), legacy)
        self.assertFalse(old.summary(self.at)["ready"])
        with self.assertRaises(ValueError):
            old.submit(
                p01, old.observations[p01]["values"], self.at.isoformat(), *REVIEW
            )
        fresh = dict(
            b.observations[p01]["values"],
            kernel_prepared_at=(START - timedelta(minutes=2)).isoformat(),
        )
        b.submit(p01, fresh, self.at.isoformat(), *REVIEW)
        journal = DeploymentSession.from_b(b, self.at).to_dict()
        self.assertEqual(validate_payload(journal, self.at).to_dict(), journal)

    def test_r02_blank_transaction_and_wrong_kernel_do_not_witness_precheck(self):
        s = self.fixture
        p01 = next(k for k in s.required() if "|P01|" in k)
        p03 = next(k for k in s.required() if "|P03|" in k)
        v = deepcopy(s.observations[p01]["values"])
        observed = self.at.isoformat()
        start = self.at - timedelta(seconds=60)

        def submit(key, values):
            s.submit(key, values, observed, *REVIEW)
            return s.result(key)[0]

        pre = deepcopy(s.observations[p03]["values"])
        v.update(
            kernel_prepared_at="",
            installed_at=(start + timedelta(seconds=30)).isoformat(),
            boot_at=(start + timedelta(seconds=50)).isoformat(),
        )
        self.assertNotEqual(submit(p01, v), "PASS")
        self.assertNotEqual(submit(p03, pre), "PASS")
        v.update(
            kernel_prepared_at=(start - timedelta(seconds=110)).isoformat(),
            boot_at=(start - timedelta(minutes=1)).isoformat(),
        )
        self.assertEqual(submit(p01, dict(v, running_kernel="wrong-build")), "FAIL")
        self.assertEqual(
            submit(p01, dict(v, boot_at=(start + timedelta(seconds=1)).isoformat())),
            "PASS",
        )
        self.assertNotEqual(submit(p03, pre), "PASS")

    def test_r02_setup_requires_explicit_decisions_and_clean_portal_values(self):
        from deployment_model import DeploymentSession
        from deployment_practice import practice_values

        s = DeploymentSession.from_b(self.fixture, self.at)

        def review():
            return s.capture_review(
                "standalone-setup", "engine", "SC", "Reviewed", "synthetic", self.at
            )

        with self.assertRaises(ValueError):
            review()
        options = practice_choices()
        s.configure_choices(dict(options, auth_mode="legacy AAA"), "synthetic", self.at)
        with self.assertRaises(ValueError):
            review()
        s.configure_choices(
            dict(
                options,
                ca_identity="",
                dc_id="",
                cluster_id="",
                host01_id="",
                host02_id="",
            ),
            "synthetic",
            self.at,
        )
        receipt = review()
        action = s.record_action(
            "standalone-setup",
            "engine",
            receipt,
            "completed",
            self.at.isoformat(),
            self.at.isoformat(),
            "practice",
            "done",
            "synthetic",
            self.at,
        )
        baseline = s.to_dict()
        for portal in (
            "https://engine.example.test/ovirt-engine/?q=synthetic-marker",
            "https://engine.example.test/ovirt-engine/#synthetic-marker",
            "https://u:synthetic-marker@engine.example.test/ovirt-engine/",
        ):
            with self.subTest(portal=portal):
                with self.assertRaises(ValueError) as caught:
                    s.submit(
                        "E01|engine",
                        dict(practice_values(s, "E01|engine"), portal=portal),
                        self.at.isoformat(),
                        action,
                        "synthetic",
                        "FAIL",
                        "SC",
                        "Practice",
                        "Browser",
                        self.at,
                    )
                self.assertNotIn("synthetic-marker", str(caught.exception))
                self.assertEqual(s.to_dict(), baseline)

    def test_manager_rhck_boot_without_uek_transaction_and_uncertain_install(self):
        from tempfile import TemporaryDirectory
        from preparation_records import load_record, save_record, validate_payload

        b = self.fixture
        p01 = next(k for k in b.required() if "|P01|" in k)
        p03 = next(k for k in b.required() if "|P03|" in k)
        # Start with an unused preparation record on a qualified RHCK profile.
        from preparation_model import PreparationSession, restore_a

        plan = deepcopy(b.plan)
        plan["targets"][0]["kernel"] = "RHCK"
        profiles = deepcopy(b.profiles)
        profiles["engine"]["kernel"] = "4.18.0-synthetic.el8.x86_64"
        original = b
        a = restore_a(original.baseline["record"])
        a.plan["targets"][0]["kernel"] = "RHCK"
        for binding, observation in a.observations.items():
            observation["binding"]["plan"] = deepcopy(a.plan)
            if binding.split("|")[1] == "engine" and "kernel" in observation["values"]:
                observation["values"]["kernel"] = "RHCK"
        b = PreparationSession.from_a(a, now=self.at)
        b.configure(plan, profiles, self.at)
        v = dict(
            original.observations[p01]["values"],
            engine_install_state="not started",
            kernel_prepared_at="",
            packages=[],
            installed_at="",
            running_kernel=profiles["engine"]["kernel"],
            installed_kernel=profiles["engine"]["kernel"],
        )

        def record(key, data):
            b.submit(key, data, self.at.isoformat(), *REVIEW)

        pre = deepcopy(original.observations[p03]["values"])
        record(p01, dict(v, reboot_completed=False))
        record(p03, pre)
        self.assertNotEqual(b.result(p03)[0], "PASS")
        record(p01, v)
        record(p03, pre)
        self.assertEqual(b.result(p03)[0], "PASS")
        self.assertTrue(b.engine_install_ready(self.at))
        raw = b.to_dict()
        self.assertEqual(validate_payload(raw).to_dict(), raw)
        with TemporaryDirectory() as directory:
            saved = save_record(b, Path(directory).resolve())
            reopened = load_record(saved, self.at)
            self.assertEqual(reopened.history, b.history)
            self.assertFalse(reopened.engine_install_ready(self.at))
        record(p01, dict(v, engine_install_state="failed or uncertain"))
        record(p03, pre)
        self.assertFalse(b.engine_install_ready(self.at))
        record(p01, v)
        record(p03, pre)
        self.assertFalse(b.engine_install_ready(self.at))

    def test_p02_output_mapping_and_r12_protocols(self):
        b = self.fixture
        key = next(k for k in b.required() if "|P02|" in k)
        card = guide.preparation(b, key)
        self.assertIn("systemctl is-enabled firewalld", card)
        self.assertIn("systemctl is-active firewalld", card)
        self.assertIn("[:lower:]", card)
        v = deepcopy(b.observations[key]["values"])
        v.update(selinux="Enforcing".lower(), firewall="enabled")

        def state(values):
            b.submit(key, values, self.at.isoformat(), *REVIEW)
            return b.result(key)[0]

        self.assertEqual(state(v), "PASS")
        for bad in (
            dict(v, firewall="active"),
            dict(v, firewall="disabled"),
            dict(v, selinux="Permissive".lower()),
        ):
            self.assertEqual(state(bad), "FAIL")
        plan = deepcopy(b.plan)
        card = guide.readiness(plan, "R12|engine|")
        for phrase in ("R09", "R10", "R15", "listening TCP", "UDP"):
            self.assertIn(phrase, card)

    def test_host_qualifications_are_specific_and_generated_ids_are_deferred(self):
        from deployment_model import DeploymentSession

        s = DeploymentSession.from_b(self.fixture, self.at)
        c = practice_choices()
        c.update(
            host01_id="",
            host02_id="",
            dc_id="",
            cluster_id="",
            ca_identity="",
            host02_agent="",
            host02_address="",
        )
        s.configure_choices(c, "synthetic", self.at)
        self.assertFalse(s.gate("standalone-setup", "engine"))
        self.assertFalse(
            any("reserved IP address" in gap for gap in s.gate("host-enroll", "host01"))
        )
        self.assertTrue(
            any("reserved IP address" in gap for gap in s.gate("host-enroll", "host02"))
        )
        host2 = next(t for t in s.b.plan["targets"] if t["id"] == "host02")
        host2["os_major"] = "9"
        self.assertTrue(
            any(
                "repository definitions" in gap
                for gap in s.gate("host-enroll", "host02")
            )
        )
        self.assertFalse(
            any(
                "repository definitions" in gap
                for gap in s.gate("host-enroll", "host01")
            )
        )
        action = guide.deployment_action(
            s, "host-enroll", "host02", s.gate("host-enroll", "host02")
        )
        self.assertNotIn("→ Hosts → New", action)

    def test_historical_portal_is_replayed_and_withheld_from_rendered_outputs(self):
        from deployment_model import DeploymentSession, display_values
        from deployment_records import validate_payload, report_html, report_json

        s = DeploymentSession.from_b(self.fixture, self.at)
        s.configure_choices(practice_choices(), "synthetic", self.at)
        receipt = s.capture_review(
            "standalone-setup", "engine", "SC", "Review", "synthetic", self.at
        )
        action = s.record_action(
            "standalone-setup",
            "engine",
            receipt,
            "completed",
            self.at.isoformat(),
            self.at.isoformat(),
            "Manager",
            "Complete",
            "synthetic",
            self.at,
        )
        for _ in range(2):
            s.submit(
                "E01|engine",
                practice_values(s, "E01|engine"),
                self.at.isoformat(),
                action,
                *REVIEW,
                "Browser",
                self.at,
            )
        raw = s.to_dict()
        marker = "example-practice-marker"
        for row in raw["preparation"]["observations"].values():
            row["values"].pop("engine_install_state", None)
        for e in raw["deployment"]["events"]:
            e["payload"].pop("standalone_review_version", None)
            if e["kind"] == "observation":
                e["payload"].pop("portal_policy", None)
                e["payload"]["values"]["portal"] += "?test=" + marker
        historic = validate_payload(raw, self.at)
        self.assertEqual(historic.to_dict(), raw)
        self.assertEqual(
            display_values(historic.observations["E01|engine"]["values"])["portal"], ""
        )
        self.assertNotIn(marker, report_html(historic, self.at))
        self.assertNotIn(marker, report_json({"base": raw}))
        self.assertIn("192.0.2.31:3260", report_json({"portal": "192.0.2.31:3260"}))
        self.assertIn(marker, json.dumps(historic.to_dict()))
        historic.submit(
            "E01|engine",
            practice_values(historic, "E01|engine"),
            self.at.isoformat(),
            action,
            *REVIEW,
            "Browser",
            self.at,
        )
        mixed = historic.to_dict()
        self.assertEqual(validate_payload(mixed, self.at).to_dict(), mixed)
        mixed["deployment"]["events"][-1]["payload"]["values"][
            "portal"
        ] += "#synthetic-marker"
        with self.assertRaises(ValueError) as caught:
            validate_payload(mixed, self.at)
        self.assertNotIn("synthetic-marker", str(caught.exception))

    def test_manager_precheck_follows_the_effective_boot_through_installation(self):
        from preparation_model import PreparationSession, restore_a

        original = self.fixture
        b = PreparationSession.from_a(
            restore_a(original.baseline["record"]), now=self.at
        )
        b.configure(original.plan, original.profiles, self.at)
        sw = next(k for k in b.required() if "|P01|" in k)
        pc = next(k for k in b.required() if "|P03|" in k)
        v = original.observations[sw]["values"]
        check = original.observations[pc]["values"]

        def t(seconds):
            return (START + timedelta(seconds=seconds)).isoformat()

        def record(key, values, seconds):
            self.at = START + timedelta(seconds=seconds)
            b.submit(key, values, t(seconds), *REVIEW)
            return b.result(key, self.at)[0]

        def boot(name, seconds, when, **overrides):
            data = dict(
                v,
                kernel_prepared_at=t(20),
                boot_at=t(seconds),
                boot_id=name,
                engine_install_state="not started",
                installed_at="",
                packages=[],
            )
            return record(sw, dict(data, **overrides), when)

        def run(start, end, when):
            return record(
                pc, dict(check, receipt_id="", run_start=t(start), run_end=t(end)), when
            )

        boot("A", 36, 40)
        boot("B", 60, 62, running_kernel="wrong")
        boot("C", 132, 135)
        self.assertNotEqual(run(90, 96, 138), "PASS")
        self.assertFalse(b.engine_install_ready(self.at))
        self.assertNotEqual(run(130, 134, 139), "PASS")
        # A precheck on A must also expire when B/C appear before installation.
        self.assertNotEqual(run(44, 48, 140), "PASS")
        self.assertEqual(run(142, 146, 147), "PASS")
        # The changed P03 facts invalidate old interpretations. Reconfirm C's
        # unchanged observed software and boot before acting.
        boot("C", 132, 148)
        self.assertTrue(b.engine_install_ready(self.at))
        boot(
            "D",
            170,
            176,
            engine_install_state="installed",
            installed_at=t(150),
            packages=v["packages"],
        )
        self.assertEqual(run(142, 146, 177), "PASS")
        self.assertNotEqual(run(90, 96, 178), "PASS")

    def test_prospective_portal_is_validated_on_import_even_for_failed_evidence(self):
        from deployment_records import validate_payload, from_dict
        from deployment_model import DeploymentSession

        s = DeploymentSession.from_b(self.fixture, self.at)
        s.configure_choices(practice_choices(), "synthetic", self.at)
        review = s.capture_review(
            "standalone-setup", "engine", "SC", "Reviewed", "synthetic", self.at
        )
        action = s.record_action(
            "standalone-setup",
            "engine",
            review,
            "completed",
            self.at.isoformat(),
            self.at.isoformat(),
            "Manager",
            "Complete",
            "synthetic",
            self.at,
        )
        values = practice_values(s, "E01|engine")
        s.submit(
            "E01|engine",
            values,
            self.at.isoformat(),
            action,
            "synthetic",
            "FAIL",
            "SC",
            "Observation",
            "Browser",
            self.at,
        )
        raw = s.to_dict()
        for remove_marker in (False, True):
            tampered = deepcopy(raw)
            facts = tampered["deployment"]["events"][-1]["payload"]
            if remove_marker:
                facts.pop("portal_policy", None)
            facts["values"]["portal"] += "?example=synthetic-marker"
            for load in (validate_payload, from_dict):
                with self.assertRaises(ValueError) as caught:
                    load(tampered, self.at)
                self.assertNotIn("synthetic-marker", str(caught.exception))
        self.assertEqual(validate_payload(raw, self.at).to_dict(), raw)
        self.assertEqual(s.to_dict(), raw)
