"""Synthetic maintenance fixtures using ordinary reviews and supplied events only."""

from copy import deepcopy
from datetime import timedelta
from functools import lru_cache
from readiness_model import utcnow, stamp
from template_vm_practice import guest_check_values, comparison
from live_migration_practice import complete_practice as migration_practice


def cmp():
    return comparison("Synthetic qualified evidence")


@lru_cache(maxsize=12)
def seed_practice(
    topology, now, source_index=0, lineage_id=None, *, manager_owner="host01"
):
    return migration_practice(
        topology,
        now,
        source_index=source_index,
        lineage_id=lineage_id,
        manager_owner=manager_owner,
    )


def practice_plan(s, route="automatic", engine_selected=True, selected_index=None):
    """Derive the intended identities from the immutable migration and E01 evidence."""
    context = deepcopy(s.seed.plan["context"])
    binding = s.binding()
    hosts = context["host_ids"]
    selected = (
        hosts[selected_index]
        if selected_index is not None
        else (
            next(h for h in hosts if h != binding["host_id"])
            if route == "already-clear"
            else binding["host_id"]
        )
    )
    peer = next(h for h in hosts if h != selected)
    engine = None
    if context["she_engine_vm_id"]:
        engine = dict(
            vm_id=context["she_engine_vm_id"],
            boot_id="synthetic-engine-boot",
            host_id=selected if engine_selected else peer,
            domain_id=context["she_domain_id"],
        )
    portal = next(
        row["values"]["portal"]
        for key, row in s.upstream.base.observations.items()
        if key.startswith("E01|")
    )
    manager_id = context["engine_id"]
    protocol = deepcopy(s.seed.plan["observation_protocol"])
    manager_protocol = deepcopy(protocol)
    manager_protocol.update(
        endpoint_id=manager_id,
        interface="independent-observer",
        method="qualified-service",
        qualification=cmp(),
    )
    return dict(
        context=context,
        seed_certificate=deepcopy(s.certificate),
        selected_host_id=selected,
        peer_host_id=peer,
        route=route,
        test_binding=binding,
        engine=engine,
        host_boots=[
            dict(host_id=host, boot_id="synthetic-host-boot-" + str(index + 1))
            for index, host in enumerate(hosts)
        ],
        manager_target=dict(
            id=manager_id, url=portal, method="qualified-service", qualification=cmp()
        ),
        protocols=[
            dict(target="test", protocol=protocol, status_horizon_ms=60000),
            dict(target="manager", protocol=manager_protocol, status_horizon_ms=60000),
        ],
        qualification_refs=["S55", "S56", "S57", "S58", "S59"],
        reviewer="Synthetic reviewer",
        rationale="Practice only; 60-second collector status horizon qualified separately from 1-second sampling.",
    )


def host_refs(s):
    """Reference actual current upstream observations, never older seed summaries."""
    result = {}
    owner = s.upstream._data["record_id"]
    for index, label in enumerate(("host01", "host02")):
        groups = dict(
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
        result[s.plan["context"]["host_ids"][index]] = {
            group: [
                dict(owner=owner, id=s.upstream.observations[key]["id"]) for key in keys
            ]
            for group, keys in groups.items()
        }
    return result


def inventory(s):
    workloads = [
        dict(
            role="test",
            vm_id=s.binding()["vm_id"],
            boot_id=s.plan["test_binding"]["boot_id"],
            host_id=s.binding()["host_id"],
            state="Up",
        )
    ]
    if s.plan["engine"]:
        engine = s.plan["engine"]
        workloads.append(
            dict(
                role="engine",
                vm_id=engine["vm_id"],
                boot_id=engine["boot_id"],
                host_id=s.positions[engine["vm_id"]],
                state="Up",
            )
        )
    return dict(
        hosts=[
            dict(
                host_id=row["host_id"],
                state=s.host_states[row["host_id"]],
                boot_id=row["boot_id"],
                workloads=[
                    deepcopy(vm) for vm in workloads if vm["host_id"] == row["host_id"]
                ],
            )
            for row in s.plan["host_boots"]
        ],
        complete=cmp(),
        spm_host_id=s.plan["peer_host_id"],
    )


def action(s, name, target=None):
    return next(
        row
        for row in reversed(list(s.actions.values()))
        if row["action"] == name
        and (target is None or row["scope"]["target"] == target)
    )


def values(s, check, at, endpoint=None):
    if check == "HM01":
        return dict(
            seed_certificate=deepcopy(s.certificate),
            context=cmp(),
            historical_qualification=cmp(),
            upstream_ref=s.upstream_ref,
        )
    if check == "HM02":
        return inventory(s)
    if check == "HM03":
        return dict(
            host_checks=[
                dict(host_id=host, **refs, management=cmp())
                for host, refs in host_refs(s).items()
            ],
            capacity=cmp(),
            eligibility=cmp(),
            path=cmp(),
            source_qualification=cmp(),
        )
    if check == "HM04":
        engine = s.plan["engine"]
        maintenance = s.host_states[s.plan["selected_host_id"]] == "Maintenance"
        clients = {}
        if s.she_guide and s.strict_clear:
            for role in ("host01", "host02"):
                local = maintenance and role == "host02"
                clients[role] = dict(
                    s.seed.current("LM01")["values"][role],
                    collected_at=at.isoformat(),
                    portal_state="Maintenance" if local else "Up",
                    local_maintenance=local,
                )
        return dict(
            **clients,
            manager=cmp(),
            engine=(
                dict(
                    vm_id=engine["vm_id"],
                    boot_id=engine["boot_id"],
                    host_id=s.positions[engine["vm_id"]],
                    health=cmp(),
                )
                if engine
                else None
            ),
            ha=(
                [
                    dict(
                        host_id=host,
                        local_mode=maintenance and host == s.plan["selected_host_id"],
                        health=cmp(),
                    )
                    for host in s.plan["context"]["host_ids"]
                ]
                if engine
                else None
            ),
            global_mode=False if engine else None,
            spm=cmp(),
        )
    if check == "HM05":
        identity = s.current("HM09")
        if identity:
            rows = [s.current(c) for c in ("HM10", "HM11", "HM12")] + [
                s.current("HM13", ep["id"])
                for ep in s.template.plan["guest"]["endpoints"]
                if ep["required"]
            ]
            return dict(
                identity_ref=s.ref(identity["id"]),
                guest_refs=[s.ref(row["id"]) for row in rows],
            )
        rows = [s.seed.current(c) for c in ("LM07", "LM08", "LM09")] + [
            s.seed.current("LM10", ep["id"])
            for ep in s.template.plan["guest"]["endpoints"]
            if ep["required"]
        ]
        return dict(
            identity_ref=s.seed.ref(s.seed.current("LM06")["id"]),
            guest_refs=[s.seed.ref(row["id"]) for row in rows],
        )
    if check == "HM06":
        return dict(
            monitors=[
                dict(
                    target=target,
                    action_ref=s.ref(action(s, "monitor", target)["id"]),
                    first_sample=sample(
                        stamp(action(s, "monitor", target)["started_at"]), 1
                    ),
                )
                for target in ("test", "manager")
            ]
        )
    if check == "HM07":
        entry = action(s, "enter")
        return dict(
            entry_ref=s.ref(entry["id"]),
            state="Maintenance",
            inventory_ref=s.ref(s.current("HM02")["id"]),
            child_refs=[s.ref(row["id"]) for row in s.children.get(entry["id"], [])],
            she_ref=s.ref(s.current("HM04")["id"]),
            spm=cmp(),
        )
    if check == "HM08":
        return dict(
            activation_ref=s.ref(action(s, "activate")["id"]),
            state="Up",
            inventory_ref=s.ref(s.current("HM02")["id"]),
            host_checks=[
                dict(
                    owner=s.upstream.base._data["record_id"],
                    id=s.upstream.base.observations["E03|" + label]["id"],
                )
                for label in ("host01", "host02")
            ],
            she_ref=s.ref(s.current("HM04")["id"]),
        )
    if check == "HM09":
        return dict(binding=s.binding(), identity=cmp(), state="Up")
    if check == "HM10":
        return dict(storage_values=guest_check_values(s.template, "TV06"))
    if check == "HM12":
        return dict(
            network_values=deepcopy(s.template.current("TV08")["values"]),
            dns_values=[
                deepcopy(s.template.current("TV09", q["id"])["values"])
                for q in s.template.plan["guest"]["dns_questions"]
            ],
        )
    probe = action(s, "file-probe" if check == "HM11" else "endpoint-probe")
    report = s.action_state(s.ref(probe["id"]))["latest"]
    if check == "HM11":
        value = deepcopy(s.template.current("TV07")["values"])
        directory = (
            s.template.plan["guest"]["test_directory"]
            + "/maintenance-"
            + probe["scope"]["artifact_id"]
        )
        value.update(
            directory=directory,
            file_path=directory + "/" + probe["scope"]["artifact_id"],
            started_at=probe["started_at"],
            ended_at=report["ended_at"],
        )
        return dict(probe_ref=s.ref(probe["id"]), storage_probe_values=value)
    value = guest_check_values(s.template, "TV10", endpoint)
    value.update(started_at=probe["started_at"], ended_at=report["ended_at"])
    return dict(
        endpoint_id=endpoint, probe_ref=s.ref(probe["id"]), endpoint_values=value
    )


def observe(s, check, at, supplied=None, endpoint=None, cycle_ref=None):
    value = values(s, check, at, endpoint) if supplied is None else supplied
    refs = [
        s.ref(row["id"])
        for row in s.observations.values()
        if row["cycle_ref"] == s.cycle_ref and row["check"] != check
    ]
    embedded = []
    if check == "HM05":
        embedded = [value["identity_ref"], *value["guest_refs"]]
    elif check == "HM06":
        embedded = [row["action_ref"] for row in value["monitors"]]
    elif check == "HM07":
        embedded = value["child_refs"]
    elif check == "HM14":
        embedded = [s.ref(s.current("HM06")["id"])]
        for row in value["coverage"]:
            embedded.extend(
                [
                    row["action_ref"],
                    s.ref(s.action_state(row["action_ref"])["latest"]["id"]),
                ]
            )
    for ref in embedded:
        if ref not in refs:
            refs.append(ref)
    for key in ("probe_ref", "entry_ref", "activation_ref"):
        if key in value:
            ref = value[key]
            if ref not in refs:
                refs.append(ref)
            latest = s.ref(s.action_state(ref)["latest"]["id"])
            if latest not in refs:
                refs.append(latest)
    return s.append(
        "observe",
        dict(
            check=check,
            subject_ref=s.ref(s.owner),
            plan_ref=s.plan_ref,
            cycle_ref=cycle_ref or s.cycle_ref,
            observed_at=at.isoformat(),
            method=(
                "guest-cli" if check in ("HM10", "HM11", "HM12", "HM13") else "portal"
            ),
            reviewer="Synthetic reviewer",
            rationale="Practice only",
            outcome="observed",
            values=value,
            dependency_refs=refs,
            evidence_refs=["Synthetic observation"],
        ),
        "synthetic",
        at,
    )


def effect(kind, resource, value, at):
    return dict(
        kind=kind,
        resource_id=resource,
        effective_at=at.isoformat(),
        observed_at=at.isoformat(),
        value=value,
        evidence_refs=["Synthetic observed effect"],
    )


def perform(
    s,
    name,
    at,
    target=None,
    endpoint=None,
    artifact=None,
    outcome="succeeded",
    duration=0,
):
    scope = s.scope_for(name, target=target, endpoint=endpoint, artifact=artifact)
    receipt = s.review(name, scope, at, "synthetic")
    end = (
        None if outcome in ("partial", "unknown") else at + timedelta(seconds=duration)
    )
    effects = []
    if end and outcome == "succeeded":
        if name == "migrate-test":
            effects.append(
                effect("placement", scope["vm_id"], scope["destination_host_id"], end)
            )
        if name in ("enter", "activate"):
            effects.append(
                effect(
                    "host-mode",
                    scope["selected_host_id"],
                    "Maintenance" if name == "enter" else "Up",
                    end,
                )
            )
            if s.plan["engine"]:
                effects.append(
                    effect(
                        "local-ha",
                        scope["selected_host_id"],
                        "true" if name == "enter" else "false",
                        end,
                    )
                )
    host = (
        scope["selected_host_id"]
        if name in ("enter", "activate")
        else (
            (scope["destination_host_id"] if end else None)
            if name == "migrate-test"
            else scope["source_host_id"]
        )
    )
    terminal = (
        None
        if end is None
        else (
            "Maintenance"
            if name == "enter"
            else (
                "Up"
                if name in ("activate", "migrate-test")
                else "completed" if outcome == "succeeded" else "failed"
            )
        )
    )
    return s.append(
        "action",
        dict(
            action=name,
            receipt_ref=receipt,
            scope=scope,
            request_id="synthetic-maintenance-request-" + str(len(s.actions)),
            started_at=at.isoformat(),
            ended_at=end.isoformat() if end else None,
            outcome=outcome,
            returned=dict(
                native_operation_id="synthetic-maintenance-operation-"
                + str(len(s.actions)),
                host_id=host,
                vm_id=scope["vm_id"],
                boot_id=scope["boot_id"],
                terminal_state=terminal,
            ),
            effects=effects,
            details="Practice only; no native action executed",
            evidence_refs=["Synthetic action"],
        ),
        "synthetic",
        end or at,
    )


def sample(start, index, result="success"):
    at = start + timedelta(seconds=index - 1)
    return dict(
        index=index,
        scheduled_at=at.isoformat(),
        observed_at=None if result == "missing" else at.isoformat(),
        result=result,
        latency_ms=1 if result == "success" else None,
    )


def status(s, target, at, state="active"):
    monitor = action(s, "monitor", target)
    start = stamp(monitor["started_at"])
    return s.append(
        "monitor-status",
        dict(
            monitor_ref=s.ref(monitor["id"]),
            observed_at=at.isoformat(),
            collector_state=state,
            latest_sample=(
                sample(start, int((at - start).total_seconds()) + 1)
                if state == "active"
                else None
            ),
            evidence_refs=["Synthetic collector status"],
        ),
        "synthetic",
        at,
    )


def stop_monitor(s, target, at, outcome="failed"):
    """Record a known collection stop without changing the actual Manager health."""
    monitor = action(s, "monitor", target)
    ref = s.ref(monitor["id"])
    latest = s.action_state(ref)["latest"]
    returned = deepcopy(latest["returned"])
    returned["terminal_state"] = "completed" if outcome == "succeeded" else "failed"
    report = s.append(
        "action-progress",
        dict(
            action_ref=ref,
            previous_report_ref=s.ref(latest["id"]),
            reported_at=at.isoformat(),
            ended_at=at.isoformat(),
            outcome=outcome,
            returned=returned,
            effects=deepcopy(latest["effects"]),
            operation_match=cmp(),
            details="Synthetic known collection stop; Manager availability is separately observed.",
            evidence_refs=["Synthetic final collection report"],
        ),
        "synthetic",
        at,
    )
    status(s, target, at, "stopped")
    return report


def refresh_phase(s, phase, at, guest=False):
    s.begin_cycle(phase, at, at + timedelta(minutes=4), "synthetic")
    for check in ("HM01", "HM02", "HM03", "HM04"):
        observe(s, check, at)
    if phase == "maintenance":
        observe(s, "HM07", at)
    if phase == "returned":
        observe(s, "HM08", at)
    if guest:
        for check in ("HM09", "HM10", "HM12"):
            observe(s, check, at)
        at += timedelta(seconds=1)
        perform(s, "file-probe", at, artifact="maintenance-" + phase + "-probe.txt")
        at += timedelta(seconds=1)
        observe(s, "HM11", at)
        for endpoint in s.template.plan["guest"]["endpoints"]:
            at += timedelta(seconds=1)
            perform(s, "endpoint-probe", at, endpoint=endpoint["id"])
            at += timedelta(seconds=1)
            observe(s, "HM13", at, endpoint=endpoint["id"])
        if phase != "returned":
            observe(s, "HM05", at)
    return at


def start_practice(
    topology="standalone",
    now=None,
    route="automatic",
    engine_selected=True,
    source_index=0,
    lineage_id=None,
):
    from host_maintenance_model import HostMaintenanceSession

    # Keep the simulated prior HA observations consistent with the requested
    # placement, including the separate Engine-evacuation practice case.
    selected = source_index if route == "already-clear" else 1 - source_index
    owner = ("host01", "host02")[selected if engine_selected else 1 - selected]
    seed, at = deepcopy(
        seed_practice(
            topology, now or utcnow(), source_index, lineage_id, manager_owner=owner
        )
    )
    s = HostMaintenanceSession.from_migration(seed, at)
    s.append("plan", practice_plan(s, route, engine_selected), "synthetic", at)
    at = refresh_phase(s, "baseline", at, guest=s.strict_clear)
    if not s.strict_clear:
        observe(s, "HM05", at)
    return s, at


def complete_practice(
    topology="standalone",
    now=None,
    route="automatic",
    engine_selected=True,
    source_index=0,
    lineage_id=None,
    sample_results=None,
    monitor_loss=None,
):
    s, at = start_practice(
        topology, now, route, engine_selected, source_index, lineage_id
    )
    for target in ("test", "manager"):
        perform(s, "monitor", at, target=target, outcome="partial")
    if s.strict_clear:
        at += timedelta(milliseconds=100)
    observe(s, "HM06", at)
    at += timedelta(seconds=1)
    for target in ("test", "manager"):
        status(s, target, at)
    if route == "manual":
        at += timedelta(seconds=1)
        perform(s, "migrate-test", at, duration=1)
        at = refresh_phase(s, "evacuated", at + timedelta(seconds=2), guest=True)
        for target in ("test", "manager"):
            status(s, target, at)
    at += timedelta(seconds=1)
    movers = [
        deepcopy(vm)
        for host in inventory(s)["hosts"]
        if host["host_id"] == s.plan["selected_host_id"]
        for vm in host["workloads"]
    ]
    entry = perform(s, "enter", at, duration=2)
    end = at + timedelta(seconds=2)
    for vm in movers:
        s.append(
            "evacuation-report",
            dict(
                entry_ref=entry,
                previous_report_ref=None,
                vm_id=vm["vm_id"],
                native_operation_id="synthetic-evacuation-" + vm["role"],
                started_at=at.isoformat(),
                ended_at=end.isoformat(),
                outcome="succeeded",
                terminal_host_id=s.plan["peer_host_id"],
                boot_id=vm["boot_id"],
                effects=[effect("placement", vm["vm_id"], s.plan["peer_host_id"], end)],
                operation_match=cmp(),
                evidence_refs=["Synthetic correlated child execution"],
            ),
            "synthetic",
            end,
        )
    if monitor_loss:
        stop_monitor(s, monitor_loss, end + timedelta(seconds=1))
    at = refresh_phase(s, "maintenance", end + timedelta(seconds=2))
    at += timedelta(seconds=1)
    perform(s, "activate", at, duration=1)
    at = refresh_phase(s, "returned", at + timedelta(seconds=2), guest=not monitor_loss)
    if monitor_loss:
        # The exception permits one normal Activate, never a later guest mutation.
        # Retain read-only outcomes and the failed collection without inventing
        # qualified probe evidence or a complete postreturn coverage set.
        for check in ("HM09", "HM10", "HM12"):
            observe(s, check, at)
        for target in ("test", "manager"):
            if target != monitor_loss:
                stop_monitor(s, target, at, "succeeded")
        return s, at
    cutoff = at
    if s.strict_clear:
        at += timedelta(milliseconds=100)
    coverage = []
    for target in ("test", "manager"):
        monitor = action(s, "monitor", target)
        ref = s.ref(monitor["id"])
        latest = s.action_state(ref)["latest"]
        if latest["ended_at"] is None:
            stop_monitor(s, target, at, "succeeded")
            latest = s.action_state(ref)["latest"]
        ended = stamp(latest["ended_at"])
        start = stamp(monitor["started_at"])
        samples = [
            sample(
                start,
                index + 1,
                (sample_results or {}).get((target, index + 1), "success"),
            )
            for index in range(int((ended - start).total_seconds()) + 1)
        ]
        coverage.append(
            dict(
                target=target,
                action_ref=ref,
                samples=samples,
                ended_at=ended.isoformat(),
                comparison=cmp(),
                limitations="Practice only. Sampling cannot exclude shorter interruptions.",
            )
        )
    post = [
        s.ref(s.current(check)["id"])
        for check in ("HM08", "HM09", "HM10", "HM11", "HM12")
    ] + [
        s.ref(s.current("HM13", ep["id"])["id"])
        for ep in s.template.plan["guest"]["endpoints"]
        if ep["required"]
    ]
    observe(
        s,
        "HM14",
        at,
        dict(coverage=coverage, postreturn_refs=post, cutoff_at=cutoff.isoformat()),
    )
    return s, at
