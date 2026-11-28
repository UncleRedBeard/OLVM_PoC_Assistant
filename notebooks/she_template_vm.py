"""Identity, capacity and guest evidence for a two-host NFS SHE continuation."""

import ipaddress
import re
from pathlib import PurePosixPath

from preparation_model import require
from readiness_model import canonical_fqdn, stamp
from template_vm_assessment import block_device_path
from template_vm_catalog import MARKER_SHA256

ROLES = ("host01", "host02")


def protected_addresses(storage):
    choices = storage.base.choices
    addresses = set()
    for key in ("engine_address", "host01_address", "host02_address"):
        try:
            addresses.add(ipaddress.ip_address(choices.get(key)))
        except ValueError:
            raise ValueError(
                "Verify the Manager and both host addresses in the deployment record."
            ) from None
    return addresses


def validate_guest_plan(plan, storage):
    guest = plan["guest"]
    protected = {canonical_fqdn(t["fqdn"]) for t in storage.base.plan["targets"]}
    require(
        canonical_fqdn(guest["hostname"]) not in protected,
        "Choose a test guest hostname distinct from the Manager VM and both physical hosts.",
    )
    artifact = plan["artifact"]
    require(
        artifact["filename"].lower().endswith(".ova")
        and PurePosixPath(artifact["staging_path"]).name == artifact["filename"],
        "Select the full path of the same named Oracle OVA on the staging host.",
    )
    isolation = guest["network_isolation"]
    if isolation is not None:
        mgmt = storage.base.choices["network"]
        require(
            isolation["vm_network_id"] == plan["context"]["network_id"]
            and isolation["management_network"] == mgmt
            and storage.plan["network"]["name"].casefold() != mgmt.casefold()
            and isolation["guest_routing_domain"].strip().casefold()
            != isolation["management_routing_domain"].strip().casefold(),
            "Verify the distinct VM network and independent routing domains with the network owner.",
        )
    else:
        addressing = guest["addressing"]
        assigned = [ipaddress.ip_interface(addr).ip for addr in addressing["cidrs"]]
        if constraints := addressing["dhcp_constraints"]:
            if reserved := constraints["reserved_ip"]:
                assigned.append(ipaddress.ip_address(reserved))
        require(
            not protected_addresses(storage).intersection(assigned),
            "Guest address conflicts with the Manager or a KVM host. Choose an unused address or qualify an isolated network.",
        )
    marker = guest["marker"]
    if marker["kind"] == "worked-marker":
        require(
            guest["probe_bytes"] == 23 and marker["expected_sha256"] == MARKER_SHA256,
            "Use 23 bytes and the published worked-marker SHA-256, or select a qualified custom marker.",
        )
    else:
        require(
            bool(marker["qualification_ref"]),
            "Identify the independent source for the custom marker size and SHA-256.",
        )


def evidence_gap(session, row):
    v, check = row["values"], row["check"]
    ctx, guest = session.plan["context"], session.plan["guest"]
    if check == "TV02":
        owner = v["manager_owner"]
        safety = session.base.observations.get("SN04", {}).get("values") or {}
        sizing = (
            session.base.base.b.observations.get(
                "she-first-deploy|P01|host01||software", {}
            ).get("values")
            or {}
        )
        retained_gib = sizing.get("guest_ram")
        if (
            not retained_gib
            or v["manager_memory_bytes"] < retained_gib * 1024**3
            or any(safety.get(role + "_owner") != owner for role in ROLES)
        ):
            return "Compare current Manager allocation and both HA owner views with preparation and storage evidence."
        for role, host in zip(ROLES, ctx["host_ids"], strict=True):
            minimum = session.plan["sizing"]["memory_bytes"] + (
                v["manager_memory_bytes"] if role != owner else 0
            )
            if v["capacity"]["host_required_memory_bytes"][host] < minimum:
                return (
                    role
                    + " budget must cover the test VM and the Manager failover reserve on its peer."
                )
        if v["stopped_label"].strip().casefold() not in {
            "down",
            "stopped",
            "powered off",
        } or v["running_label"].strip().casefold() not in {
            "up",
            "running",
            "powered on",
        }:
            return "Qualify distinct stopped and running states from the installed Manager."
    if check == "TV03" and (
        v["template_id"] == ctx["she_engine_vm_id"]
        or v["network_id"] != ctx["network_id"]
        or v["profile_id"] != ctx["vnic_profile_id"]
    ):
        return "Verify the registered template and its VM network and profile."
    if check == "TV04" and session.current("TV03"):
        template_disks = {
            disk["disk_id"]
            for disk in (session.current("TV03")["values"] or {}).get("disks", [])
        }
        if any(disk["disk_id"] in template_disks for disk in v["disks"]):
            return "Verify the distinct test VM disk against its creation task."
    if check == "TV06" and (
        not block_device_path(v["device"])
        or not v["device_is_block"]
        or v["filesystem_type"].strip().lower()
        in {"devtmpfs", "tmpfs", "ramfs", "overlay", "proc", "sysfs"}
        or not re.fullmatch(r"[0-9]+:[0-9]+", v["device_maj_min"])
        or v["device_maj_min"] != v["mount_maj_min"]
    ):
        return "Match the guest block device or its alias to the mounted disk-backed filesystem by MAJ:MIN."
    if check == "TV07" and v["expected_digest"] != guest["marker"]["expected_sha256"]:
        return "The expected and readback digests must match the independently qualified marker."
    if check == "TV08" and guest["network_isolation"] is None:
        if any(
            ipaddress.ip_interface(addr).ip in protected_addresses(session.base)
            for addr in v["addresses"]
        ):
            return "The observed guest address is already in use by the Manager or a KVM host."
    if check == "TV10":
        capacity = session.current("TV02")
        if (
            not capacity
            or (capacity["values"] or {}).get("manager_owner") != v["host01"]["owner"]
        ):
            return "The observed Manager owner must match the capacity review. Renew the two-host storage and capacity evidence after an ownership change."
        for role in ROLES:
            report = v[role]
            if not (
                canonical_fqdn(report["client_fqdn"])
                == canonical_fqdn(session.base.plan["hosts"][role]["fqdn"])
                and report["portal_state"] == "Up"
                and report["manager_vm_id"] == ctx["she_engine_vm_id"]
                and report["engine_domain_id"] == ctx["she_domain_id"]
                and report["healthy_current"]
                and not report["global_maintenance"]
                and not report["local_maintenance"]
                and report["owner"] == v["host01"]["owner"]
                and stamp(v["ended_at"])
                <= stamp(report["collected_at"])
                <= stamp(row["observed_at"])
            ):
                return (
                    role
                    + " must independently confirm Up and one current, healthy Manager after the guest probe."
                )
    return ""
