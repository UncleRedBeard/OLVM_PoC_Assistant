"""Closed schema8 value contracts; these describe supplied evidence only."""

from preparation_model import require
from readiness_model import stamp
from template_vm_catalog import (
    ID,
    REF,
    REFS,
    EVIDENCE,
    COMPARISON,
    CONTEXT,
    BINDING,
    BOOL,
    VALUES as TV_VALUES,
    text,
    integer,
    time,
    https,
    array,
    nullable,
    enum,
    validate,
)
from live_migration_catalog import SAMPLE, PROTOCOL, SOURCES as LM_SOURCES
from template_vm_catalog import observation_schema as template_schema

# Maintenance certifies the direct LM12 inputs. Its embedded migration record
# retains the larger, transitive Task 20 certificate under its own contract.
CERTIFICATE = dict(
    owner=ID, cutoff_seq=integer, evaluated_at=time, dependency_refs=REFS
)

RULESET = "host-maintenance-1"
STANDALONE_RULESET = "host-maintenance-standalone-2"
SHE_RULESET = "host-maintenance-she-2"
SOURCES = [*LM_SOURCES, "S55", "S56", "S57", "S58", "S59"]
ORIGINS = ("administrator", "synthetic")
CHECKS = tuple(f"HM{i:02}" for i in range(1, 15))
ACTIONS = (
    "monitor",
    "migrate-test",
    "enter",
    "activate",
    "file-probe",
    "endpoint-probe",
)
PHASE = enum("baseline", "evacuated", "maintenance", "returned")
PENDING = (
    "Customer scripts and troubleshooting handoff",
    "Separately authorized live acceptance",
)
LABELS = dict(
    zip(
        CHECKS,
        (
            "Qualified ancestry and current identity",
            "Complete host and workload inventory",
            "Host paths, capacity and eligibility",
            "Manager, Engine, HA and SPM duties",
            "Fresh guest baseline",
            "Original monitor starts and first samples",
            "Qualified maintenance and evacuation",
            "Normal host return",
            "Actual test VM identity and boot",
            "Guest storage mapping",
            "Fresh bounded file probe",
            "Guest network and DNS",
            "Required endpoint",
            "Historical observation coverage",
        ),
    )
)
HOST_STATE = enum(
    "Up",
    "Preparing-for-Maintenance",
    "Maintenance",
    "Unassigned",
    "Unknown",
    "NonResponsive",
)
WORKLOAD_STATE = enum("Up", "Migrating", "Unknown", "Down")
WORKLOAD = dict(
    role=enum("test", "engine"),
    vm_id=ID,
    boot_id=nullable(ID),
    host_id=nullable(ID),
    state=WORKLOAD_STATE,
)
HOST = dict(
    host_id=ID, state=HOST_STATE, boot_id=nullable(ID), workloads=array(WORKLOAD, 0, 2)
)
INVENTORY_SHAPE = dict(hosts=array(HOST, 2, 2), complete=COMPARISON, spm_host_id=ID)


def inventory(value):
    validate(value, INVENTORY_SHAPE)
    hosts = value["hosts"]
    require(
        len({h["host_id"] for h in hosts}) == 2, "Inventory host IDs must be distinct."
    )
    workloads = [w for h in hosts for w in h["workloads"]]
    require(
        len({w["vm_id"] for w in workloads}) == len(workloads),
        "Duplicate inventory workload.",
    )
    require(
        all(
            w["host_id"] is None or w["host_id"] == h["host_id"]
            for h in hosts
            for w in h["workloads"]
        ),
        "Workload placement disagrees with containing host.",
    )


# Keep an inspectable closed shape for form generation, with validation at its edge.
INVENTORY = inventory
INVENTORY.form_schema = INVENTORY_SHAPE
MANAGER_TARGET = dict(
    id=ID, url=https, method=enum("qualified-service"), qualification=COMPARISON
)
ENGINE = dict(vm_id=ID, boot_id=ID, host_id=ID, domain_id=ID)
HOST_BOOT = dict(host_id=ID, boot_id=ID)
PROTOCOL_TARGET = dict(
    target=enum("test", "manager"),
    protocol=PROTOCOL,
    status_horizon_ms=lambda v: integer(v, 1000, 120000),
)


def qualification_ref(value):
    if isinstance(value, dict):
        validate(value, REF)
    else:
        require(
            isinstance(value, str) and value in SOURCES,
            "Unknown source qualification reference.",
        )


qualification_ref.qualification_ref = True


PLAN = dict(
    context=CONTEXT,
    seed_certificate=CERTIFICATE,
    selected_host_id=ID,
    peer_host_id=ID,
    route=enum("automatic", "manual", "already-clear"),
    test_binding=BINDING,
    engine=nullable(ENGINE),
    host_boots=array(HOST_BOOT, 2, 2),
    manager_target=MANAGER_TARGET,
    protocols=array(PROTOCOL_TARGET, 2, 2),
    qualification_refs=array(qualification_ref, 1, 100, True),
    reviewer=text,
    rationale=text,
)
SCOPE = dict(
    selected_host_id=ID,
    peer_host_id=ID,
    target=enum("host", "test", "manager"),
    vm_id=nullable(ID),
    boot_id=nullable(ID),
    source_host_id=nullable(ID),
    destination_host_id=nullable(ID),
    inventory_ref=REF,
    protocol_target=nullable(enum("test", "manager")),
    disk_id=nullable(ID),
    filesystem_id=nullable(ID),
    endpoint_id=nullable(ID),
    artifact_id=nullable(ID),
)
RETURNED = dict(
    native_operation_id=nullable(ID),
    host_id=nullable(ID),
    vm_id=nullable(ID),
    boot_id=nullable(ID),
    terminal_state=nullable(
        enum(
            "Up",
            "Preparing-for-Maintenance",
            "Maintenance",
            "Unassigned",
            "Unknown",
            "NonResponsive",
            "Migrating",
            "Down",
            "completed",
            "failed",
            "unknown",
        )
    ),
)
EFFECT = dict(
    kind=enum(
        "placement",
        "host-mode",
        "local-ha",
        "global-ha",
        "boot",
        "storage",
        "network",
        "unknown",
    ),
    resource_id=ID,
    effective_at=nullable(time),
    observed_at=time,
    value=text,
    evidence_refs=EVIDENCE,
)
REPORT = dict(
    ended_at=nullable(time),
    outcome=enum("succeeded", "partial", "failed", "unknown", "cancelled"),
    returned=RETURNED,
    effects=array(EFFECT, 0, 20),
    details=text,
    evidence_refs=EVIDENCE,
)
RECOVERY = dict(action_ref=REF, issue_ref=REF, correction_ref=REF)
HOST_CHECK = dict(
    host_id=ID,
    storage_refs=array(REF, 1, 100, True),
    network_refs=array(REF, 1, 100, True),
    management=COMPARISON,
)
VALUES = {
    "HM01": dict(
        seed_certificate=CERTIFICATE,
        context=COMPARISON,
        historical_qualification=COMPARISON,
        upstream_ref=REF,
    ),
    "HM02": INVENTORY,
    "HM03": dict(
        host_checks=array(HOST_CHECK, 2, 2),
        capacity=COMPARISON,
        eligibility=COMPARISON,
        path=COMPARISON,
        source_qualification=COMPARISON,
    ),
    "HM04": dict(
        manager=COMPARISON,
        engine=nullable(dict(vm_id=ID, boot_id=ID, host_id=ID, health=COMPARISON)),
        ha=nullable(array(dict(host_id=ID, local_mode=BOOL, health=COMPARISON), 2, 2)),
        global_mode=nullable(BOOL),
        spm=COMPARISON,
    ),
    "HM05": dict(identity_ref=REF, guest_refs=array(REF, 1, 100, True)),
    "HM06": dict(
        monitors=array(
            dict(target=enum("test", "manager"), action_ref=REF, first_sample=SAMPLE),
            2,
            2,
        )
    ),
    "HM07": dict(
        entry_ref=REF,
        state=enum("Maintenance"),
        inventory_ref=REF,
        child_refs=REFS,
        she_ref=REF,
        spm=COMPARISON,
    ),
    "HM08": dict(
        activation_ref=REF,
        state=enum("Up"),
        inventory_ref=REF,
        host_checks=array(REF, 2, 2, True),
        she_ref=REF,
    ),
    "HM09": dict(binding=BINDING, identity=COMPARISON, state=enum("Up")),
    "HM10": dict(storage_values=TV_VALUES["TV06"]),
    "HM11": dict(probe_ref=REF, storage_probe_values=TV_VALUES["TV07"]),
    "HM12": dict(
        network_values=TV_VALUES["TV08"], dns_values=array(TV_VALUES["TV09"], 1, 4)
    ),
    "HM13": dict(endpoint_id=ID, probe_ref=REF, endpoint_values=TV_VALUES["TV10"]),
    "HM14": dict(
        coverage=array(
            dict(
                target=enum("test", "manager"),
                action_ref=REF,
                samples=array(SAMPLE, 2, 600),
                ended_at=time,
                comparison=COMPARISON,
                limitations=text,
            ),
            2,
            2,
        ),
        postreturn_refs=array(REF, 1, 100, True),
        cutoff_at=time,
    ),
}
PAYLOADS = {
    "plan": PLAN,
    "cycle": dict(
        plan_ref=REF,
        phase=PHASE,
        started_at=time,
        expires_at=time,
        generation=integer,
        upstream_ref=REF,
    ),
    "upstream-refresh": dict(record=lambda v: None),
    "observe": dict(
        check=enum(*CHECKS),
        subject_ref=REF,
        plan_ref=REF,
        cycle_ref=REF,
        observed_at=time,
        method=enum("portal", "host-cli", "guest-cli", "qualified-service"),
        reviewer=text,
        rationale=text,
        outcome=enum("observed", "failed", "unavailable"),
        values=nullable(lambda v: None),
        dependency_refs=REFS,
        evidence_refs=EVIDENCE,
    ),
    "monitor-status": dict(
        monitor_ref=REF,
        observed_at=time,
        collector_state=enum("active", "stopped", "unknown"),
        latest_sample=nullable(SAMPLE),
        evidence_refs=EVIDENCE,
    ),
    "review": dict(
        action=enum(*ACTIONS),
        plan_ref=REF,
        cycle_ref=REF,
        scope=SCOPE,
        prerequisite_refs=REFS,
        monitor_status_refs=array(REF, 0, 2, True),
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
    "evacuation-report": dict(
        entry_ref=REF,
        previous_report_ref=nullable(REF),
        vm_id=ID,
        native_operation_id=nullable(ID),
        started_at=time,
        ended_at=nullable(time),
        outcome=enum("succeeded", "partial", "failed", "unknown", "cancelled"),
        terminal_host_id=nullable(ID),
        boot_id=nullable(ID),
        effects=array(EFFECT, 0, 20),
        operation_match=COMPARISON,
        evidence_refs=EVIDENCE,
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


def _actual_times(value, supplied):
    """Actual observation/effect instants cannot be in the future at supply."""
    if isinstance(value, dict):
        for key, item in value.items():
            if (
                key
                in (
                    "observed_at",
                    "scheduled_at",
                    "started_at",
                    "ended_at",
                    "reported_at",
                    "reviewed_at",
                    "effective_at",
                    "cutoff_at",
                    "evaluated_at",
                )
                and item is not None
            ):
                require(
                    stamp(item) <= supplied,
                    "Actual evidence time exceeds event supply.",
                )
            _actual_times(item, supplied)
    elif isinstance(value, list):
        for item in value:
            _actual_times(item, supplied)


def observation_schema(check, she_clear=False):
    if she_clear and check == "HM04":
        views = template_schema("TV10", she=True)
        return dict(VALUES[check], host01=views["host01"], host02=views["host02"])
    return VALUES[check]


def validate_event(event, she_clear=False):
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
    kind, payload = event["kind"], event["payload"]
    validate(payload, PAYLOADS[kind])
    _actual_times(payload, stamp(event["at"]))
    if kind == "observe":
        require(
            (payload["values"] is None) == (payload["outcome"] == "unavailable"),
            "Unavailable observations alone have null values.",
        )
        if payload["values"] is not None:
            validate(payload["values"], observation_schema(payload["check"], she_clear))
            if she_clear and payload["check"] == "HM04":
                require(
                    all(
                        stamp(payload["values"][role]["collected_at"])
                        <= stamp(event["at"])
                        for role in ("host01", "host02")
                    ),
                    "HA collection exceeds supply time.",
                )
            if payload["check"] in ("HM06", "HM14"):
                rows = payload["values"][
                    "monitors" if payload["check"] == "HM06" else "coverage"
                ]
                require(
                    {r["target"] for r in rows} == {"test", "manager"},
                    "Exactly both monitor targets required.",
                )
    if kind == "monitor-status":
        require(
            payload["collector_state"] != "active"
            or payload["latest_sample"] is not None,
            "Active collector status requires a sample.",
        )
        sample = payload["latest_sample"]
        if sample is not None and sample["observed_at"] is not None:
            require(
                stamp(sample["observed_at"]) <= stamp(payload["observed_at"]),
                "Status sample must precede its collection observation.",
            )
    if kind == "review":
        expected = 2 if payload["action"] in ("migrate-test", "enter") else 0
        require(
            len(payload["monitor_status_refs"]) == expected,
            "Action requires its exact monitor status references.",
        )
    if kind == "plan":
        require(
            payload["selected_host_id"] != payload["peer_host_id"],
            "Selected and peer hosts must differ.",
        )
        require(
            {r["target"] for r in payload["protocols"]} == {"test", "manager"},
            "Exactly both protocols required.",
        )
        require(
            {r["host_id"] for r in payload["host_boots"]}
            == set(payload["context"]["host_ids"]),
            "Original boots must identify both intended hosts.",
        )
        for row in payload["protocols"]:
            protocol = row["protocol"]
            require(
                (protocol["max_samples"] - 1) * protocol["interval_ms"]
                <= protocol["max_duration_ms"],
                "Protocol duration does not cover intended samples.",
            )
