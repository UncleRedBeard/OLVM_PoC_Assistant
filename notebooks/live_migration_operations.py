"""Same-execution reporting and immutable action-specific identities."""

from datetime import timedelta
from ipaddress import ip_address
from readiness_model import canonical_fqdn, stamp


def terminal(report):
    return report["outcome"] in ("succeeded", "failed", "cancelled")


def report_conflict(previous, new):
    if new.get("operation_match", {}).get("result") != "match":
        return "Operation attribution is not a supplied match."
    if previous["ended_at"] is not None and new["ended_at"] != previous["ended_at"]:
        return "Known operation end changed."
    for k, v in previous["returned"].items():
        if v is not None and new["returned"][k] != v:
            return "Known returned identity at its fixed instant changed."
    if terminal(previous) and new["outcome"] != previous["outcome"]:
        return "Conflicting terminal outcome."
    for effect in previous["effects"]:
        if effect not in new["effects"]:
            matches = [
                e
                for e in new["effects"]
                if all(
                    e[k] == effect[k]
                    for k in ("kind", "resource_id", "value", "observed_at")
                )
            ]
            if effect["effective_at"] is not None or not matches:
                return "Known effect removed or rewritten."
    effects = previous["effects"] + new["effects"]
    for i, effect in enumerate(effects):
        for other in effects[i + 1 :]:
            if (
                effect["effective_at"] is not None
                and all(
                    effect[k] == other[k]
                    for k in ("kind", "resource_id", "effective_at")
                )
                and effect["value"] != other["value"]
            ):
                return "Conflicting effects at one instant."
    return ""


def placement_conflict(action, report, migration=None):
    placements = [e for e in report["effects"] if e["kind"] == "placement"]
    known = {}
    for effect in placements:
        instant = effect["effective_at"]
        if effect["resource_id"] != action["scope"]["vm_id"]:
            return "Placement effect belongs to another VM."
        source = action["scope"]["host_id"]
        destination = action["scope"]["destination_host_id"]
        if action["action"] == "monitor" and migration is not None:
            destination = migration["scope"]["destination_host_id"]
        allowed = (source, destination) if destination is not None else (source,)
        if effect["value"] not in allowed:
            return "Unplanned host placement."
        if (
            action["action"] == "monitor"
            and effect["value"] != source
            and (
                migration is None
                or instant is None
                or stamp(instant) < stamp(migration["started_at"])
            )
        ):
            return "Monitor shows a move before the planned migration."
        if instant is None:
            continue
        key = stamp(instant)
        if key in known and known[key] != effect["value"]:
            return "Conflicting placement at one instant."
        known[key] = effect["value"]
    if action["action"] in ("migrate", "monitor"):
        source = action["scope"]["host_id"]
        reached = False
        for instant, host in sorted(known.items()):
            if reached and host == source:
                return "Unplanned reverse placement."
            reached |= host != source
    if action["action"] == "migrate":
        end = stamp(report["ended_at"]) if report["ended_at"] else None
        returned = report["returned"]["host_id"]
        if end in known and returned is not None and known[end] != returned:
            return "Returned terminal host conflicts with end placement."
        if end and any(instant > end for instant in known):
            return "Effect after terminal end needs a separate change."
    return ""


def host_observation_values(row):
    """Compare equivalent network identities without changing the recorded evidence."""
    values = row["values"]
    if not values:
        return values
    if row["check"] in ("LM01", "HM04"):
        return {
            **values,
            **{
                role: dict(
                    values[role],
                    client_fqdn=canonical_fqdn(values[role]["client_fqdn"]),
                )
                for role in ("host01", "host02")
                if role in values
            },
        }
    if row["check"] == "LM03" and "direction_checks" in values:
        return dict(
            values,
            direction_checks=[
                dict(
                    d,
                    local_ip=ip_address(d["local_ip"]),
                    peer_ip=ip_address(d["peer_ip"]),
                )
                for d in values["direction_checks"]
            ],
        )
    return values


def timed_host_facts(row):
    """Split a combined SHE observation by reporter or path and its own collection time."""
    v = host_observation_values(row) or {}
    check = row["check"]
    if check in ("LM01", "HM04"):
        return {
            role: (
                stamp(v[role]["collected_at"]),
                {k: value for k, value in v[role].items() if k != "collected_at"},
            )
            for role in ("host01", "host02")
            if role in v
        }
    result = {}
    if check == "LM02":
        for item in v.get("host_facts", []):
            result[item["host_id"]] = (
                stamp(item["observed_at"]),
                (
                    item["state"],
                    item["eligibility"]["result"],
                    item["available_memory_bytes"],
                    item["reserve_bytes"],
                ),
            )
    if check == "LM03":
        for item in v.get("direction_checks", []):
            result[(item["from_host"], item["to_host"])] = (
                stamp(item["observed_at"]),
                (
                    item["local_ip"],
                    item["peer_ip"],
                    item["interface"],
                    item["path"]["result"],
                ),
            )
    return result


def conflicting_host_reading(later, original, start):
    if later["plan_ref"] != original["plan_ref"] or later.get(
        "binding"
    ) != original.get("binding"):
        return False
    frozen = timed_host_facts(original)
    for key, (observed, facts) in timed_host_facts(later).items():
        if key in frozen:
            collected, initial = frozen[key]
            if collected <= observed <= start and facts != initial:
                return True
    return False


class Operations:
    def operation_state(self, ref, seq=None):
        action = self.resolve_ref(ref, ("action",))
        report = latest = action
        initial_conflict = placement_conflict(action, action, self.migration())
        conflicts = [initial_conflict] if initial_conflict else []
        material = action["seq"]
        limit = seq if seq is not None else len(self.events) + 1
        for e in self.events.values():
            if (
                e["kind"] != "action-progress"
                or e["action_ref"] != ref
                or e["seq"] > limit
            ):
                continue
            latest = e
            conflict = report_conflict(report, e) or placement_conflict(
                action, e, self.migration()
            )
            if conflict:
                conflicts.append(conflict)
            elif not conflicts:
                if any(
                    report[k] != e[k]
                    for k in ("outcome", "ended_at", "returned", "effects")
                ):
                    material = e["seq"]
                report = e
        return dict(
            action=action,
            report=report,
            latest=latest,
            conflicts=conflicts,
            material_seq=material,
        )

    def scope_for(self, action, endpoint=None, artifact=None):
        b = self.seed.binding
        scope = dict(
            vm_id=b["vm_id"],
            boot_id=b["boot_id"],
            host_id=self.placement,
            destination_host_id=None,
            disk_id=None,
            filesystem_id=None,
            endpoint_id=None,
            protocol_ref=None,
            artifact_id=None,
        )
        if action == "migrate":
            scope.update(
                host_id=self.plan["source_host_id"],
                destination_host_id=self.plan["destination_host_id"],
                protocol_ref=self.plan_ref,
            )
        elif action == "monitor":
            scope.update(
                host_id=self.plan["source_host_id"],
                endpoint_id=self.plan["observation_protocol"]["endpoint_id"],
                protocol_ref=self.plan_ref,
            )
        elif action == "file-probe":
            row = self.current("LM07")
            v = (row or {}).get("values") or {}
            storage = v.get("storage_values", {})
            scope.update(
                disk_id=b["disks"][0]["disk_id"],
                filesystem_id=storage.get("filesystem_uuid"),
                artifact_id=artifact,
            )
        else:
            scope["endpoint_id"] = endpoint
        return scope

    def required_rows(self, action):
        checks = ["LM01", "LM02", "LM03"]
        if action in ("monitor", "migrate"):
            checks += ["LM04"]
        if action == "migrate":
            checks += ["LM05"]
        if action in ("file-probe", "endpoint-probe"):
            if self.migration():
                checks += ["LM06"]
            checks += ["LM07" if action == "file-probe" else "LM09"]
        return [self.current(c) for c in checks]

    def recovery_valid(self, recovery, action, scope):
        if recovery is None:
            return False
        old = self.resolve_ref(recovery["action_ref"], ("action",))
        issue = self.resolve_ref(recovery["issue_ref"], ("issue",))
        correction = self.resolve_ref(recovery["correction_ref"], ("correction",))
        state = self.operation_state(recovery["action_ref"])
        keys = (
            "vm_id",
            "boot_id",
            "host_id",
            "disk_id",
            "filesystem_id",
            "endpoint_id",
        )

        def same_obligation(ref):
            if ref == recovery["action_ref"]:
                return True
            if ref["owner"] != self.owner or ref["id"] == self.owner:
                return False
            row = self.resolve_ref(ref)
            return bool(
                row["kind"] == "observe"
                and row["check"] == ("LM08" if action == "file-probe" else "LM10")
                and (row["values"] or {}).get("probe_ref") == recovery["action_ref"]
                and (
                    action != "endpoint-probe"
                    or row["values"].get("endpoint_id") == scope["endpoint_id"]
                )
                and (row["outcome"] == "failed" or not self.compare(row)[0])
            )

        return bool(
            action in ("file-probe", "endpoint-probe")
            and old["action"] == action
            and all(old["scope"][k] == scope[k] for k in keys)
            and state["report"]["outcome"] in ("failed", "succeeded")
            and state["report"]["ended_at"] is not None
            and not state["conflicts"]
            and (
                state["report"]["outcome"] == "failed"
                or not self.eligible(recovery["action_ref"])
            )
            and recovery["action_ref"] in issue["subject_refs"]
            and all(same_obligation(ref) for ref in issue["subject_refs"])
            and issue["blocking"]
            and correction["issue_ref"] == recovery["issue_ref"]
            and (
                action != "file-probe"
                or old["scope"]["artifact_id"] != scope["artifact_id"]
            )
        )

    def history_blockers(self, now, recovery=None, scope=None, action=None):
        exempt = None
        if recovery is not None and self.recovery_valid(recovery, action, scope):
            exempt = recovery["action_ref"]["id"]
        gaps = []
        for a in self.actions.values():
            ref = self.ref(a["id"])
            if a["id"] == exempt:
                continue
            if self.action_recovered(a, now):
                continue
            if a["action"] == "monitor" and self.active_monitor(ref, now):
                continue
            if not self.eligible(ref):
                gaps.append("Unqualified/incomplete native action: " + a["id"])
            if self.probe_failed(a):
                gaps.append("Failed probe evidence: " + a["id"])
        for issue in self.issues.values():
            if issue["blocking"] and not self.resolution_for(issue, now):
                if (
                    recovery
                    and exempt
                    and self.ref(issue["id"]) == recovery["issue_ref"]
                ):
                    continue
                gaps.append("Unresolved issue: " + issue["summary"])
        return gaps

    def positive_before(self, row, instant, seq):
        if not self.current_rules(seq):
            return True
        sample = row["values"]["first_sample"]
        bound = self.resolve_ref(row["plan_ref"])["observation_protocol"][
            "uncertainty_ms"
        ]
        if (
            sample["result"] != "success"
            or sample["observed_at"] is None
            or sample["latency_ms"] is None
        ):
            return False
        # Logs timestamp probe launch. The measured exchange and the independent
        # collection of its reply must both precede the reviewed instant.
        if self.she_walkthrough and self.current_rules(row["seq"]):
            reply = stamp(row["values"]["observer"]["first_reply_at"])
            if (instant - reply).total_seconds() * 1000 <= bound:
                return False
        available_ms = (instant - stamp(sample["observed_at"])).total_seconds() * 1000
        return (
            sample["latency_ms"] + bound < available_ms
            and (instant - stamp(row["observed_at"])).total_seconds() * 1000 > bound
        )

    def gate(self, action, scope, now, recovery=None):
        gaps = self.upstream_gaps(now)
        if action in ("monitor", "migrate") and (
            self.migration() or self.retained_attempts
        ):
            gaps.append("The one migration attempt is consumed.")
        if self.pending:
            gaps.append("Record or discard pending edits.")
        if (
            not self.plan
            or not self.cycle
            or self.needs_cycle
            or not stamp(self.cycle["started_at"]) <= now < stamp(self.horizon())
        ):
            return gaps + ["Fresh current cycle required."]
        if (
            action == "monitor"
            and self.she_walkthrough
            and self.current_rules(len(self.events) + 1)
        ):
            used, cap, needed = self.monitor_budget()
            maximum = max(0, cap - used - needed)
            if self.plan["observation_protocol"]["max_samples"] > maximum:
                gaps.append(
                    f"Observation budget: {used}/{cap} used; at least {needed} other rows still required. Qualify a new plan with at most {maximum} sample slots before launching, or preserve the complete record for SC review."
                )
        expected = self.scope_for(action, scope["endpoint_id"], scope["artifact_id"])
        phase_host = (
            self.plan["source_host_id"]
            if self.cycle["phase"] == "baseline"
            else self.plan["destination_host_id"]
        )
        if self.placement != phase_host:
            gaps.append("Actual placement must match the intended phase host.")
        if scope != expected:
            gaps.append("Exact reviewed target and intent required.")
        if action == "file-probe":
            if not scope["artifact_id"] or not scope["filesystem_id"]:
                gaps.append("New file artifact and exact filesystem required.")
            if any(
                a["scope"]["artifact_id"] == scope["artifact_id"]
                for a in self.actions.values()
                if a["action"] == "file-probe"
            ):
                gaps.append("Use a new file artifact for every attempt.")
        if action == "endpoint-probe" and not any(
            e["id"] == scope["endpoint_id"]
            for e in self.seed.plan["guest"]["endpoints"]
        ):
            gaps.append("Unknown required endpoint.")
        for row in self.required_rows(action):
            if row is None or self.assess(row, now)[0] != "PASS":
                gaps.append(
                    "Missing/current qualified prerequisite: "
                    + (row["check"] if row else "observation")
                )
        if action in ("monitor", "migrate"):
            if self.current_rules(len(self.events) + 1):
                baseline = self.current("LM04")
                links = ((baseline or {}).get("values") or {}).get("guest_refs", [])
                interface = None
                for ref in links:
                    if ref["owner"] == self.seed.owner:
                        row = self.seed.resolve_ref(ref)
                        current = self.seed.current("TV08")
                        if (
                            row.get("check") == "TV08"
                            and current
                            and row["id"] == current["id"]
                        ):
                            interface = (row["values"] or {}).get("interface")
                    elif ref["owner"] == self.owner:
                        row = self.resolve_ref(ref)
                        current = self.current("LM09", phase="baseline")
                        if (
                            row.get("check") == "LM09"
                            and current
                            and row["id"] == current["id"]
                        ):
                            interface = (
                                (row["values"] or {}).get("network_values") or {}
                            ).get("interface")
                if interface != self.plan["observation_protocol"]["interface"]:
                    gaps.append(
                        "Monitor interface must match the qualified source guest NIC."
                    )
            if self.migration() or self.retained_attempts:
                gaps.append("The one migration attempt is consumed.")
            if self.cycle["phase"] != "baseline":
                gaps.append("Baseline phase required.")
            if self.plan["observation_protocol"]["qualification"]["result"] != "match":
                gaps.append("Monitor method/tool qualification required.")
        if action == "monitor" and any(
            a["action"] == "monitor" for a in self.actions.values()
        ):
            gaps.append("One bounded monitor only; no restart hides a gap.")
        if action == "migrate":
            row = self.current("LM05")
            if (
                not row
                or not row["values"]
                or not self.active_monitor(row["values"]["monitor_ref"], now)
                or not self.positive_before(row, now, len(self.events) + 1)
            ):
                gaps.append(
                    "Active qualified monitor and positive sample strictly before review, including clock uncertainty, required."
                )
        if recovery is not None and not self.recovery_valid(recovery, action, scope):
            gaps.append("Recovery is restricted to the exact corrected terminal probe.")
        gaps += self.history_blockers(now, recovery, scope, action)
        return gaps

    def review_horizon(self, action):
        """Cap a receipt by the actual current evidence it consumes."""
        horizons = [self.horizon()]
        pending = [self.ref(row["id"]) for row in self.required_rows(action) if row]
        seen = set()
        while pending:
            ref = pending.pop()
            key = (ref["owner"], ref["id"])
            if key in seen:
                continue
            seen.add(key)
            if ref["owner"] != self.owner:
                continue
            row = self.resolve_ref(ref)
            if row["kind"] != "observe":
                continue
            cycle = self.resolve_ref(row["cycle_ref"], ("cycle",))
            horizons.append(cycle["expires_at"])
            pending += row["dependency_refs"]
            guests = (row["values"] or {}).get("guest_refs", [])
            if row["check"] == "LM04" and any(
                r["owner"] == self.seed.owner for r in guests
            ):
                horizons.append(self.seed.horizon())
            pending += guests
        return min(horizons, key=stamp)

    def review(self, action, scope, now, origin="administrator", recovery=None):
        return self.append(
            "review",
            dict(
                action=action,
                plan_ref=self.plan_ref,
                cycle_ref=self.cycle_ref,
                scope=scope,
                prerequisite_refs=[
                    self.ref(r["id"]) for r in self.required_rows(action) if r
                ],
                recovery_of=recovery,
                reviewed_at=now.isoformat(),
                expires_at=self.review_horizon(action),
                reviewer="Administrator",
                rationale="Reviewed exact native action and current evidence.",
            ),
            origin,
            now,
        )

    def _review(self, e, at):
        from preparation_model import require

        require(
            e["plan_ref"] == self.plan_ref and e["cycle_ref"] == self.cycle_ref,
            "Review needs current plan/cycle.",
        )
        require(
            stamp(e["reviewed_at"])
            <= at
            < stamp(e["expires_at"])
            <= stamp(self.review_horizon(e["action"])),
            "Review expiry/collection invalid.",
        )
        expected = [self.ref(r["id"]) for r in self.required_rows(e["action"]) if r]
        require(
            e["prerequisite_refs"] == expected,
            "Review must freeze exact current prerequisite set.",
        )
        for ref in expected:
            require(
                stamp(self.resolve_ref(ref)["at"]) <= stamp(e["reviewed_at"]),
                "Review predates supplied prerequisite.",
            )
        gaps = self.gate(
            e["action"], e["scope"], stamp(e["reviewed_at"]), e["recovery_of"]
        )
        require(not gaps, "Review blocked: " + "; ".join(gaps[:6]))
        self.receipts[e["id"]] = e

    def _operation(self, e, at):
        from preparation_model import require

        if e["kind"] == "action":
            require(
                all(a["request_id"] != e["request_id"] for a in self.actions.values()),
                "Duplicate request ID.",
            )
            require(
                stamp(self._data["created_at"]) <= stamp(e["started_at"]) <= at,
                "Invalid actual start time.",
            )
            if e["receipt_ref"] is not None:
                self.resolve_ref(e["receipt_ref"], ("review",))
            action = e
        else:
            action = self.resolve_ref(e["action_ref"], ("action",))
            state = self.operation_state(e["action_ref"])
            require(
                e["previous_report_ref"] == self.ref(state["latest"]["id"]),
                "Progress must cite latest previous report.",
            )
            previous = state["latest"].get("reported_at", state["latest"]["at"])
            require(
                stamp(previous) <= stamp(e["reported_at"]) <= at,
                "Nonmonotonic/future report time.",
            )
        end = stamp(e["ended_at"]) if e["ended_at"] else None
        require(end is not None or not terminal(e), "Terminal report needs actual end.")
        if end:
            require(
                stamp(action["started_at"])
                <= end
                <= stamp(e.get("reported_at", e["at"])),
                "Invalid operation end.",
            )
        if action["action"] == "migrate" and not terminal(e):
            require(
                e["returned"]["host_id"] is None,
                "Nonterminal migration Returned.host_id must be null; retain timed placement Effects.",
            )
        for effect in e["effects"]:
            require(stamp(effect["observed_at"]) <= at, "Future effect observation.")
            if effect["effective_at"] is not None:
                require(
                    stamp(action["started_at"])
                    <= stamp(effect["effective_at"])
                    <= stamp(effect["observed_at"]),
                    "Effect outside execution chronology.",
                )
        if e["kind"] == "action":
            self.actions[e["id"]] = e
            if e["action"] == "migrate":
                self.generation += 1
                self.placement = None
                self.needs_cycle = True
        for effect in e["effects"]:
            identity = tuple(
                effect[k] for k in ("kind", "effective_at", "resource_id", "value")
            )
            if identity in self.effects_seen:
                continue
            self.effects_seen.add(identity)
            if (
                effect["kind"] == "boot"
                and effect["value"] != self.seed.binding["boot_id"]
                or effect["kind"] == "guest"
                and effect["value"] in ("lost", "missing", "rebooted")
            ):
                self.continuity_broken = True
            if (
                effect["kind"] == "placement"
                and effect["resource_id"] == self.seed.binding["vm_id"]
            ):
                if effect["effective_at"] is None:
                    self.placement = None
                    self.needs_cycle = True
                else:
                    instant = stamp(effect["effective_at"])
                    if instant > self.placement_time:
                        if effect["value"] != self.last_known_placement:
                            self.generation += 1
                        self.last_known_placement = effect["value"]
                        self.placement = effect["value"]
                        self.placement_time = instant
                        self.needs_cycle = True
                    elif instant == self.placement_time:
                        if effect["value"] != self.last_known_placement:
                            self.placement = None
                            self.needs_cycle = True
                        elif self.placement is None:
                            self.placement = effect["value"]
            elif effect["kind"] in ("boot", "disk", "network", "unknown"):
                self.generation += 1
                self.needs_cycle = True

    def corroborates_placement(self, effect, receipt):
        """Compare a late observation with placement already known at review."""
        if (
            effect["kind"] != "placement"
            or effect["effective_at"] is None
            or effect["resource_id"] != self.seed.binding["vm_id"]
        ):
            return False
        instant = stamp(effect["effective_at"])
        initial = stamp(self._data["created_at"])
        if instant < initial:
            return False
        timeline = {initial: {self.seed.binding["host_id"]}}
        for prior in self.events.values():
            if prior["seq"] >= receipt["seq"] or prior["kind"] not in (
                "action",
                "action-progress",
            ):
                continue
            for known in prior["effects"]:
                if (
                    known["kind"] != "placement"
                    or known["resource_id"] != effect["resource_id"]
                ):
                    continue
                if known["effective_at"] is None:
                    return False
                when = stamp(known["effective_at"])
                if when <= instant:
                    timeline.setdefault(when, set()).add(known["value"])
        return timeline[max(timeline)] == {effect["value"]}

    def valid_at_start(self, action):
        if action["receipt_ref"] is None:
            return False
        receipt = self.resolve_ref(action["receipt_ref"], ("review",))
        if any(
            prior["seq"] < action["seq"]
            and prior["receipt_ref"] == action["receipt_ref"]
            for prior in self.actions.values()
        ):
            return False
        start = stamp(action["started_at"])
        if (
            action["action"] != receipt["action"]
            or action["scope"] != receipt["scope"]
            or not stamp(receipt["at"]) <= start < stamp(receipt["expires_at"])
        ):
            return False
        from live_migration_adapters import ancestry_gaps

        if self.ancestry_blockers:
            return False
        dependencies = {}
        pending = list(receipt["prerequisite_refs"])
        while pending:
            ref = pending.pop()
            if ref["owner"] != self.owner or ref["id"] in dependencies:
                continue
            row = self.resolve_ref(ref)
            dependencies[row["id"]] = row
            pending += row.get("dependency_refs", [])
            pending += (row.get("values") or {}).get("guest_refs", [])
        dependency_checks = {r.get("check") for r in dependencies.values()}
        for e in self.events.values():
            if e["seq"] <= receipt["seq"]:
                continue
            if (
                e["kind"] == "observe"
                and e["check"] in dependency_checks
                and stamp(e["observed_at"]) <= start
            ):
                originals = [
                    r for r in dependencies.values() if r.get("check") == e["check"]
                ]
                current_host = (
                    self.she_walkthrough
                    and self.current_rules(action["seq"])
                    and e["check"] in ("LM01", "LM03")
                )
                if any(
                    r["outcome"] != e["outcome"]
                    or r["binding"] != e["binding"]
                    or (
                        host_observation_values(r) != host_observation_values(e)
                        if current_host
                        else r["values"] != e["values"]
                    )
                    for r in originals
                ):
                    return False
            if (
                self.she_walkthrough
                and self.current_rules(action["seq"])
                and e["kind"] == "observe"
                and e["check"] in ("LM01", "LM02", "LM03")
                and e["check"] in dependency_checks
                and any(
                    conflicting_host_reading(e, original, start)
                    for original in dependencies.values()
                    if original.get("check") == e["check"]
                )
            ):
                return False
            if e["kind"] == "issue" and e["blocking"] and stamp(e["at"]) <= start:
                return False
            if (
                e["kind"] == "action"
                and e["id"] != action["id"]
                and stamp(e["started_at"]) <= start
            ):
                if e["action"] != "monitor":
                    return False
            if e["kind"] in ("plan", "reopen", "cycle") and stamp(e["at"]) <= start:
                return False
            if e["kind"] == "change" and (
                e["effective_at"] is None or stamp(e["effective_at"]) <= start
            ):
                return False
            if e["kind"] in ("action", "action-progress"):
                original = (
                    e
                    if e["kind"] == "action"
                    else self.resolve_ref(e["action_ref"], ("action",))
                )
                if original["id"] == action["id"]:
                    continue
                for effect in e["effects"]:
                    if (
                        self.corroborates_placement(effect, receipt)
                        and not self.operation_state(self.ref(original["id"]))[
                            "conflicts"
                        ]
                    ):
                        # A matched report can corroborate the reviewed start host
                        # without creating a new placement mutation.
                        continue
                    if effect["kind"] in (
                        "boot",
                        "disk",
                        "network",
                        "unknown",
                        "guest",
                        "placement",
                    ) and (
                        effect["effective_at"] is None
                        or stamp(effect["effective_at"]) <= start
                    ):
                        return False
        cycle = self.resolve_ref(receipt["cycle_ref"], ("cycle",))
        upstream_ref = cycle["upstream_ref"]
        snapshot = (
            self.seed.base.to_dict()
            if upstream_ref["owner"] != self.owner
            else self.resolve_ref(upstream_ref, ("upstream-refresh",))["record"]
        )
        cutoff = len(snapshot["storage_networking"]["events"])
        if any(
            c["sequence"] > cutoff
            and (c["effective_at"] is None or stamp(c["effective_at"]) <= start)
            for c in self.upstream.changes
        ):
            return False
        if action["action"] == "migrate":
            if self.retained_attempts:
                return False
            for a in self.actions.values():
                if a["action"] == "migrate" and a["seq"] < action["seq"]:
                    return False
            row = next(
                (
                    self.resolve_ref(r)
                    for r in receipt["prerequisite_refs"]
                    if self.resolve_ref(r)["check"] == "LM05"
                ),
                None,
            )
            if (
                not row
                or not self.active_monitor(row["values"]["monitor_ref"], start)
                or not self.positive_before(row, start, action["seq"])
            ):
                return False
        return True

    def eligible(self, ref, seq=None, ongoing=False):
        state = self.operation_state(ref, seq)
        a = state["action"]
        r = state["report"]
        scope = a["scope"]
        ret = r["returned"]
        if state["conflicts"] or not self.valid_at_start(a) or self.probe_failed(a):
            return False
        if r["outcome"] != "succeeded" and not (
            ongoing
            and a["action"] == "monitor"
            and r["outcome"] == "partial"
            and r["ended_at"] is None
        ):
            return False
        if ret["vm_id"] != scope["vm_id"] or ret["boot_id"] != scope["boot_id"]:
            return False
        expected = (
            scope["destination_host_id"]
            if a["action"] == "migrate"
            else scope["host_id"]
        )
        if ret["host_id"] != expected:
            return False
        if ret["native_operation_id"] is None:
            if r.get("operation_match", {}).get("result") != "match":
                return False
        if any(
            e["effective_at"] is None
            or e["kind"] in ("boot", "disk", "network", "unknown", "guest")
            for e in r["effects"]
        ):
            return False
        if a["action"] == "migrate":
            if not any(
                e["kind"] == "placement"
                and e["resource_id"] == scope["vm_id"]
                and e["value"] == expected
                and e["effective_at"] is not None
                and stamp(e["effective_at"]) <= stamp(r["ended_at"])
                for e in r["effects"]
            ):
                return False
        return True

    def active_monitor(self, ref, now):
        final_state = self.operation_state(ref)
        a = final_state["action"]
        if a["action"] != "monitor" or final_state["conflicts"]:
            return False
        available = max(
            (e["seq"] for e in self.events.values() if stamp(e["at"]) <= now), default=0
        )
        state = self.operation_state(ref, available)
        r = state["report"]
        if a["seq"] > available or not self.eligible(ref, available, ongoing=True):
            return False
        # Later reports may establish a stop before this instant, but a collection
        # failure after this instant does not rewrite an otherwise qualified start.
        final_end = final_state["report"]["ended_at"]
        if final_end is not None and stamp(final_end) <= now:
            return False
        from datetime import timedelta

        protocol = self.resolve_ref(self.resolve_ref(a["receipt_ref"])["plan_ref"])[
            "observation_protocol"
        ]
        end = (
            stamp(r["ended_at"])
            if r["ended_at"]
            else stamp(a["started_at"])
            + timedelta(milliseconds=protocol["max_duration_ms"])
        )
        return stamp(a["started_at"]) <= now < end

    def probe_failed(self, action):
        if action["action"] not in ("file-probe", "endpoint-probe"):
            return False
        for row in self.observations.values():
            if (row["values"] or {}).get("probe_ref") == self.ref(action["id"]):
                if (
                    row["outcome"] == "failed"
                    or row["values"]
                    and not self.compare(row)[0]
                ):
                    return True
        return False

    def _issue_event(self, e, at):
        from preparation_model import require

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
                correction["issue_ref"] == e["issue_ref"], "Wrong issue correction."
            )
            rows = [self.resolve_ref(r, ("observe",)) for r in e["recheck_refs"]]
            require(
                all(
                    r["seq"] > correction["seq"] and self.assess(r, at)[0] == "PASS"
                    for r in rows
                ),
                "Fresh qualified post-correction rechecks required.",
            )
            for ref in issue["subject_refs"]:
                if ref == self.ref(self.owner):
                    require(
                        False, "Whole-record issue needs explicit scoped obligations."
                    )
                subject = self.resolve_ref(ref, external=True)
                if subject["kind"] == "action":
                    require(
                        any(
                            (r["values"] or {}).get("probe_ref")
                            and self.eligible(r["values"]["probe_ref"])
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
                        "Resolution needs exact fresh probe recovery.",
                    )
                elif subject["kind"] == "observe":
                    require(
                        any(r["check"] == subject["check"] for r in rows),
                        "Recheck every affected obligation.",
                    )
                else:
                    require(False, "Issue scope needs separately qualified resolution.")

    def resolution_for(self, issue, now):
        for e in reversed(list(self.events.values())):
            if (
                e["kind"] == "resolve"
                and e["issue_ref"] == self.ref(issue["id"])
                and all(
                    self.assess(self.resolve_ref(r), now)[0] == "PASS"
                    for r in e["recheck_refs"]
                )
            ):
                return e
        return None

    def action_recovered(self, action, now):
        return any(
            self.ref(action["id"]) in i["subject_refs"] and self.resolution_for(i, now)
            for i in self.issues.values()
        )
