"""Explicit synthetic storage/network fixtures; no live qualification."""

from copy import deepcopy
from datetime import timedelta
from deployment_practice import complete_practice
from preparation_model import fill_synthetic_stage
from storage_network_model import StorageNetworkSession
from storage_network_catalog import (
    HOSTS,
    CHECKS,
    P04_KEYS,
    expected,
    protocol_values,
    affected,
)
from readiness_model import utcnow


def practice_plan(d):
    c = d.choices
    resource = next(r for r in d.plan["resources"] if r["id"] == "vm-data")
    network = dict(
        plan_id="network-plan",
        mode="existing",
        network_id="practice-network",
        name="PoC",
        dc_id=c["dc_id"],
        cluster_id=c["cluster_id"],
        vm_role=True,
        vlan=None,
        mtu=1500,
        required=False,
        default_route=False,
        physical_ref="Synthetic switch qualification",
    )
    plan = dict(
        topology=d.plan["topology"],
        engine_id=c["engine_id"],
        dc_id=c["dc_id"],
        cluster_id=c["cluster_id"],
        hosts={
            h: dict(
                id=c[h + "_id"],
                fqdn=next(t["fqdn"] for t in d.plan["targets"] if t["id"] == h),
            )
            for h in HOSTS
        },
        storage=dict(
            plan_id="storage-plan",
            mode="new",
            resource_id=resource["id"],
            protocol=resource["protocol"],
            name="PoC data",
            domain_id="practice-data-domain",
            dc_id=c["dc_id"],
            operation_host="host01",
            identity=resource["identity"],
            allocation_ref="Synthetic allocation",
            unused_authorized=True,
            server="storage.example.test",
            export="/data",
            portals=[],
            iqn="",
            luns=[],
            engine_iqn="",
        ),
        network=network,
        profile=dict(
            plan_id="profile-plan",
            mode="existing",
            profile_id="practice-profile",
            network_id=network["network_id"],
            policy_ref="Synthetic profile policy",
        ),
        mappings={
            h: dict(
                host_id=c[h + "_id"],
                network_id=network["network_id"],
                nic="eth1",
                members=[],
                mode="",
                vlan=None,
                mtu=1500,
                addressing="none",
                management_interface="eth0",
                management_route="192.0.2.1",
                procedure_ref="Synthetic console and procedure",
                maintenance_required=True,
                maintenance_ref="Synthetic maintenance",
                engine_capacity_ref="Synthetic capacity",
                hba_assignment="Synthetic " + h + " HBA",
            )
            for h in HOSTS
        },
        qualification=dict(
            build_ref="Synthetic exact build",
            storage_ref="Synthetic storage procedure",
            network_ref="Synthetic network procedure",
            recovery_owner="Synthetic SC",
        ),
    )
    if resource["protocol"] != "NFS":
        plan["storage"].update(server="", export="", luns=["synthetic-vm-lun"])
    if resource["protocol"] == "iSCSI":
        plan["storage"].update(
            portals=["192.0.2.20:3260"],
            iqn=resource["target"],
            engine_iqn=next(
                (
                    r["target"]
                    for r in d.plan["resources"]
                    if r["id"] == "engine-storage"
                ),
                "",
            ),
        )
    return plan


def start_practice(topology="standalone", now=None, protocol="NFS"):
    now = now or utcnow()
    d, at = complete_practice(topology, now, protocol)
    plan = practice_plan(d)
    # Supply both hosts' pre-attachment preparation without a native attach event.
    b = deepcopy(d.b)
    for h in HOSTS:
        b.select_stage("storage-attach", h, "vm-data")
        previous = deepcopy(b.observations)
        fill_synthetic_stage(b, at)
        for k, row in b.observations.items():
            if k in previous:
                for f in ("installed_at", "boot_at"):
                    if f in row["values"]:
                        row["values"][f] = previous[k]["values"][f]
            if k.startswith("storage-attach|P04|" + h + "|vm-data"):
                row["values"].update(protocol_values(plan, h))
    for k, row in b.observations.items():
        if "|P04|" in k and "|engine-storage|" in k:
            if protocol == "NFS":
                row["values"]["server_export"] = "storage.example.test:/engine"
            else:
                row["values"]["lun_wwid"] = "synthetic-engine-lun"
                if protocol == "iSCSI":
                    row["values"]["target_iqn"] = next(
                        r["target"]
                        for r in b.plan["resources"]
                        if r["id"] == "engine-storage"
                    )
    d.sync_b(b, "synthetic", at)
    # Refresh deployed state after the preparation reconciliation using existing fixture helper.
    from deployment_practice import observe_practice
    from deployment_catalog import bindings

    for k in bindings(d.plan):
        observe_practice(d, k, at)
    s = StorageNetworkSession.from_deployment(d, at)
    s.configure(plan, "synthetic", at)
    return s, at


def values(s, key, at, manager_owner="host01"):
    if key in P04_KEYS:
        _, host, part = key.split("|")
        b = deepcopy(s.base.b)
        b.select_stage("host-storage-complete", host)
        fill_synthetic_stage(b, at)
        row = deepcopy(
            b.observations[f"host-storage-complete|P04|{host}|vm-data|{part}"]["values"]
        )
        row.update(protocol_values(s.plan, host))
        if part == "access":
            row["domain"] = s.plan["storage"]["domain_id"]
        return row
    v = expected(s.plan, key)
    if key == "SN04" and s.she_host_walkthrough():
        for host in HOSTS:
            v.update(
                {
                    host + "_" + k: value
                    for k, value in dict(
                        client_fqdn=s.plan["hosts"][host]["fqdn"],
                        owner=manager_owner,
                        vm_id=s.plan["engine_id"],
                        engine_domain_id=s.base.choices["domain_id"],
                        healthy_current=True,
                        eligible_capacity=True,
                        local_maintenance=False,
                        global_maintenance=False,
                        ha_time=at.isoformat(),
                    ).items()
                }
            )
    if key in ("SN02", "SN03"):
        host = "host01" if key == "SN02" else "host02"
        for part in ("prepare", "access"):
            v[part + "_ref"] = s.observations[f"P04|{host}|{part}"]["id"]
    return v


def observe(s, key, at, manager_owner="host01"):
    action_id = next(
        (
            a["id"]
            for a in reversed(list(s.actions.values()))
            if key in affected(a["action"], a["host"])
        ),
        "",
    )
    return s.submit(
        key,
        values(s, key, at, manager_owner),
        at.isoformat(),
        "synthetic",
        "Synthetic reviewer",
        "Practice only",
        "Synthetic supplied observation",
        at,
        action_id=action_id,
    )


def complete_storage_practice(
    topology="standalone", now=None, protocol="NFS", *, manager_owner="host01"
):
    s, at = start_practice(topology, now, protocol)
    plan = deepcopy(s.plan)
    plan["storage"]["mode"] = "existing"
    s.configure(plan, "synthetic", at)
    for key in ("SN01", *P04_KEYS):
        observe(s, key, at)
    s.existing_state(
        "Synthetic qualified existing-state inspection",
        "Practice without fabricated creation",
        "synthetic",
        at,
    )
    for key in CHECKS:
        if key != "SN01":
            observe(s, key, at, manager_owner)
    return s, at


def effects(at, attached=False, network=False):
    return {
        k: dict(
            state="observed" if yes else "unknown",
            at=at.isoformat() if yes else "",
            reference="Synthetic effect" if yes else "",
        )
        for k, yes in dict(
            created=attached, attached=attached, active=attached, network=network
        ).items()
    }
