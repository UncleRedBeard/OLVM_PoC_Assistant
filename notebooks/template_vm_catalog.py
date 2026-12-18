"""Exact schema6 value contracts, independent of the unchanged older readers."""

from datetime import datetime
import ipaddress
import math
import json
import re
from urllib.parse import urlsplit

from preparation_model import require
from readiness_model import stamp

RULESET = "olvm-template-vm-2026-11-20.1"
STANDALONE_RULESET = "olvm-template-vm-standalone-2"
MARKER_SHA256 = "3cbb49387d3ad08654866095b395410d6d767a62625e1331cf9f4635a744ac33"
SHE_RULESET = "olvm-template-vm-she-nfs-1"
SOURCES = "oracle-2026-11-20-template-vm-1"
ORIGINS = ("administrator-supplied", "synthetic")
CHECKS = tuple(f"TV{i:02}" for i in range(1, 11))
ACTIONS = (
    "import-template",
    "create-test-vm",
    "start-test-vm",
    "guest-file-probe",
    "guest-connectivity-probe",
    "inspect-existing",
)
GENERATIONS = (
    "upstream",
    "plan",
    "artifact",
    "template",
    "vm",
    "boot",
    "placement",
    "storage",
    "network",
    "cycle",
)
MAX_INTEGER = 2**53 - 1
LABELS = dict(
    zip(
        CHECKS,
        (
            "Artifact bytes",
            "Route and resources",
            "Registered template",
            "Created test VM",
            "Boot and identity",
            "Guest disk mapping",
            "Small I/O",
            "Guest NIC and route",
            "DNS",
            "Endpoint",
        ),
    )
)
METHODS = {
    "TV01": ("host-cli",),
    "TV02": ("portal", "host-cli"),
    "TV03": ("portal",),
    "TV04": ("portal",),
    "TV05": ("console", "guest-cli"),
    "TV06": ("guest-cli",),
    "TV07": ("guest-cli",),
    "TV08": ("guest-cli",),
    "TV09": ("dns-query",),
    "TV10": ("guest-cli", "qualified-service"),
}
REQUIRES = {
    "TV01": (),
    "TV02": (),
    "TV03": ("TV01", "TV02"),
    "TV04": ("TV03",),
    "TV05": ("TV04",),
    "TV06": ("TV05",),
    "TV07": ("TV06",),
    "TV08": ("TV05",),
    "TV09": ("TV08",),
    "TV10": ("TV08",),
}
ACTION_CHECKS = {
    "import-template": ("TV01", "TV02"),
    "create-test-vm": ("TV01", "TV02", "TV03"),
    "start-test-vm": ("TV02", "TV03", "TV04"),
    "guest-file-probe": ("TV05", "TV06"),
    "guest-connectivity-probe": ("TV05", "TV08"),
    "inspect-existing": ("TV01", "TV02"),
}
REQUIRED_ACTION = {
    "TV03": ("import-template", "inspect-existing"),
    "TV04": ("create-test-vm",),
    "TV05": ("start-test-vm",),
    "TV07": ("guest-file-probe",),
    "TV10": ("guest-connectivity-probe",),
}
EFFECTS = {
    "import-template": "template-created",
    "create-test-vm": "vm-created",
    "start-test-vm": "vm-started",
    "guest-file-probe": "file-created",
    "guest-connectivity-probe": "probe-performed",
    "inspect-existing": "inspection-only",
}
PENDING = (
    "Live migration and peer-host guest checks",
    "Planned host maintenance",
    "Customer scripts and troubleshooting handoff",
    "Separately authorized live acceptance",
)


_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def text(value, cap=2000, empty=False):
    require(
        isinstance(value, str) and (empty or bool(value.strip())) and len(value) <= cap,
        "Invalid or oversized text.",
    )
    require(
        _CONTROL.search(value) is None,
        "Control characters are not accepted.",
    )
    return value


def limits(value, depth=0, old=False):
    require(depth <= 29, "Record nesting exceeds 29.")
    if isinstance(value, str):
        if old:
            require(
                len(value) <= 2000 and "\x00" not in value, "Invalid old record string."
            )
        else:
            text(value, empty=True)
    elif isinstance(value, float):
        require(math.isfinite(value), "Nonfinite number.")
    elif isinstance(value, dict):
        old = (
            old
            or type(value.get("schema")) is int
            and value.get("schema") in (1, 2, 3, 4, 5)
        )
        for k, v in value.items():
            text(k)
            limits(v, depth + 1, old)
    elif isinstance(value, list):
        for v in value:
            limits(v, depth + 1, old)
    else:
        require(value is None or type(value) in (bool, int), "Unsupported JSON value.")


def exact(value, keys, label="object"):
    require(
        isinstance(value, dict) and set(value) == set(keys),
        f'Invalid {label} fields; expected {", ".join(keys)}.',
    )


def integer(value, low=0, high=MAX_INTEGER):
    require(type(value) is int and low <= value <= high, "Invalid bounded integer.")


def time(value):
    text(value, 100)
    return stamp(value)


def identifier(value):
    return text(value, 100)


def ip(value):
    text(value, 100)
    try:
        parsed = ipaddress.ip_address(value)
    except ValueError as exc:
        raise ValueError("Invalid IP address.") from exc
    require(str(parsed) == value, "IP address must be canonical.")
    return parsed


def hostname(value):
    text(value, 253)
    require(
        bool(
            re.fullmatch(
                r"(?=.{1,253}\.?$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)*[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.?",
                value,
            )
        ),
        "Invalid DNS name.",
    )


def destination(value):
    try:
        ip(value)
    except ValueError:
        hostname(value)


def cidr(value):
    text(value, 100)
    try:
        ipaddress.ip_interface(value)
    except ValueError as exc:
        raise ValueError("Invalid CIDR.") from exc


def path(value):
    text(value, 500)
    require(
        value.startswith("/")
        and "\n" not in value
        and "\r" not in value
        and not any(x == ".." for x in value.split("/")),
        "Expected absolute qualified path.",
    )


def https(value):
    text(value, 1000)
    parsed = urlsplit(value)
    require(
        parsed.scheme == "https"
        and bool(parsed.hostname)
        and not parsed.username
        and not parsed.password,
        "Expected noncredential HTTPS source URL.",
    )


def digest(value):
    require(
        isinstance(value, str) and bool(re.fullmatch("[0-9a-f]{64}", value)),
        "Expected lowercase SHA-256 digest.",
    )


def mac(value):
    require(
        isinstance(value, str)
        and bool(re.fullmatch(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", value)),
        "Expected canonical MAC.",
    )


def enum(*values):
    def check(v):
        require(type(v) is type(values[0]) and v in values, "Invalid enum value.")

    check.choices = values
    return check


def nullable(validator):
    def check(v):
        return None if v is None else validate(v, validator)

    check.nullable = validator
    return check


def array(validator, minimum=0, maximum=100, unique=False):
    def check(v):
        require(
            isinstance(v, list) and minimum <= len(v) <= maximum,
            "Invalid collection size.",
        )
        for item in v:
            validate(item, validator)
        if unique:
            require(
                len(
                    {
                        json.dumps(
                            x, sort_keys=True, separators=(",", ":"), ensure_ascii=False
                        )
                        for x in v
                    }
                )
                == len(v),
                "Duplicate collection entries.",
            )

    check.item_schema = validator
    check.minimum = minimum
    check.maximum = maximum
    return check


def validate(value, schema):
    if isinstance(schema, dict):
        exact(value, schema)
        for key, validator in schema.items():
            validate(value[key], validator)
    else:
        schema(value)


ID = identifier
BOOL = lambda v: require(type(v) is bool, "Expected boolean.")
POS = lambda v: integer(v, 1)
REF = {"owner": ID, "id": ID}
REFS = array(REF, 0, 100, True)
EVIDENCE = array(lambda v: text(v, 500), 1, 20, True)
COMPARISON = {
    "expected": text,
    "observed": text,
    "result": enum("match", "mismatch", "unverified"),
    "reviewer": text,
    "rationale": text,
    "evidence_refs": EVIDENCE,
}
DISK = {
    "disk_id": ID,
    "domain_id": ID,
    "interface": text,
    "serial": nullable(text),
    "virtual_bytes": POS,
}
NIC = {"nic_id": ID, "mac": mac, "profile_id": ID, "network_id": ID}
CONTEXT = {
    k: ID
    for k in (
        "engine_id",
        "dc_id",
        "cluster_id",
        "data_domain_id",
        "backing_id",
        "network_id",
        "vnic_profile_id",
    )
}
CONTEXT.update(
    host_ids=array(ID, 2, 2, True),
    she_engine_vm_id=nullable(ID),
    she_domain_id=nullable(ID),
)
ARTIFACT = dict(
    publisher_url=https,
    readme_url=https,
    filename=text,
    build=text,
    architecture=enum("x86_64"),
    format=enum("ova"),
    guest_release=text,
    expected_sha256=digest,
    expected_bytes=nullable(POS),
    staging_host_id=ID,
    staging_path=path,
    route=enum("direct-template-import"),
    qualification_ref=text,
)
SIZING = dict(
    vcpu=lambda v: integer(v, 1, 1024),
    memory_bytes=POS,
    firmware=enum("bios", "uefi"),
    boot_order=array(enum("disk"), 1, 1),
    clone_mode=enum("thin", "clone"),
    disk_interface=text,
    disk_profile_id=ID,
)
DNS = dict(
    id=ID, name=hostname, type=enum("A", "AAAA"), expected_answers=array(ip, 1, 8, True)
)
ENDPOINT = dict(
    id=ID,
    name=text,
    destination=destination,
    family=enum("ipv4", "ipv6"),
    method=enum("icmp", "qualified-service"),
    port=nullable(lambda v: integer(v, 1, 65535)),
    expected=text,
    required=enum(True),
)
ADDRESSING = dict(
    mode=enum("dhcp", "static"),
    cidrs=array(cidr, 0, 8, True),
    dhcp_constraints=nullable(
        dict(allowed_cidrs=array(cidr, 1, 8, True), reserved_ip=nullable(ip))
    ),
)
GUEST = dict(
    hostname=hostname,
    initialization=enum("cloud-init", "qualified-image-default"),
    auth_method=enum("password", "key"),
    addressing=ADDRESSING,
    dns_servers=array(ip, 1, 4, True),
    dns_questions=array(DNS, 1, 4),
    endpoints=array(ENDPOINT, 1, 4),
    test_directory=path,
    probe_bytes=lambda v: integer(v, 1, 4096),
    expected_initialization_status=text,
    agent_policy=enum("required", "optional"),
    expected_agent_status=nullable(text),
    mtu=lambda v: integer(v, 576, 9000),
    route_policy=text,
)
QUALREF = lambda v: validate(v, REF) if isinstance(v, dict) else text(v)
PLAN = dict(
    context=CONTEXT,
    artifact=ARTIFACT,
    sizing=SIZING,
    guest=GUEST,
    import_request_id=ID,
    vm_request_id=ID,
    template_name=text,
    template_version_policy=text,
    vm_name=text,
    expected_disks=enum(1),
    expected_nics=enum(1),
    qualification_refs=array(QUALREF, 1, 100, True),
    reviewer=text,
    rationale=text,
)
BINDING = dict(
    template_id=nullable(ID),
    template_version=nullable(text),
    vm_id=nullable(ID),
    boot_id=nullable(ID),
    host_id=nullable(ID),
    disks=array(DISK, 0, 1),
    nics=array(NIC, 0, 1),
)
ROUTE = dict(
    destination=cidr,
    gateway=nullable(ip),
    interface=text,
    table=text,
    family=enum("ipv4", "ipv6"),
)
CAPACITY = {k: integer for k in ("staging_available_bytes", "domain_available_bytes")}
CAPACITY.update(
    staging_required_bytes=POS,
    domain_required_bytes=POS,
    host_available_memory_bytes=lambda v: require(
        isinstance(v, dict), "Expected memory map."
    ),
    host_required_memory_bytes=lambda v: require(
        isinstance(v, dict), "Expected memory map."
    ),
    cpu_policy=COMPARISON,
    she_reserve_qualified=nullable(BOOL),
)
VALUES = {
    "TV01": dict(
        filename=text,
        build=text,
        architecture=text,
        format=text,
        actual_bytes=integer,
        expected_digest=digest,
        observed_digest=digest,
        staging_host_id=ID,
        staging_path=path,
        readable=BOOL,
        evidence_manifest=COMPARISON,
    ),
    "TV02": dict(
        engine_build=text,
        host_builds=array(dict(host_id=ID, build=text), 2, 2),
        guest_compatibility=COMPARISON,
        route=text,
        contained_vms=integer,
        availability_label=text,
        stopped_label=text,
        running_label=text,
        capacity=CAPACITY,
        access=COMPARISON,
        qualification_refs=array(text, 1, 100, True),
    ),
    "TV03": dict(
        template_id=ID,
        version=text,
        status=text,
        artifact_digest=digest,
        disks=array(DISK, 0, 20),
        pending_jobs=integer,
        errors=integer,
    ),
    "TV04": dict(
        vm_id=ID,
        template_id=ID,
        template_version=text,
        creation_action_ref=REF,
        creation_status=text,
        current_status=text,
        sizing=SIZING,
        disks=array(DISK, 0, 20),
        nics=array(NIC, 0, 20),
        ancestry_method=COMPARISON,
    ),
    "TV05": dict(
        vm_id=ID,
        host_id=ID,
        boot_id=ID,
        portal_state=text,
        console_usable=BOOL,
        login_usable=BOOL,
        hostname=hostname,
        os_release=text,
        architecture=text,
        kernel=text,
        initialization_status=text,
        agent_status=nullable(text),
    ),
    "TV06": dict(
        disk_id=ID,
        domain_id=ID,
        device=path,
        serial=nullable(text),
        mapping_method=COMPARISON,
        filesystem_uuid=ID,
        mount=path,
        filesystem_type=text,
        mount_options=array(text, 0, 20, True),
        available_bytes=integer,
    ),
    "TV07": dict(
        disk_id=ID,
        filesystem_uuid=ID,
        directory=path,
        file_path=path,
        byte_count=lambda v: integer(v, 0, MAX_INTEGER),
        expected_digest=digest,
        observed_digest=digest,
        write_ok=BOOL,
        read_ok=BOOL,
        started_at=time,
        ended_at=time,
    ),
    "TV08": dict(
        nic_id=ID,
        mac=mac,
        interface=text,
        profile_id=ID,
        network_id=ID,
        addresses=array(cidr, 0, 20),
        mtu=integer,
        routes=array(ROUTE, 0, 16),
        dns_servers=array(ip, 0, 20),
        route_comparison=COMPARISON,
    ),
    "TV09": dict(
        question_id=ID,
        resolver=ip,
        response_status=text,
        answers=array(ip, 0, 8),
        configured_path_used=BOOL,
    ),
    "TV10": dict(
        endpoint_id=ID,
        destination=destination,
        source_address=ip,
        interface=text,
        route=ROUTE,
        method=enum("icmp", "qualified-service"),
        port=nullable(lambda v: integer(v, 1, 65535)),
        attempts=integer,
        successes=integer,
        response=text,
        comparison=COMPARISON,
        started_at=time,
        ended_at=time,
    ),
}
SCOPES = {
    "import-template": dict(import_request_id=ID),
    "create-test-vm": dict(vm_request_id=ID, template_id=ID, template_version=text),
    "start-test-vm": dict(vm_id=ID),
    "guest-file-probe": dict(
        vm_id=ID,
        boot_id=ID,
        disk_id=ID,
        filesystem_uuid=ID,
        test_directory=path,
        probe_bytes=lambda v: integer(v, 1, 4096),
    ),
    "guest-connectivity-probe": dict(vm_id=ID, boot_id=ID, nic_id=ID, endpoint_id=ID),
    "inspect-existing": dict(
        object_kind=enum("template", "vm", "disk", "nic"), object_id=ID
    ),
}
RETURNED = dict(
    template_id=nullable(ID),
    template_version=nullable(text),
    vm_id=nullable(ID),
    disk_ids=array(ID, 0, 20),
    nic_ids=array(ID, 0, 20),
    task_ids=array(ID, 0, 20),
    file_paths=array(path, 0, 20),
)
EFFECT = dict(
    kind=enum(
        "none-observed",
        "transfer-started",
        "template-created",
        "vm-created",
        "vm-started",
        "file-created",
        "probe-performed",
        "inspection-only",
        "unknown",
    ),
    observed_at=nullable(time),
    object_ids=array(ID, 0, 20),
    evidence_refs=EVIDENCE,
)
REPORT = dict(
    outcome=enum("succeeded", "partial", "failed", "unknown"),
    ended_at=nullable(time),
    effects=array(EFFECT, 1, 20),
    returned=RETURNED,
    details=text,
    evidence_refs=EVIDENCE,
)
OBSERVATION = dict(
    check=enum(*CHECKS),
    subject=REF,
    plan_ref=REF,
    cycle_ref=REF,
    binding_ref=nullable(REF),
    upstream_refs=REFS,
    prerequisite_refs=REFS,
    observed_at=time,
    method=enum(
        "portal", "host-cli", "guest-cli", "console", "dns-query", "qualified-service"
    ),
    reviewer=text,
    rationale=text,
    outcome=enum("observed", "failed", "unavailable"),
    values=nullable(lambda v: None),
    evidence_refs=EVIDENCE,
)
PAYLOADS = {
    "plan": dict(plan=PLAN, previous_ref=nullable(REF), effective_at=nullable(time)),
    "cycle": dict(name=text, start=time, expiry=time, reviewer=text, rationale=text),
    "upstream-reconcile": dict(record=lambda v: None, previous_ref=nullable(REF)),
    "bind": dict(
        binding=BINDING,
        plan_ref=REF,
        action_refs=REFS,
        evidence_refs=EVIDENCE,
        reviewer=text,
        rationale=text,
        effective_at=nullable(time),
    ),
    "observe": OBSERVATION,
    "review": dict(
        action=enum(*ACTIONS),
        request_id=ID,
        plan_ref=REF,
        binding_ref=nullable(REF),
        scope=lambda v: None,
        cycle_ref=REF,
        prerequisite_refs=REFS,
        generations={k: integer for k in GENERATIONS},
        expiry=time,
        recovery_of=nullable(REF),
        reviewer=text,
        rationale=text,
    ),
    "action": dict(
        action=enum(*ACTIONS),
        receipt_ref=nullable(REF),
        plan_ref=REF,
        binding_ref=nullable(REF),
        scope=lambda v: None,
        request_id=ID,
        started_at=time,
        **REPORT,
    ),
    "action-progress": dict(
        action_ref=REF, previous_report_ref=REF, operation_match=COMPARISON, **REPORT
    ),
    "issue": dict(
        subject_ref=REF,
        check=nullable(enum(*CHECKS)),
        expected=text,
        observed=text,
        impact=text,
        owner=text,
        blocking=BOOL,
        evidence_refs=EVIDENCE,
    ),
    "correction": dict(
        issue_ref=REF,
        action_ref=nullable(REF),
        attempted_at=time,
        result=enum("proposed", "succeeded", "partial", "failed", "unknown"),
        decision=text,
        evidence_refs=EVIDENCE,
    ),
    "resolve": dict(
        issue_ref=REF,
        correction_ref=REF,
        recheck_refs=array(REF, 1, 100, True),
        reviewer=text,
        rationale=text,
    ),
    "reopen": dict(reason=text, previous_cycle_ref=nullable(REF)),
}


def plan_schema(she=False):
    if not she:
        return PLAN
    guest = dict(
        GUEST,
        network_isolation=nullable(
            dict(
                vm_network_id=ID,
                management_network=text,
                guest_routing_domain=text,
                management_routing_domain=text,
                reviewer=text,
                evidence_ref=text,
            )
        ),
        marker=dict(
            kind=enum("worked-marker", "qualified-custom"),
            expected_sha256=digest,
            qualification_ref=nullable(text),
        ),
    )
    return dict(PLAN, guest=guest)


def validate_plan(plan, she=False):
    validate(plan, plan_schema(she))
    c, a, g = plan["context"], plan["artifact"], plan["guest"]
    require(
        a["staging_host_id"] in c["host_ids"], "Staging host outside intended hosts."
    )
    require(
        plan["import_request_id"] != plan["vm_request_id"],
        "Distinct native requests required.",
    )
    require(
        (c["she_engine_vm_id"] is None) == (c["she_domain_id"] is None),
        "Incomplete SHE context.",
    )
    require(
        c["she_domain_id"] != c["data_domain_id"],
        "SHE and VM-data storage must differ.",
    )
    for collection in ("dns_questions", "endpoints"):
        require(
            len({x["id"] for x in g[collection]}) == len(g[collection]),
            "Duplicate obligation ID.",
        )
    for q in g["dns_questions"]:
        require(
            all(
                ip(a).version == (4 if q["type"] == "A" else 6)
                for a in q["expected_answers"]
            ),
            "DNS answer family mismatch.",
        )
    for e in g["endpoints"]:
        require(
            (e["port"] is None) == (e["method"] == "icmp"),
            "Endpoint port/method mismatch.",
        )
        try:
            address = ip(e["destination"])
        except ValueError:
            continue
        require(
            address.version == (4 if e["family"] == "ipv4" else 6),
            "Endpoint family mismatch.",
        )
    addressing = g["addressing"]
    if addressing["mode"] == "static":
        require(
            bool(addressing["cidrs"]) and addressing["dhcp_constraints"] is None,
            "Static intent requires CIDRs only.",
        )
    else:
        require(
            not addressing["cidrs"] and addressing["dhcp_constraints"] is not None,
            "DHCP intent requires constraints only.",
        )
    require(
        g["agent_policy"] == "optional" or g["expected_agent_status"] is not None,
        "Required agent needs expected status.",
    )


def validate_binding(binding, context):
    validate(binding, BINDING)
    require(
        binding["host_id"] is None or binding["host_id"] in context["host_ids"],
        "Binding host outside intended hosts.",
    )
    for key, idkey in (("disks", "disk_id"), ("nics", "nic_id")):
        require(
            len({x[idkey] for x in binding[key]}) == len(binding[key]),
            "Duplicate qualified binding.",
        )
    if binding["vm_id"] is not None:
        require(
            binding["vm_id"] != context["she_engine_vm_id"],
            "Test VM cannot be the SHE Engine.",
        )


def observation_schema(check, she=False):
    if she and check == "TV02":
        return dict(
            VALUES[check],
            manager_owner=enum("host01", "host02"),
            manager_memory_bytes=POS,
        )
    if she and check == "TV06":
        return dict(
            VALUES[check], device_is_block=BOOL, device_maj_min=text, mount_maj_min=text
        )
    if she and check == "TV03":
        return dict(VALUES[check], network_id=ID, profile_id=ID)
    if she and check == "TV10":
        host_view = dict(
            client_fqdn=hostname,
            portal_state=text,
            owner=enum("host01", "host02"),
            manager_vm_id=ID,
            engine_domain_id=ID,
            healthy_current=BOOL,
            local_maintenance=BOOL,
            global_maintenance=BOOL,
            collected_at=time,
        )
        return dict(VALUES[check], host01=host_view, host02=host_view)
    return VALUES[check]


def validate_payload(kind, payload, *, she=False):
    require(kind in PAYLOADS, "Unknown event kind.")
    schema = PAYLOADS[kind]
    if kind == "plan" and she:
        schema = dict(schema, plan=plan_schema(True))
    if kind == "upstream-reconcile" and she:
        schema = dict(
            events=lambda v: require(
                isinstance(v, list), "Expected storage event suffix."
            ),
            previous_ref=nullable(REF),
            previous_digest=digest,
            new_digest=digest,
        )
    if kind == "observe" and "obligation_id" in payload:
        require(
            payload.get("check") in ("TV09", "TV10")
            and payload.get("values") is None
            and payload.get("outcome") == "unavailable",
            "Unexpected observation obligation.",
        )
        schema = dict(schema, obligation_id=ID)
    validate(payload, schema)
    if kind == "plan":
        validate_plan(payload["plan"], she)
    if kind in ("action", "review"):
        validate(
            payload["scope"],
            dict(kind=enum(payload["action"]), **SCOPES[payload["action"]]),
        )
    if kind == "observe":
        require(
            payload["method"] in METHODS[payload["check"]],
            "Method is not valid for this check.",
        )
        require(
            payload["values"] is not None or payload["outcome"] == "unavailable",
            "Missing observed values.",
        )
        if payload["values"] is not None:
            validate(payload["values"], observation_schema(payload["check"], she))
    if kind in ("action", "action-progress"):
        require(
            payload["ended_at"] is not None
            or payload["outcome"] in ("partial", "unknown"),
            "Terminal outcome requires end time.",
        )
        markers = {e["kind"] for e in payload["effects"]} & {"none-observed", "unknown"}
        require(
            not markers or len({e["kind"] for e in payload["effects"]}) == 1,
            "Uncertainty markers cannot mix with positive effects.",
        )
        require(
            all(
                e["observed_at"] is not None or e["kind"] == "unknown"
                for e in payload["effects"]
            ),
            "Known effects require observation time.",
        )
