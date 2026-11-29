"""Historical action qualification; nothing here executes a native operation."""

from copy import deepcopy
from datetime import timedelta

from preparation_model import require
from readiness_model import stamp
from live_migration_operations import (
    conflicting_host_reading,
    host_observation_values,
    report_conflict,
    terminal,
)
from host_maintenance_catalog import SCOPE, validate
from host_maintenance_adapters import sampled_response_received

MUTATIONS = ("migrate-test", "enter", "activate")
PROBES = ("file-probe", "endpoint-probe")


def scoped_effects(action, report, she):
    """An execution cannot hide an extra mutation inside a known effect kind."""
    name, scope = action["action"], action["scope"]
    for effect in report["effects"]:
        if name in PROBES or name == "monitor":
            return False
        if name == "migrate-test":
            expected = ("placement", scope["vm_id"], scope["destination_host_id"])
            if (effect["kind"], effect["resource_id"], effect["value"]) != expected:
                return False
        elif name in ("enter", "activate"):
            allowed = {
                (
                    "host-mode",
                    scope["selected_host_id"],
                    "Maintenance" if name == "enter" else "Up",
                )
            }
            if she:
                allowed.add(
                    (
                        "local-ha",
                        scope["selected_host_id"],
                        "true" if name == "enter" else "false",
                    )
                )
            if (effect["kind"], effect["resource_id"], effect["value"]) not in allowed:
                return False
    return True


class Operations:
    def action_refs(self, action):
        return [
            self.ref(a["id"]) for a in self.actions.values() if a["action"] == action
        ]

    def action_state(self, ref, seq=None):
        action = self.resolve_ref(ref, ("action",))
        limit = len(self.events) + 1 if seq is None else seq
        require(action["seq"] <= limit, "Action is after requested cutoff.")
        reports = [r for r in self.reports[action["id"]] if r["seq"] <= limit]
        report, conflicts = action, []
        if report_conflict(action, dict(action, operation_match={"result": "match"})):
            conflicts.append("Contradictory facts in the initial execution report.")
        if not scoped_effects(action, action, bool(self.plan and self.plan["engine"])):
            conflicts.append("Execution has effects outside its reviewed action scope.")
        for new in reports[1:]:
            conflict = report_conflict(report, new)
            if not scoped_effects(action, new, bool(self.plan and self.plan["engine"])):
                conflict = "Execution has effects outside its reviewed action scope."
            if conflict:
                conflicts.append((new["id"], conflict))
            elif not conflicts:
                report = new
        return dict(
            action=action,
            report=report,
            latest=reports[-1],
            reports=reports,
            outcome=report["outcome"],
            ended_at=report["ended_at"],
            conflicts=conflicts,
        )

    operation_state = action_state

    def scope_for(self, action, target=None, endpoint=None, artifact=None):
        require(self.plan is not None, "Record a plan first.")
        inventory = self.current("HM02")
        require(inventory is not None, "Current inventory required.")
        scope = {k: None for k in SCOPE}
        scope.update(
            selected_host_id=self.plan["selected_host_id"],
            peer_host_id=self.plan["peer_host_id"],
            target="host" if action in ("enter", "activate") else target or "test",
            inventory_ref=self.ref(inventory["id"]),
        )
        binding = self.binding()
        if scope["target"] == "test":
            scope.update(
                vm_id=binding["vm_id"],
                boot_id=binding["boot_id"],
                source_host_id=binding["host_id"],
            )
        if action == "monitor":
            scope["protocol_target"] = scope["target"]
        elif action == "migrate-test":
            scope["destination_host_id"] = self.plan["peer_host_id"]
        elif action == "file-probe":
            row = self.current("HM10")
            storage = ((row or {}).get("values") or {}).get("storage_values", {})
            scope.update(
                disk_id=binding["disks"][0]["disk_id"],
                filesystem_id=storage.get("filesystem_uuid"),
                artifact_id=artifact,
            )
        elif action == "endpoint-probe":
            scope["endpoint_id"] = endpoint
        validate(scope, SCOPE)
        return scope

    def protocol_for(self, target, plan=None):
        return next(
            r for r in (plan or self.plan)["protocols"] if r["target"] == target
        )

    def monitor_deadline(self, ref):
        a = self.resolve_ref(ref, ("action",))
        plan = self.resolve_ref(self.resolve_ref(a["receipt_ref"])["plan_ref"])
        protocol = self.protocol_for(a["scope"]["target"], plan)["protocol"]
        budget = min(
            protocol["max_duration_ms"],
            (protocol["max_samples"] - 1) * protocol["interval_ms"],
        )
        return stamp(a["started_at"]) + timedelta(
            milliseconds=budget - protocol["uncertainty_ms"]
        )

    def monitor_status_refs(self, now):
        result = []
        for target in ("test", "manager"):
            actions = [
                a
                for a in self.actions.values()
                if a["action"] == "monitor" and a["scope"]["target"] == target
            ]
            if len(actions) != 1:
                return []
            rows = [
                r
                for r in self.statuses
                if r["monitor_ref"] == self.ref(actions[0]["id"])
                and stamp(r["at"]) <= now
            ]
            if not rows:
                return []
            result.append(self.ref(max(rows, key=lambda r: r["seq"])["id"]))
        return result

    def monitor_status_horizon(self, status):
        a = self.resolve_ref(status["monitor_ref"], ("action",))
        plan = self.resolve_ref(self.resolve_ref(a["receipt_ref"])["plan_ref"])
        row = self.protocol_for(a["scope"]["target"], plan)
        return min(
            self.monitor_deadline(status["monitor_ref"]),
            stamp(status["observed_at"])
            + timedelta(
                milliseconds=row["status_horizon_ms"]
                - row["protocol"]["uncertainty_ms"]
            ),
        )

    def monitor_available(self, ref, now, status_ref=None):
        a = self.resolve_ref(ref, ("action",))
        if a["action"] != "monitor" or a["receipt_ref"] is None:
            return False
        available = max(
            (r["seq"] for r in self.events.values() if stamp(r["at"]) <= now), default=0
        )
        if a["seq"] > available:
            return False
        state = self.action_state(ref, available)
        final = self.action_state(ref)
        if (
            state["report"]["ended_at"] is not None
            or state["report"]["outcome"] != "partial"
        ):
            return False
        if not self.qualified(ref, available, ongoing=True) or final["conflicts"]:
            return False
        # Late reports retain their actual stop time; unknown stop cannot prove availability.
        end = final["report"]["ended_at"]
        if end is not None and stamp(end) <= now:
            return False
        if (
            final["report"]["outcome"] in ("failed", "unknown", "cancelled")
            and end is None
        ):
            return False
        for observed in self.statuses:
            if (
                observed["monitor_ref"] != ref
                or observed["collector_state"] == "active"
            ):
                continue
            # A late status is evidence of an actual loss, not merely a newer
            # UI entry. Without an authoritative end its onset is unknown.
            if (
                end is None
                or stamp(end) <= now
                or stamp(observed["observed_at"]) <= now
            ):
                return False
        statuses = [
            r
            for r in self.statuses
            if r["monitor_ref"] == ref and r["seq"] <= available
        ]
        if not statuses:
            return False
        latest = max(statuses, key=lambda r: r["seq"])
        if status_ref is not None:
            frozen = self.resolve_ref(status_ref, ("monitor-status",))
            if frozen["monitor_ref"] != ref or frozen["seq"] > available:
                return False
            # A later active report never renews the frozen receipt's horizon.
            status = frozen
        else:
            status = latest
        if (
            latest["collector_state"] != "active"
            or status["collector_state"] != "active"
        ):
            return False
        if (
            latest["latest_sample"] is None
            or latest["latest_sample"]["result"] != "success"
        ):
            return False
        losses = [
            r
            for r in self.statuses
            if r["monitor_ref"] == ref
            and r["latest_sample"] is not None
            and r["latest_sample"]["result"] != "success"
            and stamp(r["observed_at"]) <= now
        ]
        if losses:
            boundary = max(stamp(r["observed_at"]) for r in losses)
            view = (
                self.historical_view(available)
                if available < len(self.events)
                else self
            )
            for check in ("HM04", "HM05"):
                current = view.current(check)
                if (
                    not current
                    or not boundary < stamp(current["observed_at"]) <= now
                    or stamp(current["at"]) > now
                ):
                    return False
        sample = status["latest_sample"]
        if (
            sample is None
            or sample["result"] != "success"
            or sample["observed_at"] is None
        ):
            return False
        protocol = self.protocol_for(a["scope"]["target"])["protocol"]
        if self.strict_clear and not all(
            sampled_response_received(
                r["latest_sample"], protocol, stamp(r["observed_at"])
            )
            for r in (status, latest)
        ):
            return False
        observed = stamp(sample["observed_at"])
        return bool(
            stamp(a["started_at"])
            <= observed
            <= stamp(status["observed_at"])
            <= stamp(status["at"])
            <= now
            < self.monitor_status_horizon(status)
            and (stamp(status["observed_at"]) - observed).total_seconds() * 1000
            <= protocol["interval_ms"] + protocol["uncertainty_ms"]
        )

    def _monitor_status(self, e, at):
        a = self.resolve_ref(e["monitor_ref"], ("action",))
        require(a["action"] == "monitor", "Status must identify an original monitor.")
        require(
            stamp(a["started_at"]) <= stamp(e["observed_at"]) <= at,
            "Status outside monitor/supply window.",
        )
        sample = e["latest_sample"]
        if sample:
            protocol = self.protocol_for(a["scope"]["target"])["protocol"]
            scheduled = stamp(a["started_at"]) + timedelta(
                milliseconds=(sample["index"] - 1) * protocol["interval_ms"]
            )
            require(
                sample["index"] <= protocol["max_samples"]
                and stamp(sample["scheduled_at"]) == scheduled,
                "Status sample differs from the original schedule.",
            )
            require(
                scheduled <= stamp(e["observed_at"]), "Future scheduled status sample."
            )
        self.statuses.append(e)

    def gate(self, action, scope, now, recovery=None):
        gaps = []
        if (
            not self.plan
            or not self.cycle
            or self.needs_cycle
            or now >= stamp(self.horizon())
        ):
            return ["A fresh current phase cycle is required."]
        try:
            expected = self.scope_for(
                action, scope["target"], scope["endpoint_id"], scope["artifact_id"]
            )
            if scope != expected:
                gaps.append("Scope differs from current exact inventory and binding.")
            self.requirements(action, scope, now, recovery=recovery)
        except (ValueError, KeyError) as exc:
            gaps.append(str(exc))
        projection = (
            "normal-return"
            if action == "activate" and self.normal_return_allowed(now)
            else None
        )
        gaps += self.history_blockers(now, recovery, scope, action, projection)
        if self.retained_attempts:
            gaps.append("Known earlier lineage attempt must be reopened.")
        if self.continuity_broken:
            gaps.append("Original boot or placement continuity is broken.")
        if action in MUTATIONS and self.action_refs(action):
            gaps.append("This bounded action has already been attempted.")
        if action == "monitor":
            if scope["target"] not in ("test", "manager"):
                gaps.append("Monitor target must be test or manager.")
            if any(
                a["action"] in MUTATIONS
                or a["action"] == "monitor"
                and a["scope"]["target"] == scope["target"]
                for a in self.actions.values()
            ):
                gaps.append("Each original monitor starts once before any mutation.")
        if action in ("migrate-test", "enter"):
            refs = self.monitor_status_refs(now)
            if len(refs) != 2 or not all(
                self.monitor_available(self.resolve_ref(r)["monitor_ref"], now, r)
                for r in refs
            ):
                gaps.append(
                    "Both original monitors need current qualified active status."
                )
            if any(state != "Up" for state in self.host_states.values()):
                gaps.append("Both intended hosts must be Up before evacuation/entry.")
        if action == "enter" and not self.first_responses_received(now):
            gaps.append(
                "Both first successful responses must have arrived before entry review, allowing for clock uncertainty."
            )
        if action == "migrate-test" and (
            self.plan["route"] != "manual"
            or self.action_refs("enter")
            or self.binding()["host_id"] != self.plan["selected_host_id"]
        ):
            gaps.append(
                "Manual evacuation requires the actual selected source before entry."
            )
        if action == "enter" and self.plan["route"] == "manual":
            moves = self.action_refs("migrate-test")
            if (
                len(moves) != 1
                or not self.qualified(moves[0])
                or self.binding()["host_id"] != self.plan["peer_host_id"]
            ):
                gaps.append(
                    "Complete the separately qualified manual move and refresh destination evidence."
                )
        if action == "activate":
            entries = self.action_refs("enter")
            if (
                len(entries) != 1
                or not self.qualified(entries[0])
                or self.host_states[self.plan["selected_host_id"]] != "Maintenance"
            ):
                gaps.append(
                    "Normal Activate requires qualified completed entry and actual Maintenance."
                )
        if action in PROBES:
            if self.cycle["phase"] == "maintenance" or any(
                self.action_state(r)["outcome"] != "succeeded"
                for kind in MUTATIONS
                for r in self.action_refs(kind)
            ):
                gaps.append(
                    "Probe only before mutations or after completed evacuation/return."
                )
            if action == "file-probe" and any(
                a["scope"]["artifact_id"] == scope["artifact_id"]
                for a in self.actions.values()
            ):
                gaps.append("Use a new bounded probe artifact.")
            if action == "endpoint-probe" and scope["endpoint_id"] not in {
                e["id"] for e in self.template.plan["guest"]["endpoints"]
            }:
                gaps.append("Endpoint is outside original GuestIntent.")
        return list(dict.fromkeys(gaps))

    def first_responses_received(self, at):
        if not self.strict_clear:
            return True
        row = self.current("HM06")
        if not row or not row["values"]:
            return False
        observed = stamp(row["observed_at"])
        lead_ms = (at - observed).total_seconds() * 1000
        for monitor in row["values"]["monitors"]:
            protocol = self.protocol_for(monitor["target"])["protocol"]
            if lead_ms <= protocol["uncertainty_ms"] or not sampled_response_received(
                monitor["first_sample"], protocol, observed
            ):
                return False
        return True

    def review_horizon(self, action, scope=None, now=None):
        end = stamp(self.horizon())
        if action in ("migrate-test", "enter"):
            refs = self.monitor_status_refs(
                now or stamp(next(reversed(self.events.values()))["at"])
            )
            require(len(refs) == 2, "Both monitor statuses required.")
            end = min(
                end, *(self.monitor_status_horizon(self.resolve_ref(r)) for r in refs)
            )
        return end.isoformat()

    def review(self, action, scope, now, origin="administrator", recovery=None):
        gaps = self.gate(action, scope, now, recovery)
        require(not gaps, "; ".join(gaps))
        return self.append(
            "review",
            dict(
                action=action,
                plan_ref=self.plan_ref,
                cycle_ref=self.cycle_ref,
                scope=scope,
                prerequisite_refs=self.requirements(
                    action, scope, now, recovery=recovery
                ),
                monitor_status_refs=(
                    self.monitor_status_refs(now)
                    if action in ("migrate-test", "enter")
                    else []
                ),
                recovery_of=recovery,
                reviewed_at=now.isoformat(),
                expires_at=self.review_horizon(action, scope, now),
                reviewer="Administrator",
                rationale="Reviewed supplied prerequisites for this exact native action.",
            ),
            origin,
            now,
        )

    def _review(self, e, at):
        require(
            e["plan_ref"] == self.plan_ref and e["cycle_ref"] == self.cycle_ref,
            "Review needs current plan/cycle.",
        )
        reviewed = stamp(e["reviewed_at"])
        require(
            reviewed
            <= at
            < stamp(e["expires_at"])
            <= stamp(self.review_horizon(e["action"], e["scope"], reviewed)),
            "Review exceeds its dependency/status horizon.",
        )
        for ref in e["prerequisite_refs"] + e["monitor_status_refs"]:
            require(
                stamp(
                    self.resolve_ref(ref, external=True).get(
                        "at", self._data["created_at"]
                    )
                )
                <= reviewed,
                "Review cannot use evidence supplied after its actual time.",
            )
        if not getattr(self, "_trusted_prefix", False):
            gaps = self.gate(e["action"], e["scope"], reviewed, e["recovery_of"])
            require(not gaps, "; ".join(gaps))
            require(
                e["prerequisite_refs"]
                == self.requirements(
                    e["action"], e["scope"], reviewed, recovery=e["recovery_of"]
                ),
                "Review must freeze exactly the qualified prerequisite references.",
            )
            require(
                e["monitor_status_refs"]
                == (
                    self.monitor_status_refs(reviewed)
                    if e["action"] in ("migrate-test", "enter")
                    else []
                ),
                "Review must freeze both current original monitor statuses.",
            )
        self.receipts[e["id"]] = e

    def _operation(self, e, at):
        if e["kind"] == "action":
            require(
                all(a["request_id"] != e["request_id"] for a in self.actions.values()),
                "Duplicate native request identity.",
            )
            if e["receipt_ref"]:
                self.resolve_ref(e["receipt_ref"], ("review",))
            self.resolve_ref(e["scope"]["inventory_ref"], ("observe",))
            action = e
            self.actions[e["id"]] = e
            self.reports[e["id"]] = []
            if e["action"] in MUTATIONS:
                self.generation += 1
                self.needs_cycle = True
        else:
            action = self.resolve_ref(e["action_ref"], ("action",))
            reports = self.reports[action["id"]]
            require(
                e["previous_report_ref"] == self.ref(reports[-1]["id"]),
                "Progress must link latest report of this execution.",
            )
            require(
                stamp(reports[-1].get("reported_at", reports[-1]["at"]))
                <= stamp(e["reported_at"])
                <= at,
                "Nonmonotonic report time.",
            )
        start = stamp(action["started_at"])
        supply = stamp(e.get("reported_at", e["at"]))
        require(
            start <= supply
            and (e["ended_at"] is None or start <= stamp(e["ended_at"]) <= supply),
            "Operation times outside actual window.",
        )
        require(
            not terminal(e) or e["ended_at"] is not None,
            "Terminal report needs actual end.",
        )
        for effect in e["effects"]:
            require(
                start <= stamp(effect["observed_at"]) <= supply
                and (
                    effect["effective_at"] is None
                    or start
                    <= stamp(effect["effective_at"])
                    <= stamp(effect["observed_at"])
                ),
                "Effect outside execution/report window.",
            )
            if e["ended_at"] is not None and effect["effective_at"] is not None:
                require(
                    stamp(effect["effective_at"]) <= stamp(e["ended_at"]),
                    "Execution effect follows actual end.",
                )
            self._effect(effect)
        self.reports[action["id"]].append(e)

    def _effect(self, effect):
        key = (
            effect["kind"],
            effect["resource_id"],
            effect["effective_at"],
            effect["value"],
        )
        if key in self.effects_seen:
            return
        self.effects_seen.add(key)
        self.generation += 1
        self.needs_cycle = True
        kind, resource, value = effect["kind"], effect["resource_id"], effect["value"]
        if effect["effective_at"] is None or kind in (
            "boot",
            "storage",
            "network",
            "unknown",
        ):
            self.continuity_broken = True
        if kind == "placement":
            if self.plan and (
                resource not in self.positions or value != self.plan["peer_host_id"]
            ):
                self.continuity_broken = True
            if effect["effective_at"] is not None and stamp(
                effect["effective_at"]
            ) >= self.position_times.get(resource, stamp(self._data["created_at"])):
                self.positions[resource] = value
                self.position_times[resource] = stamp(effect["effective_at"])
        if kind == "host-mode":
            if effect["effective_at"] is not None and stamp(
                effect["effective_at"]
            ) >= self.host_state_times.get(resource, stamp(self._data["created_at"])):
                self.host_states[resource] = value
                self.host_state_times[resource] = stamp(effect["effective_at"])

    def _evacuation_report(self, e, at):
        entry = self.resolve_ref(e["entry_ref"], ("action",))
        require(
            entry["action"] == "enter", "Evacuation belongs to one entry execution."
        )
        chain = self.children.setdefault(entry["id"], [])
        previous = [r for r in chain if r["vm_id"] == e["vm_id"]]
        require(
            e["previous_report_ref"]
            == (self.ref(previous[-1]["id"]) if previous else None),
            "Child progress must link its latest exact report.",
        )
        start = stamp(e["started_at"])
        require(
            stamp(entry["started_at"]) <= start <= at,
            "Child starts outside entry window.",
        )
        require(
            not terminal(e) or e["ended_at"] is not None,
            "Terminal child requires actual end.",
        )
        if e["ended_at"]:
            require(start <= stamp(e["ended_at"]) <= at, "Invalid child end time.")
        for effect in e["effects"]:
            require(
                start <= stamp(effect["observed_at"]) <= at
                and (
                    effect["effective_at"] is None
                    or start
                    <= stamp(effect["effective_at"])
                    <= stamp(effect["observed_at"])
                ),
                "Child effect outside actual window.",
            )
            self._effect(effect)
        chain.append(e)

    def expected_movers(self, entry):
        inventory = self.resolve_ref(entry["scope"]["inventory_ref"], ("observe",))
        if inventory["check"] != "HM02" or not inventory["values"]:
            return {}
        return {
            w["vm_id"]: w
            for host in inventory["values"]["hosts"]
            if host["host_id"] == self.plan["selected_host_id"]
            for w in host["workloads"]
        }

    def child_state(self, entry_ref, vm_id, seq=None):
        entry = self.resolve_ref(entry_ref, ("action",))
        limit = seq if seq is not None else len(self.events) + 1
        rows = [
            r
            for r in self.children.get(entry["id"], [])
            if r["vm_id"] == vm_id and r["seq"] <= limit
        ]
        if not rows:
            return dict(
                report=None,
                latest=None,
                conflicts=["Missing attributed child."],
                reports=[],
            )
        report, conflicts = rows[0], []
        for row in rows[1:]:
            if any(
                report[k] is not None and report[k] != row[k]
                for k in (
                    "native_operation_id",
                    "started_at",
                    "ended_at",
                    "terminal_host_id",
                    "boot_id",
                )
            ):
                conflicts.append("Known child identity/time changed.")
            if terminal(report) and report["outcome"] != row["outcome"]:
                conflicts.append("Conflicting child terminal.")
            if any(effect not in row["effects"] for effect in report["effects"]):
                conflicts.append("Known child effect removed.")
            report = row
        return dict(report=report, latest=rows[-1], conflicts=conflicts, reports=rows)

    def evacuation_qualified(self, ref, seq=None):
        state = self.action_state(ref, seq)
        entry, end = state["action"], state["report"]["ended_at"]
        if end is None:
            return False
        expected = self.expected_movers(entry)
        rows = [
            r
            for r in self.children.get(entry["id"], [])
            if seq is None or r["seq"] <= seq
        ]
        if {r["vm_id"] for r in rows} != set(expected):
            return False
        native_ids = []
        for vm, workload in expected.items():
            child = self.child_state(ref, vm, seq)
            row = child["report"]
            if (
                child["conflicts"]
                or row is None
                or row["outcome"] != "succeeded"
                or row["operation_match"]["result"] != "match"
            ):
                return False
            if (
                row["ended_at"] is None
                or stamp(row["ended_at"]) > stamp(end)
                or row["boot_id"] != workload["boot_id"]
                or row["terminal_host_id"] != self.plan["peer_host_id"]
            ):
                return False
            if any(
                e["effective_at"] is None
                or e["kind"] != "placement"
                or e["resource_id"] != vm
                or e["value"] != self.plan["peer_host_id"]
                or stamp(e["effective_at"]) > stamp(row["ended_at"])
                for e in row["effects"]
            ):
                return False
            if not any(
                e["kind"] == "placement"
                and e["resource_id"] == vm
                and e["value"] == row["terminal_host_id"]
                and e["effective_at"] is not None
                and stamp(e["effective_at"]) <= stamp(row["ended_at"])
                for e in row["effects"]
            ):
                return False
            if row["native_operation_id"]:
                native_ids.append(row["native_operation_id"])
        return len(native_ids) == len(set(native_ids))

    def valid_at_start(self, action):
        if action["receipt_ref"] is None:
            return False
        r = self.resolve_ref(action["receipt_ref"], ("review",))
        start = stamp(action["started_at"])
        if not (
            r["action"] == action["action"]
            and r["scope"] == action["scope"]
            and r["seq"] < action["seq"]
            and stamp(r["reviewed_at"])
            <= stamp(r["at"])
            <= start
            < stamp(r["expires_at"])
        ):
            return False
        for event in self.events.values():
            if event["seq"] <= r["seq"] or event["id"] == action["id"]:
                continue
            if (
                event["kind"] in ("reopen", "plan", "cycle")
                and stamp(event["at"]) <= start
            ):
                return False
            if event["kind"] == "change" and (
                event["effective_at"] is None or stamp(event["effective_at"]) <= start
            ):
                return False
            if (
                event["kind"] == "issue"
                and event["blocking"]
                and stamp(event["at"]) <= start
            ):
                return False
            if event["kind"] == "observe":
                dependencies = [
                    self.resolve_ref(ref)
                    for ref in r["prerequisite_refs"]
                    if ref["owner"] == self.owner
                ]
                originals = [
                    row for row in dependencies if row.get("check") == event["check"]
                ]
                timed_ha = (
                    self.she_guide and self.strict_clear and event["check"] == "HM04"
                )
                if timed_ha and any(
                    conflicting_host_reading(event, row, start) for row in originals
                ):
                    return False
                if stamp(event["observed_at"]) <= start and any(
                    (
                        host_observation_values(row) != host_observation_values(event)
                        if timed_ha
                        else row["values"] != event["values"]
                    )
                    or row["outcome"] != event["outcome"]
                    for row in originals
                ):
                    return False
            if (
                event["kind"] == "action"
                and event["action"] != "monitor"
                and stamp(event["started_at"]) <= start
            ):
                return False
            if event["kind"] in ("action", "action-progress", "evacuation-report"):
                original = (
                    event
                    if event["kind"] == "action"
                    else self.resolve_ref(
                        event["action_ref"]
                        if event["kind"] == "action-progress"
                        else event["entry_ref"]
                    )
                )
                if original["id"] == action["id"]:
                    continue
                for effect in event["effects"]:
                    if (
                        effect["effective_at"] is None
                        or stamp(effect["effective_at"]) <= start
                    ):
                        # Later corroboration of effects already in the review is harmless.
                        old_effects = [
                            x
                            for old in self.events.values()
                            if old["seq"] <= r["seq"]
                            for x in old.get("effects", [])
                        ]
                        if effect not in old_effects:
                            return False
        cycle = self.resolve_ref(r["cycle_ref"])
        snapshot = (
            self.seed.upstream.to_dict()
            if cycle["upstream_ref"]["owner"] != self.owner
            else self.resolve_ref(cycle["upstream_ref"])["record"]
        )
        cutoff = len(snapshot["storage_networking"]["events"])
        if any(
            c["sequence"] > cutoff
            and (c["effective_at"] is None or stamp(c["effective_at"]) <= start)
            for c in self.upstream.changes
        ):
            return False
        if action["action"] in ("migrate-test", "enter"):
            if len(r["monitor_status_refs"]) != 2 or not all(
                self.monitor_available(self.resolve_ref(ref)["monitor_ref"], start, ref)
                for ref in r["monitor_status_refs"]
            ):
                return False
        # Exact frozen prerequisites remain qualified at actual start. The prefix
        # contains no future success or this operation's own effects.
        view = self.historical_view(r["seq"])
        if action["action"] == "enter" and not view.first_responses_received(start):
            return False
        if action["action"] == "activate":
            loss = self.return_loss_state(start)
            if not loss["valid"]:
                return False
            if loss["loss_boundary"] is not None and not self.return_facts_after_loss(
                r["prerequisite_refs"], loss["loss_boundary"], stamp(r["at"])
            ):
                return False
        projection = (
            "normal-return"
            if action["action"] == "activate" and view.normal_return_allowed(start)
            else None
        )
        if any(
            view.assess(
                view.resolve_ref(ref),
                start,
                projection=projection,
                recovery=r["recovery_of"],
                scope=r["scope"],
                action=r["action"],
            )["status"]
            != "PASS"
            for ref in r["prerequisite_refs"]
            if ref["owner"] == self.owner
        ):
            return False
        return True

    def qualified(self, ref, seq=None, ongoing=False):
        key = (ref["id"], seq, ongoing, len(self.events))
        cache = self.__dict__.setdefault("_qualification_cache", {})
        if key in cache:
            return cache[key]
        state = self.action_state(ref, seq)
        a, report = state["action"], state["report"]
        result = self._qualified_state(state, ongoing, seq)
        cache[key] = result
        self._qualification_cache = cache
        return result

    def _qualified_state(self, state, ongoing, seq):
        a, report = state["action"], state["report"]
        if state["conflicts"] or not self.valid_at_start(a) or self.probe_failed(a):
            return False
        if report["outcome"] != "succeeded" and not (
            ongoing
            and a["action"] == "monitor"
            and report["outcome"] == "partial"
            and report["ended_at"] is None
        ):
            return False
        scope, returned = a["scope"], report["returned"]
        host = (
            scope["selected_host_id"]
            if a["action"] in ("enter", "activate")
            else (
                scope["destination_host_id"]
                if a["action"] == "migrate-test"
                else scope["source_host_id"]
            )
        )
        if (
            returned["host_id"] != host
            or returned["vm_id"] != scope["vm_id"]
            or returned["boot_id"] != scope["boot_id"]
        ):
            return False
        if (
            returned["native_operation_id"] is None
            and report.get("operation_match", {}).get("result") != "match"
        ):
            return False
        if report["outcome"] == "succeeded":
            expected = {
                "enter": "Maintenance",
                "activate": "Up",
                "migrate-test": "Up",
            }.get(a["action"], "completed")
            if returned["terminal_state"] != expected:
                return False
        if any(
            e["effective_at"] is None
            or e["kind"] in ("boot", "storage", "network", "unknown")
            for e in report["effects"]
        ):
            return False
        if a["action"] in MUTATIONS:
            kind = "placement" if a["action"] == "migrate-test" else "host-mode"
            resource = (
                scope["vm_id"] if kind == "placement" else scope["selected_host_id"]
            )
            value = (
                scope["destination_host_id"]
                if kind == "placement"
                else returned["terminal_state"]
            )
            if not any(
                e["kind"] == kind
                and e["resource_id"] == resource
                and e["value"] == value
                for e in report["effects"]
            ):
                return False
        if a["action"] == "enter" and not self.evacuation_qualified(
            self.ref(a["id"]), seq
        ):
            return False
        return True

    eligible = qualified

    def phase_allowed(self, phase):
        if getattr(self, "_trusted_prefix", False):
            return
        if phase == "baseline":
            require(
                not any(self.action_refs(k) for k in MUTATIONS),
                "Mutation consumes baseline phase.",
            )
            return
        required = {
            "evacuated": "migrate-test",
            "maintenance": "enter",
            "returned": "activate",
        }[phase]
        refs = self.action_refs(required)
        require(
            len(refs) == 1 and self.qualified(refs[0]),
            "Phase requires qualified terminal execution and effects.",
        )
        if phase == "evacuated":
            require(not self.action_refs("enter"), "Entry consumes evacuated phase.")
        if phase == "maintenance":
            require(
                not self.action_refs("activate"),
                "Activation consumes maintenance phase.",
            )

    def return_loss_state(self, now):
        """Classify original monitor loss at an actual time, including late reports.

        This deliberately ignores current host mode and Activate presence: recorded
        return effects and future health must not rewrite a historical start.
        """

        def state(valid, boundary=None, reason="", refs=None):
            return dict(
                valid=valid,
                loss_boundary=boundary,
                monitor_refs=refs or [],
                reason=reason,
            )

        entries = self.action_refs("enter")
        if len(entries) != 1 or not self.qualified(entries[0]):
            return state(False, reason="A qualified successful entry is required.")
        entry = self.resolve_ref(entries[0])
        entry_start = stamp(entry["started_at"])
        monitors = [a for a in self.actions.values() if a["action"] == "monitor"]
        if len(monitors) != 2 or {a["scope"]["target"] for a in monitors} != {
            "test",
            "manager",
        }:
            return state(False, reason="Both original monitor identities are required.")
        boundaries, refs = [], []
        for a in monitors:
            ref = self.ref(a["id"])
            refs.append(ref)
            operation = self.action_state(ref)
            end = operation["report"]["ended_at"]
            end = stamp(end) if end is not None else None
            stopped = [
                row
                for row in self.statuses
                if row["monitor_ref"] == ref and row["collector_state"] != "active"
            ]
            if (
                operation["conflicts"]
                or any(row["effects"] for row in operation["reports"])
                or not self.valid_at_start(a)
                or (end is None and (operation["outcome"] != "partial" or stopped))
            ):
                return state(
                    False,
                    reason="Monitoring loss timing or original execution is unqualified.",
                )
            if end is not None and (
                end <= entry_start
                or any(stamp(row["observed_at"]) <= now < end for row in stopped)
            ):
                return state(
                    False, reason="Monitoring loss is not known strictly after entry."
                )
            # A later final report cannot extend the original observation budget.
            # Status expiry alone is not an authoritative collector-stop instant.
            candidates = [self.monitor_deadline(ref)]
            if end is not None:
                candidates.append(end)
            # Once this collector has stopped, its later unused cap is not
            # another loss. Across collectors, use the latest actual onset.
            boundary = min(candidates)
            if boundary <= now:
                if boundary <= entry_start:
                    return state(
                        False, reason="Monitoring was unavailable at entry start."
                    )
                boundaries.append(boundary)
        return state(
            True,
            max(boundaries) if boundaries else None,
            (
                "Recollect safety facts after the latest applicable monitoring loss."
                if boundaries
                else "No authoritative monitoring loss at this time."
            ),
            refs,
        )

    def return_facts_after_loss(self, refs, boundary, supplied_by):
        """Require the five exact frozen safety rows, never later replacements."""
        checks = {"HM01", "HM02", "HM03", "HM04", "HM07"}
        rows = [self.resolve_ref(ref, ("observe",)) for ref in refs]
        if self.she_guide and self.strict_clear:
            ha = next((row for row in rows if row["check"] == "HM04"), None)
            readings = ha and ha["values"]
            if not readings or any(
                role not in readings
                or not boundary
                < stamp(readings[role]["collected_at"])
                <= stamp(ha["at"])
                for role in ("host01", "host02")
            ):
                return False
        return bool(
            len(rows) == len(checks)
            and {row["check"] for row in rows} == checks
            and all(
                boundary < stamp(row["observed_at"]) <= stamp(row["at"]) <= supplied_by
                for row in rows
            )
        )

    def normal_return_allowed(self, now):
        if (
            not self.plan
            or self.action_refs("activate")
            or self.host_states.get(self.plan["selected_host_id"]) != "Maintenance"
        ):
            return False
        loss = self.return_loss_state(now)
        return loss["valid"] and loss["loss_boundary"] is not None

    def recovery_valid(self, recovery, action, scope):
        if recovery is None or action not in PROBES:
            return False
        old = self.resolve_ref(recovery["action_ref"], ("action",))
        issue = self.resolve_ref(recovery["issue_ref"], ("issue",))
        correction = self.resolve_ref(recovery["correction_ref"], ("correction",))
        state = self.action_state(recovery["action_ref"])
        keys = (
            "vm_id",
            "boot_id",
            "source_host_id",
            "disk_id",
            "filesystem_id",
            "endpoint_id",
        )
        allowed = {old["id"]}
        allowed.update(
            r["id"]
            for r in self.observations.values()
            if (r["values"] or {}).get("probe_ref") == recovery["action_ref"]
        )
        return bool(
            old["action"] == action
            and all(old["scope"][k] == scope[k] for k in keys)
            and state["outcome"] in ("failed", "succeeded")
            and state["ended_at"] is not None
            and not state["conflicts"]
            and (
                state["outcome"] == "failed"
                or not self.qualified(recovery["action_ref"])
            )
            and recovery["action_ref"] in issue["subject_refs"]
            and issue["blocking"]
            and all(
                r["owner"] == self.owner and r["id"] in allowed
                for r in issue["subject_refs"]
            )
            and correction["issue_ref"] == recovery["issue_ref"]
            and (
                action != "file-probe"
                or old["scope"]["artifact_id"] != scope["artifact_id"]
            )
        )

    def history_blockers(
        self, now, recovery=None, scope=None, action=None, projection=None
    ):
        exempt = (
            recovery["action_ref"]["id"]
            if recovery and self.recovery_valid(recovery, action, scope)
            else None
        )
        monitor_exemption = (
            projection == "normal-return" and self.normal_return_allowed(now)
        )
        monitor_ids = (
            {a["id"] for a in self.actions.values() if a["action"] == "monitor"}
            if monitor_exemption
            else set()
        )
        gaps = self.ancestry_changes()
        for a in self.actions.values():
            ref = self.ref(a["id"])
            if (
                a["id"] == exempt
                or a["id"] in monitor_ids
                or self.action_recovered(a, now)
            ):
                continue
            state = self.action_state(ref)
            if (
                a["action"] == "monitor"
                and state["outcome"] == "partial"
                and state["ended_at"] is None
                and self.qualified(ref, ongoing=True)
            ):
                # HM06 does not replace the independent availability gate.
                if now >= self.monitor_deadline(ref):
                    gaps.append(
                        "Original monitor observation budget expired: " + a["id"]
                    )
                continue
            if a["action"] == "monitor" and state["ended_at"] is not None:
                activations = self.action_refs("activate")
                activation_end = (
                    self.action_state(activations[0])["ended_at"]
                    if activations
                    else None
                )
                if self.action_refs("enter") and (
                    not activations
                    or activation_end is None
                    or stamp(state["ended_at"]) <= stamp(activation_end)
                ):
                    gaps.append(
                        "Original monitor stopped before completed normal return: "
                        + a["id"]
                    )
            if not self.qualified(ref):
                gaps.append("Unqualified/incomplete native action: " + a["id"])
        for issue in self.issues.values():
            if self.resolution_for(issue, now):
                continue
            if recovery and exempt and self.ref(issue["id"]) == recovery["issue_ref"]:
                continue
            if monitor_ids and all(
                r["owner"] == self.owner and r["id"] in monitor_ids
                for r in issue["subject_refs"]
            ):
                continue
            if issue["blocking"]:
                gaps.append("Unresolved issue: " + issue["summary"])
        if self.continuity_broken:
            gaps.append("Original boot/placement continuity is broken.")
        if self.retained_attempts:
            gaps.append("Earlier maintenance lineage attempt retained.")
        return gaps

    def _issue_event(self, e, at):
        if e["kind"] == "issue":
            for ref in e["subject_refs"]:
                if ref != self.ref(self.owner):
                    self.resolve_ref(ref, external=True)
            self.issues[e["id"]] = e
        elif e["kind"] == "correction":
            self.resolve_ref(e["issue_ref"], ("issue",))
            for ref in e["action_refs"]:
                self.resolve_ref(ref, ("action",))
        else:
            issue = self.resolve_ref(e["issue_ref"], ("issue",))
            correction = self.resolve_ref(e["correction_ref"], ("correction",))
            require(
                correction["issue_ref"] == e["issue_ref"],
                "Correction belongs to another issue.",
            )
            rows = [self.resolve_ref(r, ("observe",)) for r in e["recheck_refs"]]
            require(
                all(
                    r["seq"] > correction["seq"]
                    and stamp(r["observed_at"]) > stamp(correction["at"])
                    and self.assess(r, at)["status"] == "PASS"
                    for r in rows
                ),
                "Resolve requires fresh qualified post-correction rechecks.",
            )
            for ref in issue["subject_refs"]:
                subject = self.resolve_ref(ref, external=True)
                if subject["kind"] == "observe":
                    require(
                        any(
                            r["check"] == subject["check"]
                            and (r["values"] or {}).get("endpoint_id")
                            == (subject["values"] or {}).get("endpoint_id")
                            for r in rows
                        ),
                        "Recheck every exact affected obligation.",
                    )
                elif subject["kind"] == "action":
                    require(
                        any(
                            (r["values"] or {}).get("probe_ref")
                            and self.resolve_ref(
                                self.resolve_ref(r["values"]["probe_ref"])[
                                    "receipt_ref"
                                ]
                            )["recovery_of"]
                            == dict(
                                action_ref=ref,
                                issue_ref=e["issue_ref"],
                                correction_ref=e["correction_ref"],
                            )
                            for r in rows
                        ),
                        "Action recovery needs exact scoped replacement probe.",
                    )
                else:
                    require(
                        False, "Issue requires separately qualified scoped resolution."
                    )

    def resolution_for(self, issue, now):
        return next(
            (
                e
                for e in reversed(list(self.events.values()))
                if e["kind"] == "resolve"
                and e["issue_ref"] == self.ref(issue["id"])
                and stamp(e["at"]) <= now
            ),
            None,
        )

    def action_recovered(self, action, now):
        return any(
            self.ref(action["id"]) in i["subject_refs"] and self.resolution_for(i, now)
            for i in self.issues.values()
        )
