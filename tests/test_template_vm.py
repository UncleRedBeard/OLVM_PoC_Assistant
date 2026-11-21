"""Typed current observations and immutable required native ancestry."""

from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
NOW = datetime(2026, 11, 20, 12, tzinfo=timezone.utc)


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from template_vm_practice import complete_practice

        cls.fixtures = {t: complete_practice(t, NOW) for t in ("standalone", "she")}

    def sample(self, topology="standalone"):
        return deepcopy(self.fixtures[topology])

    def test_both_routes_are_satisfied_practice_only(self):
        for topology in self.fixtures:
            s, at = self.sample(topology)
            self.assertTrue(s.summary(at)["satisfied"], s.summary(at)["blockers"])
            self.assertFalse(s.summary(at)["complete"])
            self.assertIn("Practice only", s.summary(at)["provenance"])
            self.assertEqual(len(s.actions), 5)

    def test_failed_actual_digest_is_retained(self):
        from template_vm_practice import observe

        s, at = self.sample()
        values = deepcopy(s.current("TV01")["values"])
        values["observed_digest"] = "f" * 64
        observe(s, "TV01", at, values)
        self.assertEqual(s.result("TV01", now=at)[0], "FAIL")
        self.assertFalse(s.summary(at)["satisfied"])
        self.assertEqual(s.current("TV01")["values"]["observed_digest"], "f" * 64)

    def test_extra_and_duplicate_objects_are_failed_facts(self):
        from template_vm_practice import observe

        for check, field in (("TV03", "disks"), ("TV04", "disks"), ("TV04", "nics")):
            s, at = self.sample()
            v = deepcopy(s.current(check)["values"])
            v[field] *= 2
            observe(s, check, at, v)
            self.assertEqual(s.result(check, now=at)[0], "FAIL")

    def test_reopen_requires_new_cycle_and_observations(self):
        s, at = self.sample()
        old = s.to_dict()
        s.reopen("synthetic", at)
        self.assertFalse(s.summary(at)["satisfied"])
        self.assertEqual(
            s.to_dict()["template_vm"]["events"][:-1], old["template_vm"]["events"]
        )
        s.begin_cycle("new", at, at + timedelta(minutes=5), "synthetic", at)
        self.assertEqual(s.result("TV05", now=at)[0], "STALE")

    def test_dns_plan_change_preserves_creation_operation(self):
        s, at = self.sample()
        creation = next(
            a for a in s.actions.values() if a["action"] == "create-test-vm"
        )
        plan = deepcopy(s.plan)
        plan["guest"]["dns_servers"] = ["192.0.2.54"]
        s.configure(plan, "synthetic", at, at.isoformat())
        self.assertTrue(s.eligible(s.ref(creation["id"])))
        self.assertEqual(s.result("TV04", now=at)[0], "PASS")
        self.assertEqual(s.result("TV08", now=at)[0], "STALE")

    def test_static_dhcp_dns_and_self_endpoint_boundaries(self):
        from template_vm_practice import observe

        for check, key, value in (
            ("TV08", "addresses", ["169.254.2.3/16"]),
            ("TV09", "configured_path_used", False),
            ("TV10", "destination", "192.0.2.101"),
        ):
            s, at = self.sample()
            v = deepcopy(s.current(check)["values"])
            v[key] = value
            observe(s, check, at, v)
            self.assertEqual(s.result(check, now=at)[0], "FAIL")

    def test_binding_host_move_stales_guest_but_preserves_creation(self):
        s, at = self.sample()
        b = deepcopy(s.binding)
        b["host_id"] = s.plan["context"]["host_ids"][1]
        s.bind(b, "synthetic", at, at.isoformat())
        self.assertEqual(s.result("TV04", now=at)[0], "PASS")
        self.assertEqual(s.result("TV05", now=at)[0], "STALE")


if __name__ == "__main__":
    unittest.main()


class BindingRegressionTests(unittest.TestCase):
    setUpClass = classmethod(ModelTests.setUpClass.__func__)
    sample = ModelTests.sample

    def test_guest_observation_cannot_use_template_only_binding(self):
        s, at = self.sample()
        row = deepcopy(s.current("TV05"))
        payload = {
            k: row[k]
            for k in (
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
        }
        first = next(e for e in s.events.values() if e["kind"] == "bind")
        payload["binding_ref"] = s.ref(first["id"])
        payload["subject"] = s.plan_ref
        s.append("observe", payload, "synthetic", at)
        self.assertEqual(s.result("TV05", now=at)[0], "UNQUALIFIED")

    def test_new_boot_cannot_reuse_original_start(self):
        from template_vm_practice import observe

        s, at = self.sample()
        b = deepcopy(s.binding)
        b["boot_id"] = "unstarted-boot-2"
        s.bind(b, "synthetic", at, at.isoformat())
        observe(s, "TV05", at)
        self.assertEqual(s.result("TV05", now=at)[0], "UNQUALIFIED")

    def test_changed_endpoint_criterion_needs_new_probe(self):
        from template_vm_practice import observe

        s, at = self.sample()
        at += timedelta(seconds=1)
        plan = deepcopy(s.plan)
        plan["guest"]["endpoints"][0]["expected"] = "Unprobed criterion"
        s.configure(plan, "synthetic", at)
        for check in ("TV08", "TV09", "TV10"):
            observe(s, check, at)
        self.assertEqual(s.result("TV10", now=at)[0], "UNQUALIFIED")

    def test_conflicting_creation_effect_ids_are_unqualified(self):
        from template_vm_records import validate_payload

        for action in ("import-template", "create-test-vm"):
            s, at = self.sample()
            data = s.to_dict()
            original = next(
                e
                for e in data["template_vm"]["events"]
                if e["kind"] == "action" and e["payload"]["action"] == action
            )
            original["payload"]["effects"][0]["object_ids"] = ["wrong-actual-object"]
            # Stop before the next review, preserving all immediate matching postchecks.
            later = next(
                e["sequence"]
                for e in data["template_vm"]["events"]
                if e["kind"] == "review" and e["sequence"] > original["sequence"]
            )
            data["template_vm"]["events"] = data["template_vm"]["events"][: later - 1]
            candidate = validate_payload(data, at)
            self.assertFalse(candidate.eligible(candidate.ref(original["id"])))

    def test_template_disk_must_match_returned_import_disk(self):
        from template_vm_practice import observe

        s, at = self.sample()
        v = deepcopy(s.current("TV03")["values"])
        v["disks"][0]["disk_id"] = "unreturned-disk"
        observe(s, "TV03", at, v)
        self.assertEqual(s.result("TV03", now=at)[0], "UNQUALIFIED")

    def test_endpoint_family_must_match_actual_network_path(self):
        s, at = self.sample()
        s.plan["guest"]["endpoints"][0]["family"] = "ipv6"
        passed, _ = s.compare(s.current("TV10"))
        self.assertFalse(passed)
