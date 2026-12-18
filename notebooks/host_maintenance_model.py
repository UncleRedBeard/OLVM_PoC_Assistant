"""Transactional schema8 journal of administrator-supplied maintenance evidence."""

from copy import deepcopy

from preparation_model import identifier, require
from readiness_model import stamp, utcnow
from storage_network_model import all_origins
from storage_network_records import validate_payload as validate_upstream
from live_migration_records import validate_payload as validate_seed
from live_migration_adapters import reference_inventory
from template_vm_catalog import REF, validate
from host_maintenance_catalog import (
    RULESET,
    STANDALONE_RULESET,
    SHE_RULESET,
    SOURCES,
    validate_event,
)
from host_maintenance_operations import Operations
from host_maintenance_assessment import Assessment


class HostMaintenanceSession(Operations, Assessment):
    @classmethod
    def _empty(
        cls,
        seed,
        now,
        owner=None,
        _certificate=None,
        _shared=False,
        _base=None,
        ruleset=None,
    ):
        from host_maintenance_adapters import seed_certificate

        s = cls()
        s.owner = owner or identifier()
        s.seed = seed if _shared else deepcopy(seed)
        s.template = s.seed.seed
        # Only internal read-only prefixes borrow the original storage state.
        # A refresh validates and replaces the whole projection.
        s.upstream = seed.upstream if _shared else deepcopy(seed.upstream)
        standalone = not s.template.plan["context"]["she_engine_vm_id"]
        inherited_ha = seed.current("LM01")
        host01 = s.template.plan["context"]["host_ids"][0]
        she_peer = bool(
            seed.she_walkthrough
            and seed.placement == host01
            and inherited_ha
            and inherited_ha["values"]
            and all(
                inherited_ha["values"].get(role, {}).get("owner") == "host01"
                for role in ("host01", "host02")
            )
        )
        if ruleset is None:
            ruleset = (
                SHE_RULESET
                if she_peer
                else STANDALONE_RULESET if standalone else RULESET
            )
        require(
            ruleset == RULESET
            or (standalone and ruleset == STANDALONE_RULESET)
            or (she_peer and ruleset == SHE_RULESET),
            "Maintenance ruleset differs from the qualified topology and placement.",
        )
        s._data = dict(
            schema=8,
            record_id=s.owner,
            created_at=now.isoformat(),
            base=_base if _base is not None else seed.to_dict(),
            host_maintenance=dict(ruleset=ruleset, sources=list(SOURCES), events=[]),
        )
        s.certificate = (
            deepcopy(_certificate)
            if _certificate is not None
            else seed_certificate(s.seed, now)
        )
        s.plan = s.plan_ref = s.cycle = s.cycle_ref = None
        owner5 = s.upstream._data["record_id"]
        s.upstream_ref = dict(owner=owner5, id=owner5)
        s.events, s.observations, s.actions, s.receipts, s.issues = {}, {}, {}, {}, {}
        s.reports, s.children = {}, {}
        s.statuses, s.changes, s.retained_attempts = [], [], []
        s.generation = 0
        s.needs_cycle = True
        s.pending = False
        s.continuity_broken = False
        s.effects_seen = set()
        s.positions = {s.template.binding["vm_id"]: seed.placement}
        s.position_times = {s.template.binding["vm_id"]: now}
        s.host_states = {h: "Up" for h in s.template.plan["context"]["host_ids"]}
        s.host_state_times = {h: now for h in s.host_states}
        return s

    @classmethod
    def from_migration(cls, seed, now=None, retained=()):
        from host_maintenance_records import check_bounds, owner_inventory

        now = now or utcnow()
        validated = validate_seed(seed.to_dict(), now)
        s = cls._empty(validated, now)
        s.retain_attempt_history(retained)
        require(
            not s.retained_attempts,
            "Known maintenance attempts exist; reopen their original record.",
        )
        check_bounds(s._data)
        owner_inventory(s._data)
        return s

    def __deepcopy__(self, memo):
        # Copy stable attributes into a distinct object dictionary. In particular,
        # replay caches contain sessions and must not become transactional state.
        candidate = type(self).__new__(type(self))
        memo[id(self)] = candidate
        for key, value in self.__dict__.items():
            if not key.endswith("_cache"):
                setattr(candidate, key, deepcopy(value, memo))
        return candidate

    def to_dict(self):
        return deepcopy(self._data)

    def ref(self, id):
        return dict(owner=self.owner, id=id)

    def origins(self):
        return all_origins(self._data)

    def ancestry_changes(self):
        """Local late discoveries also qualify the immutable inherited starts."""
        cache = self.__dict__.setdefault("_ancestry_changes_cache", {})
        key = len(self.changes)
        if key in cache:
            return list(cache[key])
        changes = [
            c
            for c in self.changes
            if any(r["owner"] != self.owner for r in c["targets"])
        ]
        if not changes:
            cache[key] = []
            return []
        inventory = reference_inventory(self._data["base"])

        def refs(value):
            if isinstance(value, dict):
                if set(value) == {"owner", "id"}:
                    yield value
                else:
                    for item in value.values():
                        yield from refs(item)
            elif isinstance(value, list):
                for item in value:
                    yield from refs(item)

        gaps = []
        for seed in (self.template, self.seed):
            for action in seed.actions.values():
                pending = [seed.ref(action["id"])]
                consumed = set()
                while pending:
                    ref = pending.pop()
                    identity = ref["owner"], ref["id"]
                    if identity in consumed:
                        continue
                    consumed.add(identity)
                    if identity in inventory:
                        pending.extend(refs(inventory[identity]))
                for change in changes:
                    if (
                        change["effective_at"] is None
                        or stamp(change["effective_at"]) <= stamp(action["started_at"])
                    ) and any(
                        (r["owner"], r["id"]) in consumed for r in change["targets"]
                    ):
                        gaps.append(
                            "Late inherited prerequisite change disqualifies "
                            + action["action"]
                            + ": "
                            + change["id"]
                        )
        cache[key] = list(dict.fromkeys(gaps))
        return list(cache[key])

    @property
    def she_guide(self):
        return self._data["host_maintenance"]["ruleset"] == SHE_RULESET

    @property
    def guided_peer(self):
        first, second = self.template.plan["context"]["host_ids"]
        if self.she_guide:
            return first
        if (
            self._data["host_maintenance"]["ruleset"] == STANDALONE_RULESET
            and self.seed.placement == second
        ):
            return second
        return None

    @property
    def strict_clear(self):
        return bool(
            self.plan
            and self.plan["route"] == "already-clear"
            and self.plan["peer_host_id"] == self.guided_peer
        )

    def binding(self):
        binding = deepcopy(self.template.binding)
        binding["host_id"] = self.positions[binding["vm_id"]]
        return binding

    def same_lineage(self, data):
        if data.get("schema") != 8:
            return False
        seed = data.get("base", {})
        if seed.get("record_id") == self.seed.owner:
            return True
        plans = [
            e["payload"]
            for e in data["host_maintenance"]["events"]
            if e["kind"] == "plan"
        ]
        context = self.template.plan["context"]
        return any(
            p["test_binding"]["vm_id"] == self.template.binding["vm_id"]
            and all(
                p["context"][k] == context[k]
                for k in ("engine_id", "dc_id", "cluster_id")
            )
            for p in plans
        )

    def retain_attempt_history(self, records):
        for previous in records:
            data = previous.to_dict() if hasattr(previous, "to_dict") else previous
            if not self.same_lineage(data):
                continue
            if data["record_id"] == self.owner:
                old, new = data["host_maintenance"], self._data["host_maintenance"]
                require(
                    {k: v for k, v in data.items() if k != "host_maintenance"}
                    == {k: v for k, v in self._data.items() if k != "host_maintenance"}
                    and old["ruleset"] == new["ruleset"]
                    and old["sources"] == new["sources"]
                    and new["events"][: len(old["events"])] == old["events"],
                    "Known same-owner history must remain an exact append-only prefix.",
                )
                continue
            self.retained_attempts.extend(
                deepcopy(e)
                for e in data["host_maintenance"]["events"]
                if e["kind"] == "action"
            )

    def resolve_ref(self, ref, kinds=None, external=False):
        validate(ref, REF)
        if ref["owner"] == self.owner:
            require(ref["id"] in self.events, "Unknown or forward reference.")
            event = self.events[ref["id"]]
        else:
            require(external, "Wrong reference owner.")
            if ref == self.upstream_ref:
                return dict(kind="upstream", id=ref["id"])
            if not hasattr(self, "_external_cache"):
                self._external_cache = reference_inventory(self._data["base"])
                self._external_cache.update(reference_inventory(self.upstream._data))
            inventory = self._external_cache
            event = inventory.get((ref["owner"], ref["id"]))
            require(event is not None, "Unknown external reference.")
            if "payload" in event:
                event = dict(event, **event["payload"])
        require(kinds is None or event.get("kind") in kinds, "Wrong reference type.")
        return event

    def append(self, kind, payload, origin, now=None):
        from host_maintenance_records import check_bounds, owner_inventory

        now = now or utcnow()
        event = dict(
            id=identifier(),
            seq=len(self.events) + 1,
            kind=kind,
            at=now.isoformat(),
            origin=origin,
            payload=deepcopy(payload),
        )
        # The immutable ancestry is never an append target; current state and
        # all editable journal containers remain detached. Public deepcopy still
        # produces an entirely independent session.
        memo = {
            id(self.seed): self.seed,
            id(self.template): self.template,
            id(self.upstream): self.upstream,
            id(self._data["base"]): self._data["base"],
        }
        candidate = deepcopy(self, memo)
        candidate._apply(event)
        candidate._data["host_maintenance"]["events"].append(event)
        check_bounds(candidate._data)
        owner_inventory(candidate._data)
        candidate.projection_bounds()
        self.__dict__.clear()
        self.__dict__.update(candidate.__dict__)
        return self.ref(event["id"])

    def historical_view(self, seq):
        """Give callers a detached prefix they can edit without affecting replay."""
        return self._historical_view(seq, shared=False)

    def _historical_view(self, seq, *, shared=True):
        """Only internal assessments can share prefixes in this generation."""
        require(
            type(seq) is int and 0 <= seq <= len(self.events),
            "Invalid historical cutoff.",
        )
        cache = self.__dict__.setdefault("_history_cache", {}) if shared else {}
        if seq in cache:
            return cache[seq]
        base = self._data["base"]
        view = self._empty(
            self.seed,
            stamp(self._data["created_at"]),
            self.owner,
            self.certificate,
            _shared=shared,
            _base=base if shared else deepcopy(base),
            ruleset=self._data["host_maintenance"]["ruleset"],
        )
        view._trusted_prefix = True
        for event in self._data["host_maintenance"]["events"][:seq]:
            # _apply detaches the projected event from its journal entry.
            entry = deepcopy(event)
            view._apply(entry)
            view._data["host_maintenance"]["events"].append(entry)
        view.retained_attempts = deepcopy(self.retained_attempts)
        view._trusted_prefix = False
        if shared:
            view._history_cache = cache
            cache[seq] = view
        return view

    def projection_bounds(self):
        keys = {
            (
                r["check"],
                self.observation_phase(r),
                (r["values"] or {}).get("endpoint_id"),
            )
            for r in self.observations.values()
        }
        require(
            len(keys)
            + len(self.seed.observations)
            + len(self.template.observations)
            + len(self.upstream.observations)
            + len(self.upstream.base.observations)
            <= 100,
            "Current observation limit exceeded.",
        )
        self.seed.projection_bounds()

    def _apply(self, event):
        validate_event(event, self.she_guide and self.strict_clear)
        at = stamp(event["at"])
        require(
            event["seq"] == len(self.events) + 1
            and event["id"] not in self.events
            and event["id"] != self.owner,
            "Invalid sequence or duplicate event/owner ID.",
        )
        previous = (
            next(reversed(self.events.values()))["at"]
            if self.events
            else self._data["created_at"]
        )
        require(stamp(previous) <= at, "Nonmonotonic supply time.")
        e = {k: deepcopy(v) for k, v in event.items() if k != "payload"}
        e.update(deepcopy(event["payload"]))
        kind = e["kind"]
        if kind == "plan":
            self._plan(e)
        elif kind == "cycle":
            self._cycle(e, at)
        elif kind == "upstream-refresh":
            self._refresh(e, at)
        elif kind == "observe":
            self._observe(e, at)
        elif kind == "review":
            if getattr(self, "_trusted_prefix", False):
                self.receipts[e["id"]] = e
            else:
                self._review(e, at)
        elif kind in ("action", "action-progress"):
            self._operation(e, at)
        elif kind == "evacuation-report":
            self._evacuation_report(e, at)
        elif kind == "monitor-status":
            self._monitor_status(e, at)
        elif kind == "change":
            for ref in e["targets"]:
                if ref != self.ref(self.owner):
                    self.resolve_ref(ref, external=True)
            self.changes.append(e)
            self.generation += 1
            self.needs_cycle = True
        elif kind == "reopen":
            self.needs_cycle = True
        else:
            if not getattr(self, "_trusted_prefix", False) or kind == "issue":
                self._issue_event(e, at)
        self.events[e["id"]] = e
        for key in list(self.__dict__):
            if key.endswith("_cache") and (
                key != "_external_cache" or kind == "upstream-refresh"
            ):
                del self.__dict__[key]

    def _plan(self, e):
        require(not self.actions, "Plan freezes at the first native action.")
        require(
            e["context"] == self.template.plan["context"],
            "Plan Context differs from seed.",
        )
        require(
            e["seed_certificate"] == self.certificate,
            "Plan needs exact derived seed certificate.",
        )
        require(
            e["test_binding"] == self.binding(), "Plan needs actual seed7 end binding."
        )
        require(
            {e["selected_host_id"], e["peer_host_id"]} == set(e["context"]["host_ids"]),
            "Select exactly the two intended hosts.",
        )
        initial = self.binding()["host_id"]
        require(
            initial
            == (
                e["peer_host_id"]
                if e["route"] == "already-clear"
                else e["selected_host_id"]
            ),
            "Route must agree with actual test placement.",
        )
        she = e["context"]["she_engine_vm_id"] is not None
        require((e["engine"] is not None) == she, "Engine fields must match topology.")
        if she:
            engine = e["engine"]
            if self.she_guide and e["route"] == "already-clear":
                require(
                    engine["host_id"] == self.guided_peer,
                    "Reconcile the Manager owner with the two saved HA views on host01 before continuing this route.",
                )
            require(
                engine["vm_id"] == e["context"]["she_engine_vm_id"]
                and engine["domain_id"] == e["context"]["she_domain_id"]
                and engine["vm_id"] != e["test_binding"]["vm_id"]
                and engine["host_id"] in e["context"]["host_ids"],
                "Wrong Engine identity/domain/placement.",
            )
            self.positions[engine["vm_id"]] = engine["host_id"]
            self.position_times[engine["vm_id"]] = stamp(e["at"])
        endpoints = self.template.plan["guest"]["endpoints"]
        manager = e["manager_target"]
        require(
            manager["id"] not in {x["id"] for x in endpoints},
            "Manager target must be independent.",
        )
        for row in e["protocols"]:
            p = row["protocol"]
            target = (
                manager
                if row["target"] == "manager"
                else next((x for x in endpoints if x["id"] == p["endpoint_id"]), None)
            )
            require(
                target is not None
                and p["endpoint_id"] == target["id"]
                and p["method"] == target["method"],
                "Protocol differs from qualified target.",
            )
        for ref in e["qualification_refs"]:
            if isinstance(ref, dict):
                self.resolve_ref(ref, external=True)
        self.plan, self.plan_ref = e, self.ref(e["id"])
        self.needs_cycle = True

    def _cycle(self, e, at):
        require(
            e["plan_ref"] == self.plan_ref and e["upstream_ref"] == self.upstream_ref,
            "Cycle needs current plan and upstream snapshot.",
        )
        require(
            e["generation"] == self.generation,
            "Cycle generation differs from actual changes.",
        )
        require(
            stamp(self.plan["at"])
            <= stamp(e["started_at"])
            <= at
            < stamp(e["expires_at"])
            <= stamp(self.upstream.horizon()),
            "Cycle must fit current dependency horizon.",
        )
        self.phase_allowed(e["phase"])
        if self.strict_clear and e["phase"] in ("maintenance", "returned"):
            name = "enter" if e["phase"] == "maintenance" else "activate"
            state = self.action_state(self.action_refs(name)[0])
            report = state["report"]
            boundary = max(
                stamp(report["ended_at"]),
                *(
                    stamp(value)
                    for effect in report["effects"]
                    for value in (effect["observed_at"], effect["effective_at"])
                    if value
                )
            )
            require(
                stamp(e["started_at"]) > boundary,
                "Open this cycle after observed terminal "
                + name
                + " completion and all host effects.",
            )
        self.cycle, self.cycle_ref = e, self.ref(e["id"])
        self.needs_cycle = False

    def begin_cycle(self, phase, now, expiry, origin="administrator"):
        return self.append(
            "cycle",
            dict(
                plan_ref=self.plan_ref,
                phase=phase,
                started_at=now.isoformat(),
                expires_at=expiry.isoformat(),
                generation=self.generation,
                upstream_ref=self.upstream_ref,
            ),
            origin,
            now,
        )

    def _refresh(self, e, at):
        old, new = self.upstream.to_dict(), e["record"]
        candidate = validate_upstream(new, at)
        require(
            {k: v for k, v in old.items() if k != "storage_networking"}
            == {k: v for k, v in new.items() if k != "storage_networking"},
            "Changed upstream owner/base.",
        )
        prior, updated = old["storage_networking"], new["storage_networking"]
        require(
            prior["ruleset"] == updated["ruleset"]
            and prior["sources"] == updated["sources"]
            and updated["events"][: len(prior["events"])] == prior["events"],
            "Upstream refresh requires exact append-only history.",
        )
        if candidate.changes != self.upstream.changes:
            self.generation += 1
        self.upstream = candidate
        self.upstream_ref = self.ref(e["id"])
        self.needs_cycle = True

    def observation_phase(self, row):
        return self.resolve_ref(row["cycle_ref"], ("cycle",))["phase"]

    def current(self, check, obligation=None, phase=None):
        phase = phase or (self.cycle["phase"] if self.cycle else "baseline")
        historical = check in ("HM06", "HM07", "HM14")
        candidates = [
            r
            for r in self.observations.values()
            if r["check"] == check
            and (historical or self.observation_phase(r) == phase)
            and (
                obligation is None
                or (r["values"] or {}).get("endpoint_id") in (None, obligation)
            )
        ]
        return (
            max(candidates, key=lambda r: (stamp(r["observed_at"]), r["seq"]))
            if candidates
            else None
        )

    def _observe(self, e, at):
        self.resolve_ref(e["plan_ref"], ("plan",))
        self.resolve_ref(e["cycle_ref"], ("cycle",))
        require(
            stamp(self._data["created_at"]) <= stamp(e["observed_at"]) <= at,
            "Observation outside creation/supply window.",
        )
        if e["subject_ref"] != self.ref(self.owner):
            self.resolve_ref(e["subject_ref"], external=True)
        for ref in e["dependency_refs"]:
            self.resolve_ref(ref, external=True)
        v = e["values"] or {}

        # Every embedded journal reference must resolve earlier; native IDs remain opaque.
        def refs(value):
            if isinstance(value, dict):
                if set(value) == {"owner", "id"}:
                    self.resolve_ref(value, external=True)
                else:
                    for child in value.values():
                        refs(child)
            elif isinstance(value, list):
                for child in value:
                    refs(child)

        if not getattr(self, "_trusted_prefix", False):
            refs(v)
        if e["check"] == "HM01" and v:
            require(
                v["seed_certificate"] == self.certificate,
                "Wrong historical seed certificate.",
            )
        if e["check"] == "HM02" and v:
            for host in v["hosts"]:
                planned = (
                    next(
                        x
                        for x in self.plan["host_boots"]
                        if x["host_id"] == host["host_id"]
                    )
                    if host["host_id"] in self.host_states
                    else None
                )
                if planned and host["boot_id"] != planned["boot_id"]:
                    self.continuity_broken = True
                for workload in host["workloads"]:
                    expected = (
                        self.plan["test_binding"]
                        if workload["role"] == "test"
                        else self.plan["engine"]
                    )
                    if expected and workload["vm_id"] == expected["vm_id"]:
                        if workload["boot_id"] != expected["boot_id"]:
                            self.continuity_broken = True
                        known = self.positions.get(workload["vm_id"])
                        if workload["host_id"] != known and stamp(
                            e["observed_at"]
                        ) >= self.position_times.get(
                            workload["vm_id"], stamp(self._data["created_at"])
                        ):
                            self.positions[workload["vm_id"]] = workload["host_id"]
                            self.position_times[workload["vm_id"]] = stamp(
                                e["observed_at"]
                            )
                            self.needs_cycle = True
                            self.generation += 1
                            self.continuity_broken = True
        if e["check"] == "HM04" and v and self.plan["engine"]:
            engine, expected = v["engine"], self.plan["engine"]
            if engine and engine["vm_id"] == expected["vm_id"]:
                if engine["boot_id"] != expected["boot_id"]:
                    self.continuity_broken = True
                observed = stamp(e["observed_at"])
                if engine["host_id"] != self.positions[
                    engine["vm_id"]
                ] and observed >= self.position_times.get(
                    engine["vm_id"], stamp(self._data["created_at"])
                ):
                    self.positions[engine["vm_id"]] = engine["host_id"]
                    self.position_times[engine["vm_id"]] = observed
                    self.needs_cycle = True
                    self.generation += 1
                    self.continuity_broken = True
        if (
            e["check"] == "HM09"
            and v
            and v["binding"]["boot_id"] != self.plan["test_binding"]["boot_id"]
        ):
            self.continuity_broken = True
        self.observations[e["id"]] = e

    def horizon(self):
        return (
            min(self.cycle["expires_at"], self.upstream.horizon(), key=stamp)
            if self.cycle
            else self._data["created_at"]
        )

    def reopen(self, origin="administrator", now=None):
        return self.append(
            "reopen", dict(reason="Reopened; collect fresh current facts."), origin, now
        )
