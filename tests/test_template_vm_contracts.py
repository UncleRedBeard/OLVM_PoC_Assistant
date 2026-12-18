"""Typed contract neighbors retain anomalies but reject ambiguous structure."""

from copy import deepcopy
from datetime import timedelta
import unittest
from test_template_vm import NOW
from template_vm_catalog import text, validate_plan, validate_payload, validate, VALUES


class ContractTests(unittest.TestCase):
    def test_text_rejects_control_characters_except_tab_and_line_breaks(self):
        for code in range(128):
            value = f"α{chr(code)}β"
            with self.subTest(code=code):
                if code in (9, 10, 13) or 32 <= code < 127:
                    self.assertEqual(text(value), value)
                else:
                    with self.assertRaisesRegex(ValueError, "Control characters"):
                        text(value)

    @classmethod
    def setUpClass(cls):
        from template_vm_practice import complete_practice

        cls.fixture, cls.at = complete_practice("standalone", NOW)

    def test_plan_primitive_boundaries_and_unknown_keys(self):
        for field, value in (
            ("vcpu", True),
            ("vcpu", 0),
            ("vcpu", 1025),
            ("memory_bytes", 2**53),
            ("firmware", "unknown"),
        ):
            p = deepcopy(self.fixture.plan)
            p["sizing"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate_plan(p)
        p = deepcopy(self.fixture.plan)
        p["unexpected"] = True
        with self.assertRaises(ValueError):
            validate_plan(p)
        p = deepcopy(self.fixture.plan)
        p["sizing"]["vcpu"] = 1024
        p["sizing"]["memory_bytes"] = 2**53 - 1
        validate_plan(p)

    def test_source_route_and_format_are_explicit(self):
        for field, value in (
            ("format", "qcow2"),
            ("route", "vm-import"),
            ("architecture", "aarch64"),
            ("publisher_url", "http://example.test"),
            ("expected_sha256", "A" * 64),
        ):
            p = deepcopy(self.fixture.plan)
            p["artifact"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_plan(p)

    def test_guest_bounds_endpoint_dns_and_static_dhcp_contracts(self):
        p = deepcopy(self.fixture.plan)
        p["guest"]["probe_bytes"] = 4096
        validate_plan(p)
        p["guest"]["probe_bytes"] = 4097
        with self.assertRaises(ValueError):
            validate_plan(p)
        for mutate in (
            "dnsfamily",
            "serviceport",
            "duplicate",
            "staticconstraints",
            "dhcpempty",
            "requiredagent",
        ):
            p = deepcopy(self.fixture.plan)
            g = p["guest"]
            if mutate == "dnsfamily":
                g["dns_questions"][0]["type"] = "AAAA"
            elif mutate == "serviceport":
                g["endpoints"][0]["method"] = "qualified-service"
            elif mutate == "duplicate":
                g["endpoints"] *= 2
            elif mutate == "staticconstraints":
                g["addressing"]["dhcp_constraints"] = {
                    "allowed_cidrs": ["192.0.2.0/24"],
                    "reserved_ip": None,
                }
            elif mutate == "dhcpempty":
                g["addressing"] = {
                    "mode": "dhcp",
                    "cidrs": [],
                    "dhcp_constraints": None,
                }
            else:
                g["agent_policy"] = "required"
                g["expected_agent_status"] = None
            with self.subTest(mutate=mutate), self.assertRaises(ValueError):
                validate_plan(p)

    def test_observed_extra_duplicate_devices_are_structurally_retained(self):
        value = deepcopy(self.fixture.current("TV04")["values"])
        value["disks"] *= 20
        validate(value, VALUES["TV04"])
        value["disks"].append(deepcopy(value["disks"][0]))
        with self.assertRaises(ValueError):
            validate(value, VALUES["TV04"])

    def test_capacity_wrong_hosts_and_boolean_values_reject(self):
        from template_vm_practice import observe

        for mutation in ("host", "boolean", "negative", "zero_required"):
            s = deepcopy(self.fixture)
            v = deepcopy(s.current("TV02")["values"])
            key = s.plan["context"]["host_ids"][0]
            if mutation == "host":
                v["capacity"]["host_available_memory_bytes"] = {"foreign": 100}
            elif mutation == "boolean":
                v["capacity"]["host_available_memory_bytes"][key] = True
            elif mutation == "negative":
                v["capacity"]["host_available_memory_bytes"][key] = -1
            else:
                v["capacity"]["host_required_memory_bytes"][key] = 0
            before = s.to_dict()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                observe(s, "TV02", self.at, v)
            self.assertEqual(s.to_dict(), before)

    def test_low_capacity_and_wrong_object_ids_are_recorded_failures(self):
        from template_vm_practice import observe

        for check, field, value in (
            ("TV02", "capacity", None),
            ("TV03", "template_id", "wrong-template"),
            ("TV04", "vm_id", "wrong-vm"),
            ("TV08", "profile_id", "wrong-profile"),
            ("TV06", "disk_id", "wrong-disk"),
        ):
            s = deepcopy(self.fixture)
            v = deepcopy(s.current(check)["values"])
            if check == "TV02":
                v["capacity"]["domain_available_bytes"] = 0
            else:
                v[field] = value
            observe(s, check, self.at, v)
            self.assertIn(s.result(check, now=self.at)[0], ("FAIL", "UNQUALIFIED"))
            self.assertEqual(s.current(check)["values"], v)

    def test_unavailable_and_older_late_observation_preserve_history(self):
        from template_vm_practice import observe

        s = deepcopy(self.fixture)
        old = s.current("TV01")
        at = self.at + timedelta(seconds=1)
        s.observe(
            "TV01",
            None,
            at.isoformat(),
            "synthetic",
            at,
            outcome="unavailable",
            rationale="External bounded result unavailable",
        )
        self.assertEqual(s.result("TV01", now=at)[0], "MISSING")
        s.observe(
            "TV01",
            deepcopy(old["values"]),
            old["observed_at"],
            "synthetic",
            at + timedelta(seconds=1),
        )
        self.assertIsNone(s.current("TV01")["values"])
        self.assertEqual(
            len(
                [
                    e
                    for e in s.events.values()
                    if e["kind"] == "observe" and e["check"] == "TV01"
                ]
            ),
            3,
        )

    def test_nested_creation_ref_requires_prior_own_creation_action(self):
        from template_vm_practice import observe

        for reference in (
            {"owner": "foreign", "id": "foreign"},
            {"owner": self.fixture.owner, "id": "future"},
            self.fixture.plan_ref,
            next(
                self.fixture.ref(a["id"])
                for a in self.fixture.actions.values()
                if a["action"] == "start-test-vm"
            ),
        ):
            s = deepcopy(self.fixture)
            values = deepcopy(s.current("TV04")["values"])
            values["creation_action_ref"] = reference
            before = s.to_dict()
            with self.subTest(reference=reference), self.assertRaises(ValueError):
                observe(s, "TV04", self.at, values)
            self.assertEqual(s.to_dict(), before)

    def test_retained_upstream_ref_is_valid_history_after_reconcile(self):
        from storage_network_practice import observe as observe_storage
        from template_vm_records import validate_payload as validate_schema6

        from readiness_model import Session
        from preparation_model import PreparationSession
        from deployment_model import DeploymentSession
        from storage_network_model import StorageNetworkSession
        from template_vm_model import TemplateVMSession
        from template_vm_practice import observe, practice_plan

        # A minimal valid seed leaves room for an entire immutable reconcile copy.
        a = Session()
        a.configure(deepcopy(self.fixture.base.base.b.plan), NOW)
        a.begin_cycle("Reference retention", NOW, NOW + timedelta(hours=1))
        b = PreparationSession.from_a(a, now=NOW)
        d = DeploymentSession.from_b(b, NOW)
        d.configure_choices(deepcopy(self.fixture.base.base.choices), "synthetic", NOW)
        storage = StorageNetworkSession.from_deployment(d, NOW)
        storage.configure(deepcopy(self.fixture.base.plan), "synthetic", NOW)
        observe_storage(storage, "SN01", NOW)
        s = TemplateVMSession.from_storage(storage, NOW)
        s.configure(practice_plan(s), "synthetic", NOW)
        s.begin_cycle(
            "Reference retention", NOW, NOW + timedelta(hours=1), "synthetic", NOW
        )
        observe(s, "TV02", NOW)
        row = deepcopy(s.current("TV02"))
        at = NOW + timedelta(seconds=1)
        observe_storage(storage, "SN01", at)
        s.reconcile(storage, "synthetic", at)
        current_refs = s.upstream_refs()
        self.assertNotEqual(current_refs, row["upstream_refs"])
        self.assertEqual(len(current_refs), len(row["upstream_refs"]))
        fields = (
            "check",
            "subject",
            "plan_ref",
            "cycle_ref",
            "binding_ref",
            "upstream_refs",
            "prerequisite_refs",
            "observed_at",
            "method",
            "reviewer",
            "rationale",
            "outcome",
            "values",
            "evidence_refs",
        )
        ref = s.append("observe", {key: row[key] for key in fields}, "synthetic", at)
        self.assertEqual(s.events[ref["id"]]["upstream_refs"], row["upstream_refs"])
        self.assertIn(s.result("TV02", now=at)[0], ("STALE", "UNQUALIFIED"))
        self.assertEqual(s.upstream_refs(), current_refs)
        self.assertEqual(validate_schema6(s.to_dict(), at).to_dict(), s.to_dict())
