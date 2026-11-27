"""Read-only qualification views over unchanged schema5/6/7 contracts."""

from copy import copy, deepcopy
from datetime import timedelta

from deployment_catalog import bindings, engine_target
from live_migration_adapters import (
    ancestry_gaps as template_ancestry_gaps,
    reference_inventory,
)
from live_migration_catalog import coverage_result
from preparation_model import require
from readiness_model import stamp
from storage_network_catalog import CHECKS as STORAGE_CHECKS, expected
from template_vm_assessment import Assessment as GuestAssessment
from template_vm_catalog import VALUES, validate


def seed_certificate(seed, at):
    """Recompute LM12 from a pure replay; loading must not append a reopen."""
    # Outer creation/reader validates with schema7 validate_payload first.
    validated = seed
    summary = validated.summary(at)
    require(
        summary["satisfied"],
        "Qualified current schema7 LM12 required: "
        + "; ".join(summary["blockers"][:3]),
    )
    inventory = reference_inventory(validated.to_dict())
    refs = {}

    def collect(value):
        if isinstance(value, dict):
            if set(value) == {"owner", "id"}:
                key = (value["owner"], value["id"])
                if key in inventory:
                    refs[key] = deepcopy(value)
            else:
                for name, child in value.items():
                    if name != "seed_certificate":
                        collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)

    # Record direct LM12 dependencies. Earlier certificates remain complete in
    # the immutable validated seed; flattening their transitive closure again
    # would duplicate the older boundary and consume the fixed 100-ref budget.
    for event in validated.events.values():
        collect(validated.ref(event["id"]))
        collect(event)
    # Current schema5 obligations may have been refreshed after the schema6 seed.
    upstream = validated.upstream
    for row in upstream.observations.values():
        collect(dict(owner=upstream._data["record_id"], id=row["id"]))
    return dict(
        owner=validated.owner,
        cutoff_seq=len(validated.events),
        evaluated_at=at.isoformat(),
        dependency_refs=list(refs.values()),
    )


def ancestry_gaps(seed, upstream, at):
    """Apply later actual schema5 changes to original schema6 and 7 receipts."""
    gaps = template_ancestry_gaps(seed.seed, upstream, at, seed.ancestry_contexts)
    # Current schema5/guest health is a separate projection. Original schema7
    # starts retain their own review and later-known effective-change semantics.
    # The seed is immutable at this boundary. A detached attribute dictionary
    # changes only projection inputs; copying its entire nested history for
    # every historical predicate would multiply work with no added evidence.
    view = copy(seed)
    for key in list(view.__dict__):
        if key.endswith("_cache"):
            del view.__dict__[key]
    view.upstream = upstream
    view.ancestry_blockers = list(gaps)
    for action in view.actions.values():
        if not view.eligible(view.ref(action["id"])):
            if not view.action_recovered(action, at):
                gaps.append("Original schema7 " + action["action"] + " is unqualified.")
    if view.retained_attempts:
        gaps.append("Retained earlier schema7 lineage attempt blocks continuation.")
    if view.continuity_broken:
        gaps.append("Inherited guest continuity is broken.")
    return list(dict.fromkeys(gaps))


def manager_target_matches(session, target, at):
    """Context has an Engine ID; E01 supplies the independently qualified URL."""
    base = session.upstream.base
    key = "E01|" + engine_target(base.plan)
    row = base.observations.get(key)
    context = session.template.plan["context"]
    return bool(
        row
        and base.result(key, at)[0] == "PASS"
        and row["values"]["engine_id"] == context["engine_id"]
        and target["url"] == row["values"]["portal"]
        and target["method"] == "qualified-service"
        and target["qualification"]["result"] == "match"
        and target["id"]
        not in {e["id"] for e in session.template.plan["guest"]["endpoints"]}
    )


def _deployment_envelope(base, key, at):
    """Check unchanged observation metadata and historical action independently."""
    row = base.observations.get(key)
    if not row:
        return False
    action = base._completed(*base.expected_action(key))
    return bool(
        not base.pending
        and not base.b.pending
        and row["generation"] == base.generations[key]
        and not base.needs_new_cycle
        and row["cycle"] == base.cycle
        and stamp(base.cycle["start"])
        <= stamp(row["observed_at"])
        <= at
        < stamp(base.cycle["expiry"])
        and (
            not base.boundaries.get(key)
            or stamp(row["observed_at"]) >= stamp(base.boundaries[key])
        )
        and row["plan"] == base.plan
        and row["profiles"] == base.b.profiles
        and row["choices"] == base.choices
        and action
        and row["action_id"] == action["id"]
        and stamp(row["observed_at"]) >= stamp(action["end"])
        and row["outcome"] == "PASS"
    )


def _deployment_constituents(base, key, at, selected, memo):
    """Evaluate E03/04/05 constituent facts without writing a schema5 PASS."""
    if key in memo:
        return memo[key]
    check, host = key.split("|")
    ordinary = base.result(key, at)
    if check not in ("E03", "E04", "E05"):
        return ordinary[0] == "PASS"
    if not _deployment_envelope(base, key, at):
        memo[key] = False
        return False
    v = base.observations[key]["values"]
    choices = base.choices
    peer = "host02" if host == "host01" else "host01"
    if check == "E03":
        from readiness_model import canonical_fqdn

        target = next(t for t in base.plan["targets"] if t["id"] == host)
        profile = base.b.profiles[host]
        ex = dict(
            manager_host_id=choices[host + "_id"],
            address=choices[host + "_address"],
            os_version=profile["os_version"],
            kernel=profile["kernel"],
            agent_build=choices[host + "_agent"],
            cluster_id=choices["cluster_id"],
            management_verified=True,
        )
        other = base.observations.get("E03|" + peer)
        ok = (
            all(v[k] == value and value != "" for k, value in ex.items())
            and canonical_fqdn(v["fqdn"]) == canonical_fqdn(target["fqdn"])
            and other is not None
            and all(
                v[k] != other["values"][k]
                for k in ("manager_host_id", "fqdn", "address")
            )
            and base.result("E02|placement", at)[0] == "PASS"
            and v["status"] in (("Up", "Maintenance") if host == selected else ("Up",))
        )
    elif check == "E04":
        resource = next(
            r for r in base.plan["resources"] if r["id"] == "engine-storage"
        )
        ex = dict(
            vm_id=choices["engine_id"],
            domain_id=choices["domain_id"],
            identity=resource["identity"],
            detected=True,
        )
        ok = all(v[k] == value and value != "" for k, value in ex.items())
        for part in ("prepare", "access"):
            row = next(
                (
                    r
                    for r in base.b.observations.values()
                    if r["id"] == v["p04_" + part]
                ),
                None,
            )
            ok &= bool(
                row
                and row["key"].split("|")[1:] == ["P04", host, "engine-storage", part]
                and base.b.result(row["key"], at)[0] == "PASS"
            )
        ok &= _deployment_constituents(base, "E03|" + host, at, selected, memo)
    else:
        ex = dict(
            engine_id=choices["engine_id"],
            domain_id=choices["domain_id"],
            health="healthy",
            role=True,
            fresh=True,
            global_maintenance=False,
        )
        other = base.observations.get("E05|" + peer)
        ok = (
            all(v[k] == value and value != "" for k, value in ex.items())
            and (host == selected or v["local_maintenance"] is False)
            and set(v["participant_ids"])
            == {choices["host01_id"], choices["host02_id"]}
            and v["owner"] in ("host01", "host02")
            and other is not None
            and all(
                v[k] == other["values"][k] for k in ("owner", "engine_id", "domain_id")
            )
            and all(
                _deployment_constituents(base, "E04|" + h, at, selected, memo)
                for h in ("host01", "host02")
            )
        )
    memo[key] = bool(ok)
    return bool(ok)


def upstream_projection(session, at, transition=False):
    """Return narrow constituent qualification alongside unchanged ordinary rows.

    This does not create a passing schema5 summary or edit a stored observation.
    The caller must separately prove the qualified maintenance interval and HM02/04.
    """
    upstream = session.upstream
    rows = [(key, *upstream.result(key, at)) for key in STORAGE_CHECKS]
    ordinary = upstream.summary(at)
    if not transition or not session.plan:
        return dict(
            qualified=ordinary["satisfied"],
            blockers=list(ordinary["blockers"]),
            rows=rows,
            expected_maintenance=[],
        )
    selected_id = session.plan["selected_host_id"]
    selected = next(
        (
            h
            for h in ("host01", "host02")
            if upstream.plan["mappings"][h]["host_id"] == selected_id
        ),
        None,
    )
    if selected is None:
        return dict(
            qualified=False,
            blockers=["Selected host identity does not match schema5."],
            rows=rows,
            expected_maintenance=[],
        )
    gaps, projected = [], []
    for key, status, reason in rows:
        if status == "PASS":
            continue
        if key == "SN04":
            row = upstream.observations.get(key)
            if (
                row
                and upstream.freshness(row, at)[0] == "PASS"
                and upstream.transient(selected, at)
            ):
                projected.append(key)
                continue
        gaps.append(key + ": " + status + " — " + reason)
    base = upstream.base
    memo = {}
    for key in bindings(base.plan):
        ordinary_status, reason = base.result(key, at)
        if ordinary_status == "PASS":
            continue
        if _deployment_constituents(base, key, at, selected, memo):
            projected.append(key)
        else:
            gaps.append(key + ": " + ordinary_status + " — " + reason)
    gaps += base.b.qualifications() + base.b.dependency_gaps(at)
    for prefix, owner in (("deployment", base), ("preparation", base.b)):
        for issue in owner.issues:
            if owner.issue_state(issue, at) != "Resolved":
                gaps.append("Unresolved " + prefix + " issue: " + issue["id"])
    for issue in upstream.issues.values():
        if issue["blocking"] and not issue["resolutions"]:
            gaps.append("Unresolved upstream issue: " + issue["id"])
    for action in upstream.actions.values():
        if (
            action["outcome"] != "completed" or not upstream.qualified(action)
        ) and not upstream.action_recovered(action, at):
            gaps.append("Unqualified upstream action: " + action["id"])
    return dict(
        qualified=not gaps, blockers=gaps, rows=rows, expected_maintenance=projected
    )


class GuestView:
    """Schema6 comparisons with current HM storage/network and original intent."""

    compare = GuestAssessment.compare

    def __init__(self, session, binding):
        self.session = session
        self.seed = session.template
        self.plan = self.seed.plan
        self.binding = binding

    def current(self, check, obligation=None):
        if check in ("TV06", "TV08"):
            hm, field = {
                "TV06": ("HM10", "storage_values"),
                "TV08": ("HM12", "network_values"),
            }[check]
            row = self.session.current(hm)
            return dict(values=row["values"][field]) if row and row["values"] else None
        # TV02 supplies immutable source/build labels only. Never substitute old
        # guest mappings for a missing current maintenance observation.
        return self.seed.current(check, obligation) if check == "TV02" else None


def guest_compare(session, check, values, binding, observed_at):
    validate(values, VALUES[check])
    return GuestView(session, binding).compare(
        dict(check=check, values=values, observed_at=observed_at),
        standalone_rules=getattr(session, "strict_clear", False),
    )


def sampled_response_received(sample, protocol, observed_by, *, different_clock=True):
    """Compare durations in milliseconds without inventing an unstamped response."""
    if (
        not sample
        or sample["result"] != "success"
        or sample["observed_at"] is None
        or sample["latency_ms"] is None
    ):
        return False
    observed = stamp(sample["observed_at"])
    offset_ms = (observed - stamp(sample["scheduled_at"])).total_seconds() * 1000
    clock_ms = protocol["uncertainty_ms"]
    available_ms = (observed_by - observed).total_seconds() * 1000
    return (
        abs(offset_ms) <= clock_ms
        and sample["latency_ms"] <= protocol["interval_ms"] - offset_ms
        and sample["latency_ms"] + (clock_ms if different_clock else 0) <= available_ms
    )


def coverage_metrics(
    protocol, started_at, ended_at, samples, mutation_start, return_end, cutoff_at
):
    """Keep schema7's post-operation sample rule; freeze a separate schema8 cutoff."""
    result = coverage_result(
        protocol,
        stamp(started_at),
        stamp(ended_at),
        samples,
        stamp(mutation_start),
        stamp(return_end),
    )
    tolerance = timedelta(milliseconds=protocol["uncertainty_ms"])
    result["covered"] &= (
        stamp(ended_at) - tolerance >= stamp(cutoff_at) >= stamp(return_end)
    )
    return result
