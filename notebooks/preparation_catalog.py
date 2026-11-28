"""Source-bound preparation contracts. Commands are explanatory text, never run."""

from __future__ import annotations

from dataclasses import dataclass
import re

RULESET = "olvm-preparation"
REVISION = "2026-11-18.1"
SOURCE = "oracle-2026-11-18-preparation-1"
STAGES = {
    "engine-deploy": "Prepare standalone Engine setup",
    "she-first-deploy": "Prepare initial SHE deployment",
    "host-enroll": "Prepare host enrollment",
    "storage-attach": "Prepare native storage attachment",
    "host-storage-complete": "Verify attached host storage",
}
OUTCOMES = ("PASS", "FAIL", "BLOCKED", "NOT TESTED")
ORIGINS = ("synthetic", "administrator-supplied")
BASE = "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/"
SOURCES = {
    "S04": BASE + "getstart/getstarted-manager-install-prepare.html",
    "S05": BASE + "getstart/getstarted-manager-install-kvm.html",
    "S07": BASE + "getstart/getstarted-he-deploy-prereqs.html",
    "S11": BASE + "admin/admin-storage-tasks.html",
    "S12": BASE + "getstart/getstarted-he-deploy-tasks.html",
    "S15": BASE + "getstart/getstarted-fips-mode-deploy.html",
    "S20": BASE + "getstart/getstarted-he-add-node.html",
    "RPM": "https://rpm.org/docs/6.0.x/man/rpm-version.7",
}

# Immutable implementation-owned source map; saved snapshots carry this exact value.
SOURCE_MANIFEST = {
    "id": SOURCE,
    "review_date": "2026-11-18",
    "content_revision": "preparation-source-catalog-1",
    "references": {
        key: {
            "url": url,
            "section": {
                "S04": "Preparing the Engine host; package and precheck sequence",
                "S05": "Preparing KVM hosts; release, repository and precheck requirements",
                "S07": "Self-hosted Engine prerequisites; appliance and storage",
                "S11": "Adding and activating storage domains",
                "S12": "Deploying self-hosted Engine; firewalld and deployment",
                "S15": "FIPS mode deployment; OL9 Manager availability",
                "S20": "Adding another self-hosted Engine node",
                "RPM": "Epoch, version and release comparison semantics",
            }[key],
        }
        for key, url in SOURCES.items()
    },
    "qualification_findings": [
        "OL9 standalone package/precheck order remains unresolved; affected installation stops.",
        "Exact role builds, appliance contents/resources and customer storage require qualification.",
        "OL9 FIPS Engine availability conflict remains unresolved; no automatic workaround.",
        "OL8 UEK R8 and cross-major SHE are excluded pending source resolution.",
        "First SHE requires firewalld enabled and running; editable manifests cannot waive it.",
        "A source identities remain legacy date-only; current B binds this exact catalog.",
    ],
}


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    kind: str = "text"
    required: bool = True


SOFTWARE = (
    Field("os_version", "Observed Oracle Linux release"),
    Field("architecture", "Observed architecture"),
    Field("running_kernel", "Running kernel build"),
    Field("installed_kernel", "Installed/default kernel build"),
    Field(
        "packages",
        "Installed packages: name | epoch | version | release | architecture | source",
        "packages",
    ),
    Field("repositories", "Enabled repository/channel IDs (one per line)", "lines"),
    Field("modules", "Observed module state (one per line)", "lines", False),
    Field(
        "installed_at", "Preparation package installation time with timezone", "time"
    ),
    Field("reboot_required", "Was a reboot required?", "bool"),
    Field("reboot_completed", "Required reboot completed?", "bool"),
    Field("boot_id", "Observed boot identity"),
    Field("boot_at", "Observed boot time with timezone", "time"),
    Field("action_reference", "Preparation action/evidence reference"),
)
APPLIANCE = (
    Field("tool_version", "Installed hosted-engine tool version"),
    Field("appliance", "Exact installed appliance package identity"),
    Field("guest_os", "Qualified appliance guest OS release"),
    Field("guest_build", "Qualified appliance Engine build"),
    Field("guest_cpu", "Selected guest CPU cores", "int"),
    Field("guest_ram", "Selected guest RAM GiB", "int"),
    Field("guest_disk", "Selected guest disk GiB", "int"),
    Field("content_reference", "Inspected appliance content/resource evidence"),
)
DEPENDENCIES = (
    Field(
        "minimal_provenance", "Original Minimal Install provenance retained?", "bool"
    ),
    Field("role_separation", "Current role separation remains correct?", "bool"),
    Field("changes_reviewed", "Expected preparation changes reviewed?", "bool"),
    Field("security", "Observed security profile: standard or FIPS"),
    Field(
        "services",
        "Required services: name | expected state | observed state",
        "services",
    ),
    Field("paths", "Observed required network/service paths"),
    Field("selinux", "Observed SELinux state and qualified policy"),
    Field("firewall", "Observed firewall state and qualified policy"),
    Field("continuity", "Current dependency reconciliation and action continuity"),
)
CLIENT = (
    Field("uid", "Observed VDSM UID", "int"),
    Field("gid", "Observed KVM GID", "int"),
)
ENGINE = (
    Field("engine_fqdn", "Observed Engine FQDN"),
    Field("engine_build", "Observed Engine build"),
    Field("data_center", "Observed data-center identity"),
    Field("cluster", "Observed cluster identity"),
    Field("compatibility", "Observed cluster compatibility version"),
)
PRECHECK = (
    Field("tool", "Precheck tool/package version"),
    Field("invocation", "Precheck invocation/evidence reference"),
    Field("run_start", "Original precheck start with timezone", "time"),
    Field("run_end", "Original precheck end with timezone", "time"),
    Field("exit_status", "Observed precheck exit status", "int"),
    Field(
        "findings",
        "Findings: category | PASS/WARN/FAIL | observed value | disposition/source",
        "findings",
    ),
    Field(
        "receipt_id",
        "Earlier precheck observation ID (blank for original run)",
        "text",
        False,
    ),
    Field(
        "reconciliation",
        "Current review of findings, chronology and changed dependencies",
    ),
)
PREPARE = (
    Field("identity", "Observed assigned export or LUN/WWID identity"),
    Field("protocol", "Observed protocol: NFS, iSCSI or FC"),
    Field("host_identity", "Observed host/client/initiator identity"),
    Field("ownership", "Intended new or existing domain ownership evidence"),
    Field("policy", "Effective export/array client authorization policy"),
    Field("reachable", "Required infrastructure reachability observed?", "bool"),
    Field("capacity", "Observed available capacity GiB", "int"),
    Field("path_policy", "Qualified expected path arrangement"),
    Field("paths", "Available host path/presentation observations"),
    Field(
        "fresh", "Fresh first-SHE FC LUN (not existing Engine domain)?", "bool", False
    ),
)
ACCESS = (
    Field("identity", "Observed export or LUN/WWID identity"),
    Field("protocol", "Observed protocol: NFS, iSCSI or FC"),
    Field("host_identity", "Observed host/client/initiator identity"),
    Field("connected", "Native managed connection/session established?", "bool"),
    Field("authorized", "Effective access/identity mapping verified?", "bool"),
    Field("paths_match", "Observed usable paths match qualified policy?", "bool"),
    Field(
        "connection",
        "NFS managed mount, iSCSI portal/session, or FC HBA/device evidence",
    ),
    Field("paths", "Current paths and stable identity evidence"),
    Field("domain", "Observed intended domain identity"),
)

PROTOCOL_FIELDS = {
    "NFS": (
        Field("server_export", "Observed server/export identity"),
        Field("nfs_version", "Qualified and observed NFS version"),
        Field("identity_mapping", "Effective export client / UID:GID mapping policy"),
    ),
    "iSCSI": (
        Field("portal", "Observed target portal(s)"),
        Field("target_iqn", "Observed target IQN"),
        Field("initiator_iqn", "Observed host initiator IQN"),
        Field("lun_wwid", "Assigned LUN / stable WWID"),
    ),
    "FC": (
        Field("hba_wwpn", "Observed connected host HBA WWPN(s)"),
        Field("lun_wwid", "Observed assigned LUN / stable WWID"),
        Field("presentation", "Observed zoning/masking and host presentation"),
    ),
}


def specs(
    plan: dict, stage: str, target: str, resource: str = ""
) -> dict[str, tuple[Field, ...]]:
    """Exact permitted observation keys for a selected stage binding."""
    if stage not in STAGES or target not in {x["id"] for x in plan["targets"]}:
        return {}
    topology = plan["topology"]
    if stage == "engine-deploy" and (topology != "standalone" or target != "engine"):
        return {}
    if stage == "she-first-deploy" and (topology != "she" or target != "host01"):
        return {}
    if stage in (
        "host-enroll",
        "storage-attach",
        "host-storage-complete",
    ) and target not in ("host01", "host02"):
        return {}
    if stage == "host-enroll" and topology == "she" and target == "host01":
        return {}
    if stage == "storage-attach":
        if resource != "vm-data":
            return {}
    elif resource:
        return {}
    result = {}
    fields = SOFTWARE + (APPLIANCE if stage == "she-first-deploy" else ())
    if stage == "engine-deploy" and any(
        t["id"] == target and t["os_major"] == "8" for t in plan["targets"]
    ):
        fields += (
            Field(
                "kernel_prepared_at",
                "Kernel preparation transaction time before reboot (separate OL8 Engine install)",
                "time",
                False,
            ),
            Field(
                "engine_install_state",
                "Engine package transaction state",
                "install_state",
                False,
            ),
        )
    if stage == "she-first-deploy":
        fields += (
            Field(
                "kernel_prepared_at",
                "UEK preparation transaction time before bootstrap reboot",
                "time",
                False,
            ),
            Field(
                "engine_install_state",
                "Bootstrap tool/appliance transaction state",
                "install_state",
                False,
            ),
        )
    if (
        topology == "she"
        and target == "host01"
        and stage in ("storage-attach", "host-storage-complete")
    ):
        fields += (
            Field(
                "kernel_prepared_at",
                "Original kernel preparation transaction time",
                "time",
                False,
            ),
        )
    result[f"{stage}|P01|{target}||software"] = fields
    deps = DEPENDENCIES
    if stage != "host-enroll" and target != "engine":
        deps += CLIENT
    if stage in ("host-enroll", "storage-attach", "host-storage-complete"):
        deps += ENGINE
        if topology == "she":
            deps += (
                Field(
                    "engine_domain",
                    "Observed existing Engine storage domain / resource identity",
                ),
            )
    if stage == "engine-deploy":
        deps += (Field("ipv6", "Manager IPv6 remains enabled?", "bool"),)
    if stage == "she-first-deploy":
        deps += (
            Field("extraction_gib", "Available appliance extraction GiB", "int"),
            Field(
                "extraction_access",
                "Effective extraction directory/ancestor access?",
                "bool",
            ),
        )
    result[f"{stage}|P02|{target}||dependencies"] = deps
    result[f"{stage}|P03|{target}||precheck"] = PRECHECK
    resources = (
        ["engine-storage"]
        if stage == "she-first-deploy"
        else (
            [resource]
            if stage == "storage-attach"
            else (
                [r["id"] for r in plan["resources"]]
                if stage == "host-storage-complete"
                else []
            )
        )
    )
    for rid in resources:
        protocol = next(r["protocol"] for r in plan["resources"] if r["id"] == rid)
        extra = PROTOCOL_FIELDS.get(protocol, ())
        prepare = (
            PREPARE
            if protocol == "FC" and stage == "she-first-deploy"
            else tuple(f for f in PREPARE if f.name != "fresh")
        )
        result[f"{stage}|P04|{target}|{rid}|prepare"] = prepare + extra
        if stage == "host-storage-complete":
            result[f"{stage}|P04|{target}|{rid}|access"] = ACCESS + extra
    return result


def all_specs(plan: dict) -> dict[str, tuple[Field, ...]]:
    result = {}
    for stage in STAGES:
        for target in (t["id"] for t in plan["targets"]):
            result.update(
                specs(
                    plan, stage, target, "vm-data" if stage == "storage-attach" else ""
                )
            )
    return result


def preparation_card(stage: str) -> dict:
    """Small reusable cards link to the complete, independently usable walkthrough."""
    source = {
        "engine-deploy": "S04",
        "she-first-deploy": "S12",
        "host-enroll": "S05",
        "storage-attach": "S11",
        "host-storage-complete": "S11",
    }[stage]
    return {
        "purpose": STAGES[stage],
        "target": "The selected node/resource only; administrator uses approved native access.",
        "inputs": "Current A dependencies, qualified exact software/content profile, console access and named resource owners.",
        "action": {
            "engine-deploy": "Review repositories, kernel/reboot and vendor precheck; install the qualified Engine packages. OL9 package/precheck order remains unresolved.",
            "she-first-deploy": "Review host preparation and precheck before deployment-tool/appliance installation; qualify extraction access and dedicated Engine-storage prerequisites.",
            "host-enroll": "Prepare the named KVM host and precheck; inspect the actual Engine/cluster. Additional SHE uses the existing Engine domain.",
            "storage-attach": "Review clients/accounts and assigned resource prerequisites before the native Manager attachment workflow. That workflow establishes managed storage connections.",
            "host-storage-complete": "After native attachment, inspect each host's own connection, authorization, stable resource/domain identity and qualified paths.",
        }[stage],
        "effects": "Package, reboot, enrollment and attachment actions can change host state and interrupt access. The notebook records supplied evidence only and runs none of them.",
        "expected": "Observed values must match the qualified profile and stage. Pending operation-created access is not PASS; actual later host/resource verification is mandatory.",
        "stop": "Stop on unknown ownership, unsupported combinations, failed requirements or unreviewed warnings. Preserve partial/failed action evidence and involve the responsible OS, storage or security owner; no blanket rerun or rollback is implied.",
        "resume": "After an approved correction, collect fresh affected observations and reconcile original precheck receipts without changing their timestamps.",
        "source": SOURCES[source],
        "walkthrough": "../docs/NATIVE_PREPARATION.md",
    }


def rpm_compare(left: str, right: str) -> int:
    """Compare valid ASCII RPM EVRs, including epoch, numeric runs, ~ and ^.

    Semantics: https://rpm.org/docs/6.0.x/man/rpm-version.7 .
    Invalid/ambiguous labels are rejected rather than loosely coerced.
    """

    def evr(value):
        if (
            not isinstance(value, str)
            or len(value) > 1000
            or not re.fullmatch(
                r"(?:\d+:)?[A-Za-z0-9._+~^]+(?:-[A-Za-z0-9._+~^]+)?", value
            )
        ):
            raise ValueError("Use a valid RPM epoch:version-release label.")
        epoch, _, rest = value.partition(":")
        epoch, rest = (int(epoch), rest) if rest else (0, value)
        version, _, release = rest.partition("-")
        return epoch, version, release

    def compare(a, b):
        a = re.findall(r"[0-9]+|[A-Za-z]+|[~^]", a)
        b = re.findall(r"[0-9]+|[A-Za-z]+|[~^]", b)
        while a or b:
            x, y = a[0] if a else "", b[0] if b else ""
            if x == "~" or y == "~":
                if x != y:
                    return -1 if x == "~" else 1
            elif x == "^" or y == "^":
                if x != y:
                    if not x or not y:
                        return -1 if not x else 1
                    return -1 if x == "^" else 1
            elif not x or not y:
                return -1 if not x else 1
            elif x.isdigit() != y.isdigit():
                return 1 if x.isdigit() else -1
            else:
                xv, yv = (int(x), int(y)) if x.isdigit() else (x, y)
                if xv != yv:
                    return (xv > yv) - (xv < yv)
            if a:
                a.pop(0)
            if b:
                b.pop(0)
        return 0

    a, b = evr(left), evr(right)
    return (a[0] > b[0]) - (a[0] < b[0]) or compare(a[1], b[1]) or compare(a[2], b[2])
