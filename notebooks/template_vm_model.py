"""Append-only schema6 continuation. Native actions always remain external."""

from copy import deepcopy
from preparation_model import identifier, require
from readiness_model import utcnow, stamp
from she_template_vm import evidence_gap, validate_guest_plan
from storage_network_model import all_origins, digest, retained_ids
from storage_network_records import validate_payload as validate_storage
from template_vm_catalog import (
    RULESET,
    STANDALONE_RULESET,
    SHE_RULESET,
    SOURCES,
    ORIGINS,
    GENERATIONS,
    PENDING,
)

from template_vm_operations import Operations
from template_vm_assessment import Assessment


class TemplateVMSession(Operations, Assessment):
    def compare(self, row):
        passed, reason = super().compare(row, standalone_rules=self.current_rules)
        if not passed or not self.she_walkthrough:
            return passed, reason
        gap = evidence_gap(self, row)
        return (False, gap) if gap else (passed, reason)

    @classmethod
    def _empty(cls, storage, now, owner=None, ruleset=None):
        s = cls()
        if ruleset is None:
            ruleset = (
                STANDALONE_RULESET
                if storage.base.plan["topology"] == "standalone"
                else SHE_RULESET if storage.she_host_walkthrough() else RULESET
            )
        s.she_walkthrough = ruleset == SHE_RULESET
        s.current_rules = ruleset in (SHE_RULESET, STANDALONE_RULESET)
        s.owner = owner or identifier()
        s._data = dict(
            schema=6,
            record_id=s.owner,
            created_at=now.isoformat(),
            base=storage.to_dict(),
            template_vm=dict(ruleset=ruleset, sources=SOURCES, events=[]),
        )
        s.base = deepcopy(storage)
        s.events = {}
        s.plan = s.binding = s.cycle = None
        s.plan_ref = s.binding_ref = s.cycle_ref = s.upstream_ref = None
        s.generations = dict.fromkeys(GENERATIONS, 0)
        s.observations = {}
        s.actions = {}
        s.receipts = {}
        s.issues = {}
        s.probe_failures = {}
        s.changes = []
        s.pending = False
        s.needs_cycle = True
        s.pending_work = PENDING
        return s

    @classmethod
    def from_storage(cls, storage, now=None):
        from template_vm_records import check_bounds, owner_inventory

        now = now or utcnow()
        base = validate_storage(storage.to_dict(), now)
        s = cls._empty(base, now)
        check_bounds(s._data)
        owner_inventory(s._data)
        s.check_projection_bounds()
        return s

    def ref(self, event_id):
        return dict(owner=self.owner, id=event_id)

    def to_dict(self):
        return deepcopy(self._data)

    def origins(self):
        return all_origins(self._data)

    def check_projection_bounds(self):
        from storage_network_catalog import P04_KEYS

        require(
            len(self.observations)
            + len(self.base.observations)
            + len(self.base.base.observations)
            <= 100,
            "Current observation limit exceeded.",
        )
        require(
            len(self.base.base.b.observations) + len(P04_KEYS) <= 200,
            "Current preparation/adapter observation limit exceeded.",
        )
        require(
            len(self.base.base.b.obligations()) + len(P04_KEYS) <= 200,
            "Derived preparation obligation limit exceeded.",
        )

    def resolve_ref(self, ref, kinds=None):
        from template_vm_catalog import REF, validate

        validate(ref, REF)
        require(
            ref["owner"] == self.owner and ref["id"] in self.events,
            "Unknown, forward or wrong-owner reference.",
        )
        event = self.events[ref["id"]]
        require(kinds is None or event["kind"] in kinds, "Wrong reference type.")
        return event

    def upstream_rows(self):
        rows = {}
        for owner, observations in (
            (self.base._data["record_id"], self.base.observations),
            (self.base.base._data["record_id"], self.base.base.observations),
        ):
            for key, row in observations.items():
                rows[(owner, row["id"])] = (key, row)
        return rows

    def retained_upstream_rows(self):
        """Resolve supplied historic IDs without expanding current requirements."""
        rows = self.upstream_rows()
        for session in (self.base, self.base.base):
            owner = session._data["record_id"]
            for row in session.history:
                rows[(owner, row["id"])] = (row.get("key", ""), row)
        return rows

    def upstream_refs(self):
        return [dict(owner=owner, id=event) for owner, event in self.upstream_rows()]

    def upstream_gaps(self, now):
        cache = getattr(self, "_upstream_cache", {})
        key = now.isoformat()
        if key not in cache:
            cache = {key: list(self.base.summary(now)["blockers"])}
            self._upstream_cache = cache
        gaps = list(cache[key])
        if self.plan and self.plan["context"] != self.expected_context():
            gaps.append("Plan Context differs from qualified upstream identities.")
        if self.pending:
            gaps.append("Unfinished drafts must be settled.")
        return gaps

    def expected_context(self):
        p = self.base.plan
        require(p is not None, "Configure upstream Storage and networks first.")
        d = self.base.base
        she = d.plan["topology"] == "she"
        return dict(
            engine_id=p["engine_id"],
            dc_id=p["dc_id"],
            cluster_id=p["cluster_id"],
            host_ids=[p["hosts"][h]["id"] for h in ("host01", "host02")],
            data_domain_id=p["storage"]["domain_id"],
            backing_id=p["storage"]["identity"],
            network_id=p["network"]["network_id"],
            vnic_profile_id=p["profile"]["profile_id"],
            she_engine_vm_id=(
                d.observations.get("E04|host01", {}).get("values", {}).get("vm_id")
                if she
                else None
            ),
            she_domain_id=d.choices.get("domain_id") if she else None,
        )

    def apply_current_rules(self):
        """Reassess a legacy standalone journal without changing its original events."""
        if self.current_rules or self.base.base.plan["topology"] != "standalone":
            return
        self.current_rules = True
        self._assessment_cache = {}
        for row in self.events.values():
            if row["kind"] != "observe" or row["check"] != "TV10":
                continue
            operation = self.failed_probe_operation(row)
            if operation:
                failures = self.probe_failures.setdefault(operation, [])
                if row["id"] not in failures:
                    failures.append(row["id"])

    def append(self, kind, payload, origin, now=None):
        from template_vm_records import check_bounds, owner_inventory

        now = now or utcnow()
        event = dict(
            id=identifier(),
            sequence=len(self.events) + 1,
            kind=kind,
            at=now.isoformat(),
            origin=origin,
            payload=deepcopy(payload),
        )
        # Reconciliation replaces storage only after validating its history.
        # Copy the editable journal and projections, leaving its inputs in place.
        memo = {id(self.base): self.base, id(self._data["base"]): self._data["base"]}
        candidate = deepcopy(self, memo)
        candidate.apply_current_rules()
        journal = candidate._data["template_vm"]
        if candidate.current_rules and journal["ruleset"] == RULESET:
            journal["ruleset"] = STANDALONE_RULESET
            if self.events:
                journal["legacy_events"] = len(self.events)
        candidate._apply(event)
        candidate._data["template_vm"]["events"].append(event)
        check_bounds(candidate._data)
        owner_inventory(candidate._data)
        candidate.check_projection_bounds()
        self.__dict__ = candidate.__dict__
        return self.ref(event["id"])

    def configure(self, plan, origin, now=None, effective_at="current"):
        now = now or utcnow()
        return self.append(
            "plan",
            dict(
                plan=plan,
                previous_ref=self.plan_ref,
                effective_at=(
                    now.isoformat() if effective_at == "current" else effective_at
                ),
            ),
            origin,
            now,
        )

    def begin_cycle(
        self,
        name,
        start,
        expiry,
        origin,
        now=None,
        reviewer="Administrator",
        rationale="Fresh verification cycle",
    ):
        return self.append(
            "cycle",
            dict(
                name=name,
                start=start.isoformat(),
                expiry=expiry.isoformat(),
                reviewer=reviewer,
                rationale=rationale,
            ),
            origin,
            now or start,
        )

    def bind(
        self,
        binding,
        origin,
        now=None,
        effective_at="current",
        action_refs=None,
        evidence_refs=None,
        reviewer="Administrator",
        rationale="Observed native binding",
    ):
        now = now or utcnow()
        return self.append(
            "bind",
            dict(
                binding=binding,
                plan_ref=self.plan_ref,
                action_refs=action_refs or [],
                evidence_refs=evidence_refs or ["Supplied binding evidence"],
                reviewer=reviewer,
                rationale=rationale,
                effective_at=(
                    now.isoformat() if effective_at == "current" else effective_at
                ),
            ),
            origin,
            now,
        )

    def reopen(self, origin, now=None):
        return self.append(
            "reopen",
            dict(
                reason="Opened retained record; fresh cycle and observations required",
                previous_cycle_ref=self.cycle_ref,
            ),
            origin,
            now,
        )

    def reconcile(self, storage, origin, now=None):
        raw = storage.to_dict()
        payload = dict(record=raw)
        if self.she_walkthrough:
            before = self.base.to_dict()
            prior = before["storage_networking"]["events"]
            events = raw["storage_networking"]["events"]
            payload = dict(
                events=events[len(prior) :],
                previous_digest=digest(before),
                new_digest=digest(raw),
            )
        return self.append(
            "upstream-reconcile",
            dict(**payload, previous_ref=self.upstream_ref),
            origin,
            now,
        )

    def horizon(self):
        values = [self.base.horizon()]
        if self.cycle:
            values.append(self.cycle["expiry"])
        return min(values, key=stamp)

    def _change(self, checks, effective_at, event, generations=()):
        if not checks:
            return
        self.changes.append(
            dict(
                checks=set(checks),
                effective_at=effective_at,
                sequence=event["sequence"],
                at=event["at"],
                kind=event["kind"],
            )
        )
        for key in generations:
            self.generations[key] += 1

    def _apply(self, event):
        from template_vm_catalog import (
            exact,
            identifier as check_id,
            time,
            validate_payload,
            CHECKS,
            validate_binding,
        )

        exact(event, ("id", "sequence", "kind", "at", "origin", "payload"), "event")
        check_id(event["id"])
        at = time(event["at"])
        require(
            event["id"] not in self.events and event["id"] != self.owner,
            "Duplicate event identity.",
        )
        require(
            type(event["sequence"]) is int
            and event["sequence"] == len(self.events) + 1,
            "Noncontiguous event sequence.",
        )
        previous = (
            next(reversed(self.events.values()))["at"]
            if self.events
            else self._data["created_at"]
        )
        require(
            stamp(previous) <= at and stamp(self._data["created_at"]) <= at,
            "Nonmonotonic event supply time.",
        )
        require(event["origin"] in ORIGINS, "Invalid or missing event origin.")
        kind = event["kind"]
        p = event["payload"]
        validate_payload(kind, p, she=self.she_walkthrough)
        e = dict(
            **deepcopy(p),
            id=event["id"],
            sequence=event["sequence"],
            kind=kind,
            at=event["at"],
            origin=event["origin"],
        )
        if kind == "plan":
            require(
                p["previous_ref"] == self.plan_ref,
                "Plan previous reference is not current.",
            )
            if p["effective_at"] is not None:
                require(stamp(p["effective_at"]) <= at, "Future plan effect.")
            if self.she_walkthrough:
                validate_guest_plan(p["plan"], self.base)
            for ref in p["plan"]["qualification_refs"]:
                if isinstance(ref, dict):
                    require(
                        self.resolve_ref(ref, ("observe",))["check"] == "TV02",
                        "Qualification ref must identify TV02.",
                    )
            checks = set()
            gens = ["plan"]
            old = self.plan
            new = p["plan"]
            if old:
                if old["context"] != new["context"]:
                    checks.update(CHECKS[1:])
                    gens += ["upstream", "placement", "storage", "network"]
                if old["artifact"] != new["artifact"]:
                    checks.update(CHECKS)
                    gens += ["artifact", "template"]
                if any(
                    old[k] != new[k]
                    for k in (
                        "template_name",
                        "template_version_policy",
                        "import_request_id",
                    )
                ):
                    checks.update(CHECKS[2:])
                    gens += ["template"]
                if any(
                    old[k] != new[k]
                    for k in (
                        "sizing",
                        "vm_name",
                        "vm_request_id",
                        "expected_disks",
                        "expected_nics",
                    )
                ):
                    checks.update(CHECKS[3:])
                    gens += ["vm", "storage", "network"]
                og, ng = old["guest"], new["guest"]
                if any(
                    og[k] != ng[k]
                    for k in (
                        "hostname",
                        "initialization",
                        "auth_method",
                        "expected_initialization_status",
                        "agent_policy",
                        "expected_agent_status",
                    )
                ):
                    checks.update(CHECKS[4:])
                    gens += ["boot"]
                if any(
                    og.get(k) != ng.get(k)
                    for k in ("test_directory", "probe_bytes", "marker")
                ):
                    checks.update(("TV06", "TV07"))
                    gens += ["storage"]
                if any(
                    og.get(k) != ng.get(k)
                    for k in (
                        "network_isolation",
                        "addressing",
                        "dns_servers",
                        "dns_questions",
                        "endpoints",
                        "mtu",
                        "route_policy",
                    )
                ):
                    checks.update(CHECKS[7:])
                    gens += ["network"]
            self._change(checks, p["effective_at"], event, set(gens))
            if not old:
                self.generations["plan"] += 1
            self.plan = deepcopy(new)
            self.plan_ref = self.ref(e["id"])
        elif kind == "cycle":
            require(
                stamp(p["start"])
                <= at
                < stamp(p["expiry"])
                <= stamp(self.base.horizon()),
                "Invalid cycle or upstream horizon.",
            )
            require(
                not self.cycle or stamp(p["start"]) >= stamp(self.cycle["start"]),
                "Cycle start regressed.",
            )
            self.cycle = e
            self.cycle_ref = self.ref(e["id"])
            self.needs_cycle = False
            self._change(CHECKS, p["start"], event, ("cycle",))
        elif kind == "reopen":
            require(
                p["previous_cycle_ref"] == self.cycle_ref,
                "Reopen must identify latest cycle.",
            )
            self.needs_cycle = True
            self._change(CHECKS, event["at"], event, ("cycle",))
        elif kind == "upstream-reconcile":
            require(
                p["previous_ref"] == self.upstream_ref, "Wrong upstream previous ref."
            )
            old = self.base.to_dict()
            if self.she_walkthrough:
                raw = self.base.to_dict()
                raw["storage_networking"]["events"].extend(p["events"])
                require(
                    digest(old) == p["previous_digest"]
                    and digest(raw) == p["new_digest"],
                    "Storage continuation must preserve the exact owner, base and prior history.",
                )
                require(
                    self.owner not in retained_ids(raw),
                    "Outer owner collides with storage identity.",
                )
            else:
                raw = p["record"]
            new = validate_storage(raw, at)
            raw = new.to_dict()
            require(
                all(
                    old[k] == raw[k]
                    for k in ("schema", "record_id", "created_at", "base")
                ),
                "Changed upstream owner or immutable base.",
            )
            prior = old["storage_networking"]["events"]
            incoming = raw["storage_networking"]["events"]
            require(
                incoming[: len(prior)] == prior,
                "Upstream history is not an exact prefix.",
            )
            if self.she_walkthrough:
                # Use schema 5's actual changes. Reviews alone have no physical
                # effect; reopen, cycle and host observations have known times.
                for change in new.changes:
                    seq = change["sequence"]
                    if seq <= len(prior) or not change["keys"]:
                        continue
                    ev = incoming[seq - 1]
                    cutoff = change["effective_at"]
                    self._change(CHECKS[1:], cutoff, event, ("upstream",))
                    times = ev["payload"].get("effective_times") or [cutoff]
                    self.changes[-1]["collect_after"] = max(
                        (t or ev["at"] for t in times), key=stamp
                    )
            else:
                for ev in incoming[len(prior) :]:
                    effective = ev["payload"].get("effective_at")
                    if ev["kind"] == "observe":
                        effective = ev["payload"]["observed_at"]
                    if ev["kind"] == "cycle":
                        effective = ev["payload"]["start"]
                    self._change(CHECKS[1:], effective, event, ("upstream",))
            self.base = new
            self._upstream_cache = {}
            self.upstream_ref = self.ref(e["id"])
        elif kind == "bind":
            require(
                self.plan is not None and p["plan_ref"] == self.plan_ref,
                "Binding requires current plan.",
            )
            validate_binding(p["binding"], self.plan["context"])
            if self.she_walkthrough:
                require(
                    p["binding"]["template_id"]
                    != self.plan["context"]["she_engine_vm_id"],
                    "The Manager VM cannot be bound as a template.",
                )
            if p["effective_at"] is not None:
                require(stamp(p["effective_at"]) <= at, "Future binding effect.")
            for ref in p["action_refs"]:
                self.resolve_ref(ref, ("action", "action-progress"))
            old = self.binding or {
                k: None
                for k in (
                    "template_id",
                    "template_version",
                    "vm_id",
                    "boot_id",
                    "host_id",
                    "disks",
                    "nics",
                )
            }
            new = p["binding"]
            checks = set()
            gens = []
            if any(old[k] != new[k] for k in ("template_id", "template_version")):
                checks.update(CHECKS[2:])
                gens += ["template"]
            if (
                old["vm_id"] != new["vm_id"]
                or old["disks"] != new["disks"]
                or old["nics"] != new["nics"]
            ):
                checks.update(CHECKS[3:])
                gens += ["vm", "storage", "network"]
            if old["boot_id"] != new["boot_id"]:
                checks.update(CHECKS[4:])
                gens += ["boot"]
            if old["host_id"] != new["host_id"]:
                checks.update(CHECKS[4:])
                gens += ["placement"]
            self._change(checks, p["effective_at"], event, set(gens))
            self.binding = deepcopy(new)
            self.binding_ref = self.ref(e["id"])
        elif kind == "observe":
            self._apply_observation(e, at)
        elif kind == "review":
            self._apply_review(e, at)
        elif kind in ("action", "action-progress"):
            self._apply_operation(e, at)
        elif kind in ("issue", "correction", "resolve"):
            self._apply_issue_event(e, at)
        self.events[e["id"]] = e

    def current(self, check, obligation=None):
        rows = [
            r
            for r in self.observations.values()
            if r["check"] == check
            and (obligation is None or self.obligation(r) == obligation)
        ]
        if self.current_rules and obligation and check in ("TV09", "TV10"):
            # Old unscoped unavailable rows cannot identify which planned peer was
            # checked. Keep each applicable peer due until it has a newer reading.
            unknown = self.observations.get((check, ""))
            if unknown and unknown["values"] is None:
                plan = self.resolve_ref(unknown["plan_ref"], ("plan",))["plan"]
                group = "dns_questions" if check == "TV09" else "endpoints"
                if any(item["id"] == obligation for item in plan["guest"][group]):
                    rows.append(unknown)
        return (
            max(rows, key=lambda r: (stamp(r["observed_at"]), r["sequence"]))
            if rows
            else None
        )

    @staticmethod
    def obligation(row):
        values = row.get("values") or {}
        return row.get(
            "obligation_id", values.get("question_id", values.get("endpoint_id", ""))
        )

    def _apply_observation(self, e, at):
        from template_vm_catalog import CHECKS, integer, POS

        require(self.resolve_ref(e["plan_ref"], ("plan",)) is not None, "Missing plan.")
        self.resolve_ref(e["cycle_ref"], ("cycle",))
        if e["binding_ref"] is not None:
            self.resolve_ref(e["binding_ref"], ("bind",))
        require(
            e["subject"] == self.ref(self.owner)
            and e["check"] in ("TV01", "TV02")
            or (
                e["subject"]["id"] in self.events
                and self.resolve_ref(e["subject"], ("plan", "bind", "action"))
            ),
            "Invalid observation subject.",
        )
        require(stamp(e["observed_at"]) <= at, "Future collection time.")
        upstream = self.retained_upstream_rows()
        for ref in e["upstream_refs"]:
            require(
                (ref["owner"], ref["id"]) in upstream,
                "Unknown, forward or wrong-type upstream observation.",
            )
        for ref in e["prerequisite_refs"]:
            self.resolve_ref(ref, ("observe", "action", "action-progress"))
        require(
            len(self.observation_operations(e)) <= 1,
            "Ambiguous native operation references; select the exact action as observation subject.",
        )
        if e["values"] is not None and e["check"] == "TV04":
            creation = self.resolve_ref(e["values"]["creation_action_ref"], ("action",))
            require(
                creation["action"] == "create-test-vm"
                and any(
                    op["id"] == creation["id"] for op in self.observation_operations(e)
                ),
                "Creation reference must select the cited original VM creation operation.",
            )
        if e["values"] and e["check"] == "TV02":
            c = e["values"]["capacity"]
            hosts = self.resolve_ref(e["plan_ref"], ("plan",))["plan"]["context"][
                "host_ids"
            ]
            for key, validator in (
                ("host_available_memory_bytes", integer),
                ("host_required_memory_bytes", POS),
            ):
                require(
                    set(c[key]) == set(hosts),
                    "Capacity memory maps require exact host IDs.",
                )
                for value in c[key].values():
                    validator(value)
        if e["check"] in ("TV09", "TV10") and e["values"] is None:
            if self.current_rules:
                plan = self.resolve_ref(e["plan_ref"], ("plan",))["plan"]
                group = "dns_questions" if e["check"] == "TV09" else "endpoints"
                require(
                    e.get("obligation_id") in {x["id"] for x in plan["guest"][group]},
                    "Select the planned question or endpoint for unavailable evidence.",
                )
            else:
                require("obligation_id" not in e, "Unknown legacy observation field.")
        key = (e["check"], self.obligation(e))
        old = self.observations.get(key)
        if old is None or stamp(e["observed_at"]) >= stamp(old["observed_at"]):
            if old and (old["values"] != e["values"] or old["outcome"] != e["outcome"]):
                downstream = {
                    "TV01": CHECKS[2:],
                    "TV02": CHECKS[2:],
                    "TV03": CHECKS[3:],
                    "TV04": CHECKS[4:],
                    "TV05": CHECKS[5:],
                    "TV06": ("TV07",),
                    "TV07": (),
                    "TV08": ("TV09", "TV10"),
                    "TV09": ("TV10",),
                    "TV10": (),
                }
                self._change(downstream[e["check"]], e["observed_at"], e)
            self.observations[key] = e
        failed_operation = self.failed_probe_operation(e)
        if failed_operation is not None:
            self.probe_failures.setdefault(failed_operation, []).append(e["id"])

    def observe(
        self,
        check,
        values,
        observed_at,
        origin,
        now=None,
        prerequisite_refs=None,
        method=None,
        reviewer="Administrator",
        rationale="Supplied comparison",
        evidence_refs=None,
        outcome="observed",
        subject=None,
        upstream_refs=None,
        obligation_id=None,
    ):
        from template_vm_catalog import METHODS

        if (
            self.current_rules
            and check in ("TV09", "TV10")
            and values is None
            and obligation_id is None
            and self.plan
        ):
            group = "dns_questions" if check == "TV09" else "endpoints"
            planned = self.plan["guest"][group]
            if len(planned) == 1:
                obligation_id = planned[0]["id"]
        return self.append(
            "observe",
            dict(
                check=check,
                subject=subject
                or (
                    self.ref(self.owner)
                    if check in ("TV01", "TV02")
                    else self.binding_ref
                ),
                plan_ref=self.plan_ref,
                cycle_ref=self.cycle_ref,
                binding_ref=self.binding_ref,
                upstream_refs=(
                    self.upstream_refs() if upstream_refs is None else upstream_refs
                ),
                prerequisite_refs=prerequisite_refs or [],
                observed_at=observed_at,
                method=method or METHODS[check][0],
                reviewer=reviewer,
                rationale=rationale,
                outcome=outcome,
                values=values,
                evidence_refs=evidence_refs or ["Supplied observation evidence"],
                **(
                    {"obligation_id": obligation_id}
                    if obligation_id is not None
                    else {}
                ),
            ),
            origin,
            now,
        )

    def scope_for(self, action, endpoint_id=None, object_id=None):
        from template_vm_catalog import ACTIONS

        require(
            action in ACTIONS and self.plan is not None,
            "Select an action and qualified plan.",
        )
        b = self.binding or {}
        p = self.plan
        scope = dict(kind=action)
        if action == "import-template":
            scope.update(import_request_id=p["import_request_id"])
        elif action == "create-test-vm":
            scope.update(
                vm_request_id=p["vm_request_id"],
                template_id=b.get("template_id"),
                template_version=b.get("template_version"),
            )
        elif action == "start-test-vm":
            scope.update(vm_id=b.get("vm_id"))
        elif action == "guest-file-probe":
            mapping = self.current("TV06")
            m = mapping["values"] if mapping else {}
            scope.update(
                vm_id=b.get("vm_id"),
                boot_id=b.get("boot_id"),
                disk_id=m.get("disk_id"),
                filesystem_uuid=m.get("filesystem_uuid"),
                test_directory=p["guest"]["test_directory"],
                probe_bytes=p["guest"]["probe_bytes"],
            )
        elif action == "guest-connectivity-probe":
            scope.update(
                vm_id=b.get("vm_id"),
                boot_id=b.get("boot_id"),
                nic_id=b.get("nics", [{}])[0].get("nic_id") if b.get("nics") else None,
                endpoint_id=endpoint_id,
            )
        else:
            scope.update(
                object_kind="template", object_id=object_id or b.get("template_id")
            )
        return scope

    def gate(self, action, scope, now, recovery_of=None):
        from template_vm_catalog import ACTION_CHECKS, validate, SCOPES, enum

        validate(scope, dict(kind=enum(action), **SCOPES[action]))
        gaps = self.upstream_gaps(now)
        if (
            not self.cycle
            or self.needs_cycle
            or not stamp(self.cycle["start"]) <= now < stamp(self.horizon())
        ):
            gaps.append("Start a fresh current verification cycle.")
        expected = self.scope_for(
            action, scope.get("endpoint_id"), scope.get("object_id")
        )
        if scope != expected:
            gaps.append("Action scope differs from current qualified intent.")
        required = list(ACTION_CHECKS[action])
        if action == "guest-connectivity-probe":
            from ipaddress import ip_address

            endpoint = next(
                (
                    e
                    for e in self.plan["guest"]["endpoints"]
                    if e["id"] == scope["endpoint_id"]
                ),
                None,
            )
            if endpoint is None:
                gaps.append("Unknown endpoint.")
            else:
                try:
                    ip_address(endpoint["destination"])
                except ValueError:
                    questions = [
                        q
                        for q in self.plan["guest"]["dns_questions"]
                        if q["name"].rstrip(".").lower()
                        == endpoint["destination"].rstrip(".").lower()
                    ]
                    if not questions:
                        gaps.append("Named endpoint needs an intended DNS question.")
                    for q in questions:
                        if self.result("TV09", q["id"], now)[0] != "PASS":
                            gaps.append(
                                "Current configured-path DNS required: " + q["id"]
                            )
        for check in required:
            if self.result(check, now=now)[0] != "PASS":
                gaps.append("Current " + check + " required.")
        if action == "start-test-vm":
            row = self.current("TV04")
            route = self.current("TV02")
            if (
                not row
                or not row["values"]
                or not route
                or not route["values"]
                or row["values"]["current_status"] != route["values"]["stopped_label"]
            ):
                gaps.append("Starting requires observed qualified stopped state.")
        if action in ("import-template", "create-test-vm"):
            effect = "template-created" if action == "import-template" else "vm-created"
            for a in self.actions.values():
                if a["action"] != action:
                    continue
                state = self.operation_state(self.ref(a["id"]))
                if any(
                    e["kind"] == effect
                    for r in [a]
                    + [
                        x
                        for x in self.events.values()
                        if x["kind"] == "action-progress"
                        and x["action_ref"] == self.ref(a["id"])
                    ]
                    for e in r["effects"]
                ) or state["report"]["outcome"] in ("partial", "unknown"):
                    gaps.append(
                        "Observed creation or residual state consumes this lineage intent; separate recovery design required."
                    )
        if recovery_of is not None:
            old = self.resolve_ref(recovery_of, ("action",))
            state = self.operation_state(recovery_of)
            if (
                action not in ("guest-file-probe", "guest-connectivity-probe")
                or old["action"] != action
                or state["report"]["ended_at"] is None
                or state["conflicts"]
            ):
                gaps.append(
                    "Recovery requires one ended nonconflicting probe of the same kind."
                )
            candidate = dict(action=action, scope=scope, plan_ref=self.plan_ref)
            if not self.recovery_matches(old, candidate):
                gaps.append("Recovery must preserve the exact original obligation.")
            if not any(
                i["blocking"] and i["subject_ref"] == recovery_of
                for i in self.issues.values()
            ):
                gaps.append("Create a blocking issue against the original probe first.")
        gaps += self.history_blockers(now, recovery_of)
        return gaps

    def review(
        self,
        action,
        scope,
        request_id,
        origin,
        now=None,
        recovery_of=None,
        reviewer="Administrator",
        rationale="Reviewed native action prerequisites",
    ):
        from template_vm_catalog import ACTION_CHECKS

        now = now or utcnow()
        refs = []
        for check in ACTION_CHECKS[action]:
            row = self.current(check)
            if row:
                refs.append(self.ref(row["id"]))
        if action == "guest-connectivity-probe":
            refs += [
                self.ref(r["id"])
                for r in self.observations.values()
                if r["check"] == "TV09"
            ]
        if recovery_of:
            refs += [
                self.ref(i["id"])
                for i in self.issues.values()
                if i["blocking"] and i["subject_ref"] == recovery_of
            ]
        return self.append(
            "review",
            dict(
                action=action,
                request_id=request_id,
                plan_ref=self.plan_ref,
                binding_ref=self.binding_ref,
                scope=scope,
                cycle_ref=self.cycle_ref,
                prerequisite_refs=refs,
                generations=deepcopy(self.generations),
                expiry=self.horizon(),
                recovery_of=recovery_of,
                reviewer=reviewer,
                rationale=rationale,
            ),
            origin,
            now,
        )

    def _apply_review(self, e, at):
        require(
            e["plan_ref"] == self.plan_ref
            and e["binding_ref"] == self.binding_ref
            and e["cycle_ref"] == self.cycle_ref,
            "Review must freeze current plan, binding and cycle.",
        )
        require(
            e["generations"] == self.generations and e["expiry"] == self.horizon(),
            "Review generations/horizon differ from replay.",
        )
        for ref in e["prerequisite_refs"]:
            self.resolve_ref(ref, ("observe", "issue", "action", "action-progress"))
        from template_vm_catalog import ACTION_CHECKS

        for check in ACTION_CHECKS[e["action"]]:
            row = self.current(check)
            require(
                row is not None and self.ref(row["id"]) in e["prerequisite_refs"],
                "Review omitted required exact prerequisite reference.",
            )
        if e["recovery_of"]:
            issues = [
                self.ref(i["id"])
                for i in self.issues.values()
                if i["blocking"] and i["subject_ref"] == e["recovery_of"]
            ]
            require(
                issues and all(r in e["prerequisite_refs"] for r in issues),
                "Recovery review omitted matching issue.",
            )
        for old in self.receipts.values():
            require(
                old["request_id"] != e["request_id"], "Review request ID already used."
            )
        if e["action"] == "import-template":
            require(
                e["request_id"] == self.plan["import_request_id"],
                "Wrong import request.",
            )
        if e["action"] == "create-test-vm":
            require(e["request_id"] == self.plan["vm_request_id"], "Wrong VM request.")
        gaps = self.gate(e["action"], e["scope"], at, e["recovery_of"])
        require(not gaps, "; ".join(gaps))
        self.receipts[e["id"]] = e

    def record_action(self, payload, origin, now=None):
        return self.append("action", payload, origin, now)

    def progress(self, payload, origin, now=None):
        return self.append("action-progress", payload, origin, now)

    def _apply_operation(self, e, at):
        if e["kind"] == "action":
            self.resolve_ref(e["plan_ref"], ("plan",))
            if e["binding_ref"]:
                self.resolve_ref(e["binding_ref"], ("bind",))
            if e["receipt_ref"]:
                self.resolve_ref(e["receipt_ref"], ("review",))
            start = stamp(e["started_at"])
            require(start <= at, "Future action start.")
            require(
                not any(
                    a["request_id"] == e["request_id"] for a in self.actions.values()
                ),
                "One original operation per request; use action-progress for additional reports.",
            )
            self.actions[e["id"]] = e
        else:
            a = self.resolve_ref(e["action_ref"], ("action",))
            start = stamp(a["started_at"])
            state = self.operation_state(e["action_ref"])
            require(
                e["previous_report_ref"] == self.ref(state["latest"]["id"]),
                "Progress must reference latest prior same-operation report.",
            )
        if e["ended_at"] is not None:
            require(start <= stamp(e["ended_at"]) <= at, "Invalid actual action end.")
        for effect in e["effects"]:
            if effect["observed_at"] is not None:
                require(
                    start <= stamp(effect["observed_at"]) <= at,
                    "Invalid effect observation time.",
                )

    def record_issue(
        self,
        subject_ref,
        check,
        expected,
        observed,
        impact,
        owner,
        blocking,
        evidence_refs,
        origin,
        now=None,
    ):
        return self.append(
            "issue",
            dict(
                subject_ref=subject_ref,
                check=check,
                expected=expected,
                observed=observed,
                impact=impact,
                owner=owner,
                blocking=blocking,
                evidence_refs=evidence_refs,
            ),
            origin,
            now,
        )

    def correct(
        self,
        issue_ref,
        action_ref,
        attempted_at,
        result,
        decision,
        evidence_refs,
        origin,
        now=None,
    ):
        return self.append(
            "correction",
            dict(
                issue_ref=issue_ref,
                action_ref=action_ref,
                attempted_at=attempted_at,
                result=result,
                decision=decision,
                evidence_refs=evidence_refs,
            ),
            origin,
            now,
        )

    def resolve(
        self,
        issue_ref,
        correction_ref,
        recheck_refs,
        reviewer,
        rationale,
        origin,
        now=None,
    ):
        return self.append(
            "resolve",
            dict(
                issue_ref=issue_ref,
                correction_ref=correction_ref,
                recheck_refs=recheck_refs,
                reviewer=reviewer,
                rationale=rationale,
            ),
            origin,
            now,
        )

    def _apply_issue_event(self, e, at):
        if e["kind"] == "issue":
            if e["subject_ref"] != self.ref(self.owner):
                self.resolve_ref(
                    e["subject_ref"], ("observe", "action", "bind", "plan")
                )
            self.issues[e["id"]] = e
        elif e["kind"] == "correction":
            issue = self.resolve_ref(e["issue_ref"], ("issue",))
            require(
                stamp(issue["at"]) <= stamp(e["attempted_at"]) <= at,
                "Correction chronology invalid.",
            )
            if e["action_ref"]:
                a = self.resolve_ref(e["action_ref"], ("action",))
                require(
                    stamp(a["started_at"]) >= stamp(issue["at"])
                    and stamp(e["attempted_at"]) >= stamp(a["started_at"]),
                    "Correction action predates its issue.",
                )
            require(
                e["action_ref"] is not None or e["result"] == "proposed",
                "Unexecuted correction is proposed only.",
            )
        else:
            issue = self.resolve_ref(e["issue_ref"], ("issue",))
            correction = self.resolve_ref(e["correction_ref"], ("correction",))
            require(
                correction["issue_ref"] == e["issue_ref"]
                and correction["result"] == "succeeded"
                and correction["action_ref"] is not None,
                "Resolution requires performed successful correction for this issue.",
            )
            action = self.resolve_ref(correction["action_ref"], ("action",))
            state = self.operation_state(correction["action_ref"])
            require(
                self.eligible(correction["action_ref"]),
                "Resolution correction operation is unqualified.",
            )
            for ref in e["recheck_refs"]:
                row = self.resolve_ref(ref, ("observe",))
                require(
                    row["sequence"] > action["sequence"]
                    and stamp(row["observed_at"]) >= stamp(state["report"]["ended_at"])
                    and self.assess(row, at)[0] == "PASS",
                    "Resolution needs fresh passing post-correction rechecks.",
                )
                require(
                    issue["check"] is None or row["check"] == issue["check"],
                    "Resolution recheck does not match issue check.",
                )
                require(
                    correction["action_ref"] in row["prerequisite_refs"],
                    "Resolution recheck must cite correcting action.",
                )
            subject = (
                self.resolve_ref(issue["subject_ref"])
                if issue["subject_ref"] != self.ref(self.owner)
                else None
            )
            if subject and subject["kind"] == "action":
                require(
                    self.recovery_matches(subject, action),
                    "Resolution is not the same probe obligation.",
                )
                receipt = self.resolve_ref(action["receipt_ref"], ("review",))
                require(
                    receipt["recovery_of"] == issue["subject_ref"],
                    "Correction receipt must name original probe recovery.",
                )

    def resolution_for(self, issue, now):
        resolutions = [
            e
            for e in self.events.values()
            if e["kind"] == "resolve" and e["issue_ref"] == self.ref(issue["id"])
        ]
        for e in reversed(resolutions):
            if all(
                self.assess(self.resolve_ref(r, ("observe",)), now)[0] == "PASS"
                for r in e["recheck_refs"]
            ):
                return e
        return None
