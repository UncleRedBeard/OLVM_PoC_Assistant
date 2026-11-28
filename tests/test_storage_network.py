"""Independent access, truthful actions and scoped network gates."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from storage_network_practice import (
    start_practice,
    complete_storage_practice,
    observe,
    values,
    effects,
)
from storage_network_catalog import P04_KEYS, HOSTS, validate_plan, typed

NOW = datetime(2026, 11, 19, 13, tzinfo=timezone.utc)


class StorageNetworkTests(unittest.TestCase):
    def test_attach_and_activate_reject_wrong_identity_without_requiring_future_state(
        self,
    ):
        s, at = complete_storage_practice("standalone", NOW)
        v = values(s, "SN01", at)
        v.update(domain_id="another-domain", active=False)
        s.submit(
            "SN01",
            v,
            at.isoformat(),
            "synthetic",
            "Reviewer",
            "Actual state",
            "Native",
            at,
        )
        for action in ("domain-attach", "domain-activate"):
            self.assertTrue(s.gate(action, "host01", at))
        v["domain_id"] = s.plan["storage"]["domain_id"]
        s.submit(
            "SN01",
            v,
            at.isoformat(),
            "synthetic",
            "Reviewer",
            "Inactive domain",
            "Native",
            at,
        )
        self.assertEqual(s.gate("domain-activate", "host01", at), [])

    def test_unrelated_mapping_change_does_not_rewrite_domain_action(self):
        s, at = start_practice("standalone", NOW)
        r = s.capture_review(
            "domain-create", "host01", "Reviewer", "Reviewed", "synthetic", at
        )
        aid = s.record_action(
            "domain-create",
            "host01",
            r,
            at.isoformat(),
            at.isoformat(),
            "completed",
            effects(at, attached=True),
            "Operator",
            "Created and attached",
            "synthetic",
            at,
        )
        s.invalidate(
            ["SN08"], at.isoformat(), "host02 mapping changed", "synthetic", at
        )
        self.assertTrue(s.qualified(s.actions[aid]))
        self.assertTrue(s.has_attachment())

    def test_resolved_generic_issue_cannot_clear_unqualified_native_action(self):
        s, at = complete_storage_practice("standalone", NOW)
        aid = s.record_action(
            "network-define",
            "host01",
            "",
            at.isoformat(),
            at.isoformat(),
            "failed",
            effects(at),
            "Operator",
            "Failed",
            "synthetic",
            at,
        )
        iid = s.record_issue(
            ["SN05"], "Network present", "Missing", "Blocked", "SC", "synthetic", at
        )
        s.correct(
            iid,
            at.isoformat(),
            at.isoformat(),
            "completed",
            "Comment only",
            "synthetic",
            at,
        )
        for k in ("SN05", "SN06", "SN07", "SN08", "SN09", "SN10"):
            observe(s, k, at)
        s.resolve(
            iid, [s.observations["SN05"]["id"]], "Fresh observation", "synthetic", at
        )
        self.assertFalse(s.summary(at)["satisfied"])
        self.assertTrue(any(aid in x for x in s.summary(at)["blockers"]))

    def test_host_plan_edit_keeps_peer_evidence_and_storage_attachment(self):
        s, at = complete_storage_practice("standalone", NOW)
        old = deepcopy(s.observations["SN07"])
        plan = deepcopy(s.plan)
        plan["mappings"]["host02"]["nic"] = "eth2"
        s.configure(plan, "synthetic", at)
        self.assertEqual(s.observations["SN07"], old)
        self.assertEqual(s.result("SN07", at)[0], "PASS")
        self.assertEqual(s.result("SN08", at)[0], "STALE")
        self.assertTrue(s.has_attachment())

    def test_existing_state_atomically_qualifies_both_hosts(self):
        for topology in ("standalone", "she"):
            s, at = complete_storage_practice(topology, NOW)
            self.assertTrue(s.has_attachment(), s.summary(at))
            self.assertTrue(s.summary(at)["satisfied"], s.summary(at)["blockers"])
            self.assertFalse(s.summary(at)["complete"])
            self.assertEqual(len(s.actions), 0)
            self.assertIn(
                "Guest connectivity before/after migration", s.summary(at)["pending"]
            )

    def test_failed_existing_state_keeps_raw_evidence_without_attachment(self):
        s, at = start_practice("standalone", NOW)
        for k in ("SN01", *P04_KEYS):
            observe(s, k, at)
        v = values(s, "P04|host02|access", at)
        v["authorized"] = False
        s.submit(
            "P04|host02|access",
            v,
            at.isoformat(),
            "synthetic",
            "Reviewer",
            "Denied",
            "Native observation",
            at,
        )
        s.existing_state("Qualified inspection", "Atomic candidate", "synthetic", at)
        self.assertFalse(s.has_attachment())
        self.assertFalse(s.existing_attempts[-1]["qualified"])
        self.assertEqual(s.result("P04|host02|access", at)[0], "FAIL")
        self.assertEqual(len(s.observations), 5)

    def test_peer_recheck_does_not_refresh_other_host(self):
        s, at = complete_storage_practice("standalone", NOW)
        old = deepcopy(s.observations["SN02"])
        s.invalidate(["SN02"], at.isoformat(), "host01 changed", "synthetic", at)
        observe(s, "SN03", at + timedelta(seconds=1))
        self.assertEqual(s.observations["SN02"], old)
        self.assertEqual(s.result("SN02", at + timedelta(seconds=1))[0], "STALE")
        self.assertEqual(s.result("SN03", at + timedelta(seconds=1))[0], "PASS")

    def test_wrong_backing_cannot_pass_p04(self):
        s, at = complete_storage_practice("standalone", NOW)
        v = values(s, "P04|host01|access", at)
        v["server_export"] = "wrong.example.test:/wrong"
        s.submit(
            "P04|host01|access",
            v,
            at.isoformat(),
            "synthetic",
            "Reviewer",
            "Actual mismatch",
            "Native observation",
            at,
        )
        self.assertEqual(s.result("P04|host01|access", at)[0], "FAIL")

    def test_new_domain_one_action_requires_actual_attachment(self):
        s, at = start_practice("standalone", NOW)
        self.assertEqual(s.gate("domain-create", "host01", at), [])
        r = s.capture_review(
            "domain-create", "host01", "Reviewer", "Reviewed", "synthetic", at
        )
        s.record_action(
            "domain-create",
            "host01",
            r,
            at.isoformat(),
            at.isoformat(),
            "completed",
            effects(at),
            "Operator",
            "Only created",
            "synthetic",
            at,
        )
        self.assertFalse(s.has_attachment())
        self.assertTrue(s.qualified(next(iter(s.actions.values()))))
        self.assertFalse(s.summary(at)["satisfied"])

    def test_expired_at_start_action_is_retained_unqualified(self):
        s, at = start_practice("standalone", NOW)
        s.begin_cycle("short", at, at + timedelta(seconds=2), "synthetic", at)
        r = s.capture_review(
            "domain-create", "host01", "Reviewer", "Reviewed", "synthetic", at
        )
        late = at + timedelta(seconds=3)
        s.record_action(
            "domain-create",
            "host01",
            r,
            late.isoformat(),
            late.isoformat(),
            "completed",
            effects(late, attached=True),
            "Operator",
            "Late start",
            "synthetic",
            late,
        )
        self.assertFalse(s.qualified(next(iter(s.actions.values()))))
        self.assertFalse(s.has_attachment())

    def test_scoped_maintenance_gate_and_host02_sequence(self):
        s, at = complete_storage_practice("standalone", NOW)
        v = values(s, "SN04", at)
        v.update(
            host01_state="Maintenance",
            cause="maintenance",
            affected_hosts=["host01"],
            sequence_ref="Qualified sequence",
            exit_condition="Host Up after mapping",
            maintenance_ref=s.plan["mappings"]["host01"]["maintenance_ref"],
            maintenance_observed_at=at.isoformat(),
        )
        s.submit(
            "SN04",
            v,
            at.isoformat(),
            "synthetic",
            "Reviewer",
            "Qualified maintenance",
            "Native observation",
            at,
        )
        self.assertEqual(s.result("SN04", at)[0], "FAIL")
        self.assertEqual(s.gate("host-network-apply", "host01", at), [])
        self.assertTrue(s.gate("host-network-apply", "host02", at))
        self.assertFalse(s.summary(at)["satisfied"])

    def test_false_maintenance_toggle_cannot_bypass_native_requirement(self):
        s, at = complete_storage_practice("standalone", NOW)
        s.plan["mappings"]["host01"]["maintenance_required"] = False
        self.assertTrue(s.gate("host-network-apply", "host01", at))

    def test_malformed_lists_raise_value_error(self):
        for value in ([{}], [[]], [True], ["x", "x"]):
            with self.assertRaises(ValueError):
                typed({"items": value}, {"items": list}, "sample")

    def test_plan_allows_unbound_new_objects(self):
        s, at = start_practice("standalone", NOW)
        p = deepcopy(s.plan)
        p["storage"].update(mode="new", domain_id="")
        p["network"].update(mode="new", network_id="")
        p["profile"].update(mode="new", profile_id="", network_id="")
        for h in HOSTS:
            p["mappings"][h]["network_id"] = ""
        validate_plan(p, s.base)


if __name__ == "__main__":
    unittest.main()


class StorageNetworkContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = {}

    def sample(self, topology="standalone", protocol="NFS"):
        key = topology, protocol
        if key not in self.cache:
            self.cache[key] = complete_storage_practice(topology, NOW, protocol)
        return deepcopy(self.cache[key])

    def supply(self, s, key, v, at, observed=None):
        return s.submit(
            key,
            v,
            (observed or at).isoformat(),
            "synthetic",
            "Synthetic reviewer",
            "Simulated native fact",
            "Synthetic observation",
            at,
        )

    def maintenance(self, s, host, at, cause="maintenance"):
        v = values(s, "SN04", at)
        v.update(
            cause=cause,
            affected_hosts=[host],
            sequence_ref="Synthetic qualified sequence",
            exit_condition="Return host Up",
            maintenance_ref=s.plan["mappings"][host]["maintenance_ref"],
            maintenance_observed_at=at.isoformat(),
        )
        v[host + "_state"] = (
            "Maintenance" if cause == "maintenance" else "NonOperational"
        )
        if cause == "new-required-network":
            v["network_id"] = s.plan["network"]["network_id"]
        if s.she_host_walkthrough():
            at += timedelta(seconds=2)
            peer = "host02" if host == "host01" else "host01"
            v.update(
                host01_owner=peer,
                host02_owner=peer,
                host01_ha_time=at.isoformat(),
                host02_ha_time=at.isoformat(),
                maintenance_observed_at=(at - timedelta(seconds=1)).isoformat(),
            )
            v[host + "_local_maintenance"] = True
        self.supply(s, "SN04", v, at)
        return v

    def test_all_protocols_and_topologies_have_independent_passing_paths(self):
        for top in ("standalone", "she"):
            for protocol in ("NFS", "iSCSI", "FC"):
                with self.subTest(top=top, protocol=protocol):
                    s, at = self.sample(top, protocol)
                    self.assertTrue(
                        s.summary(at)["satisfied"], s.summary(at)["blockers"]
                    )
                    self.assertFalse(s.summary(at)["complete"])
                    self.assertNotEqual(
                        s.observations["SN02"]["id"], s.observations["SN03"]["id"]
                    )

    def test_protocol_mismatch_and_overlap_block(self):
        for proto, field, value in (
            ("NFS", "server_export", "wrong:/export"),
            ("iSCSI", "target_iqn", "wrong-iqn"),
            ("iSCSI", "lun_wwid", "wrong-lun"),
            ("FC", "hba_wwpn", "peer-hba"),
            ("FC", "lun_wwid", "wrong-lun"),
        ):
            with self.subTest(proto=proto, field=field):
                s, at = self.sample("she", proto)
                v = values(s, "P04|host02|access", at)
                v[field] = value
                self.supply(s, "P04|host02|access", v, at)
                self.assertNotEqual(s.result("P04|host02|access", at)[0], "PASS")
                self.assertFalse(s.summary(at)["satisfied"])
        for proto in ("NFS", "iSCSI", "FC"):
            s, at = self.sample("she", proto)
            plan = deepcopy(s.plan)
            if proto == "NFS":
                plan["storage"]["export"] = "/engine"
            else:
                plan["storage"]["luns"] = ["synthetic-engine-lun"]
            s.configure(plan, "synthetic", at)
            self.assertTrue(s.backing_gaps(at))
            self.assertTrue(s.gate("domain-create", "host01", at))

    def test_iscsi_decoy_and_duplicate_allocation_are_rejected(self):
        s, at = self.sample("she", "iSCSI")
        for key, value in (
            ("engine_iqn", "decoy"),
            ("iqn", "wrong-target"),
            ("luns", ["duplicate", "duplicate"]),
        ):
            p = deepcopy(s.plan)
            p["storage"][key] = value
            with self.assertRaises(ValueError):
                s.configure(p, "synthetic", at)

    def test_management_and_mapping_mismatches_block_completion(self):
        cases = [
            ("SN01", "overlap", True),
            ("SN05", "cluster_id", "wrong"),
            ("SN05", "attached", False),
            ("SN06", "network_id", "wrong"),
            ("SN07", "mtu", 9000),
            ("SN08", "vlan", 200),
            ("SN08", "synchronized", False),
            ("SN08", "persistent", False),
            ("SN09", "management", False),
            ("SN10", "console", False),
        ]
        for key, field, wrong in cases:
            with self.subTest(key=key, field=field):
                s, at = self.sample()
                v = values(s, key, at)
                v[field] = wrong
                self.supply(s, key, v, at)
                self.assertNotEqual(s.result(key, at)[0], "PASS")
                self.assertFalse(s.summary(at)["satisfied"])

    def test_transient_allows_only_the_named_state_and_preserves_host_identity(self):
        for top in ("standalone", "she"):
            s, at = self.sample(top)
            v = self.maintenance(s, "host01", at)
            if s.she_host_walkthrough():
                at += timedelta(seconds=2)
            self.assertEqual(s.gate("host-network-apply", "host01", at), [])
            for field, wrong in (
                ("dc_state", "Down"),
                ("host01_state", "NonOperational"),
                ("maintenance_ref", "unqualified"),
                ("maintenance_observed_at", ""),
            ):
                bad = deepcopy(s)
                changed = {**v, field: wrong}
                self.supply(bad, "SN04", changed, at)
                self.assertTrue(bad.gate("host-network-apply", "host01", at))
            s.base.observations["E03|host01"]["values"][
                "manager_host_id"
            ] = "wrong-host"
            self.assertTrue(s.gate("host-network-apply", "host01", at))
        s, at = self.sample("she")
        self.maintenance(s, "host01", at)
        at += timedelta(seconds=2)
        s.base.observations["E05|host01"]["values"]["health"] = "unhealthy"
        self.assertTrue(s.gate("host-network-apply", "host01", at))

    def test_required_network_exception_needs_exact_network_and_maintenance_evidence(
        self,
    ):
        s, at = self.sample()
        plan = deepcopy(s.plan)
        plan["network"].update(mode="new", required=True)
        s.configure(plan, "synthetic", at)
        for k in ("SN05", "SN06", "SN07", "SN08", "SN09", "SN10"):
            observe(s, k, at)
        v = self.maintenance(s, "host01", at, "new-required-network")
        self.assertEqual(s.gate("host-network-apply", "host01", at), [])
        self.assertFalse(s.summary(at)["satisfied"])
        for field, wrong in (
            ("network_id", "other-network"),
            ("maintenance_ref", ""),
            ("maintenance_observed_at", ""),
        ):
            bad = deepcopy(s)
            self.supply(bad, "SN04", {**v, field: wrong}, at)
            self.assertTrue(bad.gate("host-network-apply", "host01", at))

    def test_unknown_time_requires_collection_after_notice(self):
        s, at = self.sample()
        later = at + timedelta(seconds=20)
        s.invalidate(["SN07"], None, "Unknown change time", "synthetic", later)
        self.supply(s, "SN07", values(s, "SN07", later), later, at)
        self.assertEqual(s.result("SN07", later)[0], "STALE")
        observe(s, "SN07", later)
        self.assertEqual(s.result("SN07", later)[0], "PASS")

    def test_partial_apply_blocks_peer_and_postchecks_follow_actual_end(self):
        s, at = self.sample()
        self.maintenance(s, "host01", at)
        receipt = s.capture_review(
            "host-network-apply", "host01", "Reviewer", "Qualified", "synthetic", at
        )
        end = at + timedelta(seconds=10)
        s.record_action(
            "host-network-apply",
            "host01",
            receipt,
            at.isoformat(),
            end.isoformat(),
            "partial",
            effects(end, network=True),
            "Operator",
            "Canceled with uncertain changes",
            "synthetic",
            end,
        )
        self.supply(s, "SN07", values(s, "SN07", end), end, at)
        self.assertEqual(s.result("SN07", end)[0], "STALE")
        self.assertTrue(s.gate("host-network-apply", "host02", end))
        self.assertFalse(s.summary(end)["satisfied"])

    def test_valid_start_late_report_and_effective_change_neighbors(self):
        s, at = start_practice("standalone", NOW)
        s.begin_cycle("short", at, at + timedelta(seconds=3), "synthetic", at)
        receipt = s.capture_review(
            "domain-create", "host01", "Reviewer", "Qualified", "synthetic", at
        )
        end = at + timedelta(seconds=5)
        aid = s.record_action(
            "domain-create",
            "host01",
            receipt,
            at.isoformat(),
            end.isoformat(),
            "completed",
            effects(end, attached=True),
            "Operator",
            "Late report",
            "synthetic",
            end,
        )
        self.assertTrue(s.qualified(s.actions[aid]))
        for effective, expected in (
            (at + timedelta(seconds=1), True),
            (at, False),
            (at - timedelta(seconds=1), False),
            (None, False),
        ):
            bad = deepcopy(s)
            bad.invalidate(
                ["P04|host01|prepare"],
                effective.isoformat() if effective else None,
                "Late known change",
                "synthetic",
                end,
            )
            self.assertEqual(bad.qualified(bad.actions[aid]), expected)

    def test_real_native_storage_path_is_one_shared_action(self):
        for top in ("standalone", "she"):
            s, at = start_practice(top, NOW)
            receipt = s.capture_review(
                "domain-create", "host01", "Reviewer", "Qualified", "synthetic", at
            )
            aid = s.record_action(
                "domain-create",
                "host01",
                receipt,
                at.isoformat(),
                at.isoformat(),
                "completed",
                effects(at, attached=True),
                "Operator",
                "One combined operation",
                "synthetic",
                at,
            )
            for k in ("SN01", *P04_KEYS, *("SN%02d" % i for i in range(2, 11))):
                observe(s, k, at)
            self.assertEqual(len(s.actions), 1)
            self.assertTrue(s.has_attachment())
            self.assertTrue(s.summary(at)["satisfied"], s.summary(at)["blockers"])
            with self.assertRaises(ValueError):
                s.record_action(
                    "domain-create",
                    "host01",
                    receipt,
                    at.isoformat(),
                    at.isoformat(),
                    "completed",
                    effects(at, attached=True),
                    "Operator",
                    "Duplicate",
                    "synthetic",
                    at,
                )

    def test_canonical_overlap_and_contradictory_engine_backing_block(self):
        s, at = self.sample("she")
        plan = deepcopy(s.plan)
        plan["storage"].update(server="STORAGE.EXAMPLE.TEST.", export="/engine")
        s.configure(plan, "synthetic", at)
        self.assertTrue(s.backing_gaps(at))
        for proto in ("iSCSI", "FC"):
            s, at = self.sample("she", proto)
            plan = deepcopy(s.plan)
            plan["storage"]["luns"] = ["synthetic-engine-lun,synthetic-other-lun"]
            with self.assertRaises(ValueError):
                s.configure(plan, "synthetic", at)
        s, at = self.sample("she")
        ref = s.base.observations["E04|host02"]["values"]["p04_access"]
        row = next(o for o in s.base.b.observations.values() if o["id"] == ref)
        row["values"]["server_export"] = "other.example.test:/engine"
        self.assertTrue(s.backing_gaps(at))

    def test_correction_end_and_equal_time_own_postcondition(self):
        s, at = self.sample()
        iid = s.record_issue(
            ["SN07"], "Match", "Wrong", "Test", "SC", "synthetic", at, blocking=False
        )
        end = at + timedelta(seconds=10)
        s.correct(
            iid,
            at.isoformat(),
            end.isoformat(),
            "completed",
            "Corrected",
            "synthetic",
            end,
        )
        self.supply(s, "SN07", values(s, "SN07", end), end, at + timedelta(seconds=1))
        self.assertEqual(s.result("SN07", end)[0], "STALE")
        s, at = self.sample()
        self.maintenance(s, "host01", at)
        r = s.capture_review(
            "host-network-apply", "host01", "Reviewer", "Qualified", "synthetic", at
        )
        aid = s.record_action(
            "host-network-apply",
            "host01",
            r,
            at.isoformat(),
            at.isoformat(),
            "completed",
            effects(at, network=True),
            "Operator",
            "Applied",
            "synthetic",
            at,
        )
        s.submit(
            "SN04",
            values(s, "SN04", at),
            at.isoformat(),
            "synthetic",
            "Reviewer",
            "Returned",
            "Native",
            at,
            action_id=aid,
        )
        self.assertTrue(s.qualified(s.actions[aid]))
        s.invalidate(
            ["SN04"], at.isoformat(), "Unrelated change at same time", "synthetic", at
        )
        self.assertFalse(s.qualified(s.actions[aid]))

    def test_prior_existing_state_cannot_clear_later_failure_at_equal_time(self):
        from storage_network_catalog import affected

        s, at = self.sample()
        aid = s.record_action(
            "domain-activate",
            "host01",
            "",
            at.isoformat(),
            at.isoformat(),
            "failed",
            effects(at),
            "Operator",
            "Failed",
            "synthetic",
            at,
        )
        keys = list(affected("domain-activate", "host01"))
        iid = s.record_issue(keys, "Usable", "Failed", "Blocked", "SC", "synthetic", at)
        s.correct(
            iid,
            at.isoformat(),
            at.isoformat(),
            "completed",
            "Inspection only",
            "synthetic",
            at,
        )
        for k in ("SN01", *P04_KEYS, "SN02", "SN03", "SN04", "SN09", "SN10"):
            observe(s, k, at)
        s.resolve(
            iid,
            [s.observations[k]["id"] for k in keys],
            "Current checks",
            "synthetic",
            at,
        )
        self.assertFalse(s.action_recovered(s.actions[aid], at))
        s.existing_state(
            "Fresh inspection", "Explicit continuation after failure", "synthetic", at
        )
        self.assertTrue(s.action_recovered(s.actions[aid], at))

    def test_host01_recovery_issue_cannot_authorize_host02(self):
        from storage_network_catalog import affected

        s, at = self.sample()
        s.record_action(
            "host-network-apply",
            "host01",
            "",
            at.isoformat(),
            at.isoformat(),
            "partial",
            effects(at),
            "Operator",
            "Partial",
            "synthetic",
            at,
        )
        iid = s.record_issue(
            list(affected("host-network-apply", "host01")),
            "Restored",
            "Uncertain",
            "Blocked",
            "SC",
            "synthetic",
            at,
        )
        for k in ("P04|host01|access", "SN02", "SN07", "SN09"):
            observe(s, k, at)
        self.maintenance(s, "host02", at)
        self.assertTrue(s.gate("host-network-apply", "host02", at, recovery_issue=iid))

    def test_creation_cannot_reuse_existing_allocation(self):
        s, at = self.sample()
        self.assertTrue(s.gate("domain-create", "host01", at))
        p = deepcopy(s.plan)
        p["storage"]["mode"] = "new"
        s.configure(p, "synthetic", at)
        self.assertTrue(s.gate("domain-create", "host01", at))

    def test_reconcile_changed_engine_cannot_complete_under_old_plan(self):
        from deployment_practice import complete_practice, observe_practice
        from deployment_catalog import bindings
        from storage_network_model import StorageNetworkSession
        from storage_network_practice import practice_plan

        d, at = complete_practice("standalone", NOW)
        s = StorageNetworkSession.from_deployment(d, at)
        s.configure(practice_plan(d), "synthetic", at)
        changed = deepcopy(d)
        c = deepcopy(changed.choices)
        c["engine_id"] = "another-engine"
        changed.configure_choices(c, "synthetic", at)
        for k in bindings(changed.plan):
            observe_practice(changed, k, at)
        s.reconcile(changed, "synthetic", at)
        observe(s, "SN07", at)
        self.assertEqual(s.result("SN07", at)[0], "BLOCKED")
        self.assertFalse(s.summary(at)["satisfied"])


class StorageNetworkCorrectionTests(unittest.TestCase):
    def test_delayed_action_uses_reviewed_plan_and_replays_on_both_topologies(self):
        from storage_network_records import validate_payload

        for topology in ("standalone", "she"):
            with self.subTest(topology=topology):
                s, at = start_practice(topology, NOW)
                receipt = s.capture_review(
                    "domain-create", "host01", "Reviewer", "Qualified", "synthetic", at
                )
                old_plan = deepcopy(s.plan)
                changed = deepcopy(old_plan)
                changed["mappings"]["host02"]["nic"] = "eth2"
                later = at + timedelta(seconds=10)
                s.configure(changed, "synthetic", later)
                end, reported = at + timedelta(seconds=5), at + timedelta(seconds=20)
                aid = s.record_action(
                    "domain-create",
                    "host01",
                    receipt,
                    at.isoformat(),
                    end.isoformat(),
                    "completed",
                    effects(end, attached=True),
                    "Operator",
                    "Delayed report",
                    "synthetic",
                    reported,
                )
                self.assertEqual(s.actions[aid]["revision"], 1)
                self.assertEqual(s.plans[1], old_plan)
                self.assertTrue(s.qualified(s.actions[aid]))
                self.assertTrue(s.has_attachment())
                replay = validate_payload(s.to_dict(), reported)
                self.assertTrue(replay.qualified(replay.actions[aid]))
                self.assertTrue(replay.has_attachment())
                # A later-known prerequisite change effective before start, or with
                # unknown timing, must not be hidden by the old plan attribution.
                for effective in (at.isoformat(), None):
                    bad = deepcopy(s)
                    bad.invalidate(
                        ["P04|host01|prepare"],
                        effective,
                        "Actual prerequisite changed",
                        "synthetic",
                        reported,
                    )
                    self.assertFalse(bad.qualified(bad.actions[aid]))
                bad = deepcopy(s)
                with self.assertRaises(ValueError):
                    bad.record_action(
                        "domain-create",
                        "host01",
                        receipt,
                        at.isoformat(),
                        end.isoformat(),
                        "completed",
                        effects(end, attached=True),
                        "Operator",
                        "Conflicting identity",
                        "synthetic",
                        reported,
                        domain_id="wrong-domain",
                    )

    def test_delayed_action_cannot_borrow_future_receipt_or_current_backing(self):
        s, at = start_practice("standalone", NOW)
        receipt = s.capture_review(
            "domain-create", "host01", "Reviewer", "Qualified", "synthetic", at
        )
        past = at - timedelta(seconds=1)
        aid = s.record_action(
            "domain-create",
            "host01",
            receipt,
            past.isoformat(),
            at.isoformat(),
            "completed",
            effects(at, attached=True),
            "Operator",
            "Reported before receipt existed",
            "synthetic",
            at,
        )
        self.assertFalse(s.qualified(s.actions[aid]))
        plan = deepcopy(s.plan)
        plan["storage"]["export"] = "/different-data"
        s.configure(plan, "synthetic", at)
        self.assertFalse(s.has_attachment())

    def test_observed_creation_consumes_backing_even_without_attachment(self):
        for outcome in ("completed", "partial", "failed"):
            with self.subTest(outcome=outcome):
                s, at = start_practice("standalone", NOW)
                receipt = s.capture_review(
                    "domain-create", "host01", "Reviewer", "Qualified", "synthetic", at
                )
                actual = effects(at)
                actual["created"] = dict(
                    state="observed",
                    at=at.isoformat(),
                    reference="Actual created domain",
                )
                aid = s.record_action(
                    "domain-create",
                    "host01",
                    receipt,
                    at.isoformat(),
                    at.isoformat(),
                    outcome,
                    actual,
                    "Operator",
                    "Created but attachment unobserved",
                    "synthetic",
                    at,
                )
                self.assertFalse(s.has_attachment())
                with self.assertRaises(ValueError):
                    s.capture_review(
                        "domain-create",
                        "host01",
                        "Reviewer",
                        "Retry creation",
                        "synthetic",
                        at,
                    )
                self.assertEqual(list(s.actions), [aid])
                # Renaming the intended domain cannot make the same backing unused.
                plan = deepcopy(s.plan)
                plan["storage"]["domain_id"] = "another-domain"
                s.configure(plan, "synthetic", at)
                self.assertTrue(
                    any(
                        "Creation requires" in gap
                        for gap in s.gate("domain-create", "host01", at)
                    )
                )
                # A distinct domain/backing is not globally consumed by that action;
                # it still needs its own backing/preparation qualification.
                plan["storage"]["export"] = "/another-data"
                s.configure(plan, "synthetic", at)
                self.assertFalse(
                    any(
                        "Creation requires" in gap
                        for gap in s.gate("domain-create", "host01", at)
                    )
                )

    def test_created_domain_can_follow_fresh_inspection_and_attach_route(self):
        s, at = start_practice("standalone", NOW)
        receipt = s.capture_review(
            "domain-create", "host01", "Reviewer", "Qualified", "synthetic", at
        )
        actual = effects(at)
        actual["created"] = dict(
            state="observed", at=at.isoformat(), reference="Created domain"
        )
        s.record_action(
            "domain-create",
            "host01",
            receipt,
            at.isoformat(),
            at.isoformat(),
            "completed",
            actual,
            "Operator",
            "Created only",
            "synthetic",
            at,
        )
        v = values(s, "SN01", at)
        v.update(attached=False, active=False)
        s.submit(
            "SN01",
            v,
            at.isoformat(),
            "synthetic",
            "Reviewer",
            "Inspect actual state",
            "Native inspection",
            at,
        )
        self.assertEqual(s.gate("domain-attach", "host01", at), [])
        self.assertTrue(
            s.capture_review(
                "domain-attach",
                "host01",
                "Reviewer",
                "Qualified recovery",
                "synthetic",
                at,
            )
        )

    def test_historical_attachment_does_not_project_to_another_engine(self):
        from deployment_practice import complete_practice
        from storage_network_model import StorageNetworkSession
        from storage_network_practice import practice_plan

        d, at = complete_practice("standalone", NOW)
        s = StorageNetworkSession.from_deployment(d, at)
        s.configure(practice_plan(d), "synthetic", at)
        observe(s, "SN01", at)
        receipt = s.capture_review(
            "domain-attach", "host01", "Reviewer", "Qualified", "synthetic", at
        )
        aid = s.record_action(
            "domain-attach",
            "host01",
            receipt,
            at.isoformat(),
            at.isoformat(),
            "completed",
            effects(at, attached=True),
            "Operator",
            "Attached",
            "synthetic",
            at,
        )
        later = at + timedelta(seconds=10)
        d.configure_choices(
            dict(d.choices, engine_id="another-engine"), "synthetic", later
        )
        s.reconcile(d, "synthetic", later)
        plan = deepcopy(s.plan)
        plan["engine_id"] = "another-engine"
        s.configure(plan, "synthetic", later)
        self.assertTrue(s.qualified(s.actions[aid]))
        self.assertFalse(s.has_attachment())

    def test_qualified_old_attachment_does_not_project_to_changed_backing(self):
        s, at = start_practice("standalone", NOW)
        receipt = s.capture_review(
            "domain-create", "host01", "Reviewer", "Qualified", "synthetic", at
        )
        later = at + timedelta(seconds=10)
        plan = deepcopy(s.plan)
        plan["storage"]["export"] = "/new-backing"
        s.configure(plan, "synthetic", later)
        aid = s.record_action(
            "domain-create",
            "host01",
            receipt,
            at.isoformat(),
            at.isoformat(),
            "completed",
            effects(at, attached=True),
            "Operator",
            "Delayed attachment report",
            "synthetic",
            later,
        )
        self.assertTrue(s.qualified(s.actions[aid]))
        self.assertFalse(s.has_attachment())

    def test_returned_new_domain_id_can_be_adopted_after_creation(self):
        s, at = start_practice("standalone", NOW)
        plan = deepcopy(s.plan)
        plan["storage"]["domain_id"] = ""
        s.configure(plan, "synthetic", at)
        receipt = s.capture_review(
            "domain-create",
            "host01",
            "Reviewer",
            "Qualified new domain",
            "synthetic",
            at,
        )
        aid = s.record_action(
            "domain-create",
            "host01",
            receipt,
            at.isoformat(),
            at.isoformat(),
            "completed",
            effects(at, attached=True),
            "Operator",
            "Returned new ID",
            "synthetic",
            at,
            domain_id="returned-domain",
        )
        later = at + timedelta(seconds=1)
        plan["storage"]["domain_id"] = "returned-domain"
        s.configure(plan, "synthetic", later)
        self.assertTrue(s.qualified(s.actions[aid]))
        self.assertTrue(s.has_attachment())
