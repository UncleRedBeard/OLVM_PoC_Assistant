"""Explicit synthetic examples; no host access or real qualification."""

from copy import deepcopy
from datetime import timedelta
from deployment_catalog import engine_target
from deployment_model import DeploymentSession
from preparation_model import synthetic_preparation, fill_synthetic_stage
from readiness_model import utcnow


def practice_choices():
    return dict(
        engine_address="192.0.2.10",
        auth_mode="Keycloak",
        ca_identity="synthetic-ca",
        dc_name="Default",
        dc_id="sample-dc",
        cluster_name="Default",
        cluster_id="sample-cluster",
        cpu="synthetic-x86_64",
        compatibility="4.7",
        network="ovirtmgmt",
        placement_mode="existing",
        engine_id="sample-engine",
        host01_address="192.0.2.11",
        host02_address="192.0.2.12",
        host01_id="sample-manager-host01",
        host02_id="sample-manager-host02",
        host01_agent="synthetic-vdsm",
        host02_agent="synthetic-vdsm",
        domain_id="sample-engine-domain",
    )


def refresh_preparation(s, stage, target, at):
    b = deepcopy(s.b)
    b.select_stage(
        stage,
        target,
        role=(
            "additional SHE"
            if s.plan["topology"] == "she" and stage == "host-enroll"
            else "ordinary KVM"
        ),
    )
    previous = deepcopy(b.observations)
    fill_synthetic_stage(b, at)
    # Recollection is not another install/reboot. Preserve these physical facts
    # while the fixture supplies fresh observation/entry timestamps.
    for key, row in b.observations.items():
        if key in previous:
            for field in ("installed_at", "boot_at"):
                if field in row["values"]:
                    row["values"][field] = previous[key]["values"][field]
    s.sync_b(b, "synthetic", at)


def practice_values(s, key):
    check, target = key.split("|")
    c = s.choices
    if check == "E01":
        fqdn = next(t["fqdn"] for t in s.plan["targets"] if t["id"] == target)
        return dict(
            fqdn=fqdn,
            address=c["engine_address"],
            engine_id=c["engine_id"],
            build="4.5.5-1.71",
            os_version="8.10",
            service="active",
            portal="https://" + fqdn + "/ovirt-engine/",
            auth_mode=c["auth_mode"],
            ca_identity=c["ca_identity"],
            trust_verified=True,
        )
    if check == "E02":
        return dict(
            {
                k: c[k]
                for k in (
                    "dc_id",
                    "dc_name",
                    "cluster_id",
                    "cluster_name",
                    "cpu",
                    "compatibility",
                    "network",
                )
            },
            dc_state="Up" if s.plan["topology"] == "she" else "Uninitialized",
            storage_pending=s.plan["topology"] == "standalone",
        )
    if check == "E03":
        fqdn = next(t["fqdn"] for t in s.plan["targets"] if t["id"] == target)
        return dict(
            manager_host_id=c[target + "_id"],
            fqdn=fqdn,
            address=c[target + "_address"],
            os_version="8.10",
            kernel=s.b.profiles[target]["kernel"],
            agent_build=c[target + "_agent"],
            cluster_id=c["cluster_id"],
            status="Up",
            management_verified=True,
        )
    if check == "E04":
        refs = {
            sub: next(
                o["id"]
                for o in reversed(list(s.b.observations.values()))
                if o["key"].split("|")[1:] == ["P04", target, "engine-storage", sub]
            )
            for sub in ("prepare", "access")
        }
        return dict(
            vm_id=c["engine_id"],
            domain_id=c["domain_id"],
            identity=next(
                r["identity"]
                for r in s.plan["resources"]
                if r["id"] == "engine-storage"
            ),
            p04_prepare=refs["prepare"],
            p04_access=refs["access"],
            detected=True,
        )
    return dict(
        participant_ids=[c["host01_id"], c["host02_id"]],
        owner="host01",
        engine_id=c["engine_id"],
        domain_id=c["domain_id"],
        health="healthy",
        role=True,
        fresh=True,
        local_maintenance=False,
        global_maintenance=False,
    )


def observe_practice(s, key, at):
    action = s._last_action(*s.expected_action(key))
    return s.submit(
        key,
        practice_values(s, key),
        at.isoformat(),
        action["id"],
        "synthetic",
        "PASS",
        "Synthetic reviewer",
        "Synthetic supplied evidence; no target inspected",
        "Synthetic native observation",
        at,
    )


def complete_practice(topology, now=None, protocol="NFS"):
    at = now or utcnow()
    s = DeploymentSession.from_b(synthetic_preparation(topology, at, protocol), at)
    s.configure_choices(practice_choices(), "synthetic", at)

    def action(name, target):
        nonlocal at
        receipt = s.capture_review(
            name,
            target,
            "Synthetic reviewer",
            "Practice-only qualified review",
            "synthetic",
            at,
        )
        start = at
        at += timedelta(seconds=1)
        s.record_action(
            name,
            target,
            receipt,
            "completed",
            start.isoformat(),
            at.isoformat(),
            "Synthetic " + target,
            "Synthetic completion only; no target action",
            "synthetic",
            at,
        )
        at += timedelta(seconds=1)

    action(
        "standalone-setup" if topology == "standalone" else "first-she",
        "engine" if topology == "standalone" else "host01",
    )
    observe_practice(s, "E01|" + engine_target(s.plan), at)
    observe_practice(s, "E02|placement", at)
    if topology == "she":
        observe_practice(s, "E03|host01", at)
        refresh_preparation(s, "host-storage-complete", "host01", at)
        observe_practice(s, "E04|host01", at)
    for host in (["host01", "host02"] if topology == "standalone" else ["host02"]):
        refresh_preparation(s, "host-enroll", host, at)
        action("host-enroll", host)
        observe_practice(s, "E03|" + host, at)
    if topology == "she":
        for host in ("host01", "host02"):
            refresh_preparation(s, "host-storage-complete", host, at)
            observe_practice(s, "E04|" + host, at)
        for host in ("host01", "host02"):
            observe_practice(s, "E05|" + host, at)
    else:
        refresh_preparation(s, "host-storage-complete", "host02", at)
    return s, at
