"""Append-only schema7 state. All native operations remain administrator-run."""

from copy import deepcopy
from preparation_model import identifier, require
from readiness_model import stamp, utcnow
from template_vm_catalog import validate, REF
from template_vm_records import validate_payload as validate_seed
from storage_network_records import validate_payload as validate_upstream
from storage_network_model import all_origins, digest
from live_migration_catalog import (
    RULESET,
    STANDALONE_RULESET,
    SHE_RULESET,
    SOURCES,
    validate_event,
)
from live_migration_adapters import (
    seed_certificate,
    reference_inventory,
    ancestry_gaps,
    historical_dependencies,
)
from live_migration_operations import Operations
from live_migration_assessment import Assessment


class LiveMigrationSession(Operations, Assessment):
    @classmethod
    def _empty(cls, seed, now, owner=None, ruleset=None):
        s = cls()
        standalone = seed.base.base.plan["topology"] == "standalone"
        current = (
            STANDALONE_RULESET
            if standalone
            else SHE_RULESET if seed.she_walkthrough else RULESET
        )
        ruleset = ruleset or current
        require(
            ruleset in (RULESET, current),
            "Migration rules must match the retained topology and guest record.",
        )
        s.strict_from = None if ruleset == RULESET else 1
        s.she_walkthrough = ruleset == SHE_RULESET
        s.owner = owner or identifier()
        s.seed = deepcopy(seed)
        s.upstream = deepcopy(seed.base)
        s._data = dict(
            schema=7,
            record_id=s.owner,
            created_at=now.isoformat(),
            base=seed.to_dict(),
            live_migration=dict(ruleset=ruleset, sources=list(SOURCES), events=[]),
        )
        s.certificate = seed_certificate(seed, now)
        from live_migration_catalog import CERTIFICATE

        validate(s.certificate, CERTIFICATE)
        if ruleset == RULESET and not seed.she_walkthrough:
            from template_vm_catalog import REFS

            validate(s.certificate["dependency_refs"], REFS)
        s.ancestry_contexts = historical_dependencies(s.seed)
        s.ancestry_blockers = ancestry_gaps(
            s.seed, s.upstream, now, s.ancestry_contexts
        )
        s.events = {}
        s.plan = s.cycle = None
        s.plan_ref = s.cycle_ref = None
        s.upstream_ref = dict(
            owner=s.upstream._data["record_id"], id=s.upstream._data["record_id"]
        )
        s.observations = {}
        s.actions = {}
        s.receipts = {}
        s.issues = {}
        s.changes = []
        s.generation = 0
        s.placement = seed.binding["host_id"]
        s.last_known_placement = s.placement
        s.placement_time = now
        s.boot = seed.binding["boot_id"]
        s.effects_seen = set()
        s.continuity_broken = False
        s.needs_cycle = True
        s.pending = False
        s.retained_attempts = []
        return s

    @classmethod
    def from_template(cls, seed, now=None, retained=()):
        from live_migration_records import check_bounds, owner_inventory

        now = now or utcnow()
        validated = validate_seed(seed.to_dict(), now)
        s = cls._empty(validated, now)
        for previous in retained:
            data = previous.to_dict() if hasattr(previous, "to_dict") else previous
            if data.get("schema") == 7 and s.same_lineage(data):
                require(
                    not any(
                        e["kind"] == "action" and e["payload"]["action"] == "migrate"
                        for e in data["live_migration"]["events"]
                    ),
                    "Retained lineage already contains a migration attempt; reopen that record.",
                )
        check_bounds(s._data)
        owner_inventory(s._data)
        return s

    def same_lineage(self, data):
        """A new envelope/seed owner cannot change the deployment/VM lineage."""
        if data.get("schema") != 7:
            return False
        plans = [
            e["payload"]["plan"]
            for e in data["base"]["template_vm"]["events"]
            if e["kind"] == "plan"
        ]
        bindings = [
            e["payload"]["binding"]
            for e in data["base"]["template_vm"]["events"]
            if e["kind"] == "bind"
        ]
        if (
            plans
            and bindings
            and bindings[-1]["vm_id"] == self.seed.binding["vm_id"]
            and all(
                plans[-1]["context"][key] == self.seed.plan["context"][key]
                for key in ("engine_id", "dc_id", "cluster_id")
            )
        ):
            return True
        for event in data["live_migration"]["events"]:
            if event["kind"] == "plan":
                plan = event["payload"]
                context = self.seed.plan["context"]
                if plan["vm_id"] == self.seed.binding["vm_id"] and all(
                    plan["context"][key] == context[key]
                    for key in ("engine_id", "dc_id", "cluster_id")
                ):
                    return True
        return data["base"]["record_id"] == self.seed.owner

    def retain_attempt_history(self, retained):
        for previous in retained:
            data = previous.to_dict() if hasattr(previous, "to_dict") else previous
            if self.same_lineage(data):
                if data["record_id"] == self.owner:
                    old = data["live_migration"]
                    incoming = self._data["live_migration"]
                    require(
                        {k: v for k, v in data.items() if k != "live_migration"}
                        == {
                            k: v for k, v in self._data.items() if k != "live_migration"
                        }
                        and old["ruleset"] == incoming["ruleset"]
                        and old["sources"] == incoming["sources"]
                        and incoming["events"][: len(old["events"])] == old["events"],
                        "Known same-owner history must remain an exact append-only prefix.",
                    )
                    continue
                attempts = [
                    e
                    for e in data["live_migration"]["events"]
                    if e["kind"] == "action" and e["payload"]["action"] == "migrate"
                ]
                for event in attempts:
                    self.retained_attempts.append(deepcopy(event))

    def ref(self, id):
        return dict(owner=self.owner, id=id)

    def to_dict(self):
        return deepcopy(self._data)

    def origins(self):
        return all_origins(self._data)

    def resolve_ref(self, ref, kinds=None, external=False):
        validate(ref, REF)
        if ref["owner"] == self.owner:
            require(ref["id"] in self.events, "Unknown or forward reference.")
            event = self.events[ref["id"]]
        else:
            require(external, "Wrong reference owner.")
            if ref == self.upstream_ref:
                return dict(kind="upstream", id=ref["id"])
            key = (ref["owner"], ref["id"])
            event = reference_inventory(self.upstream._data).get(key)
            if event is None:
                event = reference_inventory(self._data["base"]).get(key)
            else:
                # Detach the requested item, not the entire storage journal.
                event = deepcopy(event)
            require(event is not None, "Unknown external reference.")
            if "payload" in event:
                event = dict(event, **event["payload"])
        require(kinds is None or event.get("kind") in kinds, "Wrong reference type.")
        return event

    def append(self, kind, payload, origin, now=None):
        from live_migration_records import check_bounds, owner_inventory

        now = now or utcnow()
        if (
            kind == "upstream-refresh"
            and isinstance(payload, dict)
            and set(payload) == {"record"}
        ):
            before = self.upstream.to_dict()
            incoming = payload["record"]
            require(
                isinstance(incoming, dict)
                and isinstance(incoming.get("storage_networking"), dict)
                and isinstance(incoming["storage_networking"].get("events"), list),
                "Expected a schema5 storage record.",
            )
            prior_count = len(before["storage_networking"]["events"])
            payload = dict(
                events=incoming["storage_networking"]["events"][prior_count:],
                previous_digest=digest(before),
                new_digest=digest(incoming),
            )
        event = dict(
            id=identifier(),
            seq=len(self.events) + 1,
            kind=kind,
            at=now.isoformat(),
            origin=origin,
            payload=deepcopy(payload),
        )
        # Storage histories are read-only during this transaction. _refresh
        # validates a separate record before replacing the current projection.
        # Keep the seed's mutable assessment caches on the candidate.
        memo = {
            id(self._data["base"]): self._data["base"],
            id(self.upstream): self.upstream,
            id(self.seed.base): self.seed.base,
            id(self.seed._data["base"]): self.seed._data["base"],
        }
        candidate = deepcopy(self, memo)
        candidate._apply(event)
        candidate._data["live_migration"]["events"].append(event)
        check_bounds(candidate._data)
        owner_inventory(candidate._data)
        candidate.projection_bounds()
        self.__dict__ = candidate.__dict__
        return self.ref(event["id"])

    def projection_bounds(self):
        require(
            len(
                {
                    (
                        r["check"],
                        endpoint,
                        self.observation_phase(r),
                    )
                    for r in self.observations.values()
                    for endpoint in (
                        [self.observation_endpoint(r)]
                        if r["check"] != "LM10"
                        or self.observation_endpoint(r) is not None
                        else [ep["id"] for ep in self.seed.plan["guest"]["endpoints"]]
                    )
                }
            )
            + len(self.seed.observations)
            + len(self.upstream.observations)
            + len(self.upstream.base.observations)
            <= 100,
            "Current observation limit exceeded.",
        )
        self.seed.check_projection_bounds()

    def _apply(self, event):
        validate_event(
            event, self.current_rules(len(self.events) + 1), self.she_walkthrough
        )
        p = event["payload"]
        kind = event["kind"]
        at = stamp(event["at"])
        require(
            event["seq"] == len(self.events) + 1
            and event["id"] not in self.events
            and event["id"] != self.owner,
            "Invalid sequence or duplicate owner/event ID.",
        )
        previous = (
            next(reversed(self.events.values()))["at"]
            if self.events
            else self._data["created_at"]
        )
        require(stamp(previous) <= at, "Nonmonotonic supply time.")

        def actual_times(value):
            if isinstance(value, dict):
                for key, item in value.items():
                    if (
                        key
                        in (
                            "started_at",
                            "ended_at",
                            "observed_at",
                            "scheduled_at",
                            "effective_at",
                            "reported_at",
                            "reviewed_at",
                            "evaluated_at",
                        )
                        and item is not None
                    ):
                        require(
                            stamp(item) <= at, "Future actual time in event payload."
                        )
                    if key != "record":
                        actual_times(item)
            elif isinstance(value, list):
                for item in value:
                    actual_times(item)

        actual_times(p)
        e = {k: v for k, v in event.items() if k != "payload"}
        e.update(deepcopy(p))
        if kind == "plan":
            self._plan(e)
        elif kind == "cycle":
            require(e["plan_ref"] == self.plan_ref, "Cycle needs current plan.")
            require(
                e["upstream_ref"] == self.upstream_ref,
                "Cycle needs current upstream snapshot.",
            )
            require(
                stamp(self.events[self.plan_ref["id"]]["at"])
                <= stamp(e["started_at"])
                <= at
                < stamp(e["expires_at"])
                <= stamp(self.upstream.horizon()),
                "Cycle must fit current upstream horizon.",
            )
            require(
                e["placement_generation"] == self.generation,
                "Wrong placement generation.",
            )
            if e["phase"] == "destination":
                require(
                    self.migration() is not None
                    and self.placement == self.plan["destination_host_id"],
                    "Establish destination placement effect before destination cycle.",
                )
                if self.she_walkthrough:
                    state = self.operation_state(self.ref(self.migration()["id"]))
                    report = state["report"]
                    require(
                        report["ended_at"]
                        and stamp(e["started_at"]) > stamp(report["ended_at"])
                        and all(
                            stamp(e["started_at"]) > stamp(effect["observed_at"])
                            for effect in report["effects"]
                        ),
                        "Start the destination checks after the migration end and observed placement.",
                    )
            else:
                require(
                    self.migration() is None,
                    "A migration attempt consumes baseline phase.",
                )
            self.cycle = e
            self.cycle_ref = self.ref(e["id"])
            self.needs_cycle = False
        elif kind == "upstream-refresh":
            self._refresh(e, at)
        elif kind == "observe":
            self._observe(e, at)
        elif kind == "review":
            self._review(e, at)
        elif kind in ("action", "action-progress"):
            self._operation(e, at)
        elif kind == "change":
            for ref in e["targets"]:
                if ref != self.ref(self.owner):
                    self.resolve_ref(ref, external=True)
            require(
                e["effective_at"] is None or stamp(e["effective_at"]) <= at,
                "Future effective time.",
            )
            self.changes.append(e)
            self.needs_cycle = True
            self.generation += 1
        elif kind == "reopen":
            if "ruleset" in e:
                require(
                    self.strict_from is None and e["ruleset"] == self.next_ruleset(),
                    "Unexpected migration rules transition.",
                )
                self.strict_from = e["seq"]
                self.she_walkthrough = e["ruleset"] == SHE_RULESET
            self.needs_cycle = True
        else:
            self._issue_event(e, at)
        self.events[e["id"]] = e
        for name in ("_assessment_cache", "_upstream_cache", "_eligibility_cache"):
            self.__dict__.pop(name, None)

    def _plan(self, e):
        require(
            self.migration() is None,
            "Direction/protocol freeze after first migration attempt.",
        )
        require(
            e["context"] == self.seed.plan["context"],
            "Plan Context differs from immutable seed.",
        )
        require(
            e["seed_binding_ref"] == self.seed.binding_ref
            and e["vm_id"] == self.seed.binding["vm_id"],
            "Wrong seed Binding/VM.",
        )
        hosts = e["context"]["host_ids"]
        require(
            e["source_host_id"] == self.seed.binding["host_id"]
            and e["destination_host_id"] in hosts
            and e["source_host_id"] != e["destination_host_id"],
            "Select observed source and exact peer.",
        )
        for key, action in (
            ("creation_ref", "create-test-vm"),
            ("start_ref", "start-test-vm"),
        ):
            original = self.seed.resolve_ref(e[key], ("action",))
            require(
                original["action"] == action and self.seed.eligible(e[key]),
                "Qualified original creation/start required.",
            )
        protocol = e["observation_protocol"]
        require(
            any(
                x["id"] == protocol["endpoint_id"] and x["method"] == protocol["method"]
                for x in self.seed.plan["guest"]["endpoints"]
            ),
            "Protocol endpoint/method differs from guest intent.",
        )
        for ref in e["qualification_refs"]:
            if isinstance(ref, dict):
                self.resolve_ref(ref, external=True)
        self.plan = e
        self.plan_ref = self.ref(e["id"])
        self.needs_cycle = True

    def _refresh(self, e, at):
        old = self.upstream.to_dict()
        if "record" in e:
            new = e["record"]
        else:
            new = self.upstream.to_dict()
            new["storage_networking"]["events"].extend(e["events"])
            require(
                digest(old) == e["previous_digest"] and digest(new) == e["new_digest"],
                "Refresh must continue the exact storage owner, base and event history.",
            )
        candidate = validate_upstream(new, at)
        require(
            {k: v for k, v in old.items() if k != "storage_networking"}
            == {k: v for k, v in new.items() if k != "storage_networking"},
            "Changed upstream owner/base.",
        )
        prior = old["storage_networking"]
        updated = new["storage_networking"]
        require(
            prior["ruleset"] == updated["ruleset"]
            and prior["sources"] == updated["sources"]
            and updated["events"][: len(prior["events"])] == prior["events"],
            "Upstream refresh must preserve exact prefix.",
        )
        self.ancestry_blockers = ancestry_gaps(
            self.seed,
            candidate,
            stamp(self._data["created_at"]),
            self.ancestry_contexts,
        )
        self.upstream = candidate
        e["storage_cutoff"] = len(updated["events"])
        self.upstream_ref = self.ref(e["id"])
        self.needs_cycle = True

    def observation_phase(self, row):
        return (
            self.resolve_ref(row["cycle_ref"], ("cycle",))["phase"]
            if row["check"] in ("LM07", "LM08", "LM09", "LM10")
            else ""
        )

    def observation_endpoint(self, row):
        value = row["values"] or {}
        if value.get("endpoint_id") is not None:
            return value["endpoint_id"]
        if row["check"] == "LM10" and row["subject"] != self.ref(self.owner):
            subject = self.resolve_ref(row["subject"], ("action",))
            if subject["action"] == "endpoint-probe":
                return subject["scope"]["endpoint_id"]
        # An unavailable owner-wide LM10 cannot silently preserve an endpoint PASS.
        return None

    def current(self, check, endpoint=None, phase=None):
        phase = phase or (self.cycle["phase"] if self.cycle else "baseline")
        candidates = [
            r
            for r in self.observations.values()
            if r["check"] == check
            and (
                check not in ("LM07", "LM08", "LM09", "LM10")
                or self.observation_phase(r) == phase
            )
            and (endpoint is None or self.observation_endpoint(r) in (None, endpoint))
        ]
        return (
            max(candidates, key=lambda r: (stamp(r["observed_at"]), r["seq"]))
            if candidates
            else None
        )

    def _observe(self, e, at):
        self.resolve_ref(e["plan_ref"], ("plan",))
        cycle = self.resolve_ref(e["cycle_ref"], ("cycle",))
        require(
            stamp(e["observed_at"]) <= at
            and stamp(e["observed_at"]) >= stamp(self._data["created_at"]),
            "Observation outside creation/supply window.",
        )
        if e["subject"] != self.ref(self.owner):
            self.resolve_ref(e["subject"], ("action",))
        for ref in e["dependency_refs"]:
            self.resolve_ref(ref, external=True)
        v = e["values"] or {}
        check = e["check"]
        for key in ("guest_refs",):
            for ref in v.get(key, []):
                self.resolve_ref(ref, external=True)
        for key in ("monitor_ref", "migration_ref", "probe_ref"):
            if key in v:
                self.resolve_ref(v[key], ("action",))
        if check == "LM01" and v:
            require(
                v["seed_certificate"] == self.certificate,
                "Seed certificate does not match derived TV11 dependencies.",
            )
            self.resolve_ref(v["upstream_ref"], external=True)
        if check == "LM03" and v:
            for host in v["host_checks"]:
                for ref in host["storage_refs"] + host["network_refs"]:
                    self.resolve_ref(ref, external=True)
        if check in ("LM05", "LM11") and v:
            from live_migration_catalog import SAMPLE

            for sample in ([v["first_sample"]] if check == "LM05" else v["samples"]):
                validate(sample, SAMPLE)
                require(
                    stamp(sample["scheduled_at"]) <= at
                    and (
                        sample["observed_at"] is None
                        or stamp(sample["observed_at"]) <= at
                    ),
                    "Future sample.",
                )
        if check == "LM06" and v:
            if v["actual_host_id"] != self.placement:
                self.generation += 1
                self.placement = v["actual_host_id"]
                self.needs_cycle = True
            if v["boot_id"] != self.seed.binding["boot_id"]:
                self.continuity_broken = True
        self.observations[e["id"]] = e

    def migration(self):
        return next(
            (a for a in self.actions.values() if a["action"] == "migrate"), None
        )

    def horizon(self):
        return (
            min(self.cycle["expires_at"], self.upstream.horizon(), key=stamp)
            if self.cycle
            else self._data["created_at"]
        )

    def upstream_gaps(self, now):
        key = (len(self.events), now.isoformat())
        cache = getattr(self, "_upstream_cache", {})
        if key not in cache:
            gaps = list(self.upstream.summary(now)["blockers"])
            gaps += self.ancestry_blockers
            cache[key] = gaps
            self._upstream_cache = cache
        return list(cache[key])

    def monitor_budget(self):
        """Current observation slots and the minimum rows still needed before a clean finish."""
        from live_migration_records import counts, CAPS, storage_form

        key = len(self.events)
        cached = getattr(self, "_monitor_budget_cache", None)
        if cached is None or cached[0] != key:
            used = counts(storage_form(self._data))["observations"]
            self._monitor_budget_cache = (key, used)
        else:
            used = cached[1]
        pending_baseline = sum(
            not (
                self.cycle
                and (row := self.current(code))
                and row["cycle_ref"] == self.cycle_ref
            )
            for code in ("LM01", "LM02", "LM03", "LM04")
        )
        # LM05 and its first sample, destination LM01–03 and LM06–10,
        # plus the LM11 row. Every extra recheck consumes another slot.
        minimum = pending_baseline + 10 + len(self.seed.plan["guest"]["endpoints"])
        return used, CAPS["observations"], minimum

    def begin_cycle(self, phase, now, expiry, origin="administrator"):
        return self.append(
            "cycle",
            dict(
                plan_ref=self.plan_ref,
                started_at=now.isoformat(),
                expires_at=expiry.isoformat(),
                upstream_ref=self.upstream_ref,
                phase=phase,
                placement_generation=self.generation,
            ),
            origin,
            now,
        )

    def reopen(self, origin="administrator", now=None):
        payload = dict(reason="Reopened; collect fresh current facts.")
        if self.strict_from is None and self.next_ruleset() != RULESET:
            payload["ruleset"] = self.next_ruleset()
        return self.append("reopen", payload, origin, now)

    def next_ruleset(self):
        if self.seed.she_walkthrough:
            return SHE_RULESET
        return (
            STANDALONE_RULESET
            if self.seed.base.base.plan["topology"] == "standalone"
            else RULESET
        )

    def current_rules(self, seq):
        return self.strict_from is not None and seq >= self.strict_from
