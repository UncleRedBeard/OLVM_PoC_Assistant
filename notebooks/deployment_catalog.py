"""Typed deployment evidence and explanatory native actions; never an executor."""

from preparation_catalog import Field, ORIGINS, OUTCOMES

RULESET = "olvm-deployment-2026-11-19.1"
SOURCE = {
    "id": "oracle-2026-11-18-deployment-1",
    "review_date": "2026-11-18",
    "references": {
        "S04": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-manager-install-prepare.html",
        "S05": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-manager-install-kvm.html",
        "S12": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-deploy-tasks.html",
        "S20": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-add-node.html",
        "S26": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-data-center-tasks.html",
        "S27": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-cluster-tasks.html",
        "S29": "https://www.ovirt.org/documentation/installing_ovirt_as_a_self-hosted_engine_using_the_command_line/",
    },
}

ACTIONS = {
    "standalone-setup": (
        "Configure standalone Engine",
        "engine-deploy",
        "On the qualified dedicated Engine: sudo engine-setup. Review non-secret choices and final summary. Verify service, trusted portal and intended placement afterward.",
    ),
    "first-she": (
        "Deploy first SHE host and Engine VM",
        "she-first-deploy",
        "On qualified host01: hosted-engine --deploy (add --4 only for the qualified IPv4 plan). This creates Engine storage and enrolls host01. Verify final shared-storage placement; do not repeat on host02.",
    ),
    "placement-configure": (
        "Create intended placement (conditional)",
        "",
        "Only if new placement is planned: Compute → Data Centers/Clusters → New. Preserve reviewed choices and created IDs; refresh placement and enrollment reviews. Reuse of matching placement performs no write.",
    ),
    "host-enroll": (
        "Enroll the selected host",
        "host-enroll",
        "Compute → Hosts → New. Choose the intended cluster and native SSH authentication. For SHE host02 choose Hosted Engine → Deploy; detect the existing Engine domain. Record actual outcome, then verify this host independently.",
    ),
}

CHOICES = tuple(
    Field(k, label)
    for k, label in (
        ("engine_address", "Planned Engine address"),
        ("auth_mode", "Authentication mode: Keycloak or legacy AAA"),
        ("ca_identity", "Trusted certificate/CA identity"),
        ("dc_name", "Planned data center name"),
        ("dc_id", "Expected data center ID (after creation if new)"),
        ("cluster_name", "Planned cluster name"),
        ("cluster_id", "Expected cluster ID (after creation if new)"),
        ("cpu", "Qualified CPU baseline"),
        ("compatibility", "Qualified cluster compatibility"),
        ("network", "Management network identity"),
        ("placement_mode", "Placement choice: existing or new"),
        ("engine_id", "Expected Engine instance / VM ID"),
        ("host01_address", "Planned host01 address"),
        ("host02_address", "Planned host02 address"),
        ("host01_id", "Expected Manager host01 ID"),
        ("host02_id", "Expected Manager host02 ID"),
        ("host01_agent", "Qualified host01 agent build"),
        ("host02_agent", "Qualified host02 agent build"),
        ("domain_id", "Expected Engine storage domain ID"),
    )
)

FIELDS = {
    "E01": tuple(
        Field(k, label)
        for k, label in (
            ("fqdn", "Observed Engine FQDN"),
            ("address", "Observed Engine address"),
            ("engine_id", "Observed Engine instance / VM ID"),
            ("build", "Observed Engine build"),
            ("os_version", "Observed Engine OS release"),
            ("service", "Engine service: active, inactive or unknown"),
            ("portal", "Canonical HTTPS portal URL (address and path only)"),
            ("auth_mode", "Observed authentication mode"),
            ("ca_identity", "Observed certificate/CA identity"),
        )
    )
    + (Field("trust_verified", "Trust independently verified?", "bool"),),
    "E02": tuple(
        Field(k, label)
        for k, label in (
            ("dc_id", "Observed data center ID"),
            ("dc_name", "Observed data center name"),
            ("cluster_id", "Observed cluster ID"),
            ("cluster_name", "Observed cluster name"),
            ("cpu", "Observed CPU baseline"),
            ("compatibility", "Observed compatibility"),
            ("network", "Observed management network identity"),
            ("dc_state", "Data center state: Up, Uninitialized or unknown"),
        )
    )
    + (
        Field(
            "storage_pending",
            "Uninitialized only because VM-data storage is pending?",
            "bool",
        ),
    ),
    "E03": tuple(
        Field(k, label)
        for k, label in (
            ("manager_host_id", "Observed Manager host ID"),
            ("fqdn", "Observed host FQDN"),
            ("address", "Observed host address"),
            ("os_version", "Observed host OS release"),
            ("kernel", "Observed running kernel build"),
            ("agent_build", "Observed VDSM/agent build"),
            ("cluster_id", "Observed cluster ID"),
            ("status", "Host status: Up, Installing, NonOperational or unknown"),
        )
    )
    + (Field("management_verified", "Management path verified?", "bool"),),
    "E04": tuple(
        Field(k, label)
        for k, label in (
            ("vm_id", "Engine VM ID"),
            ("domain_id", "Engine domain ID"),
            ("identity", "Engine storage export/target/LUN identity"),
            ("p04_prepare", "This host's current P04 preparation observation ID"),
            ("p04_access", "This host's current P04 access observation ID"),
        )
    )
    + (Field("detected", "Intended Engine domain detected?", "bool"),),
    "E05": (
        Field(
            "participant_ids",
            "Observed participant Manager IDs (one per line)",
            "lines",
        ),
        Field("owner", "Observed Engine owner: host01 or host02"),
        Field("engine_id", "Observed Engine VM ID"),
        Field("domain_id", "Observed Engine domain ID"),
        Field("health", "Engine health: healthy, unhealthy or unknown"),
        Field("role", "This host is a SHE participant?", "bool"),
        Field("fresh", "Status update freshness verified?", "bool"),
        Field("local_maintenance", "This host in maintenance?", "bool"),
        Field("global_maintenance", "Global maintenance enabled?", "bool"),
    ),
}

ENUMS = {
    "auth_mode": {"", "Keycloak", "legacy AAA", "unknown"},
    "placement_mode": {"", "existing", "new"},
    "service": {"", "active", "inactive", "unknown"},
    "dc_state": {"", "Up", "Uninitialized", "unknown"},
    "status": {"", "Up", "Installing", "NonOperational", "unknown"},
    "owner": {"", "host01", "host02", "unknown"},
    "health": {"", "healthy", "unhealthy", "unknown"},
}
PENDING = (
    "VM-data domain and both-host access",
    "VM networking",
    "Oracle Linux template and test VM",
    "Live migration",
    "Planned host maintenance",
    "Prerequisite script",
    "Troubleshooting handoff",
    "Installation script",
)


def engine_target(plan):
    return "engine" if plan["topology"] == "standalone" else "engine-vm"


def bindings(plan):
    keys = [f"E01|{engine_target(plan)}", "E02|placement", "E03|host01", "E03|host02"]
    if plan["topology"] == "she":
        keys += [f"{c}|{h}" for c in ("E04", "E05") for h in ("host01", "host02")]
    return keys


def action_targets(plan, action):
    if action == "standalone-setup":
        return ["engine"] if plan["topology"] == "standalone" else []
    if action == "first-she":
        return ["host01"] if plan["topology"] == "she" else []
    if action == "host-enroll":
        return ["host01", "host02"] if plan["topology"] == "standalone" else ["host02"]
    return ["placement"] if action == "placement-configure" else []
