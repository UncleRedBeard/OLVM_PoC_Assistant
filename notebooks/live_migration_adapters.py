"""Read-only adapters over the accepted schema6 evidence contract."""

from copy import deepcopy
from deployment_model import updated_preparation
from preparation_model import require
from readiness_model import stamp
from template_vm_assessment import Assessment
from template_vm_catalog import SHE_RULESET, observation_schema, validate


def reference_inventory(data):
    """Index retained event/row IDs by record owner, never by display name."""
    result = {}

    def visit_lineage(storage, seed=None, migration=None):
        # Compact events belong to their upstream journal even when stored
        # inside an outer reconciliation. Index each one under its real owner.
        deployment = storage["base"]
        preparation = deployment["preparation"]

        def visit_deployment(event):
            nonlocal preparation
            if event["kind"] == "preparation":
                p = event["payload"]
                preparation = (
                    p["record"]
                    if "record" in p
                    else updated_preparation(preparation, p)
                )
                visit(preparation)
            visit_event(event, deployment["record_id"], "preparation")

        def visit_storage(event):
            if event["kind"] == "base-reconcile":
                payload = event["payload"]
                if "record" in payload:
                    visit_deployment_record(payload["record"])
                else:
                    for item in payload["events"]:
                        visit_deployment(item)
            visit_event(event, storage["record_id"], "base-reconcile")

        def visit_deployment_record(record):
            nonlocal preparation
            preparation = record["preparation"]
            visit(preparation)
            for item in record["deployment"]["events"]:
                visit_deployment(item)

        def visit_storage_record(record):
            visit_deployment_record(record["base"])
            for item in record["storage_networking"]["events"]:
                visit_storage(item)

        visit_storage_record(storage)
        for record, extension, refresh in (
            (seed, "template_vm", "upstream-reconcile"),
            (migration, "live_migration", "upstream-refresh"),
        ):
            if record is None:
                continue
            for event in record[extension]["events"]:
                if event["kind"] == refresh:
                    payload = event["payload"]
                    if "record" in payload:
                        visit_storage_record(payload["record"])
                    else:
                        for item in payload["events"]:
                            visit_storage(item)
                visit_event(event, record["record_id"], refresh)

    def visit_event(event, owner, nested_kind):
        if event["kind"] == nested_kind:
            result[(owner, event["id"])] = event
        else:
            visit(event, owner)

    def visit(value, owner=None):
        if isinstance(value, dict):
            if value.get("schema") == 7 and any(
                event["kind"] == "upstream-refresh" and "events" in event["payload"]
                for event in value["live_migration"]["events"]
            ):
                seed = value["base"]
                visit_lineage(seed["base"], seed, value)
                return
            if (
                value.get("schema") == 6
                and value.get("template_vm", {}).get("ruleset") == SHE_RULESET
            ):
                visit_lineage(value["base"], value)
                return
            if value.get("schema") == 5 and any(
                event["kind"] == "base-reconcile" and "events" in event["payload"]
                for event in value["storage_networking"]["events"]
            ):
                visit_lineage(value)
                return
            if "schema" in value and "record_id" in value:
                owner = value["record_id"]
                if value["schema"] == 3:
                    for issue in value.get("issues", []):
                        result[(owner, issue["id"])] = issue
                        for transition in issue["transitions"]:
                            result[(owner, transition["id"])] = transition
            if (
                owner
                and "id" in value
                and isinstance(value["id"], str)
                and ("kind" in value or "key" in value)
            ):
                result[(owner, value["id"])] = value
            for child in value.values():
                visit(child, owner)
        elif isinstance(value, list):
            for child in value:
                visit(child, owner)

    visit(data)
    return result


def seed_certificate(seed, at):
    summary = seed.summary(at)
    require(
        summary["satisfied"],
        "Qualified current schema6 TV11 required: "
        + "; ".join(summary["blockers"][:3]),
    )
    refs = {}
    pending = []

    def collect(value):
        if isinstance(value, dict):
            if set(value) == {"owner", "id"}:
                key = (value["owner"], value["id"])
                if key == (seed.owner, seed.owner):
                    return
                require(key in inventory, "Unresolved certificate dependency.")
                if key not in refs:
                    refs[key] = deepcopy(value)
                    pending.append(key)
            else:
                for child in value.values():
                    collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)

    inventory = reference_inventory(seed.to_dict())
    for ref in (seed.plan_ref, seed.binding_ref, seed.cycle_ref):
        collect(ref)
    for row in seed.observations.values():
        collect(seed.ref(row["id"]))
        collect(row)
    for action in seed.actions.values():
        collect(seed.ref(action["id"]))
        collect(seed.ref(seed.operation_state(seed.ref(action["id"]))["latest"]["id"]))
    collect(seed.upstream_refs())
    # Summary consumes the real journals, current preparation obligations and
    # explicitly cited historic receipts. Obsolete preparation rows remain in the
    # immutable snapshots; they are not current TV11 dependencies.
    for (owner, event_id), event in inventory.items():
        if event.get("kind") is not None:
            collect(dict(owner=owner, id=event_id))
    preparation = seed.base.base.b
    preparation_owner = preparation.to_dict()["record_id"]
    for row in preparation.observations.values():
        collect(dict(owner=preparation_owner, id=row["id"]))
        receipt = row.get("values", {}).get("receipt_id")
        if receipt:
            collect(dict(owner=preparation_owner, id=receipt))
    for action in preparation.actions:
        for receipt in action.get("receipt", []):
            preparation.observation(receipt)
            collect(dict(owner=preparation_owner, id=receipt))
    for issue in preparation.issues:
        collect(dict(owner=preparation_owner, id=issue["id"]))
        for transition in issue["transitions"]:
            collect(dict(owner=preparation_owner, id=transition["id"]))
            if transition["state"] == "Resolved" and transition["evidence"]:
                evidence = transition["evidence"]
                preparation.observation(evidence)
                collect(dict(owner=preparation_owner, id=evidence))
    while pending:
        collect(inventory[pending.pop()])
    return dict(
        owner=seed.owner,
        cutoff_seq=len(seed.events),
        evaluated_at=at.isoformat(),
        dependency_refs=list(refs.values()),
    )


class GuestView:
    """Use unchanged TV value semantics with explicit phase-local projection."""

    compare = Assessment.compare

    def __init__(self, session, binding, phase):
        self.seed = session.seed
        self.plan = deepcopy(self.seed.plan)
        self.binding = deepcopy(binding)
        self.session = session
        self.phase = phase

    def current(self, check, obligation=None):
        mapping = {
            "TV06": ("LM07", "storage_values"),
            "TV08": ("LM09", "network_values"),
        }
        if check in mapping:
            lm, key = mapping[check]
            row = self.session.current(lm, phase=self.phase)
            return dict(values=row["values"][key]) if row and row["values"] else None
        return self.seed.current(check, obligation)


def guest_compare(session, check, values, binding, phase, observed_at, seq):
    she = session.she_walkthrough and session.current_rules(seq)
    validate(values, observation_schema(check, she and check == "TV06"))
    row = dict(check=check, values=values, observed_at=observed_at)
    ok, reason = GuestView(session, binding, phase).compare(
        row, standalone_rules=session.current_rules(seq)
    )
    if ok and she:
        if check in ("TV06", "TV07", "TV08"):
            from she_template_vm import evidence_gap

            gap = evidence_gap(session.seed, row)
            if gap:
                return False, gap
        if check == "TV06":
            original = session.seed.current("TV06")["values"]
            if any(
                values[k] != original[k]
                for k in (
                    "filesystem_uuid",
                    "filesystem_type",
                    "mount",
                    "serial",
                    "disk_id",
                    "domain_id",
                )
            ):
                return (
                    False,
                    "Match the original guest filesystem, mount and disk backing.",
                )
    return ok, reason


def historical_dependencies(seed):
    """Freeze each ancestry action's exact historical schema5 keys and cutoff."""
    contexts = []
    inventory = reference_inventory(seed.to_dict())
    for action in seed.actions.values():
        if action["action"] not in (
            "import-template",
            "inspect-existing",
            "create-test-vm",
            "start-test-vm",
        ):
            continue
        if action["receipt_ref"] is None:
            contexts.append((action, 0, set()))
            continue
        receipt = seed.resolve_ref(action["receipt_ref"], ("review",))
        snapshot = seed._data["base"]
        count = len(snapshot["storage_networking"]["events"])
        for event in seed.events.values():
            if (
                event["sequence"] < receipt["sequence"]
                and event["kind"] == "upstream-reconcile"
            ):
                if "events" in event:
                    count += len(event["events"])
                else:
                    count = len(event["record"]["storage_networking"]["events"])
        owner = snapshot["record_id"]
        keys = set()
        seen = set()
        pending = list(receipt["prerequisite_refs"])
        while pending:
            ref = pending.pop()
            key = (ref["owner"], ref["id"])
            if key in seen:
                continue
            seen.add(key)
            if ref["owner"] == seed.owner:
                event = seed.resolve_ref(ref)
                pending += event.get("prerequisite_refs", []) + event.get(
                    "upstream_refs", []
                )
                if event.get("receipt_ref"):
                    pending.append(event["receipt_ref"])
                if event.get("action_ref"):
                    pending.append(event["action_ref"])
                creation = (event.get("values") or {}).get("creation_action_ref")
                if creation:
                    pending.append(creation)
            elif ref["owner"] == owner:
                require(
                    key in inventory, "Historical upstream reference does not resolve."
                )
                row = inventory[key]
                value = row.get("key", row.get("payload", {}).get("key"))
                require(
                    value is not None,
                    "Historical upstream reference is not an observation.",
                )
                keys.add(value)
        contexts.append((action, count, keys))
    return contexts


def ancestry_gaps(seed, upstream, at, contexts=None):
    """Preserve original qualification; replay only actual semantic changes."""
    gaps = list(seed.history_blockers(at))
    contexts = contexts if contexts is not None else historical_dependencies(seed)
    for action, cutoff, keys in contexts:
        if not seed.eligible(seed.ref(action["id"])):
            gaps.append("Original " + action["action"] + " was not qualified.")
            continue
        for change in upstream.changes:
            if change["sequence"] <= cutoff or not keys.intersection(change["keys"]):
                continue
            effective = change["effective_at"]
            if effective is None or stamp(effective) <= stamp(action["started_at"]):
                event = upstream.to_dict()["storage_networking"]["events"][
                    change["sequence"] - 1
                ]
                gaps.append(
                    "Late upstream "
                    + event["id"]
                    + " disqualifies original "
                    + action["action"]
                    + " ancestry."
                )
    return gaps
