"""Derived maintenance checks, current safety gates and frozen historical coverage."""

from datetime import timedelta
from pathlib import PurePosixPath
import json

from template_vm_assessment import block_device_path
from preparation_model import require
from readiness_model import canonical_fqdn, stamp, utcnow
from live_migration_operations import conflicting_host_reading
from host_maintenance_adapters import (
    ancestry_gaps,
    coverage_metrics,
    guest_compare,
    manager_target_matches,
    sampled_response_received,
    upstream_projection,
)


def matches(*values):
    return all(v is not None and v.get("result") == "match" for v in values)


def retained_samples_match(statuses, action_ref, samples):
    """Every supplied status sample is immutable evidence of its original slot."""
    for status in statuses:
        sample = status["latest_sample"]
        if status["monitor_ref"] != action_ref or sample is None:
            continue
        index = sample["index"] - 1
        if index < 0 or index >= len(samples) or samples[index] != sample:
            return False
    return True


DEPENDENCIES = {
    "HM01": (),
    "HM02": ("HM01",),
    "HM03": ("HM01", "HM02"),
    "HM04": ("HM01", "HM02", "HM03"),
    "HM05": ("HM01", "HM02", "HM03", "HM04"),
    "HM06": ("HM05",),
    "HM07": ("HM01", "HM02", "HM03", "HM04"),
    "HM08": ("HM01", "HM02", "HM03", "HM04"),
    "HM09": ("HM01", "HM02", "HM03", "HM04"),
    "HM10": ("HM09",),
    "HM11": ("HM10",),
    "HM12": ("HM09",),
    "HM13": ("HM12",),
}


class Assessment:
    def result(self, check, obligation=None, now=None, projection=None):
        if check == "HM15":
            summary = self.summary(now)
            return dict(
                check=check,
                ref=None,
                status="PASS" if summary["satisfied"] else "UNKNOWN",
                reason=summary["label"],
            )
        return self.assess(self.current(check, obligation), now, projection)

    def assess(
        self, row, now=None, projection=None, *, recovery=None, scope=None, action=None
    ):
        now = now or utcnow()
        if row is None:
            return dict(
                check=None,
                ref=None,
                status="UNKNOWN",
                reason="Collect this required observation.",
            )
        context = (
            dict(recovery=recovery, scope=scope, action=action)
            if recovery is not None
            else None
        )
        status, reason = self._assess(row, now, projection, set(), context=context)
        return dict(
            check=row["check"], ref=self.ref(row["id"]), status=status, reason=reason
        )

    def _changed(self, row, historical=False):
        refs = [self.ref(row["id"]), row["plan_ref"], *row["dependency_refs"]]
        for change in self.changes:
            if historical and change["seq"] <= row["seq"]:
                continue
            targets = change["targets"]
            if self.ref(self.owner) in targets or any(ref in targets for ref in refs):
                if change["effective_at"] is None or (
                    stamp(change["effective_at"]) <= stamp(row["observed_at"])
                    if historical
                    else stamp(change["effective_at"]) >= stamp(row["observed_at"])
                ):
                    return True
        return False

    def _assess(self, row, now, projection, trail, historical=False, context=None):
        if row["id"] in trail:
            return "UNQUALIFIED", "Cyclic observation dependency."
        if (
            row["check"] in ("HM11", "HM13")
            and row["values"]
            and not (context or {}).get("recovery")
        ):
            probe_ref = row["values"]["probe_ref"]
            probe = self.resolve_ref(probe_ref, ("action",))
            if probe["receipt_ref"]:
                receipt = self.resolve_ref(probe["receipt_ref"], ("review",))
                recovery = receipt["recovery_of"]
                if (
                    recovery
                    and self.recovery_valid(recovery, probe["action"], probe["scope"])
                    and self.qualified(probe_ref, seq=row["seq"])
                ):
                    # Only this replacement's own recheck can use its already
                    # qualified predecessor exemption before issue resolution.
                    context = dict(
                        recovery=recovery, scope=probe["scope"], action=probe["action"]
                    )
        # Every accepted dependency points backwards in the journal. Cache only
        # immutable derivations; append/replay clears caches before new evidence.
        key = (
            row["id"],
            now.isoformat(),
            projection,
            historical,
            len(self.events),
            self.generation,
            self.needs_cycle,
            json.dumps(context, sort_keys=True),
        )
        cache = self.__dict__.setdefault("_assessment_cache", {})
        if key not in cache:
            cache[key] = self._assess_uncached(
                row, now, projection, trail, historical, context
            )
        return cache[key]

    def _assess_uncached(
        self, row, now, projection, trail, historical=False, context=None
    ):
        if row["id"] in trail:
            return "UNQUALIFIED", "Cyclic observation dependency."
        trail = trail | {row["id"]}
        check, values = row["check"], row["values"]
        if row["outcome"] == "failed":
            return "FAIL", "Retained failed observation."
        if values is None:
            return "UNKNOWN", "Observation unavailable; the original reason remains."
        if check == "HM14":
            return self.coverage_assessment(row, now)
        cycle = self.resolve_ref(row["cycle_ref"], ("cycle",))
        if (
            check in ("HM06", "HM07")
            and not historical
            and (
                len(self.events) > row["seq"]
                or row["cycle_ref"] != self.cycle_ref
                or self.needs_cycle
                or cycle["generation"] != self.generation
                or now >= stamp(cycle["expires_at"])
            )
        ):
            if self._changed(row, historical=True):
                return (
                    "STALE",
                    "A retained effective change invalidates this historical observation.",
                )
            view = self._historical_view(row["seq"])
            status, reason = view._assess(
                row,
                stamp(row["observed_at"]),
                projection,
                set(),
                historical=True,
                context=context,
            )
            if status != "PASS":
                return status, reason
            refs = (
                [m["action_ref"] for m in values["monitors"]]
                if check == "HM06"
                else [values["entry_ref"]]
            )
            if any(
                not self.qualified(ref, seq=row["seq"], ongoing=check == "HM06")
                for ref in refs
            ):
                return (
                    "UNQUALIFIED",
                    "Later-known evidence disqualifies the original historical action.",
                )
            return (
                "PASS",
                "Qualified historical "
                + check
                + "; current phase is evaluated separately.",
            )
        if (
            self.needs_cycle
            or row["cycle_ref"] != self.cycle_ref
            or row["plan_ref"] != self.plan_ref
            or cycle["generation"] != self.generation
            or not stamp(cycle["started_at"])
            <= stamp(row["observed_at"])
            <= now
            < stamp(self.horizon())
            or self._changed(row)
        ):
            return (
                "STALE",
                "Fresh current plan/cycle/generation and collection after changes required.",
            )
        if check == "HM07" and cycle["phase"] != "maintenance":
            return (
                "UNQUALIFIED",
                "Maintenance phase required for independent entry postchecks.",
            )
        if check == "HM08" and cycle["phase"] != "returned":
            return (
                "UNQUALIFIED",
                "Returned phase required for independent activation postchecks.",
            )
        for dependency in DEPENDENCIES[check]:
            candidates = [
                self.resolve_ref(ref)
                for ref in row["dependency_refs"]
                if ref["owner"] == self.owner
                and self.resolve_ref(ref).get("check") == dependency
            ]
            if not candidates or not any(
                dep["seq"] < row["seq"]
                and stamp(dep["observed_at"]) <= stamp(row["observed_at"])
                and self._assess(dep, now, projection, trail, context=context)[0]
                == "PASS"
                for dep in candidates
            ):
                return (
                    "UNQUALIFIED",
                    "Missing exact qualified dependency " + dependency + ".",
                )
        if check == "HM01":
            if values["upstream_ref"] != self.upstream_ref:
                return (
                    "STALE",
                    "A newer upstream snapshot requires fresh current identity checks.",
                )
            transition = cycle["phase"] == "maintenance"
            gaps = self._inherited_gaps(now, transition)
            gaps += self.history_blockers(now, projection=projection, **(context or {}))
            if gaps:
                return "UNQUALIFIED", "; ".join(gaps[:3])
        if check == "HM04" and not manager_target_matches(
            self, self.plan["manager_target"], now
        ):
            return (
                "FAIL",
                "Current trusted Manager endpoint differs from the frozen target.",
            )
        if check == "HM05":
            return self._guest_baseline(row, now, projection, trail, context)
        if check == "HM06":
            return self._first_samples(row)
        if check in ("HM07", "HM08", "HM11", "HM13"):
            field, action_name = {
                "HM07": ("entry_ref", "enter"),
                "HM08": ("activation_ref", "activate"),
                "HM11": ("probe_ref", "file-probe"),
                "HM13": ("probe_ref", "endpoint-probe"),
            }[check]
            ref = values[field]
            state = self.action_state(ref, row["seq"])
            latest, action = state["latest"], state["action"]
            if (
                action["action"] != action_name
                or ref not in row["dependency_refs"]
                or self.ref(latest["id"]) not in row["dependency_refs"]
                or not self.qualified(ref, seq=row["seq"])
                or self.action_state(ref)["conflicts"]
            ):
                return (
                    "UNQUALIFIED",
                    "Exact qualified original action and latest report at collection required.",
                )
            report = state.get("report", latest)
            if report["ended_at"] is None or stamp(row["observed_at"]) <= stamp(
                report["ended_at"]
            ):
                return (
                    "UNQUALIFIED",
                    "Collect independent evidence strictly after completion.",
                )
            if any(
                stamp(effect["observed_at"]) >= stamp(row["observed_at"])
                for effect in report["effects"]
            ):
                return (
                    "STALE",
                    "Collect the postcheck strictly after all observed operation effects.",
                )
            if check in ("HM11", "HM13"):
                if self.strict_clear and cycle["phase"] == "returned":
                    receipt = self.resolve_ref(action["receipt_ref"], ("review",))
                    if receipt["cycle_ref"] != row["cycle_ref"] or stamp(
                        action["started_at"]
                    ) < stamp(cycle["started_at"]):
                        return (
                            "STALE",
                            "Run a fresh guest probe under this returned cycle after Activate.",
                        )
                ok, reason = self._probe_binding(row, action, report)
                if not ok:
                    return "FAIL", reason
        if check == "HM07":
            ok, reason = self._entry_postcheck(row)
            if not ok:
                return "UNQUALIFIED", reason
        if check == "HM08":
            inventory = self.current("HM02")
            she = self.current("HM04")
            if (
                not inventory
                or not she
                or values["inventory_ref"] != self.ref(inventory["id"])
                or values["she_ref"] != self.ref(she["id"])
            ):
                return (
                    "UNQUALIFIED",
                    "Exact current returned inventory and SHE/Manager references required.",
                )
            base = self.upstream.base
            expected_refs = [
                dict(
                    owner=base._data["record_id"],
                    id=base.observations["E03|" + host]["id"],
                )
                for host in ("host01", "host02")
                if "E03|" + host in base.observations
            ]
            if (
                values["host_checks"] != expected_refs
                or len(expected_refs) != 2
                or any(
                    base.result("E03|" + host, now)[0] != "PASS"
                    for host in ("host01", "host02")
                )
            ):
                return (
                    "UNQUALIFIED",
                    "Both exact current normal-Up host references required.",
                )
        ok, reason = self.comparison(row)
        return ("PASS" if ok else "FAIL"), reason

    def _inherited_gaps(self, now, transition):
        key = (now.isoformat(), transition, len(self.events), self.generation)
        cache = self.__dict__.setdefault("_inherited_assessment_cache", {})
        if key not in cache:
            snapshot = (self.upstream_ref["owner"], self.upstream_ref["id"])
            historical = getattr(self, "_ancestry_snapshot", None)
            if historical is None or historical[0] != snapshot:
                # A continuation certifies old issue/action history at creation.
                # Current freshness is separate; later actual upstream changes
                # still requalify each original receipt against its own start.
                historical = (
                    snapshot,
                    tuple(
                        ancestry_gaps(
                            self.seed, self.upstream, stamp(self._data["created_at"])
                        )
                    ),
                )
                self._ancestry_snapshot = historical
            cache[key] = (
                tuple(upstream_projection(self, now, transition=transition)["blockers"])
                + historical[1]
            )
        return list(cache[key])

    def _guest_baseline(self, row, now, projection, trail, context=None):
        values = row["values"]
        refs = [values["identity_ref"], *values["guest_refs"]]
        seed_refs = [ref for ref in refs if ref["owner"] == self.seed.owner]
        if seed_refs:
            if len(seed_refs) != len(refs) or any(
                event["kind"] in ("upstream-refresh", "reopen")
                or event["kind"] == "action"
                and event["action"] in ("migrate-test", "enter", "activate")
                for event in self.events.values()
                if event["seq"] < row["seq"]
            ):
                return (
                    "STALE",
                    "After refresh, reopen or movement collect fresh HM09–13 and HM05.",
                )
            observations = [self.seed.resolve_ref(ref, ("observe",)) for ref in refs]
            required = [
                ("LM06", None),
                ("LM07", None),
                ("LM08", None),
                ("LM09", None),
            ] + [
                ("LM10", endpoint["id"])
                for endpoint in self.template.plan["guest"]["endpoints"]
            ]
            passing = (
                lambda observation: self.seed.assess(observation, now)[0] == "PASS"
            )
        else:
            if any(ref["owner"] != self.owner for ref in refs):
                return "UNQUALIFIED", "Guest baseline references have the wrong owner."
            observations = [self.resolve_ref(ref, ("observe",)) for ref in refs]
            required = [
                ("HM09", None),
                ("HM10", None),
                ("HM11", None),
                ("HM12", None),
            ] + [
                ("HM13", endpoint["id"])
                for endpoint in self.template.plan["guest"]["endpoints"]
            ]
            passing = (
                lambda observation: self._assess(
                    observation, now, projection, trail, context=context
                )[0]
                == "PASS"
            )
        if len(observations) != len(required) or any(
            ref not in row["dependency_refs"] for ref in refs
        ):
            return (
                "UNQUALIFIED",
                "Exact complete guest baseline reference set required.",
            )
        for check, obligation in required:
            candidates = [
                observation
                for observation in observations
                if observation["check"] == check
                and (
                    obligation is None
                    or observation["values"]["endpoint_id"] == obligation
                )
            ]
            if len(candidates) != 1 or not passing(candidates[0]):
                return (
                    "UNQUALIFIED",
                    "Missing qualified current " + check + " guest obligation.",
                )
        if (
            self.resolve_ref(values["identity_ref"], external=True)["check"]
            != required[0][0]
        ):
            return (
                "UNQUALIFIED",
                "Identity reference must identify the independent current guest identity.",
            )
        return (
            "PASS",
            "Complete current guest baseline; no new creation or boot invented.",
        )

    def _first_samples(self, row):
        for monitor in row["values"]["monitors"]:
            ref, sample = monitor["action_ref"], monitor["first_sample"]
            state = self.action_state(ref, row["seq"])
            action = state["action"]
            if (
                action["action"] != "monitor"
                or action["scope"]["target"] != monitor["target"]
                or not self.qualified(ref, seq=row["seq"], ongoing=True)
            ):
                return (
                    "UNQUALIFIED",
                    "Both original qualified target-specific monitor starts required.",
                )
            if (
                ref not in row["dependency_refs"]
                or self.ref(state["latest"]["id"]) not in row["dependency_refs"]
            ):
                return (
                    "UNQUALIFIED",
                    "Original monitor and latest supplied report references required.",
                )
            protocol = next(
                p["protocol"]
                for p in self.plan["protocols"]
                if p["target"] == monitor["target"]
            )
            scheduled = stamp(action["started_at"]) + timedelta(
                milliseconds=(sample["index"] - 1) * protocol["interval_ms"]
            )
            observed = stamp(sample["observed_at"]) if sample["observed_at"] else None
            if (
                sample["result"] != "success"
                or sample["latency_ms"] is None
                or observed is None
                or not stamp(action["started_at"])
                <= observed
                <= stamp(row["observed_at"])
                or (
                    self.strict_clear
                    and not sampled_response_received(
                        sample, protocol, stamp(row["observed_at"])
                    )
                )
                or stamp(sample["scheduled_at"]) != scheduled
                or abs(observed - scheduled)
                > timedelta(milliseconds=protocol["uncertainty_ms"])
            ):
                return (
                    "FAIL",
                    "First positive samples must match each original qualified schedule.",
                )
        return (
            "PASS",
            "Original positive samples retained; active collection is a separate gate.",
        )

    def _probe_binding(self, row, action, report):
        scope, values = action["scope"], row["values"]
        binding = self.binding()
        if any(
            scope[key] != binding[target]
            for key, target in (
                ("vm_id", "vm_id"),
                ("boot_id", "boot_id"),
                ("source_host_id", "host_id"),
            )
        ):
            return False, "Probe belongs to another guest boot or placement."
        supplied = (
            values["storage_probe_values"]
            if row["check"] == "HM11"
            else values["endpoint_values"]
        )
        if (
            supplied["started_at"] != action["started_at"]
            or supplied["ended_at"] != report["ended_at"]
        ):
            return (
                False,
                "Guest observation must describe this exact probe execution window.",
            )
        if row["check"] == "HM11":

            if (
                supplied["disk_id"] != scope["disk_id"]
                or supplied["filesystem_uuid"] != scope["filesystem_id"]
                or PurePosixPath(supplied["file_path"]).name != scope["artifact_id"]
            ):
                return (
                    False,
                    "File probe disk/filesystem/artifact differs from reviewed scope.",
                )
        elif values["endpoint_id"] != scope["endpoint_id"]:
            return False, "Endpoint probe belongs to another required endpoint."
        return True, "Exact probe scope and execution."

    def probe_failed(self, action):
        """Retain failed postchecks of this execution without recursive assessment."""
        if action["action"] not in ("file-probe", "endpoint-probe"):
            return False
        ref = self.ref(action["id"])
        for row in self.observations.values():
            if (
                row["check"] not in ("HM11", "HM13")
                or not row["values"]
                or row["values"]["probe_ref"] != ref
            ):
                continue
            if row["outcome"] == "failed":
                return True
            view = self._historical_view(row["seq"])
            report = view.action_state(ref, row["seq"])["report"]
            if (
                not view.comparison(row)[0]
                or not view._probe_binding(row, action, report)[0]
            ):
                return True
        return False

    def _entry_postcheck(self, row):
        values = row["values"]
        inventory, protection = self.current("HM02"), self.current("HM04")
        if (
            not inventory
            or not protection
            or values["inventory_ref"] != self.ref(inventory["id"])
            or values["she_ref"] != self.ref(protection["id"])
        ):
            return (
                False,
                "Exact current Maintenance inventory and protection references required.",
            )
        selected = next(
            h
            for h in inventory["values"]["hosts"]
            if h["host_id"] == self.plan["selected_host_id"]
        )
        if selected["state"] != "Maintenance" or selected["workloads"]:
            return (
                False,
                "Independently confirm the selected host is empty and in Maintenance.",
            )
        entry = self.action_state(values["entry_ref"], row["seq"])["action"]
        original_inventory = self.resolve_ref(entry["scope"]["inventory_ref"])["values"]
        movers = [
            w
            for host in original_inventory["hosts"]
            if host["host_id"] == self.plan["selected_host_id"]
            for w in host["workloads"]
        ]
        reports = [
            self.resolve_ref(ref, ("evacuation-report",))
            for ref in values["child_refs"]
        ]
        if len(reports) != len(movers) or {report["vm_id"] for report in reports} != {
            mover["vm_id"] for mover in movers
        }:
            return (
                False,
                "Exactly one latest attributed child report per entry mover is required.",
            )
        entry_state = self.action_state(values["entry_ref"], row["seq"])
        entry_end = entry_state["report"]["ended_at"]
        for report in reports:
            chain = [
                r
                for r in self.children.get(entry["id"], [])
                if r["vm_id"] == report["vm_id"] and r["seq"] < row["seq"]
            ]
            mover = next(w for w in movers if w["vm_id"] == report["vm_id"])
            if (
                not chain
                or report["id"] != chain[-1]["id"]
                or report["entry_ref"] != values["entry_ref"]
                or report["outcome"] != "succeeded"
                or report["ended_at"] is None
                or report["terminal_host_id"] != self.plan["peer_host_id"]
                or report["boot_id"] != mover["boot_id"]
                or not matches(report["operation_match"])
                or not stamp(entry["started_at"])
                <= stamp(report["started_at"])
                <= stamp(report["ended_at"])
                <= stamp(entry_end)
                or self.ref(report["id"]) not in row["dependency_refs"]
            ):
                return (
                    False,
                    "An evacuation child is incomplete, unattributed or inconsistent with its parent.",
                )
        return True, "Complete entry evacuation and independently observed Maintenance."

    def host_refs(self):
        owner = self.upstream._data["record_id"]
        result = {}
        for index, host in enumerate(self.plan["context"]["host_ids"]):
            label = "host01" if index == 0 else "host02"
            keys = dict(
                storage_refs=[
                    "SN01",
                    "SN02" if index == 0 else "SN03",
                    "P04|" + label + "|access",
                ],
                network_refs=[
                    "SN05",
                    "SN06",
                    "SN07" if index == 0 else "SN08",
                    "SN09" if index == 0 else "SN10",
                ],
            )
            result[host] = {
                field: [
                    dict(owner=owner, id=self.upstream.observations[key]["id"])
                    for key in checks
                    if key in self.upstream.observations
                ]
                for field, checks in keys.items()
            }
        return result

    def comparison(self, row):
        check, values, plan = row["check"], row["values"], self.plan
        phase = self.cycle["phase"]
        if check == "HM01":
            ok = values["seed_certificate"] == self.certificate and matches(
                values["context"], values["historical_qualification"]
            )
        elif check == "HM02":
            hosts = values["hosts"]
            expected_boots = {h["host_id"]: h["boot_id"] for h in plan["host_boots"]}
            workloads = [w for h in hosts for w in h["workloads"]]
            expected_workloads = {"test": plan["test_binding"]}
            if plan["engine"]:
                expected_workloads["engine"] = plan["engine"]
            ok = (
                matches(values["complete"])
                and len(hosts) == 2
                and {h["host_id"] for h in hosts} == set(expected_boots)
                and len(workloads) == len(expected_workloads)
                and {w["vm_id"] for w in workloads}
                == {w["vm_id"] for w in expected_workloads.values()}
                and values["spm_host_id"] in expected_boots
                and (
                    phase != "maintenance"
                    or values["spm_host_id"] == plan["peer_host_id"]
                )
            )
            for host in hosts:
                state = (
                    "Maintenance"
                    if phase == "maintenance"
                    and host["host_id"] == plan["selected_host_id"]
                    else "Up"
                )
                ok &= (
                    host["boot_id"] == expected_boots.get(host["host_id"])
                    and host["state"] == state
                )
                for workload in host["workloads"]:
                    intent = expected_workloads.get(workload["role"])
                    ok &= bool(
                        intent
                        and workload["vm_id"] == intent["vm_id"]
                        and workload["boot_id"] == intent["boot_id"]
                        and workload["host_id"]
                        == host["host_id"]
                        == self.positions.get(workload["vm_id"])
                        and workload["state"] == "Up"
                        and (
                            not (self.she_guide and self.strict_clear)
                            or host["host_id"] == plan["peer_host_id"]
                        )
                    )
        elif check == "HM03":
            expected_refs = self.host_refs()
            ok = (
                matches(
                    *(
                        values[key]
                        for key in (
                            "capacity",
                            "eligibility",
                            "path",
                            "source_qualification",
                        )
                    )
                )
                and len(values["host_checks"]) == 2
                and {h["host_id"] for h in values["host_checks"]} == set(expected_refs)
            )
            for host in values["host_checks"]:
                ok &= (
                    matches(host["management"])
                    and host["host_id"] in expected_refs
                    and all(
                        host[field] == expected_refs.get(host["host_id"], {}).get(field)
                        for field in ("storage_refs", "network_refs")
                    )
                )
        elif check == "HM04":
            ok = matches(values["manager"], values["spm"])
            engine = plan["engine"]
            if engine is None:
                ok &= (
                    values["engine"] is None
                    and values["ha"] is None
                    and values["global_mode"] is None
                )
            else:
                observed = values["engine"]
                expected_host = (
                    plan["peer_host_id"]
                    if phase in ("maintenance", "returned")
                    else self.positions.get(engine["vm_id"])
                )
                ok &= bool(
                    observed
                    and all(
                        observed[key] == engine[key] for key in ("vm_id", "boot_id")
                    )
                    and observed["host_id"] == expected_host
                    and matches(observed["health"])
                )
                ok &= (
                    values["global_mode"] is False
                    and values["ha"] is not None
                    and len(values["ha"]) == 2
                    and {h["host_id"] for h in values["ha"]}
                    == set(plan["context"]["host_ids"])
                )
                if values["ha"]:
                    ok &= all(
                        matches(h["health"])
                        and h["local_mode"]
                        == (
                            phase == "maintenance"
                            and h["host_id"] == plan["selected_host_id"]
                        )
                        for h in values["ha"]
                    )
                if self.she_guide and self.strict_clear:
                    for role, host in zip(
                        ("host01", "host02"), plan["context"]["host_ids"]
                    ):
                        report = values[role]
                        local = (
                            phase == "maintenance" and host == plan["selected_host_id"]
                        )
                        ok &= (
                            canonical_fqdn(report["client_fqdn"])
                            == canonical_fqdn(self.upstream.plan["hosts"][role]["fqdn"])
                            and report["owner"] == "host01"
                            and report["manager_vm_id"] == engine["vm_id"]
                            and report["engine_domain_id"] == engine["domain_id"]
                            and observed is not None
                            and observed["host_id"] == plan["peer_host_id"]
                            and report["portal_state"]
                            == ("Maintenance" if local else "Up")
                            and report["healthy_current"]
                            and report["local_maintenance"] == local
                            and not report["global_maintenance"]
                            and stamp(self.cycle["started_at"])
                            <= stamp(report["collected_at"])
                            <= stamp(row["observed_at"])
                        )
                    if any(
                        other["id"] != row["id"]
                        and other["check"] == check
                        and conflicting_host_reading(other, row, stamp(other["at"]))
                        for other in self.observations.values()
                    ):
                        return (
                            False,
                            "A newer or simultaneous HA reading conflicts. Recollect both named hosts.",
                        )
        elif check == "HM07":
            ok = values["state"] == "Maintenance" and matches(values["spm"])
        elif check == "HM08":
            ok = values["state"] == "Up"
        elif check == "HM09":
            ok = (
                values["binding"] == self.binding()
                and values["binding"]["boot_id"] == plan["test_binding"]["boot_id"]
                and values["state"] == "Up"
                and matches(values["identity"])
            )
        elif check in ("HM10", "HM11", "HM13"):
            tv, field = {
                "HM10": ("TV06", "storage_values"),
                "HM11": ("TV07", "storage_probe_values"),
                "HM13": ("TV10", "endpoint_values"),
            }[check]
            if (
                check == "HM13"
                and values["endpoint_id"] != values[field]["endpoint_id"]
            ):
                return False, "Outer endpoint obligation differs from supplied result."
            if check == "HM10" and self.strict_clear:
                if not block_device_path(values[field]["device"]):
                    return (
                        False,
                        "HM10 needs the verified guest block device or its block-device alias.",
                    )
                original = self.seed.current("LM07")["values"]["storage_values"]
                if any(
                    values[field][key] != original[key]
                    for key in (
                        "disk_id",
                        "domain_id",
                        "serial",
                        "filesystem_uuid",
                        "mount",
                        "filesystem_type",
                    )
                ):
                    return (
                        False,
                        "Guest disk, domain, serial, mount or filesystem differs from the migrated boot disk mapping.",
                    )
            return guest_compare(
                self, tv, values[field], self.binding(), row["observed_at"]
            )
        elif check == "HM12":
            questions = self.template.plan["guest"]["dns_questions"]
            ok = guest_compare(
                self,
                "TV08",
                values["network_values"],
                self.binding(),
                row["observed_at"],
            )[0]
            ok &= len(values["dns_values"]) == len(questions) and {
                q["question_id"] for q in values["dns_values"]
            } == {q["id"] for q in questions}
            ok &= all(
                guest_compare(
                    self, "TV09", question, self.binding(), row["observed_at"]
                )[0]
                for question in values["dns_values"]
            )
        else:
            ok = False
        return bool(ok), (
            "Exact supplied maintenance facts agree."
            if ok
            else "Identity, boot, phase, mapping, workload or supplied comparison differs."
        )

    def requirements(self, action, scope, now, recovery=None):
        projection = None
        if action == "activate" and self.normal_return_allowed(now):
            projection = "normal-return"
        checks = {
            "monitor": ("HM01", "HM02", "HM03", "HM04", "HM05"),
            "migrate-test": ("HM01", "HM02", "HM03", "HM04", "HM05", "HM06"),
            "enter": ("HM01", "HM02", "HM03", "HM04", "HM05", "HM06"),
            "activate": ("HM01", "HM02", "HM03", "HM04", "HM07"),
            "file-probe": ("HM01", "HM02", "HM03", "HM04", "HM09", "HM10"),
            "endpoint-probe": ("HM01", "HM02", "HM03", "HM04", "HM09", "HM12"),
        }[action]
        if self.strict_clear and action == "monitor" and scope["target"] == "test":
            checks = (*checks, "HM12")
        refs = []
        for check in checks:
            row = self.current(check)
            if action == "activate" and check == "HM07":
                require(
                    row is not None and row["cycle_ref"] == self.cycle_ref,
                    "Collect fresh maintenance HM07 in the current cycle before Activate.",
                )
            result = self.assess(
                row, now, projection, recovery=recovery, scope=scope, action=action
            )
            require(result["status"] == "PASS", check + ": " + result["reason"])
            if self.strict_clear and action == "monitor" and check == "HM12":
                require(
                    self.protocol_for("test")["protocol"]["interface"]
                    == row["values"]["network_values"]["interface"],
                    "Guest monitor interface must match fresh HM12 for this guest and boot.",
                )
            refs.append(self.ref(row["id"]))
        if projection == "normal-return":
            loss = self.return_loss_state(now)
            require(
                loss["valid"]
                and self.return_facts_after_loss(refs, loss["loss_boundary"], now),
                "Recollect HM01–04 and HM07 after monitoring loss before reviewing Activate.",
            )
        require(
            scope["inventory_ref"] == self.ref(self.current("HM02")["id"]),
            "Action scope must freeze current complete inventory.",
        )
        if action == "monitor":
            require(
                manager_target_matches(self, self.plan["manager_target"], now),
                "Manager target needs intended Engine ID and exact current trusted portal.",
            )
        return refs

    def coverage_assessment(self, row, now):
        values = row["values"]
        if self.continuity_broken:
            return (
                "FAIL",
                "Retained reboot, unexpected movement or identity loss prevents continuity.",
            )
        cutoff = stamp(values["cutoff_at"])
        refs = values["postreturn_refs"]
        observations = [self.resolve_ref(ref, ("observe",)) for ref in refs]
        if any(
            self._changed(observation, historical=True) for observation in observations
        ):
            return (
                "UNQUALIFIED",
                "Later-known effective change disqualifies an original postreturn fact.",
            )
        required = [
            ("HM08", None),
            ("HM09", None),
            ("HM10", None),
            ("HM11", None),
            ("HM12", None),
        ] + [
            ("HM13", endpoint["id"])
            for endpoint in self.template.plan["guest"]["endpoints"]
        ]
        if (
            len(refs) != len(required)
            or len({(ref["owner"], ref["id"]) for ref in refs}) != len(refs)
            or any(
                r["seq"] >= row["seq"] or self.observation_phase(r) != "returned"
                for r in observations
            )
        ):
            return (
                "UNQUALIFIED",
                "Freeze the exact original returned HM08–13 observation set.",
            )
        if cutoff != max(
            stamp(r["observed_at"]) for r in observations
        ) or cutoff > stamp(row["observed_at"]):
            return (
                "FAIL",
                "Coverage cutoff must equal the latest original postreturn collection.",
            )
        view = self._historical_view(max(r["seq"] for r in observations))
        upstream_cutoff = len(view.upstream._data["storage_networking"]["events"])
        if any(
            change["sequence"] > upstream_cutoff
            and (
                change["effective_at"] is None
                or stamp(change["effective_at"]) <= cutoff
            )
            for change in self.upstream.changes
        ):
            # Every original postreturn row consumes the current infrastructure
            # gate. Replay its exact prefix, but do not hide a subsequently
            # supplied change that already applied at that frozen cutoff.
            return (
                "UNQUALIFIED",
                "Later-known upstream change disqualifies facts at the frozen cutoff.",
            )
        for check, obligation in required:
            found = [
                r
                for r in observations
                if r["check"] == check
                and (obligation is None or r["values"]["endpoint_id"] == obligation)
            ]
            if len(found) != 1 or view.assess(found[0], cutoff)["status"] != "PASS":
                return (
                    "UNQUALIFIED",
                    "Original postreturn obligation did not qualify at the frozen cutoff.",
                )
        first = self.current("HM06")
        if (
            not first
            or self.assess(first, now)["status"] != "PASS"
            or self.ref(first["id"]) not in row["dependency_refs"]
        ):
            return "UNQUALIFIED", "Qualified original HM06 required."
        mutations = [
            a for a in self.actions.values() if a["action"] in ("migrate-test", "enter")
        ]
        activations = [a for a in self.actions.values() if a["action"] == "activate"]
        if (
            not mutations
            or len(activations) != 1
            or any(
                not self.qualified(self.ref(a["id"]))
                for a in [*mutations, *activations]
            )
        ):
            return (
                "UNQUALIFIED",
                "Qualified original evacuation, entry and completed normal return required.",
            )
        activation = activations[0]
        return_end = self.action_state(self.ref(activation["id"]))["report"]["ended_at"]
        first_mutation = min(a["started_at"] for a in mutations)
        failures = 0
        for coverage in values["coverage"]:
            ref = coverage["action_ref"]
            state = self.action_state(ref, row["seq"])
            action, report = state["action"], state["report"]
            baseline = next(
                (
                    m
                    for m in first["values"]["monitors"]
                    if m["target"] == coverage["target"]
                ),
                None,
            )
            if (
                baseline is None
                or baseline["action_ref"] != ref
                or action["action"] != "monitor"
                or action["scope"]["target"] != coverage["target"]
                or not self.qualified(ref, seq=row["seq"])
                or self.action_state(ref)["conflicts"]
                or report["ended_at"] != coverage["ended_at"]
                or not matches(coverage["comparison"])
                or ref not in row["dependency_refs"]
                or self.ref(state["latest"]["id"]) not in row["dependency_refs"]
            ):
                return (
                    "UNQUALIFIED",
                    "Both exact original succeeded monitor reports and matched clocks required.",
                )
            protocol = next(
                p["protocol"]
                for p in self.plan["protocols"]
                if p["target"] == coverage["target"]
            )
            if self.strict_clear and any(
                reading["result"] == "success"
                and not sampled_response_received(
                    reading,
                    protocol,
                    stamp(coverage["ended_at"]),
                    different_clock=False,
                )
                for reading in coverage["samples"]
            ):
                return (
                    "FAIL",
                    "A claimed response lies outside its original slot or collector footer.",
                )
            metrics = coverage_metrics(
                protocol,
                action["started_at"],
                coverage["ended_at"],
                coverage["samples"],
                first_mutation,
                return_end,
                values["cutoff_at"],
            )
            sample = baseline["first_sample"]
            supplied_samples = list(self.statuses)
            supplied_samples += [
                dict(
                    monitor_ref=monitor["action_ref"],
                    latest_sample=monitor["first_sample"],
                )
                for observation in self.observations.values()
                if observation["check"] == "HM06" and observation["values"]
                for monitor in observation["values"]["monitors"]
            ]
            if (
                not metrics["covered"]
                or sample["index"] > len(coverage["samples"])
                or coverage["samples"][sample["index"] - 1] != sample
                or not retained_samples_match(
                    supplied_samples, ref, coverage["samples"]
                )
            ):
                return (
                    "FAIL",
                    "Missing tail, changed retained sample, clock uncertainty or incomplete frozen coverage.",
                )
            failures += metrics["failures"]
            for prior in self.observations.values():
                if (
                    prior["check"] != "HM14"
                    or not prior["values"]
                    or prior["seq"] >= row["seq"]
                ):
                    continue
                old = next(
                    (c for c in prior["values"]["coverage"] if c["action_ref"] == ref),
                    None,
                )
                if old and (
                    old != coverage
                    or prior["values"]["postreturn_refs"] != refs
                    or prior["values"]["cutoff_at"] != values["cutoff_at"]
                ):
                    return (
                        "FAIL",
                        "Original coverage, sample facts and postreturn cutoff cannot be replaced.",
                    )
                if prior["outcome"] == "failed":
                    return (
                        "FAIL",
                        "Retained failed coverage cannot be erased by later health.",
                    )
        return "PASS", (
            "Bounded coverage with observed interruptions."
            if failures
            else "Bounded supplied coverage; no zero-downtime guarantee."
        )

    def summary(self, now=None):
        now = now or utcnow()
        checks = [
            "HM01",
            "HM02",
            "HM03",
            "HM04",
            "HM06",
            "HM07",
            "HM08",
            "HM09",
            "HM10",
            "HM11",
            "HM12",
        ]
        rows = [dict(self.result(check, now=now), check=check) for check in checks]
        rows += [
            dict(
                self.result("HM13", endpoint["id"], now), check="HM13/" + endpoint["id"]
            )
            for endpoint in self.template.plan["guest"]["endpoints"]
        ]
        rows.append(dict(self.result("HM14", now=now), check="HM14"))
        blockers = [
            row["check"] + ": " + row["status"] + " — " + row["reason"]
            for row in rows
            if row["status"] != "PASS"
        ]
        blockers += self.history_blockers(now)
        if not self.cycle or self.cycle["phase"] != "returned":
            blockers.append("Normal returned phase and fresh postchecks required.")
        if self.continuity_broken:
            blockers.append("Original boot or placement continuity was lost.")
        if getattr(self, "pending", False):
            blockers.append("Record or discard pending edits.")
        origins = self.origins()
        practice = (
            bool(origins - {"administrator", "administrator-supplied"}) or not origins
        )
        satisfied = not blockers
        returned = self.cycle and self.cycle["phase"] == "returned"
        label = (
            "Host maintenance evidence complete — bounded supplied evidence"
            if satisfied
            else (
                "Returned; continuity evidence incomplete"
                if returned
                else "Host maintenance evidence incomplete"
            )
        )
        if practice:
            label += " — Practice only"
        return dict(
            satisfied=satisfied,
            complete=satisfied and not practice,
            practice_only=practice,
            label=label,
            state=label,
            blockers=blockers,
            rows=rows,
            results=[(r["check"], r["status"], r["reason"]) for r in rows],
            pending=["Customer handoff and scripts", "Real deployment validation"],
            provenance=(
                "Synthetic or mixed — Practice only"
                if practice
                else "Administrator-supplied"
            ),
            limits="One selected-host cycle; undisclosed external actions cannot be detected. Sampling cannot prove zero downtime or full PoC acceptance.",
        )
