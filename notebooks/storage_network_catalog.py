"""Typed, bounded host-side storage/network intent and observations."""

from copy import deepcopy
from preparation_model import canonical_export, require, bounded_text
from preparation_catalog import ORIGINS

RULESET = "olvm-storage-network-2026-11-19.1"
SHE_NFS_RULESET = "olvm-she-nfs-network-2026-11-28.1"
SOURCES = {
    "id": "oracle-2026-11-19-storage-network-1",
    "references": ["S07", "S11", "S26", "S32", "S33", "S34", "S35", "S36", "S37"],
}
HOSTS = ("host01", "host02")
CHECKS = tuple(f"SN{i:02}" for i in range(1, 11))
P04_KEYS = tuple(f"P04|{h}|{part}" for h in HOSTS for part in ("prepare", "access"))
KEYS = CHECKS + P04_KEYS
PENDING = (
    "Oracle Linux template import",
    "Test VM creation and VM I/O",
    "Guest connectivity before/after migration",
    "Live migration",
    "Planned host-maintenance demonstration",
    "Prerequisite-check and installation scripts",
)
ACTIONS = {
    "domain-create": "Storage → Domains → New: qualified unused backing, one operation host. Record actual created/attached/active effects separately; then verify both hosts.",
    "domain-attach": "Use the qualified installed-build/state-specific attachment procedure for the exact domain. Verify effective attachment and both host paths afterward.",
    "domain-activate": "Use a qualified activation procedure on a known attached domain. Activation does not establish attachment or access.",
    "network-define": "Network → Networks → New: review VM role, physical plan, VLAN and MTU; preserve management access.",
    "cluster-network-assign": "Qualify the cluster assignment and Required/default-route policy before changing it; protect peer and Engine availability.",
    "profile-configure": "Inspect or configure the intended vNIC profile under the qualified procedure. Match network ID and policy, not name alone.",
    "host-network-apply": "On one qualified host, Setup Host Networks under the documented maintenance/console procedure. Verify actual mapping, synchronization, persistence and management/storage afterward.",
    "host-network-sync": "Use the qualified synchronization procedure; a successful dialog is not effective-state proof.",
    "host-network-persist": "Use the installed-build persistence procedure; independently verify the saved mapping and operational return.",
}
LABELS = dict(
    zip(
        CHECKS,
        (
            "Data domain",
            "host01 storage access",
            "host02 storage access",
            "Operational placement",
            "Logical network and cluster",
            "vNIC profile",
            "host01 mapping",
            "host02 mapping",
            "host01 management/storage",
            "host02 management/storage",
        ),
    )
)


def exact(value, fields, label):
    require(
        isinstance(value, dict) and set(value) == set(fields),
        f"Invalid {label} fields.",
    )


def text(value, label, empty=False):
    require(
        bounded_text(value, 2000, empty) and (empty or bool(value.strip())),
        f"Invalid {label}.",
    )


def typed(values, schema, label):
    exact(values, schema, label)
    for name, kind in schema.items():
        value = values[name]
        if kind == str:
            text(value, name)
        elif kind == list:
            require(
                isinstance(value, list) and len(value) <= 32, f"Invalid {name} list."
            )
            for item in value:
                text(item, name)
            require(len(set(value)) == len(value), f"Duplicate {name}.")
        elif kind == "optional":
            text(value, name, True)
        elif kind == "vlan":
            require(
                value is None or type(value) is int and 1 <= value <= 4094,
                "VLAN must be untagged (null) or 1–4094.",
            )
        else:
            require(type(value) is kind, f"Invalid {name} type.")


STORAGE = dict(
    plan_id=str,
    mode=str,
    resource_id=str,
    protocol=str,
    name=str,
    domain_id="optional",
    dc_id=str,
    operation_host=str,
    identity=str,
    allocation_ref=str,
    unused_authorized=bool,
    server="optional",
    export="optional",
    portals=list,
    iqn="optional",
    luns=list,
    engine_iqn="optional",
)
NETWORK = dict(
    plan_id=str,
    mode=str,
    network_id="optional",
    name=str,
    dc_id=str,
    cluster_id=str,
    vm_role=bool,
    vlan="vlan",
    mtu=int,
    required=bool,
    default_route=bool,
    physical_ref=str,
)
PROFILE = dict(
    plan_id=str, mode=str, profile_id="optional", network_id="optional", policy_ref=str
)
MAPPING = dict(
    host_id=str,
    network_id="optional",
    nic=str,
    members=list,
    mode="optional",
    vlan="vlan",
    mtu=int,
    addressing=str,
    management_interface=str,
    management_route=str,
    procedure_ref=str,
    maintenance_required=bool,
    maintenance_ref=str,
    engine_capacity_ref=str,
    hba_assignment=str,
)
QUALIFICATION = dict(
    build_ref=str, storage_ref=str, network_ref=str, recovery_owner=str
)


def validate_plan(p, d):
    exact(
        p,
        (
            "topology",
            "engine_id",
            "dc_id",
            "cluster_id",
            "hosts",
            "storage",
            "network",
            "profile",
            "mappings",
            "qualification",
        ),
        "plan",
    )
    require(p["topology"] == d.plan["topology"], "Topology differs from deployment.")
    for key in ("engine_id", "dc_id", "cluster_id"):
        text(p[key], key)
        require(p[key] == d.choices[key], f"{key} differs from deployment.")
    exact(p["hosts"], HOSTS, "hosts")
    exact(p["mappings"], HOSTS, "mappings")
    for h in HOSTS:
        typed(p["hosts"][h], dict(id=str, fqdn=str), h)
        node = next(t for t in d.plan["targets"] if t["id"] == h)
        require(
            p["hosts"][h] == {"id": d.choices[h + "_id"], "fqdn": node["fqdn"]},
            "Host identity differs from deployment.",
        )
        typed(p["mappings"][h], MAPPING, h + " mapping")
        m = p["mappings"][h]
        require(
            m["host_id"] == p["hosts"][h]["id"]
            and m["network_id"] == p["network"]["network_id"],
            "Mapping identity mismatch.",
        )
        require(
            m["mtu"] == p["network"]["mtu"] and m["vlan"] == p["network"]["vlan"],
            "Mapping VLAN/MTU differs from network.",
        )
        require(
            bool(m["members"]) == bool(m["mode"]),
            "Bond members and mode must be specified together.",
        )
    typed(p["storage"], STORAGE, "storage")
    typed(p["network"], NETWORK, "network")
    typed(p["profile"], PROFILE, "profile")
    typed(p["qualification"], QUALIFICATION, "qualification")
    for obj, idkey in (
        (p["storage"], "domain_id"),
        (p["network"], "network_id"),
        (p["profile"], "profile_id"),
    ):
        require(obj["mode"] in ("new", "existing"), "Choose new or existing object.")
        require(
            obj["mode"] == "new" or bool(obj[idkey]),
            "Existing object requires its actual ID.",
        )
    require(
        len({p["storage"]["plan_id"], p["network"]["plan_id"], p["profile"]["plan_id"]})
        == 3,
        "Duplicate local object IDs.",
    )
    s, n = p["storage"], p["network"]
    for label, items in (("portal", s["portals"]), ("LUN", s["luns"])):
        require(
            all(not any(c.isspace() or c == "," for c in item) for item in items),
            "Each "
            + label
            + " must be one canonical token, without whitespace or delimiters.",
        )
    require(
        s["operation_host"] in HOSTS and s["protocol"] in ("NFS", "iSCSI", "FC"),
        "Unknown operation host/protocol.",
    )
    resource = next(
        (r for r in d.plan["resources"] if r["id"] == s["resource_id"]), None
    )
    require(
        resource
        and resource["id"] != "engine-storage"
        and resource["protocol"] == s["protocol"]
        and resource["identity"] == s["identity"],
        "VM-data binding differs from preparation.",
    )
    require(
        s["dc_id"] == n["dc_id"] == p["dc_id"] and n["cluster_id"] == p["cluster_id"],
        "Placement mismatch.",
    )
    require(
        p["profile"]["network_id"] == n["network_id"]
        and n["vm_role"]
        and 576 <= n["mtu"] <= 9216,
        "Invalid VM network/profile/MTU.",
    )
    if s["protocol"] == "NFS":
        require(
            bool(s["server"])
            and not any(c.isspace() for c in s["server"])
            and s["export"].startswith("/")
            and not (s["portals"] or s["iqn"] or s["luns"]),
            "NFS server/export required; conflicting block fields.",
        )
    elif s["protocol"] == "iSCSI":
        require(
            bool(s["portals"])
            and bool(s["iqn"])
            and bool(s["luns"])
            and not (s["server"] or s["export"]),
            "iSCSI portal/IQN/LUN required; conflicting fields.",
        )
        require(
            s["iqn"] == resource["target"],
            "VM-data IQN differs from upstream target assignment.",
        )
        if p["topology"] == "she":
            engine = next(r for r in d.plan["resources"] if r["id"] == "engine-storage")
            require(
                (engine["protocol"] != "iSCSI" and not s["engine_iqn"])
                or (
                    s["engine_iqn"] == engine["target"]
                    and bool(s["engine_iqn"])
                    and s["iqn"] != s["engine_iqn"]
                ),
                "SHE Engine iSCSI target must be separate.",
            )
    else:
        require(
            bool(s["luns"])
            and not (s["server"] or s["export"] or s["portals"] or s["iqn"]),
            "FC LUNs required; conflicting protocol fields.",
        )


FIELDS = {
    "SN01": dict(
        domain_id=str,
        resource_id=str,
        dc_id=str,
        identity=str,
        protocol=str,
        function=str,
        attached=bool,
        active=bool,
        task_state=str,
        allocation_ref=str,
        overlap=bool,
    ),
    "SN04": dict(
        dc_id=str,
        cluster_id=str,
        dc_state=str,
        host01_state=str,
        host02_state=str,
        cause=str,
        affected_hosts=list,
        sequence_ref=str,
        exit_condition=str,
        peer_available=bool,
        engine_available=bool,
        network_id="optional",
        maintenance_ref="optional",
        maintenance_observed_at="optional",
    ),
    "SN05": dict(
        network_id=str,
        dc_id=str,
        cluster_id=str,
        vm_role=bool,
        vlan="vlan",
        mtu=int,
        required=bool,
        default_route=bool,
        attached=bool,
    ),
    "SN06": dict(profile_id=str, network_id=str, policy_ref=str),
}
for key in ("SN02", "SN03"):
    FIELDS[key] = dict(
        host_id=str,
        resource_id=str,
        domain_id=str,
        identity=str,
        prepare_ref=str,
        access_ref=str,
    )
for key in ("SN07", "SN08"):
    FIELDS[key] = dict(
        host_id=str,
        network_id=str,
        nic=str,
        members=list,
        mode="optional",
        vlan="vlan",
        mtu=int,
        addressing=str,
        synchronized=bool,
        persistent=bool,
        operational=bool,
    )
for key in ("SN09", "SN10"):
    FIELDS[key] = dict(
        host_id=str,
        engine_id=str,
        management_interface=str,
        management_route=str,
        management=bool,
        console=bool,
        storage=bool,
        engine_storage=bool,
        peer_available=bool,
        engine_available=bool,
        recovery_ref=str,
    )


# Each reporter independently identifies the Manager and its dedicated storage.
SHE_HA_FIELDS = {
    f"{host}_{name}": kind
    for host in HOSTS
    for name, kind in (
        ("client_fqdn", str),
        ("owner", str),
        ("vm_id", str),
        ("engine_domain_id", str),
        ("healthy_current", bool),
        ("eligible_capacity", bool),
        ("local_maintenance", bool),
        ("global_maintenance", bool),
        ("ha_time", str),
    )
}


def affected(action, host):
    if action.startswith("domain-"):
        return ("SN01", "SN02", "SN03", "SN04", "SN09", "SN10", *P04_KEYS)
    if action.startswith("host-"):
        return (
            ("SN02", "SN04", "SN07", "SN09", "P04|host01|access")
            if host == "host01"
            else ("SN03", "SN04", "SN08", "SN10", "P04|host02|access")
        )
    return ("SN05", "SN06", "SN07", "SN08", "SN09", "SN10")


def prerequisites(action, host):
    """Dependency closure used by an immutable review, distinct from effects."""
    if action.startswith("domain-"):
        return ("SN01", "SN02", "SN03", "SN04", "SN09", "SN10", *P04_KEYS)
    if action.startswith("host-"):
        return (
            "SN01",
            "SN02",
            "SN03",
            "SN04",
            "SN05",
            "SN06",
            "SN09",
            "SN10",
            *P04_KEYS,
        ) + (("SN07",) if host == "host02" else ())
    return ("SN01", "SN02", "SN03", "SN04", *P04_KEYS)


def plan_changes(old, new):
    if old is None or any(
        old[k] != new[k]
        for k in ("topology", "engine_id", "dc_id", "cluster_id", "qualification")
    ):
        return KEYS
    keys = set()
    if old["storage"] != new["storage"]:
        keys.update(affected("domain-create", "host01"))
    if old["network"] != new["network"] or old["profile"] != new["profile"]:
        keys.update(affected("network-define", "host01"))
    for h in HOSTS:
        if (
            old["mappings"][h] != new["mappings"][h]
            or old["hosts"][h] != new["hosts"][h]
        ):
            keys.update(affected("host-network-apply", h))
            if (
                old["hosts"][h] != new["hosts"][h]
                or old["mappings"][h]["hba_assignment"]
                != new["mappings"][h]["hba_assignment"]
            ):
                keys.add(f"P04|{h}|prepare")
    return tuple(k for k in KEYS if k in keys)


def expected(plan, key):
    s, n = plan["storage"], plan["network"]
    if key == "SN01":
        return dict(
            domain_id=s["domain_id"],
            resource_id=s["resource_id"],
            dc_id=s["dc_id"],
            identity=s["identity"],
            protocol=s["protocol"],
            function="Data",
            attached=True,
            active=True,
            task_state="finished",
            allocation_ref=s["allocation_ref"],
            overlap=False,
        )
    if key == "SN04":
        return dict(
            dc_id=plan["dc_id"],
            cluster_id=plan["cluster_id"],
            dc_state="Up",
            host01_state="Up",
            host02_state="Up",
            cause="none",
            affected_hosts=[],
            sequence_ref="none",
            exit_condition="none",
            peer_available=True,
            engine_available=True,
            network_id="",
            maintenance_ref="",
            maintenance_observed_at="",
        )
    if key == "SN05":
        return {
            **{k: deepcopy(n[k]) for k in FIELDS[key] if k != "attached"},
            "attached": True,
        }
    if key == "SN06":
        return {k: plan["profile"][k] for k in FIELDS[key]}
    host = "host01" if key in ("SN02", "SN07", "SN09") else "host02"
    m = plan["mappings"][host]
    if key in ("SN02", "SN03"):
        return dict(
            host_id=m["host_id"],
            resource_id=s["resource_id"],
            domain_id=s["domain_id"],
            identity=s["identity"],
            prepare_ref="",
            access_ref="",
        )
    if key in ("SN07", "SN08"):
        return {
            **{k: deepcopy(m[k]) for k in FIELDS[key] if k in m},
            "synchronized": True,
            "persistent": True,
            "operational": True,
        }
    return dict(
        host_id=m["host_id"],
        engine_id=plan["engine_id"],
        management_interface=m["management_interface"],
        management_route=m["management_route"],
        management=True,
        console=True,
        storage=True,
        engine_storage=True,
        peer_available=True,
        engine_available=True,
        recovery_ref=m["procedure_ref"],
    )


def protocol_values(plan, host):
    s = plan["storage"]
    if s["protocol"] == "NFS":
        return {"server_export": s["server"].lower().rstrip(".") + ":" + s["export"]}
    if s["protocol"] == "iSCSI":
        return {
            "portal": ",".join(s["portals"]),
            "target_iqn": s["iqn"],
            "lun_wwid": ",".join(s["luns"]),
        }
    return {
        "hba_wwpn": plan["mappings"][host]["hba_assignment"],
        "lun_wwid": ",".join(s["luns"]),
    }


def canonical_protocol(field, value):
    if field == "server_export":
        return canonical_export(value)
    if field in ("portal", "lun_wwid"):
        require(isinstance(value, str), "Invalid protocol identity set.")
        parts = value.split(",")
        require(
            all(x and not any(c.isspace() for c in x) for x in parts)
            and len(parts) == len(set(parts)),
            "Protocol identity must contain distinct canonical tokens.",
        )
        return tuple(sorted(parts))
    return value
