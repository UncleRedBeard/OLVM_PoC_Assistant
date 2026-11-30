"""Closed schema7 shapes and bounded observation protocol; no target execution."""

from datetime import timedelta
import math
from preparation_model import require
from readiness_model import stamp
from template_vm_catalog import (
    observation_schema as template_schema,
    POS,
    hostname,
    ID,
    REF,
    REFS,
    digest,
    EVIDENCE,
    COMPARISON,
    CONTEXT,
    BINDING,
    VALUES as TV_VALUES,
    BOOL,
    QUALREF,
    text,
    integer,
    ip,
    time,
    array,
    nullable,
    enum,
    validate,
)

RULESET = "live-migration-1"
STANDALONE_RULESET = "live-migration-standalone-2"
SHE_RULESET = "live-migration-she-2"
SOURCES = [
    "S19",
    "S27",
    "S28",
    "S40",
    "S42",
    "S43",
    "S44",
    "S45",
    "S46",
    "S47",
    "S49",
    "S50",
    "S51",
    "S52",
    "S53",
    "S54",
]
ORIGINS = ("administrator", "synthetic")
CHECKS = tuple(f"LM{i:02}" for i in range(1, 12))
ACTIONS = ("monitor", "migrate", "file-probe", "endpoint-probe")
PHASE = enum("baseline", "destination")
PENDING = (
    "Planned host maintenance",
    "Customer scripts and troubleshooting handoff",
    "Separately authorized live acceptance",
)
LABELS = dict(
    zip(
        CHECKS,
        (
            "Qualified ancestry and infrastructure",
            "Both hosts and eligibility",
            "Both storage/network paths",
            "Source guest baseline",
            "Active observation",
            "Actual destination and boot",
            "Guest storage mapping",
            "Fresh bounded file probe",
            "Guest network and DNS",
            "Required endpoint",
            "Historical observation coverage",
        ),
    )
)
PROTOCOL = dict(
    endpoint_id=ID,
    interface=text,
    method=enum("icmp", "qualified-service"),
    tool_version=text,
    qualification=COMPARISON,
    interval_ms=lambda v: integer(v, 1000, 60000),
    max_samples=lambda v: integer(v, 2, 600),
    max_duration_ms=lambda v: integer(v, 2000, 600000),
    clock=text,
    uncertainty_ms=lambda v: integer(v, 0, 600000),
)


def nonnegative(v):
    require(
        type(v) in (int, float) and math.isfinite(v) and v >= 0,
        "Expected finite nonnegative number.",
    )


SAMPLE = dict(
    index=lambda v: integer(v, 1, 600),
    scheduled_at=time,
    observed_at=nullable(time),
    result=enum("success", "failure", "missing"),
    latency_ms=nullable(nonnegative),
)
CERTIFICATE = dict(
    owner=ID,
    cutoff_seq=integer,
    evaluated_at=time,
    # This certificate spans the retained journals. Ordinary observations
    # still use the 100-reference cap; the record keeps its 4 MiB budget.
    dependency_refs=array(REF, 1, 2500, True),
)
PLAN = dict(
    context=CONTEXT,
    seed_binding_ref=REF,
    creation_ref=REF,
    start_ref=REF,
    source_host_id=ID,
    destination_host_id=ID,
    vm_id=ID,
    observation_protocol=PROTOCOL,
    qualification_refs=array(QUALREF, 1, 100, True),
    reviewer=text,
    rationale=text,
)
SCOPE = dict(
    vm_id=ID,
    boot_id=ID,
    host_id=ID,
    destination_host_id=nullable(ID),
    disk_id=nullable(ID),
    filesystem_id=nullable(ID),
    endpoint_id=nullable(ID),
    protocol_ref=nullable(REF),
    artifact_id=nullable(ID),
)
EFFECT = dict(
    kind=enum("placement", "boot", "disk", "network", "guest", "unknown"),
    effective_at=nullable(time),
    observed_at=time,
    resource_id=ID,
    value=text,
    evidence_refs=EVIDENCE,
)
RETURNED = {
    k: nullable(ID) for k in ("native_operation_id", "vm_id", "host_id", "boot_id")
}
REPORT = dict(
    ended_at=nullable(time),
    outcome=enum("succeeded", "partial", "failed", "unknown", "cancelled"),
    effects=array(EFFECT, 0, 20),
    returned=RETURNED,
    details=text,
    evidence_refs=EVIDENCE,
)
RECOVERY = dict(action_ref=REF, issue_ref=REF, correction_ref=REF)
VALUES = {
    "LM01": dict(
        upstream_ref=REF,
        seed_certificate=CERTIFICATE,
        identity=COMPARISON,
        engine_health=COMPARISON,
        she_duties=nullable(COMPARISON),
    ),
    "LM02": dict(
        source_state=text,
        destination_state=text,
        cluster_cpu=COMPARISON,
        capacity=COMPARISON,
        policies_devices=COMPARISON,
    ),
    "LM03": dict(
        host_checks=array(
            dict(
                host_id=ID,
                storage_refs=array(REF, 1, 100, True),
                network_refs=array(REF, 1, 100, True),
            ),
            2,
            2,
        ),
        migration_path=COMPARISON,
    ),
    "LM04": dict(guest_refs=array(REF, 1, 100, True), identity=COMPARISON, boot_id=ID),
    "LM05": dict(monitor_ref=REF, first_sample=SAMPLE),
    "LM06": dict(
        migration_ref=REF,
        state=text,
        actual_host_id=ID,
        boot_id=ID,
        identity=COMPARISON,
        mappings=COMPARISON,
    ),
    "LM07": dict(phase=PHASE, storage_values=TV_VALUES["TV06"]),
    "LM08": dict(phase=PHASE, probe_ref=REF, storage_probe_values=TV_VALUES["TV07"]),
    "LM09": dict(
        phase=PHASE,
        network_values=TV_VALUES["TV08"],
        dns_values=array(TV_VALUES["TV09"], 1, 4),
    ),
    "LM10": dict(
        phase=PHASE, endpoint_id=ID, probe_ref=REF, endpoint_values=TV_VALUES["TV10"]
    ),
    "LM11": dict(
        monitor_ref=REF,
        samples=array(SAMPLE, 2, 600),
        ended_at=time,
        coverage=COMPARISON,
        limitations=text,
    ),
}
PAYLOADS = {
    "plan": PLAN,
    "cycle": dict(
        plan_ref=REF,
        started_at=time,
        expires_at=time,
        upstream_ref=REF,
        phase=PHASE,
        placement_generation=integer,
    ),
    "upstream-refresh": dict(record=lambda v: None),
    "observe": dict(
        check=enum(*CHECKS),
        subject=REF,
        plan_ref=REF,
        cycle_ref=REF,
        binding=BINDING,
        dependency_refs=REFS,
        observed_at=time,
        method=enum(
            "portal",
            "host-cli",
            "guest-cli",
            "console",
            "dns-query",
            "qualified-service",
        ),
        reviewer=text,
        rationale=text,
        outcome=enum("observed", "failed", "unavailable"),
        values=nullable(lambda v: None),
        evidence_refs=EVIDENCE,
    ),
    "review": dict(
        action=enum(*ACTIONS),
        plan_ref=REF,
        cycle_ref=REF,
        scope=SCOPE,
        prerequisite_refs=REFS,
        recovery_of=nullable(RECOVERY),
        reviewed_at=time,
        expires_at=time,
        reviewer=text,
        rationale=text,
    ),
    "action": dict(
        action=enum(*ACTIONS),
        receipt_ref=nullable(REF),
        scope=SCOPE,
        request_id=ID,
        started_at=time,
        **REPORT,
    ),
    "action-progress": dict(
        action_ref=REF,
        previous_report_ref=REF,
        reported_at=time,
        operation_match=COMPARISON,
        **REPORT,
    ),
    "change": dict(
        targets=array(REF, 1, 100, True),
        effective_at=nullable(time),
        reason=text,
        evidence_refs=EVIDENCE,
    ),
    "issue": dict(
        subject_refs=array(REF, 1, 100, True),
        blocking=BOOL,
        summary=text,
        evidence_refs=EVIDENCE,
    ),
    "correction": dict(
        issue_ref=REF, action_refs=REFS, description=text, evidence_refs=EVIDENCE
    ),
    "resolve": dict(
        issue_ref=REF,
        correction_ref=REF,
        recheck_refs=array(REF, 1, 100, True),
        rationale=text,
    ),
    "reopen": dict(reason=text),
}


def observation_schema(check, current, she=False):
    schema = VALUES[check]
    if she and check in ("LM05", "LM11"):
        observer = dict(
            client_fqdn=hostname, source_address=ip, guest_address=ip, run_id=ID
        )
        if check == "LM05":
            return dict(
                schema, observer=dict(observer, started_at=time, first_reply_at=time)
            )
        return dict(
            schema,
            observer=dict(
                observer,
                ended_at=time,
                last_reply_at=time,
                sent=POS,
                received=integer,
                complete_log=BOOL,
            ),
        )
    if she and check == "LM01":
        ha = template_schema("TV10", True)
        return dict(schema, host01=ha["host01"], host02=ha["host02"])
    if she and check == "LM07":
        return dict(schema, storage_values=template_schema("TV06", True))
    if current and check == "LM03":
        return dict(
            schema,
            direction_checks=array(
                dict(
                    from_host=ID,
                    to_host=ID,
                    local_ip=ip,
                    peer_ip=ip,
                    interface=text,
                    observed_at=time,
                    path=COMPARISON,
                ),
                0,
                2,
            ),
        )
    if current and check == "LM02":
        return dict(
            schema,
            **(dict(manager_memory_bytes=POS, guest_memory_bytes=POS) if she else {}),
            host_facts=array(
                dict(
                    host_id=ID,
                    state=text,
                    observed_at=time,
                    eligibility=COMPARISON,
                    **(
                        dict(available_memory_bytes=integer, reserve_bytes=integer)
                        if she
                        else {}
                    ),
                ),
                0,
                2,
            ),
        )
    return schema


def validate_event(event, current=False, she=False):
    validate(
        event,
        dict(
            id=ID,
            seq=lambda v: integer(v, 1),
            kind=enum(*PAYLOADS),
            at=time,
            origin=enum(*ORIGINS),
            payload=lambda v: None,
        ),
    )
    p = event["payload"]
    schema = PAYLOADS[event["kind"]]
    if event["kind"] == "upstream-refresh" and "events" in p:
        schema = dict(
            events=lambda v: require(
                isinstance(v, list), "Expected storage event suffix."
            ),
            previous_digest=digest,
            new_digest=digest,
        )
    if event["kind"] == "reopen" and "ruleset" in p:
        schema = dict(schema, ruleset=enum(STANDALONE_RULESET, SHE_RULESET))
    validate(p, schema)
    if event["kind"] == "observe":
        require(
            (p["values"] is None) == (p["outcome"] == "unavailable"),
            "Unavailable observations alone have null values.",
        )
        if p["values"] is not None:
            validate(p["values"], observation_schema(p["check"], current, she))
        require(
            all(
                p["binding"][k] is not None
                for k in (
                    "template_id",
                    "template_version",
                    "vm_id",
                    "boot_id",
                    "host_id",
                )
            )
            and len(p["binding"]["disks"]) == len(p["binding"]["nics"]) == 1,
            "Complete exact guest Binding required.",
        )
    if event["kind"] == "plan":
        protocol = p["observation_protocol"]
        require(
            (protocol["max_samples"] - 1) * protocol["interval_ms"]
            <= protocol["max_duration_ms"],
            "Protocol duration does not cover intended samples.",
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


def coverage_result(
    protocol,
    start,
    end,
    samples,
    migration_start,
    migration_end,
    *,
    check_responses=False,
):
    """Count every scheduled slot; failures and missing coverage are different."""
    validate(protocol, PROTOCOL)
    validate(samples, array(SAMPLE, 0, 600))
    duration = (end - start).total_seconds() * 1000
    expected = int(duration // protocol["interval_ms"]) + 1 if duration >= 0 else 0
    tol = timedelta(milliseconds=protocol["uncertainty_ms"])
    covered = (
        2 <= expected <= protocol["max_samples"]
        and duration <= protocol["max_duration_ms"]
        and len(samples) == expected
        and start + tol < migration_start
        and end - tol > migration_end
    )
    failures = missing = run = longest = 0
    previous = None
    positive_after = False
    for i, sample in enumerate(samples, 1):
        scheduled = start + timedelta(milliseconds=(i - 1) * protocol["interval_ms"])
        observed = stamp(sample["observed_at"]) if sample["observed_at"] else None
        shape = sample["index"] == i and stamp(sample["scheduled_at"]) == scheduled
        if sample["result"] == "missing":
            missing += 1
            shape &= observed is None and sample["latency_ms"] is None
            covered = False
            run = 0
        else:
            shape &= observed is not None and start <= observed <= end
            if observed is not None:
                shape &= abs(observed - scheduled) <= tol and (
                    previous is None or observed >= previous
                )
                previous = observed
            if sample["result"] == "failure":
                failures += 1
                run += 1
                longest = max(longest, run)
                shape &= sample["latency_ms"] is None
            else:
                run = 0
                shape &= sample["latency_ms"] is not None
                if check_responses:
                    shape &= sampled_response_received(
                        sample, protocol, end, different_clock=False
                    )
                positive_after |= (
                    observed is not None and observed - tol > migration_end
                )
        covered &= shape
    return dict(
        covered=bool(covered and positive_after),
        failures=failures,
        missing=missing,
        longest_failure_span_ms=longest * protocol["interval_ms"],
        limitation="Sampled failure span, not exact outage duration; successful samples cannot exclude shorter interruptions.",
    )
