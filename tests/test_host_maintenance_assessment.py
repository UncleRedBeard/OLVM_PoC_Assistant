"""Maintenance projections preserve current safety and historical evidence."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
NOW = datetime(2026, 11, 22, 12, tzinfo=timezone.utc)


class AdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from live_migration_practice import complete_practice

        cls.seeds = {
            topology: complete_practice(topology, NOW)
            for topology in ("standalone", "she")
        }

    def test_seed_certificate_recomputes_without_reopen_and_retains_practice(self):
        from host_maintenance_adapters import seed_certificate

        for seed, at in self.seeds.values():
            before = seed.to_dict()
            certificate = seed_certificate(seed, at)
            self.assertEqual(seed.to_dict(), before)
            self.assertLessEqual(len(certificate["dependency_refs"]), 100)
            self.assertEqual(certificate["owner"], seed.owner)
            self.assertEqual(certificate["cutoff_seq"], len(seed.events))
            self.assertEqual(certificate["evaluated_at"], at.isoformat())
            self.assertIn(
                seed.ref(seed.migration()["id"]), certificate["dependency_refs"]
            )
            self.assertFalse(seed.summary(at)["complete"])
            with self.assertRaisesRegex(ValueError, "LM12"):
                seed_certificate(seed, at + timedelta(days=1))

    def test_failed_inherited_coverage_cannot_seed_new_envelope(self):
        from host_maintenance_adapters import seed_certificate
        from live_migration_practice import observe

        seed, at = deepcopy(self.seeds["standalone"])
        values = deepcopy(seed.current("LM11")["values"])
        values["samples"][1].update(result="missing", observed_at=None, latency_ms=None)
        observe(seed, "LM11", at, values)
        with self.assertRaisesRegex(ValueError, "LM12"):
            seed_certificate(seed, at)

    def test_direct_certificate_does_not_hide_failed_inherited_probe(self):
        from host_maintenance_adapters import seed_certificate
        from live_migration_practice import perform

        seed, at = deepcopy(self.seeds["standalone"])
        perform(
            seed,
            "file-probe",
            at,
            artifact="failed-inherited-probe.txt",
            outcome="failed",
        )
        with self.assertRaisesRegex(ValueError, "LM12"):
            seed_certificate(seed, at)

    def test_transition_projects_only_selected_host_predicates_without_mutation(self):
        from host_maintenance_adapters import upstream_projection

        for topology, (seed, at) in self.seeds.items():
            upstream = deepcopy(seed.upstream)
            host = seed.plan["context"]["host_ids"][0]
            peer = seed.plan["context"]["host_ids"][1]
            upstream.base.observations["E03|host01"]["values"]["status"] = "Maintenance"
            placement = deepcopy(upstream.observations["SN04"]["values"])
            placement.update(
                host01_state="Maintenance",
                cause="maintenance",
                affected_hosts=["host01"],
                sequence_ref="qualified-entry",
                exit_condition="normal-activate",
                maintenance_ref=upstream.plan["mappings"]["host01"]["maintenance_ref"],
                maintenance_observed_at=at.isoformat(),
            )
            if topology == "she":
                upstream.base.observations["E05|host01"]["values"][
                    "local_maintenance"
                ] = True
                for role in ("host01", "host02"):
                    placement[role + "_owner"] = "host02"
                    placement[role + "_local_maintenance"] = role == "host01"
                    placement[role + "_ha_time"] = at.isoformat()
                    upstream.base.observations["E05|" + role]["values"][
                        "owner"
                    ] = "host02"
            upstream.submit(
                "SN04",
                placement,
                at.isoformat(),
                "synthetic",
                "Reviewer",
                "Observe the actual selected host in Maintenance.",
                "Portal and separate host readbacks",
                at,
            )
            session = SimpleNamespace(
                upstream=upstream, plan={"selected_host_id": host, "peer_host_id": peer}
            )
            before = deepcopy((upstream.observations, upstream.base.observations))
            result = upstream_projection(session, at, transition=True)
            self.assertTrue(result["qualified"], result["blockers"])
            self.assertIn("E03|host01", result["expected_maintenance"])
            self.assertNotEqual(upstream.base.result("E03|host01", at)[0], "PASS")
            self.assertEqual(
                (upstream.observations, upstream.base.observations), before
            )
            upstream.base.observations["E03|host01"]["values"][
                "management_verified"
            ] = False
            result = upstream_projection(session, at, transition=True)
            self.assertFalse(result["qualified"])
            self.assertTrue(any("E03|host01" in gap for gap in result["blockers"]))

    def test_unknown_host_state_and_peer_failure_never_project_as_expected(self):
        from host_maintenance_adapters import upstream_projection

        seed, at = deepcopy(self.seeds["standalone"])
        host, peer = seed.plan["context"]["host_ids"]
        session = SimpleNamespace(
            upstream=seed.upstream,
            plan={"selected_host_id": host, "peer_host_id": peer},
        )
        for key, state in (
            ("E03|host01", "NonResponsive"),
            ("E03|host02", "Maintenance"),
        ):
            bad = deepcopy(session)
            bad.upstream.base.observations[key]["values"]["status"] = state
            self.assertFalse(upstream_projection(bad, at, transition=True)["qualified"])

    def test_manager_target_uses_intended_engine_and_exact_portal(self):
        from host_maintenance_adapters import manager_target_matches
        from deployment_catalog import engine_target
        from template_vm_practice import comparison

        for seed, at in self.seeds.values():
            upstream = seed.upstream
            portal = upstream.base.observations[
                "E01|" + engine_target(upstream.base.plan)
            ]["values"]["portal"]
            session = SimpleNamespace(upstream=upstream, template=seed.seed)
            target = dict(
                id="manager-target",
                url=portal,
                method="qualified-service",
                qualification=comparison("Manager endpoint"),
            )
            self.assertTrue(manager_target_matches(session, target, at))
            target["url"] = "https://unrelated.invalid/"
            self.assertFalse(manager_target_matches(session, target, at))

    def test_current_protection_row_rejects_unrelated_manager_endpoint(self):
        from host_maintenance_model import HostMaintenanceSession
        from host_maintenance_practice import practice_plan, refresh_phase

        seed, at = self.seeds["standalone"]
        session = HostMaintenanceSession.from_migration(seed, at)
        plan = practice_plan(session)
        plan["manager_target"]["url"] = "https://unrelated.invalid/"
        session.append("plan", plan, "synthetic", at)
        refresh_phase(session, "baseline", at)
        self.assertEqual(session.result("HM04", now=at)["status"], "FAIL")

    def test_guest_mapping_never_falls_back_to_old_template_storage(self):
        from host_maintenance_adapters import guest_compare

        seed, at = self.seeds["standalone"]
        row = seed.current("LM08")
        session = SimpleNamespace(template=seed.seed, current=lambda *args: None)
        binding = deepcopy(seed.seed.binding)
        binding["host_id"] = seed.placement
        self.assertFalse(
            guest_compare(
                session,
                "TV07",
                row["values"]["storage_probe_values"],
                binding,
                at.isoformat(),
            )[0]
        )

    def test_coverage_accepts_exact_frozen_cutoff_and_retains_missing_tail(self):
        from host_maintenance_adapters import coverage_metrics

        seed, at = self.seeds["standalone"]
        row = seed.current("LM11")["values"]
        action = seed.operation_state(row["monitor_ref"])["action"]
        move = seed.migration()
        end = datetime.fromisoformat(row["ended_at"])
        result = coverage_metrics(
            seed.plan["observation_protocol"],
            action["started_at"],
            row["ended_at"],
            row["samples"],
            move["started_at"],
            seed.operation_state(seed.ref(move["id"]))["report"]["ended_at"],
            end.isoformat(),
        )
        self.assertTrue(result["covered"])
        broken = deepcopy(row["samples"])
        broken[-1].update(result="missing", observed_at=None, latency_ms=None)
        self.assertFalse(
            coverage_metrics(
                seed.plan["observation_protocol"],
                action["started_at"],
                row["ended_at"],
                broken,
                move["started_at"],
                seed.operation_state(seed.ref(move["id"]))["report"]["ended_at"],
                end.isoformat(),
            )["covered"]
        )
        self.assertFalse(
            coverage_metrics(
                seed.plan["observation_protocol"],
                action["started_at"],
                row["ended_at"],
                row["samples"],
                move["started_at"],
                seed.operation_state(seed.ref(move["id"]))["report"]["ended_at"],
                (end + timedelta(microseconds=1)).isoformat(),
            )["covered"]
        )

    def assessment(self, topology):
        from host_maintenance_assessment import Assessment
        from template_vm_practice import comparison

        seed, at = deepcopy(self.seeds[topology])
        s = Assessment()
        s.she_guide = s.strict_clear = (
            False  # This fixture exercises the generic automatic route.
        )
        s.seed, s.template, s.upstream = seed, seed.seed, seed.upstream
        host, peer = seed.plan["context"]["host_ids"]
        binding = deepcopy(seed.seed.binding)
        binding["host_id"] = seed.placement
        s.plan = dict(
            context=deepcopy(seed.plan["context"]),
            test_binding=binding,
            selected_host_id=host,
            peer_host_id=peer,
            route="automatic",
            host_boots=[
                dict(host_id=host, boot_id="host-one-boot"),
                dict(host_id=peer, boot_id="host-two-boot"),
            ],
            engine=(
                None
                if topology == "standalone"
                else dict(
                    vm_id=seed.plan["context"]["engine_id"],
                    boot_id="engine-boot",
                    host_id=host,
                    domain_id=seed.upstream.base.choices["domain_id"],
                )
            ),
        )
        s.cycle = dict(phase="baseline")
        s.positions = {binding["vm_id"]: binding["host_id"]}
        if s.plan["engine"]:
            s.positions[s.plan["engine"]["vm_id"]] = host
        s.host_states = {host: "Up", peer: "Up"}
        s.binding = lambda: deepcopy(binding)
        s.current = lambda *args: None
        inventory = dict(
            hosts=[
                dict(
                    host_id=h["host_id"], state="Up", boot_id=h["boot_id"], workloads=[]
                )
                for h in s.plan["host_boots"]
            ],
            complete=comparison("Complete inventory"),
            spm_host_id=peer,
        )
        for role, vm in (("test", binding), ("engine", s.plan["engine"])):
            if vm:
                next(h for h in inventory["hosts"] if h["host_id"] == vm["host_id"])[
                    "workloads"
                ].append(
                    dict(
                        role=role,
                        vm_id=vm["vm_id"],
                        boot_id=vm["boot_id"],
                        host_id=vm["host_id"],
                        state="Up",
                    )
                )
        return s, inventory, at

    def test_inventory_rejects_missing_extra_reboot_and_wrong_host_workloads(self):
        for topology in self.seeds:
            s, inventory, at = self.assessment(topology)
            row = dict(check="HM02", values=inventory, observed_at=at.isoformat())
            self.assertTrue(s.comparison(row)[0])
            for mutate in (
                lambda v: v["hosts"][0].update(boot_id="rebooted"),
                lambda v: v["hosts"][0]["workloads"].append(
                    dict(
                        role="test",
                        vm_id="unexpected",
                        boot_id="extra",
                        host_id=v["hosts"][0]["host_id"],
                        state="Down",
                    )
                ),
                lambda v: v["hosts"][1].update(workloads=[]),
            ):
                bad = deepcopy(row)
                mutate(bad["values"])
                self.assertFalse(s.comparison(bad)[0])

    def test_she_return_requires_peer_engine_original_boot_and_both_ha_participants(
        self,
    ):
        from template_vm_practice import comparison

        s, _, at = self.assessment("she")
        s.cycle = dict(phase="maintenance")
        engine = s.plan["engine"]
        peer = s.plan["peer_host_id"]
        s.positions[engine["vm_id"]] = peer
        values = dict(
            manager=comparison("Manager access"),
            spm=comparison("SPM duty"),
            engine=dict(
                vm_id=engine["vm_id"],
                boot_id=engine["boot_id"],
                host_id=peer,
                health=comparison("Engine healthy"),
            ),
            ha=[
                dict(
                    host_id=h["host_id"],
                    local_mode=h["host_id"] == s.plan["selected_host_id"],
                    health=comparison("HA healthy"),
                )
                for h in s.plan["host_boots"]
            ],
            global_mode=False,
        )
        row = dict(check="HM04", values=values, observed_at=at.isoformat())
        self.assertTrue(s.comparison(row)[0])
        s.cycle = dict(phase="returned")
        self.assertFalse(s.comparison(row)[0])
        values["ha"][0]["local_mode"] = False
        self.assertTrue(s.comparison(row)[0])
        values["engine"]["boot_id"] = "new-boot"
        self.assertFalse(s.comparison(row)[0])

    def test_guest_identity_requires_original_boot_and_actual_current_placement(self):
        from template_vm_practice import comparison

        s, _, at = self.assessment("standalone")
        row = dict(
            check="HM09",
            observed_at=at.isoformat(),
            values=dict(
                binding=s.binding(), identity=comparison("Exact guest"), state="Up"
            ),
        )
        self.assertTrue(s.comparison(row)[0])
        row["values"]["binding"]["boot_id"] = "rebooted"
        self.assertFalse(s.comparison(row)[0])

    def test_maintenance_inventory_requires_spm_duty_on_peer(self):
        session, inventory, at = self.assessment("standalone")
        session.cycle = dict(phase="maintenance")
        selected = session.plan["selected_host_id"]
        next(host for host in inventory["hosts"] if host["host_id"] == selected)[
            "state"
        ] = "Maintenance"
        row = dict(check="HM02", values=inventory, observed_at=at.isoformat())
        self.assertTrue(session.comparison(row)[0])
        inventory["spm_host_id"] = selected
        self.assertFalse(session.comparison(row)[0])

    def test_late_healthy_upstream_refresh_disqualifies_original_migration_start(self):
        from unittest.mock import patch
        from test_live_migration_review_evidence import prepared_standalone_storage
        from template_vm_practice import complete_practice as template_practice
        from live_migration_practice import complete_practice as migration_practice
        from host_maintenance_model import HostMaintenanceSession
        from host_maintenance_practice import practice_plan, refresh_phase
        from host_maintenance_adapters import ancestry_gaps
        from storage_network_practice import observe as storage_observe

        storage, at = prepared_standalone_storage()
        with patch(
            "template_vm_practice.complete_storage_practice", return_value=(storage, at)
        ):
            template, at = template_practice("standalone", at)
        with patch(
            "live_migration_practice.seed_practice", return_value=(template, at)
        ):
            seed, at = migration_practice("standalone", at)
        session = HostMaintenanceSession.from_migration(seed, at)
        session.append("plan", practice_plan(session), "synthetic", at)
        refresh_phase(session, "baseline", at)
        before = session.to_dict()["base"]
        upstream = deepcopy(session.upstream)
        supplied = at + timedelta(seconds=1)
        upstream.invalidate(
            ["SN02"],
            seed.migration()["started_at"],
            "Late discovered original-start storage change",
            "synthetic",
            supplied,
        )
        fresh = supplied + timedelta(seconds=1)
        storage_observe(upstream, "SN02", fresh)
        self.assertTrue(upstream.summary(fresh)["satisfied"])
        session.append(
            "upstream-refresh", dict(record=upstream.to_dict()), "synthetic", fresh
        )
        refresh_phase(session, "baseline", fresh)
        gaps = ancestry_gaps(session.seed, session.upstream, at)
        self.assertTrue(any("schema7 migrate" in gap for gap in gaps), gaps)
        self.assertNotEqual(session.result("HM01", now=fresh)["status"], "PASS")
        self.assertEqual(session.to_dict()["base"], before)


class CoverageFactTests(unittest.TestCase):
    def test_historical_change_distinguishes_known_prior_fact_from_late_discovery(self):
        from host_maintenance_assessment import Assessment

        session = Assessment()
        session.owner = "record"
        session.ref = lambda value: dict(owner=session.owner, id=value)
        row = dict(
            id="observation",
            seq=4,
            plan_ref=session.ref("plan"),
            dependency_refs=[],
            observed_at=NOW.isoformat(),
        )
        change = dict(
            seq=2,
            targets=[session.ref("observation")],
            effective_at=(NOW - timedelta(seconds=1)).isoformat(),
        )
        session.changes = [change]
        self.assertFalse(session._changed(row, historical=True))
        change["seq"] = 5
        self.assertTrue(session._changed(row, historical=True))
        change["effective_at"] = (NOW + timedelta(seconds=1)).isoformat()
        self.assertFalse(session._changed(row, historical=True))

    def test_retained_status_failure_cannot_be_erased_by_success_series(self):
        from host_maintenance_assessment import retained_samples_match

        ref = dict(owner="record", id="monitor")
        sample = dict(
            index=1,
            scheduled_at=NOW.isoformat(),
            observed_at=NOW.isoformat(),
            result="failure",
            latency_ms=None,
        )
        status = dict(monitor_ref=ref, latest_sample=deepcopy(sample))
        self.assertTrue(retained_samples_match([status], ref, [sample]))
        good = dict(sample, result="success", latency_ms=1)
        self.assertFalse(retained_samples_match([status], ref, [good]))
        self.assertFalse(retained_samples_match([status], ref, []))
        self.assertFalse(
            retained_samples_match(
                [status, dict(monitor_ref=ref, latest_sample=good)], ref, [good]
            )
        )


class FrozenUpstreamCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from unittest.mock import patch
        from test_live_migration_review_evidence import prepared_standalone_storage
        from template_vm_practice import complete_practice as template_practice
        from live_migration_practice import complete_practice as migration_practice
        from host_maintenance_practice import complete_practice

        storage, at = prepared_standalone_storage()
        with patch(
            "template_vm_practice.complete_storage_practice", return_value=(storage, at)
        ):
            template, at = template_practice("standalone", at)
        with patch(
            "live_migration_practice.seed_practice", return_value=(template, at)
        ):
            seed, at = migration_practice("standalone", at)
        with patch("host_maintenance_practice.seed_practice", return_value=(seed, at)):
            cls.completed = complete_practice("standalone", at)

    def test_upstream_refresh_preserves_only_changes_after_frozen_coverage_cutoff(
        self,
    ):
        from readiness_model import stamp
        from storage_network_practice import observe as storage_observe

        source, original_at = self.completed
        frozen = deepcopy(source.current("HM14")["values"])
        cutoff = stamp(frozen["cutoff_at"])
        for effect, expected in (
            (cutoff.isoformat(), "UNQUALIFIED"),
            (None, "UNQUALIFIED"),
            ((cutoff + timedelta(seconds=1)).isoformat(), "PASS"),
        ):
            with self.subTest(effective_at=effect):
                session = deepcopy(source)
                original_base = session.to_dict()["base"]
                upstream = deepcopy(session.upstream)
                supplied = original_at + timedelta(seconds=2)
                upstream.invalidate(
                    ["SN02"],
                    effect,
                    "Later-supplied storage change around frozen postreturn cutoff",
                    "synthetic",
                    supplied,
                )
                fresh = supplied + timedelta(seconds=1)
                storage_observe(upstream, "SN02", fresh)
                if effect is not None:
                    self.assertTrue(upstream.summary(fresh)["satisfied"])
                session.append(
                    "upstream-refresh",
                    dict(record=upstream.to_dict()),
                    "synthetic",
                    fresh,
                )
                if effect is not None:
                    self.assertTrue(
                        session.qualified(session.action_refs("activate")[0])
                    )
                result = session.result("HM14", now=fresh)
                self.assertEqual(result["status"], expected, result)
                if expected == "UNQUALIFIED":
                    self.assertIn("frozen cutoff", result["reason"])
                self.assertEqual(session.current("HM14")["values"], frozen)
                self.assertEqual(session.to_dict()["base"], original_base)


class IntegratedAssessmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from host_maintenance_practice import complete_practice

        cls.completed = {
            topology: complete_practice(topology, NOW)
            for topology in ("standalone", "she")
        }

    def test_both_topologies_keep_source_and_current_state_unchanged_during_assessment(
        self,
    ):
        from host_maintenance_adapters import ancestry_gaps

        for source, at in self.completed.values():
            s = deepcopy(source)
            before = s.to_dict()
            cycle, owner, certificate = (
                deepcopy(s.cycle),
                s.owner,
                deepcopy(s.certificate),
            )
            self.assertEqual(ancestry_gaps(s.seed, s.upstream, at), [])
            summary = s.summary(at)
            self.assertTrue(summary["satisfied"], summary["blockers"])
            self.assertFalse(summary["complete"])
            self.assertEqual(s.to_dict(), before)
            self.assertEqual(
                (s.cycle, s.owner, s.certificate), (cycle, owner, certificate)
            )

    def test_reopen_retains_frozen_coverage_and_requires_fresh_current_checks(self):
        for source, at in self.completed.values():
            s = deepcopy(source)
            old_coverage = deepcopy(s.current("HM14"))
            s.reopen("synthetic", at + timedelta(seconds=1))
            self.assertEqual(
                s.assess(s.current("HM06"), at + timedelta(seconds=1))["status"], "PASS"
            )
            self.assertEqual(
                s.assess(s.current("HM07"), at + timedelta(seconds=1))["status"], "PASS"
            )
            self.assertEqual(
                s.assess(old_coverage, at + timedelta(seconds=1))["status"], "PASS"
            )
            self.assertEqual(
                s.result("HM09", now=at + timedelta(seconds=1))["status"], "STALE"
            )
            self.assertFalse(s.summary(at + timedelta(seconds=1))["satisfied"])

    def test_fresh_returned_checks_after_reopen_restore_current_evidence_without_new_cutoff(
        self,
    ):
        from host_maintenance_practice import refresh_phase, observe, perform

        for source, original_at in self.completed.values():
            session = deepcopy(source)
            frozen = deepcopy(session.current("HM14")["values"])
            at = original_at + timedelta(seconds=1)
            session.reopen("synthetic", at)
            at += timedelta(seconds=1)
            refresh_phase(session, "returned", at)
            for check in ("HM09", "HM10", "HM12"):
                observe(session, check, at)
            at += timedelta(seconds=1)
            perform(
                session, "file-probe", at, artifact="fresh-reopened-return-probe.txt"
            )
            at += timedelta(seconds=1)
            observe(session, "HM11", at)
            for endpoint in session.template.plan["guest"]["endpoints"]:
                at += timedelta(seconds=1)
                perform(session, "endpoint-probe", at, endpoint=endpoint["id"])
                at += timedelta(seconds=1)
                observe(session, "HM13", at, endpoint=endpoint["id"])
            summary = session.summary(at)
            self.assertTrue(summary["satisfied"], summary["blockers"])
            self.assertFalse(summary["complete"])
            self.assertEqual(session.current("HM14")["values"], frozen)
            self.assertEqual(len(session.action_refs("activate")), 1)
            self.assertEqual(len(session.action_refs("enter")), 1)

    def test_late_change_to_original_postreturn_fact_disqualifies_coverage(self):
        s, at = deepcopy(self.completed["standalone"])
        original = s.current("HM08")
        s.append(
            "change",
            dict(
                targets=[s.ref(original["id"])],
                effective_at=original["observed_at"],
                reason="Late discovery at the original postreturn collection",
                evidence_refs=["Synthetic"],
            ),
            "synthetic",
            at + timedelta(seconds=1),
        )
        self.assertNotEqual(
            s.result("HM14", now=at + timedelta(seconds=1))["status"], "PASS"
        )

    def test_a_missing_tail_cannot_be_replaced_by_later_good_series(self):
        from host_maintenance_practice import observe

        s, at = deepcopy(self.completed["standalone"])
        values = deepcopy(s.current("HM14")["values"])
        bad = deepcopy(values)
        bad["coverage"][0]["samples"][-1].update(
            result="missing", observed_at=None, latency_ms=None
        )
        observe(s, "HM14", at, bad)
        self.assertEqual(s.result("HM14", now=at)["status"], "FAIL")
        observe(s, "HM14", at, values)
        self.assertEqual(s.result("HM14", now=at)["status"], "FAIL")

    def test_known_postentry_monitor_loss_allows_return_without_completing_continuity(
        self,
    ):
        from host_maintenance_practice import complete_practice

        for topology in ("standalone", "she"):
            s, at = complete_practice(topology, NOW, monitor_loss="test")
            self.assertEqual(s.cycle["phase"], "returned")
            self.assertEqual(len(s.action_refs("activate")), 1)
            self.assertTrue(s.qualified(s.action_refs("activate")[0]))
            self.assertNotEqual(s.result("HM14", now=at)["status"], "PASS")
            self.assertFalse(s.summary(at)["satisfied"])
            self.assertIn("continuity evidence incomplete", s.summary(at)["label"])

    def test_scoped_probe_recovery_recheck_resolves_only_its_predecessor(self):
        for topology in self.completed:
            with self.subTest(topology=topology):
                self._assert_scoped_probe_recovery(topology, native_failure=True)

    def test_succeeded_probe_failed_postcheck_has_scoped_replacement_recovery(self):
        for topology in self.completed:
            with self.subTest(topology=topology):
                self._assert_scoped_probe_recovery(topology, native_failure=False)

    def test_endpoint_recovery_requires_exact_predecessor_endpoint(self):
        for topology in self.completed:
            for native_failure in (True, False):
                with self.subTest(topology=topology, native_failure=native_failure):
                    self._assert_scoped_probe_recovery(
                        topology, native_failure, action="endpoint-probe"
                    )

    def _assert_scoped_probe_recovery(
        self, topology, native_failure, action="file-probe"
    ):
        from host_maintenance_practice import perform, observe, values

        s, at = deepcopy(self.completed[topology])
        endpoint = (
            s.template.plan["guest"]["endpoints"][0]["id"]
            if action == "endpoint-probe"
            else None
        )
        check = "HM13" if endpoint else "HM11"
        at += timedelta(seconds=1)
        failed = perform(
            s,
            action,
            at,
            artifact="failed-recovery-source.txt",
            endpoint=endpoint,
            outcome="failed" if native_failure else "succeeded",
        )
        if not native_failure:
            at += timedelta(seconds=1)
            bad = values(s, check, at, endpoint)
            if endpoint:
                bad["endpoint_values"]["successes"] = 0
            else:
                bad["storage_probe_values"]["observed_digest"] = "f" * 64
            observe(s, check, at, bad, endpoint=endpoint)
            self.assertFalse(s.qualified(failed))
        issue = s.append(
            "issue",
            dict(
                subject_refs=[failed],
                blocking=True,
                summary="Synthetic failed " + action,
                evidence_refs=["Synthetic"],
            ),
            "synthetic",
            at,
        )
        correction = s.append(
            "correction",
            dict(
                issue_ref=issue,
                action_refs=[],
                description="Synthetic independently checked mapping and safe failed artifact",
                evidence_refs=["Synthetic"],
            ),
            "synthetic",
            at,
        )
        recovery = dict(action_ref=failed, issue_ref=issue, correction_ref=correction)
        at += timedelta(seconds=1)
        scope = s.scope_for(
            action, artifact="fresh-recovery-probe.txt", endpoint=endpoint
        )
        if endpoint:
            wrong_scope = deepcopy(scope)
            wrong_scope["endpoint_id"] = "another-endpoint"
            self.assertFalse(s.recovery_valid(recovery, action, wrong_scope))
            before = s.to_dict()
            with self.assertRaises(ValueError):
                s.review(action, wrong_scope, at, "synthetic", recovery=recovery)
            self.assertEqual(s.to_dict(), before)
        self.assertTrue(s.recovery_valid(recovery, action, scope))
        receipt = s.review(action, scope, at, "synthetic", recovery=recovery)
        old = s.resolve_ref(failed)
        payload = {
            key: deepcopy(old[key])
            for key in (
                "action",
                "scope",
                "request_id",
                "receipt_ref",
                "started_at",
                "ended_at",
                "outcome",
                "returned",
                "effects",
                "details",
                "evidence_refs",
            )
        }
        payload.update(
            scope=scope,
            request_id="fresh-recovery-request",
            receipt_ref=receipt,
            started_at=at.isoformat(),
            ended_at=at.isoformat(),
            outcome="succeeded",
        )
        payload["returned"].update(
            native_operation_id="fresh-recovery-native", terminal_state="completed"
        )
        fresh = s.append("action", payload, "synthetic", at)
        self.assertNotEqual(fresh, failed)
        self.assertNotEqual(s.resolve_ref(fresh)["request_id"], old["request_id"])
        self.assertTrue(s.qualified(fresh))
        at += timedelta(seconds=1)
        recheck = observe(s, check, at, endpoint=endpoint)
        self.assertEqual(s.assess(s.resolve_ref(recheck), at)["status"], "PASS")
        self.assertNotEqual(s.result("HM01", now=at)["status"], "PASS")
        s.append(
            "resolve",
            dict(
                issue_ref=issue,
                correction_ref=correction,
                recheck_refs=[recheck],
                rationale="Qualified fresh scoped probe and unchanged mapping verified.",
            ),
            "synthetic",
            at,
        )
        self.assertIsNotNone(s.resolution_for(s.resolve_ref(issue), at))
        self.assertFalse(s.qualified(failed))

    def test_same_execution_good_probe_observation_cannot_erase_failed_digest(self):
        for topology in self.completed:
            with self.subTest(topology=topology):
                self._assert_same_execution_failure_retained(topology, "HM11")

    def test_same_execution_endpoint_success_cannot_erase_failed_response(self):
        for topology in self.completed:
            with self.subTest(topology=topology):
                self._assert_same_execution_failure_retained(topology, "HM13")

    def _assert_same_execution_failure_retained(self, topology, check):
        from host_maintenance_practice import observe

        session, at = deepcopy(self.completed[topology])
        endpoint = (
            session.template.plan["guest"]["endpoints"][0]["id"]
            if check == "HM13"
            else None
        )
        original = deepcopy(session.current(check, endpoint)["values"])
        failed = deepcopy(original)
        if endpoint:
            failed["endpoint_values"]["successes"] = 0
        else:
            failed["storage_probe_values"]["observed_digest"] = "f" * 64
        observe(session, check, at, failed, endpoint=endpoint)
        self.assertFalse(session.qualified(original["probe_ref"]))
        observe(session, check, at, original, endpoint=endpoint)
        self.assertNotEqual(session.result(check, endpoint, now=at)["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
