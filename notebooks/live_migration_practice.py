"""Deterministic synthetic examples. No native action or network access."""

from copy import deepcopy
from datetime import timedelta
from functools import lru_cache
from readiness_model import utcnow
from template_vm_practice import (
    guest_check_values,
    complete_practice as template_practice,
    comparison,
)
from live_migration_model import LiveMigrationSession


@lru_cache(maxsize=4)
def seed_practice(
    topology, now, source_index=0, lineage_id=None, *, manager_owner="host01"
):
    seed, at = template_practice(topology, now, manager_owner=manager_owner)
    if source_index:
        from template_vm_records import validate_payload

        data = seed.to_dict()
        host = seed.plan["context"]["host_ids"][source_index]
        for event in data["template_vm"]["events"]:
            p = event["payload"]
            if event["kind"] == "bind" and p["binding"]["host_id"] is not None:
                p["binding"]["host_id"] = host
            if event["kind"] == "observe" and p["check"] == "TV05":
                p["values"]["host_id"] = host
        seed = validate_payload(data, at)
    if lineage_id is not None:
        from template_vm_records import validate_payload

        old_vm = seed.binding["vm_id"]
        new_vm = "synthetic-vm-" + lineage_id

        def rename(value):
            if isinstance(value, dict):
                return {k: rename(v) for k, v in value.items()}
            if isinstance(value, list):
                return [rename(v) for v in value]
            return new_vm if value == old_vm else value

        seed = validate_payload(rename(seed.to_dict()), at)
    return seed, at


def practice_plan(s):
    seed = s.seed
    host = seed.binding["host_id"]
    hosts = seed.plan["context"]["host_ids"]
    ep = seed.plan["guest"]["endpoints"][0]
    maximum = 600
    if s.she_walkthrough:
        used, cap, needed = s.monitor_budget()
        maximum = max(2, min(600, cap - used - needed - 2))
    return dict(
        context=deepcopy(seed.plan["context"]),
        seed_binding_ref=seed.binding_ref,
        creation_ref=next(
            seed.ref(a["id"])
            for a in seed.actions.values()
            if a["action"] == "create-test-vm"
        ),
        start_ref=next(
            seed.ref(a["id"])
            for a in seed.actions.values()
            if a["action"] == "start-test-vm"
        ),
        source_host_id=host,
        destination_host_id=next(h for h in hosts if h != host),
        vm_id=seed.binding["vm_id"],
        observation_protocol=dict(
            endpoint_id=ep["id"],
            interface=seed.current("TV08")["values"]["interface"],
            method=ep["method"],
            tool_version="Synthetic qualified tool",
            qualification=comparison("Synthetic qualified protocol"),
            interval_ms=1000,
            max_samples=maximum,
            max_duration_ms=600000,
            clock="Synthetic UTC clock",
            uncertainty_ms=0,
        ),
        qualification_refs=["S49", "S50", "S52"],
        reviewer="Synthetic reviewer",
        rationale="Practice only; externally performed actions are simulated.",
    )


def start_practice(
    topology="standalone",
    now=None,
    source_index=0,
    lineage_id=None,
    *,
    manager_owner="host01",
):
    seed, at = deepcopy(
        seed_practice(
            topology,
            now or utcnow(),
            source_index,
            lineage_id,
            manager_owner=manager_owner,
        )
    )
    s = LiveMigrationSession.from_template(seed, at)
    s.append("plan", practice_plan(s), "synthetic", at)
    s.begin_cycle("baseline", at, at + timedelta(minutes=5), "synthetic")
    for check in ("LM01", "LM02", "LM03", "LM04"):
        observe(s, check, at)
    return s, at


def observer_facts(s, at, ending=False):
    from ipaddress import ip_interface

    if ending:
        initial = s.current("LM05")["values"]["observer"]
        return dict(
            {
                k: initial[k]
                for k in ("client_fqdn", "source_address", "guest_address", "run_id")
            },
            last_reply_at=at.isoformat(),
            ended_at=at.isoformat(),
            sent=4,
            received=3,
            complete_log=True,
        )
    guest = ip_interface(s.seed.current("TV08")["values"]["addresses"][0]).ip
    return dict(
        client_fqdn="observer.example.test",
        source_address="192.0.2.230" if guest.version == 4 else "2001:db8::230",
        guest_address=str(guest),
        run_id="synthetic-observer-log",
        started_at=at.isoformat(),
        first_reply_at=at.isoformat(),
    )


def values(s, check, at, endpoint=None):
    cmp = lambda: comparison("Synthetic qualified evidence")
    if check == "LM01":
        reports = {}
        if s.she_walkthrough:
            endpoint = s.seed.plan["guest"]["endpoints"][0]["id"]
            original = s.seed.current("TV10", endpoint)["values"]
            reports = {
                role: dict(original[role], collected_at=at.isoformat())
                for role in ("host01", "host02")
            }
        return dict(
            **reports,
            upstream_ref=s.upstream_ref,
            seed_certificate=deepcopy(s.certificate),
            identity=cmp(),
            engine_health=cmp(),
            she_duties=cmp() if s.plan["context"]["she_engine_vm_id"] else None,
        )
    if check == "LM02":
        v = dict(
            source_state="Up",
            destination_state="Up",
            cluster_cpu=cmp(),
            capacity=cmp(),
            policies_devices=cmp(),
        )
        if s.current_rules(len(s.events) + 1):
            v["host_facts"] = [
                dict(
                    host_id=h, state="Up", observed_at=at.isoformat(), eligibility=cmp()
                )
                for h in s.plan["context"]["host_ids"]
            ]
        if s.she_walkthrough:
            sizing = s.seed.current("TV02")["values"]
            guest = s.seed.plan["sizing"]["memory_bytes"]
            manager = sizing["manager_memory_bytes"]
            v.update(guest_memory_bytes=guest, manager_memory_bytes=manager)
            for role, fact in zip(("host01", "host02"), v["host_facts"], strict=True):
                host = fact["host_id"]
                budgets = sizing["capacity"]
                reserve = (
                    budgets["host_required_memory_bytes"][host]
                    - guest
                    - (manager if role != sizing["manager_owner"] else 0)
                )
                fact.update(
                    available_memory_bytes=budgets["host_available_memory_bytes"][host],
                    reserve_bytes=reserve,
                )
        return v
    if check == "LM03":
        v = dict(
            host_checks=[dict(host_id=h, **refs) for h, refs in s.host_refs().items()],
            migration_path=cmp(),
        )
        if s.current_rules(len(s.events) + 1):
            hosts = s.plan["context"]["host_ids"]
            v["direction_checks"] = [
                dict(
                    from_host=h,
                    to_host=hosts[1 - i],
                    local_ip="192.0.2." + str(10 + i),
                    peer_ip="192.0.2." + str(11 - i),
                    interface="synthetic0",
                    observed_at=at.isoformat(),
                    path=cmp(),
                )
                for i, h in enumerate(hosts)
            ]
        return v
    if check == "LM04":
        return dict(
            guest_refs=[
                s.seed.ref(r["id"])
                for r in s.seed.observations.values()
                if r["check"] in ("TV05", "TV06", "TV07", "TV08", "TV09", "TV10")
            ],
            identity=cmp(),
            boot_id=s.seed.binding["boot_id"],
        )
    if check == "LM05":
        action = next(a for a in s.actions.values() if a["action"] == "monitor")
        return dict(
            monitor_ref=s.ref(action["id"]),
            **(dict(observer=observer_facts(s, at)) if s.she_walkthrough else {}),
            first_sample=dict(
                index=1,
                scheduled_at=action["started_at"],
                observed_at=action["started_at"],
                result="success",
                latency_ms=1,
            ),
        )
    if check == "LM06":
        return dict(
            migration_ref=s.ref(s.migration()["id"]),
            state="Up",
            actual_host_id=s.plan["destination_host_id"],
            boot_id=s.seed.binding["boot_id"],
            identity=cmp(),
            mappings=cmp(),
        )
    phase = s.cycle["phase"]
    if check == "LM07":
        return dict(
            phase=phase,
            storage_values=(
                deepcopy(s.seed.current("TV06")["values"])
                if s.she_walkthrough
                else guest_check_values(s.seed, "TV06")
            ),
        )
    if check == "LM09":
        return dict(
            phase=phase,
            network_values=deepcopy(s.seed.current("TV08")["values"]),
            dns_values=[
                deepcopy(s.seed.current("TV09", q["id"])["values"])
                for q in s.seed.plan["guest"]["dns_questions"]
            ],
        )
    action = next(
        a
        for a in reversed(list(s.actions.values()))
        if a["action"] == ("file-probe" if check == "LM08" else "endpoint-probe")
        and (endpoint is None or a["scope"]["endpoint_id"] == endpoint)
    )
    report = s.operation_state(s.ref(action["id"]))["report"]
    if check == "LM08":
        value = deepcopy(s.seed.current("TV07")["values"])
        directory = (
            s.seed.plan["guest"]["test_directory"]
            + "/migration-"
            + action["scope"]["artifact_id"]
        )
        value.update(
            directory=directory,
            file_path=directory + "/" + action["scope"]["artifact_id"],
            started_at=action["started_at"],
            ended_at=report["ended_at"],
        )
        return dict(
            phase=phase, probe_ref=s.ref(action["id"]), storage_probe_values=value
        )
    value = guest_check_values(s.seed, "TV10", endpoint)
    value.update(started_at=action["started_at"], ended_at=report["ended_at"])
    return dict(
        phase=phase,
        endpoint_id=endpoint,
        probe_ref=s.ref(action["id"]),
        endpoint_values=value,
    )


def observe(s, check, at, supplied=None, endpoint=None, cycle_ref=None, binding=None):
    v = values(s, check, at, endpoint) if supplied is None else supplied
    refs = []
    for row in s.observations.values():
        if row["cycle_ref"] == s.cycle_ref and row["check"] != check:
            refs.append(s.ref(row["id"]))
    for key in ("monitor_ref", "migration_ref", "probe_ref"):
        if key in v:
            ref = v[key]
            refs.append(ref)
            latest = s.ref(s.operation_state(ref)["latest"]["id"])
            if latest not in refs:
                refs.append(latest)
    if check == "LM11":
        first = s.current("LM05")
        refs.append(s.ref(first["id"]))
        cycle_ref = first["cycle_ref"]
        binding = deepcopy(first["binding"])
    b = deepcopy(binding or s.seed.binding)
    if binding is None:
        b["host_id"] = (
            s.plan["destination_host_id"]
            if s.cycle["phase"] == "destination"
            else s.plan["source_host_id"]
        )
    return s.append(
        "observe",
        dict(
            check=check,
            subject=s.ref(s.owner),
            plan_ref=s.plan_ref,
            cycle_ref=cycle_ref or s.cycle_ref,
            binding=b,
            dependency_refs=refs,
            observed_at=at.isoformat(),
            method=(
                "guest-cli" if check in ("LM07", "LM08", "LM09", "LM10") else "portal"
            ),
            reviewer="Synthetic reviewer",
            rationale="Practice only",
            outcome="observed",
            values=v,
            evidence_refs=["Synthetic observation"],
        ),
        "synthetic",
        at,
    )


def perform(
    s, action, at, endpoint=None, artifact=None, outcome="succeeded", duration=0
):
    scope = s.scope_for(action, endpoint, artifact)
    receipt = s.review(action, scope, at, "synthetic")
    end = (
        None if outcome in ("partial", "unknown") else at + timedelta(seconds=duration)
    )
    effects = []
    if action == "migrate" and end:
        effects = [
            dict(
                kind="placement",
                effective_at=end.isoformat(),
                observed_at=end.isoformat(),
                resource_id=scope["vm_id"],
                value=scope["destination_host_id"],
                evidence_refs=["Synthetic destination effect"],
            )
        ]
    return s.append(
        "action",
        dict(
            action=action,
            receipt_ref=receipt,
            scope=scope,
            request_id="synthetic-request-" + str(len(s.actions)),
            started_at=at.isoformat(),
            ended_at=end.isoformat() if end else None,
            outcome=outcome,
            effects=effects,
            returned=dict(
                native_operation_id="synthetic-operation-" + str(len(s.actions)),
                vm_id=scope["vm_id"],
                host_id=(
                    (scope["destination_host_id"] if end else None)
                    if action == "migrate"
                    else scope["host_id"]
                ),
                boot_id=scope["boot_id"],
            ),
            details="Practice only; no action executed",
            evidence_refs=["Synthetic action"],
        ),
        "synthetic",
        end or at,
    )


def complete_practice(
    topology="standalone",
    now=None,
    source_index=0,
    sample_results=None,
    lineage_id=None,
    *,
    manager_owner="host01",
):
    s, at = start_practice(
        topology, now, source_index, lineage_id, manager_owner=manager_owner
    )
    monitor = perform(s, "monitor", at, outcome="partial")
    observe(s, "LM05", at + timedelta(milliseconds=2) if s.she_walkthrough else at)
    move_start = at + timedelta(seconds=2)
    perform(s, "migrate", move_start, duration=2)
    dest = at + timedelta(seconds=5)
    s.begin_cycle("destination", dest, dest + timedelta(minutes=4), "synthetic")
    for c in ("LM01", "LM02", "LM03", "LM06", "LM07", "LM09"):
        observe(s, c, dest)
    probe_at = dest + timedelta(seconds=1)
    perform(s, "file-probe", probe_at, artifact="migration-probe.txt")
    observe(s, "LM08", probe_at + timedelta(seconds=1))
    current = probe_at + timedelta(seconds=2)
    for ep in s.seed.plan["guest"]["endpoints"]:
        perform(s, "endpoint-probe", current, endpoint=ep["id"])
        current += timedelta(seconds=1)
        observe(s, "LM10", current, endpoint=ep["id"])
        current += timedelta(seconds=1)
    if s.she_walkthrough:
        current += timedelta(milliseconds=2)
    action = s.resolve_ref(monitor)
    report = {
        k: deepcopy(action[k])
        for k in ("effects", "returned", "details", "evidence_refs")
    }
    s.append(
        "action-progress",
        dict(
            action_ref=monitor,
            previous_report_ref=monitor,
            reported_at=current.isoformat(),
            ended_at=current.isoformat(),
            outcome="succeeded",
            operation_match=comparison("Same synthetic monitor"),
            **report,
        ),
        "synthetic",
        current,
    )
    samples = [
        dict(
            index=i + 1,
            scheduled_at=(at + timedelta(seconds=i)).isoformat(),
            observed_at=(at + timedelta(seconds=i)).isoformat(),
            result="success",
            latency_ms=1,
        )
        for i in range(int((current - at).total_seconds()) + 1)
    ]
    for index, result in (sample_results or {}).items():
        samples[index - 1]["result"] = result
        samples[index - 1]["latency_ms"] = 1 if result == "success" else None
        if result == "missing":
            samples[index - 1]["observed_at"] = None
    observe(
        s,
        "LM11",
        current,
        dict(
            monitor_ref=monitor,
            **(
                dict(observer=observer_facts(s, current, True))
                if s.she_walkthrough
                else {}
            ),
            samples=samples,
            ended_at=current.isoformat(),
            coverage=comparison("Synthetic aligned clock and complete slots"),
            limitations="Practice only; sampling cannot exclude shorter interruptions.",
        ),
    )
    return s, current
