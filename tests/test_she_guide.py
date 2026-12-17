"""Two-node deployment through the administrator's real notebook forms."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

import she_guide
from preparation_model import synthetic_preparation


class SheGuideTests(unittest.TestCase):
    def test_reserved_manager_is_checked_from_the_hosts(self):
        plan = synthetic_preparation("she").plan
        guide = she_guide.readiness(plan, "R21|engine-vm|")
        self.assertIn("dig +short", guide)
        self.assertIn("host01", guide)
        self.assertIn("host02", guide)
        self.assertNotIn("ssh -l YOUR_LOGIN engine-vm", guide)

    def test_blank_plan_to_two_participants(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            self.walkthrough(Path(tmp))

    def walkthrough(self, directory, kernel_book=None):
        from copy import deepcopy
        from datetime import timedelta
        import json
        from pathlib import Path
        from deployment_practice import practice_choices
        import test_standalone_guide as shared

        h = shared.StandaloneGuideTests()
        h.setUp()
        self.addCleanup(h.doCleanups)
        h.fixture = synthetic_preparation("she", h.at)
        book = kernel_book if kernel_book is not None else h.main_workbook(directory)
        a, b, d = book.a, book.b, book.d
        if kernel_book is not None and not hasattr(d, "session_mode"):
            d.directory = directory.resolve()
        self.assertEqual(len(book.tabs.children), 7)
        h.apply_plan(a)
        for resource in a.session.plan["resources"]:
            a.resource_fields[resource["id"]]["identity"].value = (
                "nfs01.example.test:/exports/olvm-"
                + ("engine" if resource["id"] == "engine-storage" else "vm-data")
            )
        a.profile_fields["appliance_build"].value = h.fixture.profiles["host01"][
            "appliance"
        ]
        a.apply_plan.click()
        self.assertFalse(a._dirty, a.message.value)
        h.supply_a(a)
        b.create.click()
        self.assertIsNotNone(b.session, b.message.value)

        def fill(entries, values):
            for name, value in values.items():
                item = entries[name]
                if item.field.kind in (
                    "packages",
                    "services",
                    "findings",
                    "profile_services",
                ):
                    for i, row in enumerate(value):
                        if i == len(item.rows):
                            item.add.click()
                        for column, cell in row.items():
                            item.rows[i][column].value = str(cell)
                elif item.field.kind == "lines":
                    item.control.value = "\n".join(value)
                elif item.field.kind == "bool":
                    item.control.value = value
                else:
                    item.control.value = "" if value is None else str(value)

        for target, profile in h.fixture.profiles.items():
            b.profile_target.value = target
            fill(b.profile_entries, profile)
            h.click(b.view, "Apply qualified manifest")
            self.assertEqual(b.session.profiles[target], profile, b.message.value)

        def prepare(core):
            from preparation_model import fill_synthetic_stage

            ref = deepcopy(b.session)
            fill_synthetic_stage(ref, h.at)
            keys = list(b.session.required())
            if core:
                keys.sort(
                    key=lambda k: {"P03": 0, "P01": 1, "P02": 2, "P04": 3}[
                        k.split("|")[1]
                    ]
                )
            else:
                keys = [k for k in keys if "|P04|" in k and "|engine-storage|" in k]

            def enter(k, vals):
                b.check.value = k
                b.origin.value = "synthetic"
                fill(b.entries, vals)
                for name, item in b.metadata.items():
                    if name != "issue_id":
                        item.control.value = (
                            h.at.isoformat()
                            if name == "observed_at"
                            else "Practice console"
                        )
                b.outcome.value = "PASS"
                b.record.click()

            if b.session.stage == "she-first-deploy":
                sw = next(k for k in keys if "|P01|" in k)
                pre = next(k for k in keys if "|P03|" in k)
                actual = deepcopy(ref.observations[sw]["values"])
                install_command = (
                    "sudo dnf install ovirt-hosted-engine-setup ovirt-engine-appliance"
                )
                partial = dict(
                    actual,
                    engine_install_state="not started",
                    installed_at="",
                    appliance="",
                    tool_version="",
                    content_reference="",
                    guest_cpu=None,
                    guest_ram=None,
                    guest_disk=None,
                    guest_os="",
                    guest_build="",
                )
                # Collect on the verified boot before starting the original precheck.
                b.check.value = sw
                self.assertIn("Review outcome → PASS", b.guidance.value)
                self.assertIn("P01 result stays <b>BLOCKED", b.guidance.value)
                enter(sw, partial)
                self.assertNotEqual(b.session.result(sw)[0], "PASS")
                self.assertNotIn(install_command, b.guidance.value)
                original = dict(
                    ref.observations[pre]["values"], run_start=h.at.isoformat()
                )
                h.at += timedelta(seconds=1)
                original["run_end"] = h.at.isoformat()
                enter(pre, original)
                self.assertEqual(b.session.result(pre)[0], "PASS", b.message.value)
                b.check.value = sw
                self.assertEqual(
                    b.guidance.value.count(install_command), 1, b.guidance.value
                )
                h.at += timedelta(seconds=1)
                actual["installed_at"] = h.at.isoformat()
                enter(sw, actual)
                self.assertEqual(b.session.result(sw)[0], "PASS", b.message.value)
                self.assertNotIn(install_command, b.guidance.value)
                b.check.value = pre
                b.entries["receipt_id"].control.value = b.session.observations[pre][
                    "id"
                ]
                b.metadata["observed_at"].control.value = h.at.isoformat()
                b.metadata["rationale"].control.value = (
                    "Original precheck after qualified bootstrap boot"
                )
                b.record.click()
                self.assertEqual(
                    b.session.result(pre)[0],
                    "PASS",
                    (b.session.result(pre), b.message.value),
                )
                enter(sw, actual)
                keys = [k for k in keys if k not in (sw, pre)]
            for k in keys:
                vals = deepcopy(ref.observations[k]["values"])
                if "|P04|" in k:
                    vals.update(
                        server_export=vals["identity"],
                        host_identity=b.session.target + ".example.test",
                        identity_mapping="site grant and verified 36:36",
                        nfs_version="4.1",
                    )
                enter(k, vals)
                self.assertEqual(
                    b.session.result(k)[0],
                    "PASS",
                    (k, b.session.result(k), b.message.value),
                )

        prepare(True)
        h.click(d.view, "Continue current preparation")
        self.assertIsNotNone(d.session, d.message.value)
        d.origin.value = "synthetic"
        assigned = practice_choices()
        choices = dict(assigned)
        for key in (
            "engine_id",
            "host01_id",
            "host02_id",
            "domain_id",
            "dc_id",
            "cluster_id",
            "ca_identity",
        ):
            choices[key] = ""
        h.set_choices(d, choices)
        first = h.action(d, "first-she", "host01")
        choices.update({k: v for k, v in assigned.items() if k != "host02_id"})
        h.set_choices(d, choices)
        checks = {}

        def observe(key, action, **changes):
            return h.observe(d, key, action, **changes)

        def current():
            for key, action in checks.items():
                if d.session.result(key)[0] != "PASS":
                    self.assertEqual(
                        observe(key, action),
                        "PASS",
                        (key, d.session.result(key), d.message.value),
                    )

        def add(key, action):
            checks[key] = action
            current()

        def stage(name, host):
            b.stage.value = (name, host, "")
            self.assertEqual((b.session.stage, b.session.target), (name, host))
            prepare(name != "host-storage-complete")
            h.click(d.forms, "Reconcile preparation")
            self.assertFalse(d.session.pending, d.message.value)
            current()

        for key in ("E01|engine-vm", "E02|placement", "E03|host01"):
            add(key, first)
        for viewpoint in ("host01", "host02", "engine-vm"):
            h.supply_a(a, viewpoint, through_widgets=True)
        b.transfer.click()
        stage("host-storage-complete", "host01")
        add("E04|host01", first)
        stage("host-enroll", "host02")
        second = h.action(d, "host-enroll", "host02")
        h.set_choices(d, assigned)
        for viewpoint in ("host01", "host02", "engine-vm"):
            h.supply_a(a, viewpoint, through_widgets=True)
        b.transfer.click()
        stage("host-storage-complete", "host01")
        add("E03|host02", second)
        stage("host-storage-complete", "host02")
        self.assertNotEqual(observe("E04|host02", second, p04_access=""), "PASS")
        peer = d.session.observations["E04|host01"]["values"]["p04_access"]
        self.assertNotEqual(observe("E04|host02", second, p04_access=peer), "PASS")
        planned_export = next(
            r["identity"]
            for r in d.session.plan["resources"]
            if r["id"] == "engine-storage"
        )
        server, path = planned_export.split(":", 1)
        self.assertEqual(
            observe("E04|host02", second, identity=server.upper() + ".:" + path), "PASS"
        )
        add("E04|host02", second)
        self.assertNotEqual(observe("E05|host01", first), "PASS")
        self.assertNotEqual(observe("E05|host02", second, role=False), "PASS")
        self.assertNotEqual(observe("E05|host02", second, fresh=False), "PASS")
        self.assertNotEqual(observe("E05|host02", second, owner="host02"), "PASS")
        self.assertFalse(d.session.summary()["verified"])
        self.assertEqual(observe("E05|host02", second), "PASS")
        self.assertTrue(
            d.session.summary()["verified"], d.session.summary()["blockers"]
        )
        self.assertIn("Practice only", d.status.value)
        self.assertEqual(
            [r["action"] for r in d.session.actions], ["first-she", "host-enroll"]
        )
        self.assertFalse(
            any("|P04|" in k and "|vm-data|" in k for k in d.session.b.observations)
        )
        before = d.session.to_dict()
        h.click(d.view, "Save new local record")
        record = Path(d.message.value.removeprefix("Saved "))
        self.assertTrue(record.is_file(), d.message.value)
        h.click(d.view, "Export static report")
        html = Path(d.message.value.removeprefix("Exported "))
        report = html.read_text()
        self.assertIn("Practice only", report)
        self.assertIn("E05|host02", report)
        journal = before["deployment"]["events"]
        stored = [
            r
            for r in journal
            if r["kind"] == "observation" and r["payload"].get("key") == "E05|host02"
        ]
        self.assertEqual(
            [r["payload"]["values"]["role"] for r in stored], [False, True, True, True]
        )
        self.assertEqual(
            [r["payload"]["values"]["owner"] for r in stored],
            ["host01", "host01", "host02", "host01"],
        )
        self.assertEqual(json.loads(record.read_text()), before)
        from deployment_records import validate_payload

        for bad in (
            dict(host02_address=assigned["engine_address"]),
            dict(auth_mode="legacy AAA"),
            dict(engine_address="malformed"),
        ):
            candidate = validate_payload(before, h.at)
            candidate.configure_choices(dict(assigned, **bad), "synthetic", h.at)
            from deployment_practice import observe_practice

            for key in candidate.observations.copy():
                observe_practice(candidate, key, h.at)
            self.assertFalse(candidate.summary(h.at)["verified"])

        d.path.value = str(record)
        h.click(d.view, "Open record / preview")
        self.assertTrue(d.session.needs_new_cycle, d.message.value)
        self.assertEqual(
            d.session.to_dict()["deployment"]["events"][:-1],
            before["deployment"]["events"],
        )
        return record, html

    def test_bootstrap_review_requires_site_decisions_before_assigned_ids(self):
        from copy import deepcopy
        from datetime import timedelta
        from deployment_model import DeploymentSession
        from deployment_practice import practice_choices
        from deployment_records import from_dict
        from test_standalone_guide import START

        session = DeploymentSession.from_b(synthetic_preparation("she", START), START)
        choices = practice_choices()
        for key in (
            "engine_id",
            "domain_id",
            "host01_id",
            "host02_id",
            "cluster_id",
            "dc_id",
            "ca_identity",
        ):
            choices[key] = ""

        def review(s):
            return s.capture_review(
                "first-she", "host01", "SC", "Practice", "synthetic", START
            )

        with self.assertRaisesRegex(ValueError, "management IP"):
            review(session)
        for changes in (
            {"engine_address": "invalid"},
            {"engine_address": choices["host01_address"]},
            {"host02_address": choices["host01_address"]},
            {
                "engine_address": "ff02::1",
                "host01_address": "2001:db8::11",
                "host02_address": "2001:db8::12",
            },
            {"host02_address": "::1"},
            {"network": ""},
            {"auth_mode": "legacy AAA"},
            {"compatibility": "unknown"},
        ):
            with self.subTest(changes=changes):
                s = deepcopy(session)
                s.configure_choices(dict(choices, **changes), "synthetic", START)
                with self.assertRaises(ValueError):
                    review(s)
        for family in (4, 6):
            s = deepcopy(session)
            values = dict(choices)
            if family == 6:
                for n, ip in zip(("engine", "host01", "host02"), ("10", "11", "12")):
                    values[n + "_address"] = "2001:db8::" + ip
            s.configure_choices(values, "synthetic", START)
            receipt = review(s)
            card = she_guide.first_host_action(s)
            self.assertEqual("--deploy --4" in card, family == 4)
            self.assertEqual(card.count("sudo hosted-engine --deploy"), 1)
            later = START + timedelta(seconds=1)
            s.configure_choices(
                dict(values, engine_address=values["host01_address"]),
                "synthetic",
                later,
            )
            s.record_action(
                "first-she",
                "host01",
                receipt,
                "failed",
                later.isoformat(),
                later.isoformat(),
                "host01",
                "Observed failure",
                "synthetic",
                later,
            )
            self.assertFalse(s.actions[-1]["qualified"])
            self.assertEqual(s.actions[-1]["outcome"], "failed")
            raw = s.to_dict()
            raw["deployment"]["events"][-1]["payload"].pop("she_review_version")
            with self.assertRaises(ValueError):
                from_dict(raw, later)

    def test_storage_commands_return_to_each_reporting_host(self):
        from test_standalone_guide import START

        s = synthetic_preparation("she", START)
        storage = next(r for r in s.plan["resources"] if r["id"] == "engine-storage")
        storage["identity"] = "nfs01.example.test:/exports/olvm-engine"
        for host in ("host01", "host02"):
            html = she_guide.preparation(
                s, f"host-storage-complete|P04|{host}|engine-storage|access"
            )
            self.assertIn(storage["identity"], html)
            self.assertNotIn("/exports/olvm-vm-data", html)
            switch = html.index("Return to the selected physical host")
            self.assertLess(html.index("getfacl"), switch)
            self.assertLess(
                html.index(host + ".example.test", switch),
                html.index("findmnt", switch),
            )
            self.assertLess(
                html.index("hostname -f", switch), html.index("findmnt", switch)
            )

    def test_bootstrap_kernel_precheck_then_appliance_and_wrong_storage_client(self):
        from copy import deepcopy
        from datetime import timedelta
        from test_standalone_guide import START

        s = synthetic_preparation("she", START)
        sw = "she-first-deploy|P01|host01||software"
        pre = "she-first-deploy|P03|host01||precheck"
        row = s.observations[sw]
        kernel_at = row["values"]["kernel_prepared_at"]
        self.assertLess(kernel_at, row["values"]["boot_at"])
        self.assertLess(
            row["values"]["boot_at"], s.observations[pre]["values"]["run_start"]
        )
        self.assertLess(
            s.observations[pre]["values"]["run_end"], row["values"]["installed_at"]
        )
        self.assertEqual(s.result(pre, START)[0], "PASS")

        def submit(session, key, values):
            session.submit(
                key,
                values,
                START.isoformat(),
                "synthetic",
                "PASS",
                "SC",
                "Practice",
                now=START,
            )

        for bad in (
            {"kernel_prepared_at": ""},
            {"boot_at": (START - timedelta(minutes=4)).isoformat()},
        ):
            case = deepcopy(s)
            submit(case, sw, dict(row["values"], **bad))
            self.assertNotEqual(case.result(sw, START)[0], "PASS")
            self.assertFalse(case.engine_install_ready(START))
        case = deepcopy(s)
        submit(
            case, sw, dict(row["values"], engine_install_state="failed or uncertain")
        )
        self.assertFalse(case.engine_install_ready(START))
        # A later unstarted claim cannot clear an attempted installation.
        submit(
            case,
            sw,
            dict(
                row["values"],
                engine_install_state="not started",
                installed_at="",
                tool_version="",
                appliance="",
            ),
        )
        self.assertFalse(case.engine_install_outstanding(START))
        k = "she-first-deploy|P04|host01|engine-storage|prepare"
        submit(
            s, k, dict(s.observations[k]["values"], host_identity="host02.example.test")
        )
        self.assertNotEqual(s.result(k, START)[0], "PASS")

    def test_storage_spelling_and_firewalld_unit(self):
        from copy import deepcopy
        from deployment_model import DeploymentSession
        from deployment_practice import practice_choices
        from test_standalone_guide import START

        s = synthetic_preparation("she", START)
        session = DeploymentSession.from_b(s, START)
        session.configure_choices(practice_choices(), "synthetic", START)
        engine = next(
            r for r in session.plan["resources"] if r["id"] == "engine-storage"
        )
        data = next(r for r in session.plan["resources"] if r["id"] == "vm-data")
        engine["identity"], data["identity"] = (
            "NFS.EXAMPLE.TEST.:/Engine",
            "nfs.example.test:/Engine",
        )
        self.assertTrue(session.she_choice_gaps("first-she", "host01"))
        data["identity"] = "nfs.example.test:/engine"
        self.assertFalse(session.she_choice_gaps("first-she", "host01"))
        for unit in ("firewalld", "firewalld.service"):
            for running, enabled, expected in (
                ("active", "enabled", "PASS"),
                ("inactive", "enabled", "FAIL"),
                ("active", "disabled", "FAIL"),
            ):
                case = deepcopy(s)
                key = "she-first-deploy|P02|host01||dependencies"
                case.profiles["host01"]["services"] = [
                    dict(name=unit, expected="active")
                ]
                value = dict(
                    case.observations[key]["values"],
                    firewall=enabled,
                    services=[dict(name=unit, expected="active", observed=running)],
                )
                case.submit(
                    key,
                    value,
                    START.isoformat(),
                    "synthetic",
                    "PASS",
                    "SC",
                    "Practice",
                    now=START,
                )
                self.assertEqual(case.result(key, START)[0], expected)
