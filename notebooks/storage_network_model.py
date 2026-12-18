"""Immutable schema5 event history and independent supplied-evidence evaluation."""

from copy import copy, deepcopy
from hashlib import sha256
import json

from deployment_model import count_preparation_updates
from deployment_catalog import bindings as deployment_bindings
from deployment_records import validate_payload as validate_deployment
from preparation_catalog import specs, all_specs
from preparation_model import (
    capacity_gap,
    matching_export,
    vm_data_nfs,
    PreparationSession,
    identifier,
    require,
    validate_fields,
)
from preparation_records import limits, MAX_BYTES
from readiness_model import canonical_fqdn, stamp, utcnow
from storage_network_catalog import (
    RULESET,
    SHE_NFS_RULESET,
    SOURCES,
    HOSTS,
    CHECKS,
    P04_KEYS,
    KEYS,
    PENDING,
    ACTIONS,
    FIELDS,
    SHE_HA_FIELDS,
    ORIGINS,
    exact,
    text,
    typed,
    validate_plan,
    expected,
    affected,
    protocol_values,
    canonical_protocol,
    prerequisites,
    plan_changes,
)


def digest(value):
    return sha256(
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def all_origins(value, allowed=ORIGINS):
    found = set()
    if isinstance(value, dict):
        if value.get("origin") in allowed:
            found.add(value["origin"])
        for item in value.values():
            found.update(all_origins(item, allowed))
    elif isinstance(value, list):
        for item in value:
            found.update(all_origins(item, allowed))
    return found


def retained_ids(value):
    """Reserve all seed identities without treating repeated snapshots as new IDs."""
    found = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if key in (
                "id",
                "record_id",
                "cycle_id",
                "issue_id",
                "snapshot_id",
            ) and isinstance(item, str):
                found.add(item)
            found.update(retained_ids(item))
    elif isinstance(value, list):
        for item in value:
            found.update(retained_ids(item))
    return found


def record_owners(value, owners=None):
    """Schema5-only ownership: repeated snapshots may evolve, owners may not."""
    owners = {} if owners is None else owners
    if isinstance(value, dict):
        if value.get("schema") in (3, 4, 5) and "record_id" in value:
            owner = (value["schema"], value["created_at"])
            prior = owners.setdefault(value["record_id"], owner)
            require(prior == owner, "Record ID belongs to distinct embedded owners.")
        for item in value.values():
            record_owners(item, owners)
    elif isinstance(value, list):
        for item in value:
            record_owners(item, owners)
    return owners


def integer_map(value):
    return isinstance(value, dict) and all(
        type(v) is int and v >= 0 for v in value.values()
    )


def deployment_change_times(previous, current):
    """Use validated schema4 effective facts, including equal-time changes."""
    before, after = previous.to_dict(), current.to_dict()
    require(
        all(
            before[k] == after[k]
            for k in ("schema", "record_id", "created_at", "preparation")
        ),
        "Reconciliation must continue the same immutable deployment seed.",
    )
    old_events, new_events = (
        before["deployment"]["events"],
        after["deployment"]["events"],
    )
    require(
        new_events[: len(old_events)] == old_events,
        "Reconciliation cannot rewrite or drop deployment history.",
    )
    return [
        t.isoformat() if t is not None else None
        for e in new_events[len(old_events) :]
        for t in current.event_changes[e["id"]]
    ]


class PreparationView(PreparationSession):
    """Ephemeral view; never serialized as a historical schema3 record."""

    def attached(self, host, resource):
        return (host, resource) in self.attachment_facts or super().attached(
            host, resource
        )


class StorageNetworkSession:
    @classmethod
    def from_deployment(cls, deployment, now=None, *, ruleset=None):
        now = now or utcnow()
        s = cls()
        raw = deployment.to_dict()
        s.base = validate_deployment(raw, now)
        record_owners(raw)
        she_nfs = deployment.plan["topology"] == "she" and vm_data_nfs(deployment.plan)
        if ruleset is None:
            ruleset = SHE_NFS_RULESET if she_nfs else RULESET
        require(
            ruleset == RULESET or (ruleset == SHE_NFS_RULESET and she_nfs),
            "Storage/network rules do not match the source deployment.",
        )
        s._data = dict(
            schema=5,
            record_id=identifier(),
            created_at=now.isoformat(),
            base=raw,
            storage_networking=dict(
                ruleset=ruleset, sources=deepcopy(SOURCES), events=[]
            ),
        )
        s.plan = None
        s.plans = {}
        s.plan_ids = set()
        s.revision = 0
        s.base_digest = digest(raw)
        s.cycle = deepcopy(s.base.cycle)
        s.generation = {k: 0 for k in KEYS}
        s.boundaries = {k: "" for k in KEYS}
        s.observations, s.receipts, s.actions, s.issues = {}, {}, {}, {}
        s.history, s.changes, s.existing_attempts = [], [], []
        s.attachments = set()
        s.seed_ids = retained_ids(raw)
        s.ids = {s._data["record_id"], *s.seed_ids}
        s.pending = False
        s.needs_cycle = False
        return s

    def to_dict(self):
        return deepcopy(self._data)

    def origins(self):
        return all_origins(self._data)

    def _event(self, kind, payload, origin, now=None):
        now = now or utcnow()
        event = dict(
            id=identifier(),
            sequence=len(self._data["storage_networking"]["events"]) + 1,
            kind=kind,
            at=now.isoformat(),
            origin=origin,
            payload=deepcopy(payload),
        )
        candidate = deepcopy(self)
        candidate._apply(event)
        candidate._data["storage_networking"]["events"].append(event)
        candidate.check_bounds()
        self.__dict__ = candidate.__dict__
        return event["id"]

    def configure(
        self, plan, origin, now=None, effective_at=None, reason="Plan reviewed"
    ):
        now = now or utcnow()
        return self._event(
            "plan",
            dict(
                plan=plan,
                revision=self.revision + 1,
                previous=self.revision or None,
                effective_at=effective_at or now.isoformat(),
                reason=reason,
            ),
            origin,
            now,
        )

    def begin_cycle(self, name, start, expiry, origin, now=None):
        return self._event(
            "cycle",
            dict(
                id=identifier(),
                name=name,
                start=start.isoformat(),
                expiry=expiry.isoformat(),
                reason="Fresh verification cycle",
            ),
            origin,
            now or start,
        )

    def invalidate(self, keys, effective_at, reason, origin, now=None):
        return self._event(
            "invalidate",
            dict(
                keys=list(keys),
                effective_at=effective_at,
                reason=reason,
                generations={k: self.generation[k] for k in keys},
            ),
            origin,
            now,
        )

    def reconcile(self, deployment, origin, now=None):
        now = now or utcnow()
        raw = deployment.to_dict()
        # Keep the immutable seed once. The ordered suffix reconstructs the exact
        # next deployment and both digests bind it to the retained history.
        times = deployment_change_times(self.base, deployment)
        suffix = self.she_nfs_rules or (
            self.nfs_walkthrough()
            and (
                any(
                    cycle["expiry"] and now >= stamp(cycle["expiry"])
                    for cycle in (self.cycle, self.base.cycle, self.base.b.cycle)
                )
                or any(
                    e["kind"] == "base-reconcile" and "events" in e["payload"]
                    for e in self._data["storage_networking"]["events"]
                )
            )
        )
        return self._event(
            "base-reconcile",
            dict(
                **(
                    {
                        "events": raw["deployment"]["events"][
                            len(self.base._data["deployment"]["events"]) :
                        ]
                    }
                    if suffix
                    else {"record": raw}
                ),
                previous_digest=self.base_digest,
                new_digest=digest(raw),
                effective_times=times,
                rationale="Reconcile current deployment",
            ),
            origin,
            now,
        )

    @property
    def she_nfs_rules(self):
        return self._data["storage_networking"]["ruleset"] == SHE_NFS_RULESET

    def nfs_walkthrough(self):
        return bool(
            self.plan
            and (self.plan["topology"] == "standalone" or self.she_nfs_rules)
            and self.plan["storage"]["protocol"] == "NFS"
            and (self.she_nfs_rules or self.plan["storage"]["mode"] == "new")
        )

    def she_host_walkthrough(self):
        return bool(
            self.she_nfs_rules
            and self.plan
            and self.plan["storage"]["protocol"] == "NFS"
        )

    def evidence_schema(self, key):
        if key == "SN04" and self.she_host_walkthrough():
            return {**FIELDS[key], **SHE_HA_FIELDS}
        return FIELDS[key]

    def object_exists(self, kind):
        obj = self.plan[kind]
        field = kind + "_id"
        if obj["mode"] == "existing" or obj[field]:
            return True
        for action in self.actions.values():
            if action["action"] not in ("network-define", "profile-configure"):
                continue
            previous = self.plans[action["revision"]]
            if previous["dc_id"] != self.plan["dc_id"]:
                continue
            same_network = (
                previous["network"]["plan_id"] == self.plan["network"]["plan_id"]
                or previous["network"]["name"] == self.plan["network"]["name"]
                or bool(
                    self.plan["network"]["network_id"]
                    and action["network_id"] == self.plan["network"]["network_id"]
                )
            )
            if not same_network:
                continue
            if kind == "network" and (
                action[field] or action["effects"]["network"]["state"] == "observed"
            ):
                return True
            if (
                kind == "profile"
                and previous[kind]["plan_id"] == obj["plan_id"]
                and action[field]
            ):
                return True
        return False

    def observation_expected(self, key, bind_client, at=None):
        facts = expected(self.plan, key) if key in CHECKS else {}
        if (
            bind_client
            and self.nfs_walkthrough()
            and key in (*P04_KEYS, "SN02", "SN03")
        ):
            host = {"SN02": "host01", "SN03": "host02"}.get(key) or key.split("|")[1]
            facts["client_fqdn"] = self.plan["hosts"][host]["fqdn"]
            if (
                self.she_host_walkthrough()
                and key in P04_KEYS
                and key.endswith("|prepare")
            ):
                facts["r16_budget"] = self.base.b.nfs_budget(at or utcnow())
        return facts

    def capture_review(
        self, action, host, reviewer, rationale, origin, now=None, recovery_issue=""
    ):
        now = now or utcnow()
        gaps = self.gate(action, host, now, recovery_issue)
        require(not gaps, "; ".join(gaps))
        return self._event(
            "review",
            dict(
                action=action,
                host=host,
                revision=self.revision,
                base_digest=self.base_digest,
                **(
                    {"walkthrough_version": 3 if self.she_nfs_rules else 2}
                    if self.nfs_walkthrough()
                    else {}
                ),
                generations=deepcopy(self.generation),
                observation_ids=[o["id"] for o in self.observations.values()],
                expiry=self.horizon(),
                reviewer=reviewer,
                rationale=rationale,
                recovery_issue=recovery_issue,
                procedure_ref=self.procedure(action, host),
            ),
            origin,
            now,
        )

    def record_action(
        self,
        action,
        host,
        receipt_id,
        start,
        end,
        outcome,
        effects,
        operator,
        details,
        origin,
        now=None,
        domain_id=None,
        network_id=None,
        profile_id=None,
    ):
        revision = self.receipts.get(receipt_id, {}).get("revision", self.revision)
        plan = self.plans[revision]
        return self._event(
            "action",
            dict(
                action=action,
                host=host,
                receipt_id=receipt_id,
                revision=revision,
                start=start,
                end=end,
                outcome=outcome,
                effects=effects,
                operator=operator,
                details=details,
                resource_id=plan["storage"]["resource_id"],
                domain_id=domain_id or plan["storage"]["domain_id"],
                network_id=network_id or plan["network"]["network_id"],
                profile_id=profile_id or plan["profile"]["profile_id"],
                procedure_ref=self.procedure(action, host, plan),
            ),
            origin,
            now,
        )

    def submit(
        self,
        key,
        values,
        observed_at,
        origin,
        reviewer,
        rationale,
        method,
        now=None,
        action_id="",
        outcome="PASS",
    ):
        return self._event(
            "observe",
            dict(
                key=key,
                values=values,
                observed_at=observed_at,
                revision=self.revision,
                generation=self.generation[key]
                + bool(self.observation_changes(key, values, origin, outcome)),
                cycle_id=self.cycle["id"],
                base_digest=self.base_digest,
                expected=self.observation_expected(key, bind_client=True, at=now),
                reviewer=reviewer,
                rationale=rationale,
                method=method,
                action_id=action_id,
                outcome=outcome,
            ),
            origin,
            now,
        )

    def existing_state(self, qualification_ref, rationale, origin, now=None):
        refs = [self.observations[k]["id"] for k in ("SN01", *P04_KEYS)]
        return self._event(
            "existing-state",
            dict(
                resource_id=self.plan["storage"]["resource_id"],
                domain_id=self.plan["storage"]["domain_id"],
                revision=self.revision,
                references=refs,
                qualification_ref=qualification_ref,
                rationale=rationale,
            ),
            origin,
            now,
        )

    def record_issue(
        self,
        keys,
        expected_condition,
        observed,
        impact,
        owner,
        origin,
        now=None,
        blocking=True,
    ):
        now = now or utcnow()
        return self._event(
            "issue",
            dict(
                issue_id=identifier(),
                keys=list(keys),
                expected=expected_condition,
                observed=observed,
                impact=impact,
                owner=owner,
                opened_at=now.isoformat(),
                blocking=blocking,
            ),
            origin,
            now,
        )

    def correct(
        self, issue_id, start, end, outcome, details, origin, now=None, action_id=""
    ):
        return self._event(
            "correction",
            dict(
                issue_id=issue_id,
                start=start,
                end=end,
                outcome=outcome,
                details=details,
                action_id=action_id,
            ),
            origin,
            now,
        )

    def resolve(self, issue_id, references, rationale, origin, now=None):
        return self._event(
            "resolve",
            dict(issue_id=issue_id, references=list(references), rationale=rationale),
            origin,
            now,
        )

    def reopen(self, origin, now=None):
        return self._event(
            "reopen",
            dict(previous_digest=digest(self._data), cycle_id=identifier()),
            origin,
            now,
        )

    def horizon(self):
        return min(
            self.cycle["expiry"],
            self.base.cycle["expiry"],
            self.base.b.cycle["expiry"],
            key=stamp,
        )

    def procedure(self, action, host, plan=None):
        plan = self.plan if plan is None else plan
        if action.startswith("host-"):
            return plan["mappings"][host]["procedure_ref"]
        return plan["qualification"][
            "storage_ref" if action.startswith("domain-") else "network_ref"
        ]

    def _invalidate(self, keys, effective_at, seq, reported_at=None):
        if effective_at:
            stamp(effective_at)
        boundary = reported_at if effective_at is None else effective_at
        for key in keys:
            require(key in KEYS, "Unknown affected binding.")
            self.generation[key] += 1
            if boundary and (
                not self.boundaries[key]
                or stamp(boundary) > stamp(self.boundaries[key])
            ):
                self.boundaries[key] = boundary
        self.changes.append(
            dict(keys=list(keys), effective_at=effective_at, sequence=seq)
        )

    def _apply(self, e):
        exact(e, ("id", "sequence", "kind", "at", "origin", "payload"), "event")
        text(e["id"], "event ID")
        require(e["id"] not in self.ids, "Duplicate event/record ID.")
        events = self._data["storage_networking"]["events"]
        require(
            type(e["sequence"]) is int and e["sequence"] == len(events) + 1,
            "Invalid event sequence.",
        )
        at = stamp(e["at"])
        require(
            at >= stamp(events[-1]["at"] if events else self._data["created_at"]),
            "Decreasing event time.",
        )
        require(e["origin"] in ORIGINS, "Missing or unsupported event origin.")
        require(isinstance(e["payload"], dict), "Invalid event payload.")
        p = e["payload"]
        require(
            not set(p).intersection(("origin", "provenance", "aggregate")),
            "Redundant payload provenance.",
        )
        handler = (
            getattr(self, "_apply_" + e["kind"].replace("-", "_"), None)
            if isinstance(e["kind"], str)
            else None
        )
        require(handler is not None, "Unknown event kind.")
        self.ids.add(e["id"])
        handler(e, p, at)

    def _apply_plan(self, e, p, at):
        exact(
            p, ("plan", "revision", "previous", "effective_at", "reason"), "plan event"
        )
        require(
            type(p["revision"]) is int
            and p["revision"] == self.revision + 1
            and (p["previous"] is None or type(p["previous"]) is int)
            and p["previous"] == (self.revision or None),
            "Invalid plan revision.",
        )
        text(p["reason"], "plan reason")
        require(stamp(p["effective_at"]) <= at, "Future plan change.")
        validate_plan(p["plan"], self.base)
        object_ids = {
            p["plan"][k]["plan_id"] for k in ("storage", "network", "profile")
        }
        require(
            not (object_ids - self.plan_ids).intersection(self.ids),
            "Local plan object ID collides with retained history.",
        )
        self.plan_ids.update(object_ids)
        self.ids.update(object_ids)
        changed = plan_changes(self.plan, p["plan"])
        old_storage = self.plan["storage"] if self.plan else None
        self.plan, self.revision = deepcopy(p["plan"]), p["revision"]
        self.plans[self.revision] = deepcopy(self.plan)
        if old_storage and any(
            old_storage[k] != self.plan["storage"][k]
            for k in (
                "resource_id",
                "identity",
                "protocol",
                "server",
                "export",
                "portals",
                "iqn",
                "luns",
            )
        ):
            self.attachments.clear()
        self._invalidate(changed, p["effective_at"], e["sequence"])

    def _apply_cycle(self, e, p, at):
        typed(p, dict(id=str, name=str, start=str, expiry=str, reason=str), "cycle")
        require(p["id"] not in self.ids, "Duplicate cycle ID.")
        require(
            stamp(p["start"])
            <= at
            < stamp(p["expiry"])
            <= min(
                stamp(self.base.cycle["expiry"]), stamp(self.base.b.cycle["expiry"])
            ),
            "Cycle exceeds current upstream horizon.",
        )
        self.ids.add(p["id"])
        self.cycle = {k: p[k] for k in ("id", "start", "expiry")}
        self.needs_cycle = False
        self._invalidate(KEYS, p["start"], e["sequence"])

    def _apply_reopen(self, e, p, at):
        typed(p, dict(previous_digest=str, cycle_id=str), "reopen")
        require(
            p["previous_digest"] == digest(self._data)
            and p["cycle_id"] not in self.ids,
            "Invalid reopen reference.",
        )
        self.ids.add(p["cycle_id"])
        self.needs_cycle = True
        self._invalidate(KEYS, e["at"], e["sequence"])

    def _apply_invalidate(self, e, p, at):
        exact(p, ("keys", "effective_at", "reason", "generations"), "invalidation")
        self._keys(p["keys"])
        text(p["reason"], "invalidation reason")
        require(
            p["effective_at"] is None or stamp(p["effective_at"]) <= at,
            "Future invalidation.",
        )
        require(
            integer_map(p["generations"])
            and p["generations"] == {k: self.generation[k] for k in p["keys"]},
            "Wrong prior generation.",
        )
        self._invalidate(p["keys"], p["effective_at"], e["sequence"], e["at"])

    def _apply_base_reconcile(self, e, p, at):
        suffix = "events" in p
        require(
            (
                (self.nfs_walkthrough() or self.she_nfs_rules)
                if suffix
                else not self.she_nfs_rules
            ),
            "Deployment reconciliation representation does not match the ruleset.",
        )
        exact(
            p,
            (
                "events" if suffix else "record",
                "previous_digest",
                "new_digest",
                "effective_times",
                "rationale",
            ),
            "base reconciliation",
        )
        text(p["rationale"], "reconciliation rationale")
        if suffix:
            require(
                isinstance(p["events"], list),
                "Invalid deployment continuation.",
            )
            raw = self.base.to_dict()
            raw["deployment"]["events"].extend(deepcopy(p["events"]))
        else:
            raw = p["record"]
        require(
            p["previous_digest"] == self.base_digest and p["new_digest"] == digest(raw),
            "Wrong snapshot digest.",
        )
        candidate = validate_deployment(raw, at)
        record_owners(raw, record_owners(self._data))
        new_ids = retained_ids(raw)
        require(
            not (new_ids - self.seed_ids).intersection(self.ids),
            "Reconciled identity collides with extension history.",
        )
        self.seed_ids.update(new_ids)
        self.ids.update(new_ids)
        actual_times = deployment_change_times(self.base, candidate)
        require(
            p["effective_times"] == actual_times, "Incorrect effective change-time map."
        )
        # A changed deployment snapshot is conservatively effective at its earliest new fact.
        times = (
            [v for v in actual_times if isinstance(v, str)]
            if isinstance(actual_times, list)
            else []
        )
        effective = min(times, key=stamp) if times else None
        self.base = candidate
        self.base_digest = p["new_digest"]
        if actual_times:
            unknown = None in actual_times
            self._invalidate(
                KEYS, None if unknown else effective, e["sequence"], e["at"]
            )
            if suffix:
                # Past receipts face the earliest possible effect. A new collection
                # must follow *all* changes, including one with unknown effective time.
                latest = max([*(stamp(t) for t in times), *([at] if unknown else [])])
                for key in KEYS:
                    self.boundaries[key] = max(
                        stamp(self.boundaries[key]), latest
                    ).isoformat()

    def _apply_review(self, e, p, at):
        current_rules = "walkthrough_version" in p
        if self.she_nfs_rules and self.nfs_walkthrough():
            require(current_rules, "Current SHE walkthrough review required.")
        if current_rules:
            require(
                self.nfs_walkthrough()
                and type(p["walkthrough_version"]) is int
                and p["walkthrough_version"] == (3 if self.she_nfs_rules else 2),
                "Invalid walkthrough review version.",
            )
        exact(
            p,
            (
                "action",
                "host",
                "revision",
                "base_digest",
                *(("walkthrough_version",) if current_rules else ()),
                "generations",
                "observation_ids",
                "expiry",
                "reviewer",
                "rationale",
                "recovery_issue",
                "procedure_ref",
            ),
            "review",
        )
        for k in ("reviewer", "rationale", "procedure_ref"):
            text(p[k], k)
        require(
            type(p["revision"]) is int
            and p["revision"] == self.revision
            and p["base_digest"] == self.base_digest
            and integer_map(p["generations"])
            and p["generations"] == self.generation,
            "Stale review binding.",
        )
        require(
            p["observation_ids"] == [o["id"] for o in self.observations.values()]
            and p["expiry"] == self.horizon(),
            "Wrong review evidence/horizon.",
        )
        require(
            p["procedure_ref"] == self.procedure(p["action"], p["host"]),
            "Wrong procedure reference.",
        )
        require(
            not self.gate(
                p["action"],
                p["host"],
                at,
                p["recovery_issue"],
                current_rules=current_rules,
            ),
            "Action prerequisites not satisfied.",
        )
        self.receipts[e["id"]] = {
            **deepcopy(p),
            **{k: e[k] for k in ("id", "at", "origin", "sequence")},
        }

    def _apply_action(self, e, p, at):
        exact(
            p,
            (
                "action",
                "host",
                "receipt_id",
                "revision",
                "start",
                "end",
                "outcome",
                "effects",
                "operator",
                "details",
                "resource_id",
                "domain_id",
                "network_id",
                "profile_id",
                "procedure_ref",
            ),
            "action",
        )
        require(
            self.plan is not None and p["action"] in ACTIONS and p["host"] in HOSTS,
            "Unknown action/host.",
        )
        require(
            not p["receipt_id"] or p["receipt_id"] in self.receipts,
            "Unknown receipt reference.",
        )
        revision = self.receipts.get(p["receipt_id"], {}).get("revision", self.revision)
        require(
            type(p["revision"]) is int and p["revision"] == revision,
            "Action belongs to another reviewed plan revision.",
        )
        plan = self.plans[revision]
        for k in ("operator", "details", "procedure_ref", "resource_id"):
            text(p[k], k)
        for k in ("receipt_id", "domain_id", "network_id", "profile_id"):
            text(p[k], k, True)
        for obj, key in (("network", "network_id"), ("profile", "profile_id")):
            require(
                not plan[obj][key] or p[key] == plan[obj][key],
                "Returned object ID differs from the qualified binding.",
            )
        identity = (
            "action",
            "host",
            "start",
            "end",
            "resource_id",
            "domain_id",
            "network_id",
            "profile_id",
        )
        require(
            not any(all(a[k] == p[k] for k in identity) for a in self.actions.values()),
            "Duplicate native outcome; retain the original operation.",
        )
        require(
            p["resource_id"] == plan["storage"]["resource_id"]
            and (
                not plan["storage"]["domain_id"]
                or p["domain_id"] == plan["storage"]["domain_id"]
            ),
            "Wrong action resource/domain.",
        )
        require(
            stamp(p["start"]) <= stamp(p["end"]) <= at, "Invalid action chronology."
        )
        require(
            p["outcome"] in ("completed", "partial", "failed", "unknown"),
            "Invalid action outcome.",
        )
        require(
            p["procedure_ref"] == self.procedure(p["action"], p["host"], plan),
            "Wrong action procedure.",
        )
        if p["action"].startswith("domain-"):
            require(
                p["host"] == plan["storage"]["operation_host"],
                "Wrong operation host.",
            )
        require(
            not p["receipt_id"] or p["receipt_id"] in self.receipts,
            "Unknown receipt reference.",
        )
        exact(p["effects"], ("created", "attached", "active", "network"), "effects")
        for effect in p["effects"].values():
            typed(
                effect, dict(state=str, at="optional", reference="optional"), "effect"
            )
            require(
                effect["state"] in ("observed", "not observed", "unknown"),
                "Invalid effect state.",
            )
            if effect["state"] == "observed":
                require(
                    bool(effect["reference"])
                    and stamp(p["start"]) <= stamp(effect["at"]) <= stamp(p["end"]),
                    "Observed effect requires actual bounded time/reference.",
                )
            else:
                require(not effect["at"], "Unobserved effect cannot assert a time.")
        row = {**deepcopy(p), **{k: e[k] for k in ("id", "at", "origin", "sequence")}}
        self.actions[e["id"]] = row
        if (
            p["action"].startswith("domain-")
            and p["effects"]["attached"]["state"] == "observed"
        ):
            self.attachments.add((e["id"], p["resource_id"], p["domain_id"]))
        keys = affected(p["action"], p["host"])
        self._invalidate(keys, p["start"], e["sequence"])
        for key in keys:
            self.boundaries[key] = max(self.boundaries[key], p["end"], key=stamp)

    def observation_changes(self, key, values, origin, outcome):
        old = self.observations.get(key)
        if not old or (
            old["values"] == values
            and old["origin"] == origin
            and old["outcome"] == outcome
        ):
            return ()
        # A new binding is a fact, not an automatic refresh of dependent evidence.
        keys = {key}
        if key.startswith("P04|"):
            host = key.split("|")[1]
            keys.update(("SN02", "SN09") if host == "host01" else ("SN03", "SN10"))
        if key == "SN01":
            keys.update(affected("domain-create", "host01"))
        if key in ("SN05", "SN06"):
            keys.update(affected("network-define", "host01"))
        if key in ("SN07", "SN08"):
            keys.add("SN09" if key == "SN07" else "SN10")
        return tuple(k for k in KEYS if k in keys)

    def _apply_observe(self, e, p, at):
        exact(
            p,
            (
                "key",
                "values",
                "observed_at",
                "revision",
                "generation",
                "cycle_id",
                "base_digest",
                "expected",
                "reviewer",
                "rationale",
                "method",
                "action_id",
                "outcome",
            ),
            "observation",
        )
        require(
            self.plan is not None and p["key"] in KEYS, "Plan and valid check required."
        )
        key = p["key"]
        for k in ("reviewer", "rationale", "method"):
            text(p[k], k)
        require(
            p["outcome"] in ("PASS", "FAIL", "BLOCKED", "UNKNOWN"),
            "Invalid evidence outcome.",
        )
        require(stamp(p["observed_at"]) <= at, "Future observation.")
        changes = self.observation_changes(key, p["values"], e["origin"], p["outcome"])
        require(
            type(p["revision"]) is int
            and p["revision"] == self.revision
            and type(p["generation"]) is int
            and p["generation"] == self.generation[key] + bool(changes)
            and p["cycle_id"] == self.cycle["id"]
            and p["base_digest"] == self.base_digest,
            "Wrong observation revision/cycle.",
        )
        require(
            (
                not self.she_host_walkthrough()
                or key not in (*P04_KEYS, "SN02", "SN03")
                or "client_fqdn" in p["expected"]
            )
            and digest(p["expected"])
            == digest(
                self.observation_expected(
                    key, bind_client="client_fqdn" in p["expected"], at=at
                )
            ),
            "Expected values must match plan.",
        )
        if key in CHECKS:
            typed(p["values"], self.evidence_schema(key), key)
            if key == "SN04" and self.she_host_walkthrough():
                for host in HOSTS:
                    require(
                        stamp(p["values"][host + "_ha_time"])
                        <= stamp(p["observed_at"]),
                        "HA readback cannot follow the enclosing collection.",
                    )
            if key in ("SN02", "SN03"):
                host = "host01" if key == "SN02" else "host02"
                for part in ("prepare", "access"):
                    ref_id = p["values"][part + "_ref"]
                    retained = [*self.history, *self.observations.values()]
                    ref = next((r for r in retained if r["id"] == ref_id), None)
                    require(
                        ref is not None
                        and ref["key"] == f"P04|{host}|{part}"
                        and ref["sequence"] < e["sequence"],
                        "P04 reference must identify an earlier observation for this host and part.",
                    )
                    binding = self.plans[ref["revision"]]
                    require(
                        p["values"]["host_id"] == binding["hosts"][host]["id"]
                        and p["values"]["resource_id"]
                        == binding["storage"]["resource_id"]
                        and p["values"]["domain_id"] == binding["storage"]["domain_id"]
                        and p["values"]["identity"] == binding["storage"]["identity"],
                        "P04 reference belongs to another recorded host/resource binding.",
                    )
            if key == "SN04" and p["values"]["maintenance_observed_at"]:
                require(
                    stamp(p["values"]["maintenance_observed_at"])
                    <= stamp(p["observed_at"]),
                    "Maintenance observation is later than its enclosing observation.",
                )
        else:
            _, host, part = key.split("|")
            fields = specs(self.base.plan, "host-storage-complete", host, "")
            bkey = f'host-storage-complete|P04|{host}|{self.plan["storage"]["resource_id"]}|{part}'
            require(bkey in fields, "Unknown P04 binding.")
            validate_fields(fields[bkey], p["values"])
        if p["action_id"]:
            require(p["action_id"] in self.actions, "Unknown/forward action reference.")
            a = self.actions[p["action_id"]]
            require(
                key in affected(a["action"], a["host"])
                and stamp(p["observed_at"]) >= stamp(a["end"]),
                "Postcheck binding/time differs from action.",
            )
        else:
            text(p["action_id"], "action reference", True)
        if changes:
            self._invalidate(changes, p["observed_at"], e["sequence"])
            self.changes[-1]["action_id"] = p["action_id"]
        if key in self.observations:
            self.history.append(self.observations[key])
        self.observations[key] = {
            **deepcopy(p),
            **{k: e[k] for k in ("id", "at", "origin", "sequence")},
        }

    def _apply_existing_state(self, e, p, at):
        exact(
            p,
            (
                "resource_id",
                "domain_id",
                "revision",
                "references",
                "qualification_ref",
                "rationale",
            ),
            "existing state",
        )
        for k in ("qualification_ref", "rationale"):
            text(p[k], k)
        require(
            type(p["revision"]) is int
            and p["revision"] == self.revision
            and p["resource_id"] == self.plan["storage"]["resource_id"]
            and p["domain_id"] == self.plan["storage"]["domain_id"],
            "Wrong existing-state binding.",
        )
        require(
            p["references"]
            == [self.observations[k]["id"] for k in ("SN01", *P04_KEYS)],
            "Wrong existing-state observations.",
        )
        passed = self.result("SN01", at)[0] == "PASS" and all(
            self.result(k, at, provisional=True)[0] == "PASS" for k in P04_KEYS
        )
        row = {
            **deepcopy(p),
            **{k: e[k] for k in ("id", "at", "origin", "sequence")},
            "qualified": passed,
        }
        self.existing_attempts.append(row)
        if passed:
            self.attachments.add((e["id"], p["resource_id"], p["domain_id"]))

    def _keys(self, keys):
        require(
            isinstance(keys, list)
            and bool(keys)
            and all(isinstance(k, str) for k in keys)
            and len(set(keys)) == len(keys)
            and all(k in KEYS for k in keys),
            "Invalid check bindings.",
        )

    def _apply_issue(self, e, p, at):
        typed(
            p,
            dict(
                issue_id=str,
                keys=list,
                expected=str,
                observed=str,
                impact=str,
                owner=str,
                opened_at=str,
                blocking=bool,
            ),
            "issue",
        )
        self._keys(p["keys"])
        require(
            p["issue_id"] not in self.ids and stamp(p["opened_at"]) <= at,
            "Duplicate/future issue.",
        )
        self.ids.add(p["issue_id"])
        # Public record_issue returns event ID; both identifiers are stored, but references use event ID.
        self.issues[e["id"]] = {
            **deepcopy(p),
            "id": e["id"],
            "at": e["at"],
            "origin": e["origin"],
            "corrections": [],
            "sequence": e["sequence"],
            "resolutions": [],
        }

    def _apply_correction(self, e, p, at):
        typed(
            p,
            dict(
                issue_id=str,
                start=str,
                end=str,
                outcome=str,
                details=str,
                action_id="optional",
            ),
            "correction",
        )
        require(p["issue_id"] in self.issues, "Unknown issue.")
        i = self.issues[p["issue_id"]]
        require(
            not i["resolutions"]
            and stamp(i["opened_at"]) <= stamp(p["start"]) <= stamp(p["end"]) <= at,
            "Invalid correction chronology/state.",
        )
        require(
            p["outcome"] in ("completed", "partial", "failed", "unknown"),
            "Invalid correction outcome.",
        )
        if p["action_id"]:
            require(
                p["action_id"] in self.actions
                and set(i["keys"]).intersection(
                    affected(
                        self.actions[p["action_id"]]["action"],
                        self.actions[p["action_id"]]["host"],
                    )
                ),
                "Wrong correction action binding.",
            )
        i["corrections"].append(
            {
                **deepcopy(p),
                "id": e["id"],
                "at": e["at"],
                "origin": e["origin"],
                "sequence": e["sequence"],
            }
        )
        self._invalidate(i["keys"], p["start"], e["sequence"])
        self.changes[-1]["action_id"] = p["action_id"]
        for key in i["keys"]:
            self.boundaries[key] = max(self.boundaries[key], p["end"], key=stamp)

    def _apply_resolve(self, e, p, at):
        typed(p, dict(issue_id=str, references=list, rationale=str), "resolution")
        require(p["issue_id"] in self.issues, "Unknown issue.")
        i = self.issues[p["issue_id"]]
        require(
            not i["resolutions"]
            and bool(i["corrections"])
            and i["corrections"][-1]["outcome"] == "completed",
            "Fresh successful correction required; already-resolved issues cannot resolve twice.",
        )
        require(
            p["references"] == [self.observations[k]["id"] for k in i["keys"]],
            "Wrong resolution references.",
        )
        require(
            all(
                self.result(k, at)[0] == "PASS"
                and stamp(self.observations[k]["observed_at"])
                >= stamp(i["corrections"][-1]["end"])
                for k in i["keys"]
            ),
            "Fresh bound passing rechecks required.",
        )
        i["resolutions"].append(
            {**deepcopy(p), "id": e["id"], "at": e["at"], "origin": e["origin"]}
        )

    def qualified(self, action):
        r = self.receipts.get(action["receipt_id"])
        if not r:
            return False
        if (r["action"], r["host"], r["revision"]) != (
            action["action"],
            action["host"],
            action["revision"],
        ):
            return False
        if not stamp(r["at"]) <= stamp(action["start"]) < stamp(r["expiry"]):
            return False
        if r.get("walkthrough_version") == 3 and self.late_ha_change(
            r, stamp(action["start"])
        ):
            return False
        return not any(
            c["sequence"] > r["sequence"]
            and c["sequence"] != action["sequence"]
            and c.get("action_id") != action["id"]
            and set(c["keys"]).intersection(
                prerequisites(action["action"], action["host"])
            )
            and (
                c["effective_at"] is None
                or stamp(c["effective_at"]) <= stamp(action["start"])
            )
            for c in self.changes
        )

    def late_ha_change(self, receipt, start):
        """Use each reporter's actual collection time to assess a frozen review."""
        rows = [
            r
            for r in (*self.history, *self.observations.values())
            if r["key"] == "SN04"
        ]
        frozen = next((r for r in rows if r["id"] in receipt["observation_ids"]), None)
        if not frozen:
            return False
        before = frozen["values"]
        for row in rows:
            if row["sequence"] <= receipt["sequence"]:
                continue
            after = row["values"]
            for host in HOSTS:
                time_key = host + "_ha_time"
                if (
                    time_key not in before
                    or time_key not in after
                    or not stamp(before[time_key]) <= stamp(after[time_key]) <= start
                ):
                    continue
                if any(
                    after[field] != before[field]
                    for field in SHE_HA_FIELDS
                    if field.startswith(host + "_") and field != time_key
                ):
                    return True
        return False

    def has_attachment(self):
        for aid, resource, domain in self.attachments:
            if self.plan and (resource, domain) == (
                self.plan["storage"]["resource_id"],
                self.plan["storage"]["domain_id"],
            ):
                if aid in self.actions:
                    a = self.actions[aid]
                    if (
                        a["action"] != "domain-activate"
                        and a["outcome"] == "completed"
                        and self.qualified(a)
                        and self.attachment_binding(
                            self.plans[a["revision"]], self.plan
                        )
                    ):
                        return True
                elif any(
                    x["id"] == aid
                    and x["qualified"]
                    and self.attachment_binding(self.plans[x["revision"]], self.plan)
                    and self.plans[x["revision"]]["storage"] == self.plan["storage"]
                    for x in self.existing_attempts
                ):
                    return True
        return False

    def preparation_view(self, provisional=False, selected_key=None):
        view = PreparationView()
        view.__dict__ = deepcopy(self.base.b.__dict__)
        resource = self.plan["storage"]["resource_id"]
        view.attachment_facts = (
            {(h, resource) for h in HOSTS}
            if provisional or self.has_attachment()
            else set()
        )
        # Only P04 extension values are overlaid. Original B evidence stays untouched.
        for key in (P04_KEYS if selected_key is None else (selected_key,)):
            row = self.observations.get(key)
            if not row:
                continue
            _, host, part = key.split("|")
            view.select_stage("host-storage-complete", host)
            bkey = f"host-storage-complete|P04|{host}|{resource}|{part}"
            view.submit(
                bkey,
                row["values"],
                row["observed_at"],
                row["origin"],
                row["outcome"],
                row["reviewer"],
                row["rationale"],
                stamp(row["at"]),
                method=row["method"],
            )
            if "client_fqdn" in row["expected"]:
                view.observations[bkey]["client_fqdn"] = row["expected"]["client_fqdn"]
        return view

    def freshness(self, row, now):
        if self.pending or self.base.pending or self.base.b.pending:
            return "STALE", "Settle linked drafts and reconcile."
        if (
            self.needs_cycle
            or row["cycle_id"] != self.cycle["id"]
            or not stamp(self.cycle["start"]) <= now < stamp(self.horizon())
        ):
            return "STALE", "New/current cycle and fresh observations required."
        if (
            row["generation"] != self.generation[row["key"]]
            or row["base_digest"] != self.base_digest
        ):
            return "STALE", "Plan/upstream dependency generation changed."
        observed = stamp(row["observed_at"])
        boundary = self.boundaries[row["key"]]
        if (
            observed < stamp(self.cycle["start"])
            or observed > now
            or (boundary and observed < stamp(boundary))
        ):
            return "STALE", "Observation predates the latest change/cycle."
        if row["outcome"] != "PASS":
            return (
                "FAIL" if row["outcome"] == "FAIL" else "BLOCKED"
            ), "Recorded nonpassing evidence."
        return "PASS", "Current supplied observation."

    def result(self, key, now=None, provisional=False):
        now = now or utcnow()
        if self.plan is None:
            return "BLOCKED", "Record the intended storage/network plan."
        try:
            validate_plan(self.plan, self.base)
        except ValueError as exc:
            return "BLOCKED", "Reconcile intended identities: " + str(exc)
        if key in ("SN01", "SN02", "SN03", *P04_KEYS):
            backing = self.backing_gaps(now)
            if backing:
                return "BLOCKED", "; ".join(backing)
        row = self.observations.get(key)
        if not row:
            return "MISSING", "Supply independent evidence for this binding."
        fresh = self.freshness(row, now)
        if fresh[0] != "PASS":
            return fresh
        if key in P04_KEYS:
            _, host, part = key.split("|")
            if self.she_host_walkthrough() and part == "prepare":
                for budget in (
                    row["expected"]["r16_budget"],
                    self.base.b.nfs_budget(now),
                ):
                    gap = capacity_gap(row["values"]["capacity"], budget)
                    if gap:
                        return ("FAIL" if budget else "BLOCKED"), gap
            for field, value in protocol_values(self.plan, host).items():
                try:
                    matches = canonical_protocol(
                        field, row["values"][field]
                    ) == canonical_protocol(field, value)
                except ValueError:
                    matches = False
                if not matches:
                    return (
                        "FAIL",
                        "Protocol backing differs from qualified plan: " + field,
                    )
            if (
                part == "access"
                and row["values"]["domain"] != self.plan["storage"]["domain_id"]
            ):
                return "FAIL", "Managed domain identity differs."
            view = self.preparation_view(provisional, key)
            view.select_stage("host-storage-complete", host)
            return view.result(
                f'host-storage-complete|P04|{host}|{self.plan["storage"]["resource_id"]}|{part}',
                now,
            )
        v, ex = row["values"], expected(self.plan, key)
        if key in ("SN02", "SN03"):
            host = "host01" if key == "SN02" else "host02"
            for part in ("prepare", "access"):
                ref = self.observations.get(f"P04|{host}|{part}")
                if (
                    not ref
                    or (
                        "client_fqdn" in row["expected"]
                        and canonical_fqdn(ref["values"]["host_identity"])
                        != canonical_fqdn(row["expected"]["client_fqdn"])
                    )
                    or v[part + "_ref"] != ref["id"]
                    or self.result(f"P04|{host}|{part}", now)[0] != "PASS"
                ):
                    return (
                        "BLOCKED",
                        "Independent current P04 preparation/access required.",
                    )
                ex[part + "_ref"] = ref["id"]
        if any(not ex[k] for k in ex if k.endswith("_id") and FIELDS[key][k] is str):
            return "BLOCKED", "Bind the actual object ID explicitly in the plan."
        if key == "SN04" and self.she_host_walkthrough():
            gap = self.she_ha_gap(row)
            if gap:
                return "FAIL", gap
        mismatches = [name for name in ex if v[name] != ex[name]]
        if mismatches:
            return "FAIL", "Observed mismatch: " + ", ".join(mismatches)
        return "PASS", "Current supplied values match planned binding."

    def she_ha_gap(self, row, maintenance_host=""):
        values = row["values"]
        owner = values["host01_owner"]
        if (
            owner not in HOSTS
            or owner == maintenance_host
            or values["host02_owner"] != owner
        ):
            return (
                "Both HA views must agree on one running Manager on an available host."
            )
        earliest = max(
            stamp(self.cycle["start"]),
            *(
                [
                    stamp(action["end"])
                    for action in self.actions.values()
                    if action["sequence"] < row["sequence"]
                ]
                or [stamp(self.cycle["start"])]
            ),
        )
        if maintenance_host:
            earliest = max(earliest, stamp(values["maintenance_observed_at"]))
        events = self._data["storage_networking"]["events"]
        for change in self.changes:
            seq = change["sequence"]
            if "SN04" not in change["keys"] or seq >= row["sequence"]:
                continue
            # Every reporter must collect again after a known loss or upstream
            # revision. An enclosing form timestamp cannot refresh old HA reads.
            event = events[seq - 1]
            if event["kind"] == "base-reconcile":
                times = event["payload"]["effective_times"]
                cutoff = max(stamp(t or event["at"]) for t in times)
            else:
                cutoff = stamp(change["effective_at"] or event["at"])
            earliest = max(earliest, cutoff)
        for host in HOSTS:

            def fact(name):
                return values[host + "_" + name]

            if (
                canonical_fqdn(fact("client_fqdn"))
                != canonical_fqdn(self.plan["hosts"][host]["fqdn"])
                or fact("vm_id") != self.plan["engine_id"]
                or fact("engine_domain_id") != self.base.choices["domain_id"]
                or not fact("healthy_current")
                or fact("global_maintenance")
                or fact("local_maintenance") != (host == maintenance_host)
                or stamp(fact("ha_time")) < earliest
                or (host != maintenance_host and not fact("eligible_capacity"))
            ):
                return (
                    host
                    + ": verify the current HA report, Manager/Engine domain IDs, maintenance mode and peer capacity."
                )
        return ""

    def transient(self, host, now):
        row = self.observations.get("SN04")
        if not row or self.freshness(row, now)[0] != "PASS":
            return False
        v = row["values"]
        cause_valid = (
            v["cause"] == "maintenance" and v[host + "_state"] == "Maintenance"
        ) or (
            v["cause"] == "new-required-network"
            and v[host + "_state"] == "NonOperational"
            and self.plan["network"]["required"]
            and self.plan["network"]["mode"] == "new"
            and bool(v["network_id"])
            and v["network_id"] == self.plan["network"]["network_id"]
            and not any(
                a["host"] == host and a["action"].startswith("host-")
                for a in self.actions.values()
            )
        )
        maintenance_time = v["maintenance_observed_at"]
        if self.she_host_walkthrough():
            if not maintenance_time or self.she_ha_gap(row, host):
                return False
            # Verify the pre-entry normal observation for this window. Superseding
            # SN04 makes it historical but cannot manufacture a pre-entry check.
            earlier = [
                r
                for r in self.history
                if r["key"] == "SN04" and r["values"]["cause"] == "none"
            ]
            if not earlier:
                return False
            pre = earlier[-1]
            entry = stamp(maintenance_time)
            for change in self.changes:
                if (
                    "SN04" in change["keys"]
                    and pre["sequence"] < change["sequence"] < row["sequence"]
                    and (
                        change["effective_at"] is None
                        or stamp(change["effective_at"]) <= entry
                    )
                ):
                    return False
            if (
                pre["outcome"] != "PASS"
                or pre["cycle_id"] != self.cycle["id"]
                or pre["base_digest"] != self.base_digest
                or pre["revision"] != self.revision
                or stamp(pre["at"]) >= stamp(maintenance_time)
                or any(
                    pre["values"].get(k) != value
                    for k, value in expected(self.plan, "SN04").items()
                )
                or self.she_ha_gap(pre)
            ):
                return False
        return (
            v["dc_id"] == self.plan["dc_id"]
            and v["cluster_id"] == self.plan["cluster_id"]
            and v["dc_state"] == "Up"
            and cause_valid
            and v["maintenance_ref"] == self.plan["mappings"][host]["maintenance_ref"]
            and bool(maintenance_time)
            and stamp(self.cycle["start"])
            <= stamp(maintenance_time)
            <= stamp(row["observed_at"])
            and v["affected_hosts"] == [host]
            and v["sequence_ref"] != "none"
            and v["exit_condition"] != "none"
            and v["peer_available"]
            and v["engine_available"]
            and v[("host02" if host == "host01" else "host01") + "_state"] == "Up"
        )

    def backing_gaps(self, now):
        """Compare physical backing against the independently retained SHE domain."""
        if self.plan["topology"] != "she":
            return []
        gaps = []
        storage = self.plan["storage"]
        engine_bindings = set()
        engine = next(
            r for r in self.base.plan["resources"] if r["id"] == "engine-storage"
        )
        if (
            storage["domain_id"]
            and storage["domain_id"] == self.base.choices["domain_id"]
        ):
            gaps.append("VM-data domain cannot reuse the Engine domain")
        for host in HOSTS:
            deployment = self.base.observations.get("E04|" + host)
            if not deployment:
                gaps.append(host + ": current Engine-domain evidence required")
                continue
            for part in ("prepare", "access"):
                ref = deployment["values"]["p04_" + part]
                row = next(
                    (o for o in self.base.b.observations.values() if o["id"] == ref),
                    None,
                )
                if (
                    not row
                    or row["key"].split("|")[1:]
                    != ["P04", host, "engine-storage", part]
                    or self.base.b.result(row["key"], now)[0] != "PASS"
                ):
                    gaps.append(host + ": fresh independent Engine backing required")
                    continue
                v = row["values"]
                try:
                    if engine["protocol"] == "NFS":
                        engine_backing = canonical_protocol(
                            "server_export", v["server_export"]
                        )
                        engine_bindings.add(engine_backing)
                        vm_backing = protocol_values(self.plan, host).get(
                            "server_export"
                        )
                        overlaps = engine_backing == vm_backing
                        if self.she_host_walkthrough() and vm_backing:
                            engine_server, engine_path = engine_backing.split(":/", 1)
                            vm_server, vm_path = vm_backing.split(":/", 1)
                            if any(
                                part in ("", ".", "..")
                                for path in (engine_path, vm_path)
                                for part in path.split("/")
                            ):
                                gaps.append(
                                    "Confirm canonical absolute NFS export paths with the storage owner before using either allocation."
                                )
                            if engine_server == vm_server:
                                overlaps = (
                                    overlaps
                                    or vm_path.startswith(engine_path + "/")
                                    or engine_path.startswith(vm_path + "/")
                                )
                        if overlaps:
                            gaps.append("VM-data export overlaps Engine storage")
                    else:
                        engine_bindings.add(
                            canonical_protocol("lun_wwid", v["lun_wwid"])
                        )
                except ValueError:
                    gaps.append("Engine backing lacks canonical physical identities")
                if storage["protocol"] in ("iSCSI", "FC") and engine["protocol"] in (
                    "iSCSI",
                    "FC",
                ):
                    try:
                        if set(storage["luns"]).intersection(
                            canonical_protocol("lun_wwid", v["lun_wwid"])
                        ):
                            gaps.append(
                                "VM-data LUN allocation overlaps Engine storage"
                            )
                    except ValueError:
                        gaps.append(
                            "Engine LUN backing lacks canonical stable identities"
                        )
                if (
                    engine["protocol"] == "iSCSI"
                    and v["target_iqn"] != engine["target"]
                ):
                    gaps.append("Observed Engine IQN differs from upstream assignment")
        if len(engine_bindings) != 1:
            gaps.append(
                "Both hosts' Engine preparation/access backing identities must agree"
            )
        return list(dict.fromkeys(gaps))

    def upstream_gaps(self, now, transient_host=""):
        gaps = self.base.b.qualifications() + self.base.b.dependency_gaps(now)
        evaluation = self.base
        if transient_host or self.attachments:
            # Derived evaluation changes only the explicitly superseded state fields.
            # Identity, build, freshness, storage, health and action checks still run.
            evaluation = copy(self.base)
            evaluation.observations = self.base.observations.copy()

            def project(key):
                row = self.base.observations.get(key)
                if row:
                    row = dict(row, values=row["values"].copy())
                    evaluation.observations[key] = row
                return row

            placement = project("E02|placement")
            if placement and placement["values"]["dc_state"] in ("Up", "Uninitialized"):
                placement["values"].update(dc_state="Up", storage_pending=False)
            if transient_host:
                host = project("E03|" + transient_host)
                if host and host["values"]["status"] in (
                    "Up",
                    "Maintenance",
                    "NonOperational",
                ):
                    host["values"]["status"] = "Up"
                participant = project("E05|" + transient_host)
                if participant:
                    participant["values"]["local_maintenance"] = False
        for k in deployment_bindings(self.base.plan):
            if evaluation.result(k, now)[0] != "PASS":
                gaps.append(k + ": current upstream verification required")
        for i in self.base.issues:
            if self.base.issue_state(i, now) != "Resolved":
                gaps.append("Unresolved deployment issue: " + i["id"])
        for i in self.base.b.issues:
            if self.base.b.issue_state(i, now) != "Resolved":
                gaps.append("Unresolved preparation issue: " + i["id"])
        return gaps

    @staticmethod
    def attachment_binding(left, right):
        return (
            all(left[k] == right[k] for k in ("engine_id", "dc_id"))
            and all(
                left["storage"][k] == right["storage"][k]
                for k in ("protocol", "resource_id")
            )
            and StorageNetworkSession.same_backing(left, right)
        )

    @staticmethod
    def same_backing(left, right):
        """Compare actual backing identities, independent of local labels/mode."""
        a, b = left["storage"], right["storage"]
        if a["protocol"] == b["protocol"] == "NFS":
            return canonical_protocol(
                "server_export", a["server"] + ":" + a["export"]
            ) == canonical_protocol("server_export", b["server"] + ":" + b["export"])
        return (
            a["protocol"] != "NFS"
            and b["protocol"] != "NFS"
            and set(a["luns"]) == set(b["luns"])
        )

    @staticmethod
    def occupied_assignment(left, right, domain_id=""):
        """Observed creation/attachment consumes its domain or overlapping backing."""
        a, b = left["storage"], right["storage"]
        same_domain = (
            left["engine_id"] == right["engine_id"]
            and bool(domain_id)
            and domain_id == b["domain_id"]
        )
        overlaps = StorageNetworkSession.same_backing(left, right)
        if a["protocol"] != "NFS" and b["protocol"] != "NFS":
            overlaps = bool(set(a["luns"]).intersection(b["luns"]))
        return same_domain or overlaps

    def creation_consumed(self):
        for action in self.actions.values():
            if any(
                action["effects"][k]["state"] == "observed"
                for k in ("created", "attached", "active")
            ) and self.occupied_assignment(
                self.plans[action["revision"]], self.plan, action["domain_id"]
            ):
                return True
        return any(
            x["qualified"]
            and self.occupied_assignment(
                self.plans[x["revision"]],
                self.plan,
                self.plans[x["revision"]]["storage"]["domain_id"],
            )
            for x in self.existing_attempts
        )

    def gate(self, action, host, now=None, recovery_issue="", *, current_rules=True):
        now = now or utcnow()
        require(action in ACTIONS and host in HOSTS, "Unknown action/host.")
        if self.plan is None:
            return ["Record the qualified plan."]
        gaps = []
        try:
            validate_plan(self.plan, self.base)
            gaps += self.backing_gaps(now)
        except ValueError as exc:
            gaps.append(str(exc))
        if (
            self.pending
            or self.needs_cycle
            or not stamp(self.cycle["start"]) <= now < stamp(self.horizon())
        ):
            gaps.append("Current settled cycle required.")
        transient = action.startswith("host-") and self.transient(host, now)
        gaps += self.upstream_gaps(now, host if transient else "")
        walkthrough = current_rules and self.nfs_walkthrough()
        if (
            walkthrough
            and action.startswith("domain-")
            and host != self.plan["storage"]["operation_host"]
        ):
            gaps.append("Select the Host to Use recorded in the storage plan.")
        if walkthrough and action == "network-define" and self.object_exists("network"):
            gaps.append(
                "Inspect the existing network, cluster assignment and profile. Bind their IDs and collect SN05/SN06. Review a separate change only if required."
            )
        if (
            self.she_host_walkthrough()
            and not action.startswith("domain-")
            and (
                self.plan["network"]["required"]
                or self.plan["network"]["default_route"]
            )
        ):
            gaps.append(
                "This two-host SHE walkthrough requires an optional VM network. "
                "Keep Required and Default Route clear and preserve the management route. "
                "Qualify a separate procedure with your SC if the site needs either role."
            )
        owed = []
        if action == "domain-create":
            current = self.observations.get("SN01")
            if (
                self.plan["storage"]["mode"] != "new"
                or self.creation_consumed()
                or (
                    current
                    and self.occupied_assignment(
                        self.plans[current["revision"]],
                        self.plan,
                        current["values"]["domain_id"],
                    )
                    and (current["values"]["attached"] or current["values"]["active"])
                )
            ):
                gaps.append(
                    "Creation requires new intent and unoccupied backing; use qualified existing-state or recovery instead."
                )
            if not self.plan["storage"]["unused_authorized"]:
                gaps.append("Unused authorized allocation required.")
            budget = self.base.b.nfs_budget(now) if walkthrough else None
            for h in HOSTS:
                b = deepcopy(self.base.b)
                b.select_stage("storage-attach", h, self.plan["storage"]["resource_id"])
                gaps += b.summary(now)["blockers"]
                for k, row in b.observations.items():
                    if k.startswith(
                        "storage-attach|P04|"
                        + h
                        + "|"
                        + self.plan["storage"]["resource_id"]
                    ):
                        if walkthrough:
                            gap = capacity_gap(row["values"]["capacity"], budget)
                            if gap:
                                gaps.append(h + ": " + gap)
                        if walkthrough and canonical_fqdn(
                            row["values"]["host_identity"]
                        ) != canonical_fqdn(self.plan["hosts"][h]["fqdn"]):
                            gaps.append(
                                "Recollect hostname -f on the selected NFS client " + h
                            )
                        if any(
                            (
                                not matching_export(row["values"].get(f), v)
                                if walkthrough and f == "server_export"
                                else row["values"].get(f) != v
                            )
                            for f, v in protocol_values(self.plan, h).items()
                        ):
                            gaps.append("Prepared protocol backing mismatch for " + h)
        elif action.startswith("domain-"):
            # Explicit source-qualified recovery needs current observed state, not future success.
            row = self.observations.get("SN01")
            identity = {
                k: v
                for k, v in expected(self.plan, "SN01").items()
                if k not in ("attached", "active", "task_state")
            }
            if (
                not row
                or self.freshness(row, now)[0] != "PASS"
                or any(row["values"][k] != v for k, v in identity.items())
            ):
                gaps.append("Fresh current domain-state evidence required.")
            elif row["values"]["task_state"] != "finished" and not recovery_issue:
                gaps.append(
                    "Explicit bound recovery issue required for unfinished native state."
                )
            if action == "domain-activate" and not self.has_attachment():
                gaps.append("Activation requires a known qualified attachment.")
        elif action.startswith("host-"):
            mapping = self.plan["mappings"][host]
            if (
                walkthrough
                and transient
                and self.observations["SN04"]["values"][host + "_state"]
                != "Maintenance"
            ):
                gaps.append(
                    "Restore and freshly verify current Maintenance on this host before using Verify connectivity. Confirm the peer remains Up."
                )
            if not mapping["maintenance_required"] or not transient:
                gaps.append(
                    "Qualified observed maintenance is required by the native host-network procedure."
                )
            if mapping["members"] and mapping["vlan"] is not None:
                gaps.append(
                    "VLAN-over-bond procedure remains unqualified; MOS reference was not inspected."
                )
            owed = ["SN01", "SN02", "SN03", "SN05", "SN06", "SN09", "SN10"]
            if not transient:
                owed.append("SN04")
            if host == "host02":
                owed += ["SN07", "SN09"]
        else:
            owed = ["SN01", "SN02", "SN03", "SN04"]
        exempt = set()
        if recovery_issue:
            issue = self.issues.get(recovery_issue)
            if not issue or issue["resolutions"]:
                gaps.append("Unknown/closed recovery issue.")
            elif walkthrough and not set(issue["keys"]).intersection(
                affected(action, host)
            ):
                gaps.append(
                    "Select an open recovery issue affecting this action and host."
                )
            else:
                exempt = set(issue["keys"]).intersection(affected(action, host)) - {
                    "SN09",
                    "SN10",
                    "SN02",
                    "SN03",
                }
        for key in owed:
            if walkthrough and key in ("SN02", "SN03"):
                client = "host01" if key == "SN02" else "host02"
                for part in ("prepare", "access"):
                    row = self.observations.get(f"P04|{client}|{part}")
                    if row and canonical_fqdn(
                        row["values"]["host_identity"]
                    ) != canonical_fqdn(self.plan["hosts"][client]["fqdn"]):
                        gaps.append(
                            "Recollect hostname -f on the selected NFS client " + client
                        )
            if key not in exempt and self.result(key, now)[0] != "PASS":
                gaps.append(key + ": " + self.result(key, now)[1])
        for iid, issue in self.issues.items():
            if issue["blocking"] and not issue["resolutions"] and iid != recovery_issue:
                gaps.append("Open issue: " + iid)
        for prior in self.actions.values():
            if prior["outcome"] == "completed" and self.qualified(prior):
                continue
            issue = self.issues.get(recovery_issue)
            correcting = (
                issue
                and not issue["resolutions"]
                and (not prior["action"].startswith("host-") or host == prior["host"])
                and set(affected(prior["action"], prior["host"])).issubset(
                    affected(action, host)
                )
                and set(affected(prior["action"], prior["host"])).issubset(
                    issue["keys"]
                )
            )
            if not correcting and not self.action_recovered(prior, now):
                gaps.append(
                    "Resolve the retained unqualified/incomplete native outcome: "
                    + prior["id"]
                )
        return list(dict.fromkeys(gaps))

    def summary(self, now=None):
        now = now or utcnow()
        rows = [(k, *self.result(k, now)) for k in CHECKS]
        gaps = [
            f"{k}: {state} — {reason}" for k, state, reason in rows if state != "PASS"
        ]
        gaps += self.upstream_gaps(now)
        gaps += [
            "Unresolved issue: " + i["id"]
            for i in self.issues.values()
            if i["blocking"] and not i["resolutions"]
        ]
        for aid, action in self.actions.items():
            if action["outcome"] != "completed" or not self.qualified(action):
                if not self.action_recovered(action, now):
                    gaps.append("Unqualified/incomplete actual outcome: " + aid)
        origins = self.origins()
        provenance = (
            "Mixed — Practice only"
            if len(origins) > 1
            else (
                "Synthetic — Practice only"
                if origins == {"synthetic"}
                else "Administrator-supplied"
            )
        )
        satisfied = not gaps
        return dict(
            results=rows,
            blockers=gaps,
            pending=list(PENDING),
            satisfied=satisfied,
            complete=satisfied and origins == {"administrator-supplied"},
            provenance=provenance,
            state=(
                "VM-data and host VM-network checks satisfied — supplied evidence"
                if satisfied
                else "Storage/network verification incomplete"
            )
            + (" — Practice only" if origins != {"administrator-supplied"} else ""),
        )

    def action_recovered(self, action, now):
        owed = set(affected(action["action"], action["host"]))
        for issue in self.issues.values():
            if (
                not issue["resolutions"]
                or issue["sequence"] <= action["sequence"]
                or issue["at"] < action["at"]
                or not owed.issubset(issue["keys"])
            ):
                continue
            correction = issue["corrections"][-1]
            recovery = self.actions.get(correction["action_id"])
            native = (
                recovery
                and recovery["outcome"] == "completed"
                and self.qualified(recovery)
                and self.receipts[recovery["receipt_id"]]["recovery_issue"]
                == issue["id"]
                and owed.issubset(affected(recovery["action"], recovery["host"]))
            )
            existing = action["action"].startswith("domain-") and any(
                x["qualified"]
                and x["sequence"] > correction["sequence"] > action["sequence"]
                and stamp(x["at"]) >= stamp(correction["end"])
                and x["resource_id"] == action["resource_id"]
                and x["domain_id"] == action["domain_id"]
                for x in self.existing_attempts
            )
            if (native or existing) and all(
                self.result(k, now)[0] == "PASS" for k in owed
            ):
                return True
        return False

    def check_bounds(self):
        limits(self._data)
        require(
            len(
                json.dumps(
                    self._data, indent=2, ensure_ascii=False, allow_nan=False
                ).encode("utf-8")
            )
            <= MAX_BYTES,
            "Record exceeds 4 MiB.",
        )
        require(
            len(self.observations) + len(self.base.observations) <= 100,
            "Current segment/deployment observation limit.",
        )
        require(
            len(self.base.b.observations) + len(P04_KEYS) <= 200,
            "Current preparation/adapter observation limit.",
        )
        totals = dict(
            events=0, actions=0, observations=0, snapshots=0, issues=0, transitions=0
        )

        def count(v):
            if isinstance(v, dict):
                for k, x in v.items():
                    if isinstance(x, (list, dict)):
                        if k == "events":
                            totals["events"] += len(x)
                            for event in x:
                                kind = event["kind"]
                                if (
                                    kind == "preparation"
                                    and "updates" in event["payload"]
                                ):
                                    count_preparation_updates(
                                        event["payload"]["updates"], totals
                                    )
                                totals["actions"] += kind in ("action", "review")
                                totals["snapshots"] += kind in (
                                    "base-reconcile",
                                    "review",
                                )
                                totals["issues"] += kind == "issue"
                                totals["transitions"] += kind in (
                                    "correction",
                                    "resolve",
                                    "resolution",
                                )
                                totals["observations"] += kind in (
                                    "observe",
                                    "observation",
                                )
                        if k in ("actions", "receipts"):
                            totals["actions"] += len(x)
                        if k == "snapshots":
                            totals["snapshots"] += len(x)
                        if k in ("observations", "history"):
                            totals["observations"] += len(x)
                        if k == "issues":
                            totals["issues"] += len(x)
                        if k in ("transitions", "corrections", "resolutions"):
                            totals["transitions"] += len(x)
                    count(x)
            elif isinstance(v, list):
                for x in v:
                    count(x)

        count(self._data)
        for k, cap in dict(
            events=2500,
            actions=500,
            observations=1000,
            snapshots=100,
            issues=200,
            transitions=500,
        ).items():
            require(
                totals[k] <= cap,
                f"Aggregate {k} limit exceeded; preserve full history.",
            )
        require(
            len(self.base.b.obligations()) + len(P04_KEYS) <= 200,
            "Derived obligation limit exceeded.",
        )
