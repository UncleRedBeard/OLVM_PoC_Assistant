"""Administrator-run observations for a two-host self-hosted Engine deployment."""

from datetime import timedelta, timezone
from html import escape
from ipaddress import ip_address

import standalone_field_help as fields
from standalone_guide import (
    PROTOCOL,
    commands,
    target_name,
    where,
)


def sample_sheet(now):
    now = now.astimezone(timezone.utc).replace(microsecond=0)
    return (
        "<h3>Two-node self-hosted Engine walkthrough</h3><p>Host01 creates one Manager VM on shared Engine storage. Host02 joins that same deployment. "
        "Start with two customer-provided Oracle Linux Minimal Install hosts, recovery consoles, verified SSH access, DNS/IP reservations, synchronized time, "
        "network/firewall approvals, qualified package content and a dedicated shared allocation accessible to both hosts.</p>"
        + fields.details(
            "Practice by hand · two-node SHE build sheet",
            "<p>Type these fictional values under Plan. Use synthetic evidence throughout practice. In a customer environment, use the site’s actual assignments.</p>"
            + fields.table(
                ("Role", "Stable inventory / reservation ID", "FQDN", "Management IP"),
                [
                    (r, "sample-" + r, r + ".example.test", "192.0.2." + ip)
                    for r, ip in (
                        ("host01", "11"),
                        ("host02", "12"),
                        ("engine-vm", "10"),
                    )
                ],
            )
            + "<p>Select OL major 8 for each row, UEK R7 for the two OL8.10 Minimal hosts. For the future Manager use its reservation ID and the qualified appliance guest OS. "
            "The deployed VM will receive a different, Manager-assigned UUID. The sample uses ovirtmgmt on enp1s0, 192.0.2.0/24, gateway 192.0.2.1 and site DNS 192.0.2.53.</p>"
            + fields.table(
                ("Plan field", "Practice entry"),
                (
                    (
                        "Qualified Engine package build / cluster compatibility",
                        "4.5.5-1.71 / 4.7",
                    ),
                    ("Security profile / appliance guest OS major", "standard / 8"),
                    (
                        "Appliance build / qualification reference",
                        "synthetic-OL8-appliance / Practice only: OL8.10 host and OL8.10 appliance, approved fictional manifest",
                    ),
                    ("engine-storage · NFS", "nfs01.example.test:/exports/olvm-engine"),
                    ("vm-data · NFS", "nfs01.example.test:/exports/olvm-vm-data"),
                    ("iSCSI target", "Leave empty for both NFS assignments."),
                ),
            )
            + "<p>Click <b>Apply plan changes</b>. Name the cycle SHE practice. Example start "
            + escape((now - timedelta(minutes=5)).isoformat())
            + " and expiry "
            + escape((now + timedelta(hours=4)).isoformat())
            + ". Click <b>Apply verification cycle</b>. Under <b>2 · Checks → Plan, identity and access → R01</b>, verify the synthetic origin. Match both physical identities and the distinct Manager reservation. Enter Yes, actual time, PASS, reviewer and your reason. Click <b>Record and evaluate</b>. Repeat the host checks separately. The Engine VM becomes available for sign-in after deployment.</p>",
        )
    )


def readiness(plan, key):
    code, role, resource = key.split("|")
    if role != "plan" and not target_name(plan, role):
        return "<p>Apply this target’s confirmed FQDN in Plan before using these instructions.</p>"
    if code == "R20":
        return (
            where(plan, "host01")
            + commands("dnf --showduplicates list ovirt-engine-appliance")
            + "<p>Read the candidate version, release, architecture and repository alongside the content owner’s appliance manifest. In Appliance record the exact RPM, verified source, guest release and included Engine. In Resources copy the qualified guest vCPU, RAM and disk allocation. S06 lists variants for different guests on the same host. Apply the same-release S07 prerequisite for this route. A filename alone cannot verify the guest contents.</p>"
        )
    if code == "R21":
        fqdn = target_name(plan, "engine-vm")
        if not fqdn:
            return "<p>Apply the reserved Engine VM FQDN in Plan first.</p>"
        return (
            "<p><b>On host01, then host02</b>, query DNS for the planned guest from each host’s network. Confirm the reservation in IPAM and reachability of the site’s required same-subnet test address.</p>"
            + commands(
                f"dig +short {fqdn} A\ndig +short {fqdn} AAAA\nread -r -p 'Reserved Manager IP: ' addr\ndig +short -x \"$addr\""
            )
            + "<p>From each physical host verify the site-approved same-subnet gateway or test IP. Match the source NIC and preferred source in the route, then confirm replies using the approved test method.</p>"
            + commands(
                'read -r -p "Approved same-subnet gateway/test IP: " gateway\nip route get "$gateway"\nping -c 3 "$gateway"'
            )
            + "<p>If ICMP is restricted use a qualified permitted check. Record both actual results in the R21 rationale. Enter the guest FQDN and compare its A/AAAA and PTR records with the reservation. For DHCP verify the reserved MAC with the DHCP owner. Record both viewpoints and actual collection time. Reserve portal and service verification for E01.</p>"
        )
    if code == "R23":
        return (
            where(plan, role)
            + commands("df -B1 --output=target,avail /var/tmp\nnamei -l /var/tmp")
            + "<p>Enter /var/tmp or the approved alternate extraction directory. Divide the Avail bytes for that filesystem by 1073741824 to obtain free GiB. Verify effective access at P02 when the service account exists.</p>"
        )
    if code == "R22":
        storage = next(r for r in plan["resources"] if r["id"] == resource)
        cmd, detail = PROTOCOL.get(
            storage["protocol"],
            ("", "Confirm the protocol and assignment with the storage owner."),
        )
        return (
            where(plan, role)
            + "<p>Inspect the dedicated Engine assignment <b>"
            + escape(storage["identity"])
            + "</b> for this physical host.</p>"
            + (commands(cmd) if cmd else "")
            + "<p>"
            + detail
            + "</p>"
            + "<p>Obtain usable GiB, client grant and assignment from the owner. Verify independent allocation from VM-data, dedicated target for iSCSI, or fresh unused LUN for first-deploy FC. In the rationale record this host’s route or fabric and ownership evidence. Managed attachment is verified after the wizard.</p>"
        )
    return ""


READY_FIELDS = {
    "appliance": "Enter the exact candidate RPM, repository and content-owner reference identifying the included guest OS and Engine.",
    "resources": "Enter the approved vCPU count, RAM and virtual disk in GiB from the inspected appliance and capacity sheet.",
    "qualified": "Confirm only when both hosts, appliance and planned guest match the reviewed versions.",
    "fqdn": "Copy the reserved engine-vm FQDN and compare the PTR answer from each host.",
    "dns_ok": "Compare both hosts’ A/AAAA and PTR answers with the distinct reservation.",
    "address_ok": "Match the reserved static IP/subnet or the DHCP MAC binding to the planned management network.",
    "capacity_gib": "Enter usable dedicated Engine space from the owner in GiB, separately from VM-data.",
    "assignment": "Record the dedicated export or LUN, this client, effective policy, route or fabric and source record.",
    "isolated": "Compare the two allocation IDs and their consumers. For iSCSI compare the target IQNs too.",
    "fresh_lun": "For initial FC have the storage owner verify a new unused LUN. Leave inapplicable for NFS and iSCSI.",
    "infrastructure_ok": "Confirm assignment, policy and path preparation for this host from its own evidence.",
    "path": "Copy the planned extraction directory, e.g. /var/tmp.",
    "free_gib": "Divide available bytes reported by df for the extraction filesystem by 1073741824.",
}

APPLIANCE_FIELDS = {
    "appliance": "Copy the exact qualified appliance RPM identity, including version, release and architecture.",
    "guest_os": "Copy the included guest major.minor from the verified appliance content record.",
    "guest_build": "Copy the included ovirt-engine version-release from that record.",
    "guest_cpu": "Enter approved guest vCPUs as a whole number.",
    "guest_ram": "Enter approved guest RAM in GiB.",
    "guest_disk": "Enter approved guest virtual disk size in GiB. The dedicated domain capacity is a separate value.",
}
PROFILE = fields.PROFILE | APPLIANCE_FIELDS
PREPARATION = (
    fields.PREPARATION
    | APPLIANCE_FIELDS
    | {
        "kernel_prepared_at": "Enter the UEK modules/kernel transaction end from DNF history before the verified reboot. Enter the later setup/appliance transaction end separately in Installation time.",
        "engine_install_state": "Check rpm -q and DNF history for the setup tool and appliance. For a confirmed unstarted transaction and verified boot, select Confirmed not started and Review outcome PASS. Record the boot comparison in rationale. P01 stays BLOCKED until installation. For an uncertain attempt choose Failed or uncertain and stop. After verified installation choose Installed.",
        "tool_version": "Copy the ovirt-hosted-engine-setup version-release from rpm -q on host01.",
        "content_reference": "Identify the verified artifact contents and site CPU/RAM/disk worksheet.",
        "engine_domain": "From Storage → Domains read the actual backing export or LUN identity of the existing Engine domain.",
        "engine_fqdn": "Copy the deployed Manager VM’s hostname -f from E01.",
        "engine_build": "Copy the ovirt-engine version-release observed inside the Manager VM.",
        "extraction_gib": "Use available bytes from df on the chosen extraction directory divided by 1073741824.",
        "extraction_access": "Check directory traversal and effective read/write/execute permissions for the service identity.",
        "identity": "Copy the Engine export server:path or stable LUN WWID and compare with Plan.",
        "protocol": "Enter the actual storage protocol: NFS, iSCSI or FC.",
        "host_identity": "Enter this host’s client FQDN, initiator IQN or HBA WWPN as appropriate.",
        "ownership": "Use the storage owner’s dedicated allocation before bootstrap, and the existing Engine domain ID and owner afterward.",
        "policy": "Copy this host’s export grant and effective mapping, or initiator/array masking and zoning.",
        "reachable": "Confirm the approved route or fabric and endpoint from the selected host.",
        "capacity": "Enter usable assigned GiB from the storage owner, accounting for the Engine allocation.",
        "path_policy": "Copy the expected path count, endpoints and fault domains from the site design.",
        "paths": "For storage, record this host’s NIC/source and NFS mount or HBA/initiator, live paths and WWID. For P02 record the required network/service paths.",
        "fresh": "First FC deployment only: confirm the owner verified the LUN contains no existing data.",
        "connected": "Match the managed mount/session/device on this host with the active Manager domain.",
        "authorized": "Confirm this client’s effective access and identity mapping with the storage owner.",
        "paths_match": "Compare all usable paths from this host with its qualified design.",
        "connection": "Copy the relevant managed mount and options, session mapping, or FC device/multipath details.",
        "domain": "Copy the Engine domain UUID from Storage → Domains or its authorized Manager API object. Enter this same UUID in E04.",
        "server_export": "Copy the observed NFS server and export path as server:/path.",
        "nfs_version": "Record the approved NFS version and, once mounted, the observed vers= option.",
        "identity_mapping": "Record the client grant and effective numeric VDSM/KVM UID:GID mapping.",
        "portal": "Copy only the storage portal address and port.",
        "target_iqn": "Copy the target IQN from the qualified mapping or established session.",
        "initiator_iqn": "Copy the local value after InitiatorName=.",
        "lun_wwid": "Copy the assigned stable WWID from array and device mapping.",
        "hba_wwpn": "Copy each connected HBA’s port_name.",
        "presentation": "Compare host WWPN, fabric zone and array mask with the assigned LUN.",
    }
)
MANIFEST = "<h3>Qualify each physical host</h3><p>In Manifest and cycle select host01 and click <b>Apply qualified manifest</b> after entering its approved OS, kernel, content route, exact packages/repositories and services. Include enabled and active firewalld, inspected appliance build, included guest release, Engine build and guest sizing for the bootstrap host. Repeat for host02 using its own approved KVM content. Use S06/S07/S12 to resolve versions with the content owner. The Engine VM is created from the appliance.</p>"


def preparation(session, key):
    stage, check, role, resource, part = key.split("|")
    plan = session.plan
    if check == "P04" and resource != "engine-storage":
        return "<p>The two-host SHE walkthrough ends before VM-data attachment. Select this host’s engine-storage preparation and access rows.</p>"
    here = where(plan, role)
    if check == "P04":
        storage = next(r for r in plan["resources"] if r["id"] == resource)
        protocol = storage["protocol"]
        cmd, detail = PROTOCOL.get(
            protocol, ("", "Confirm the storage protocol in the plan.")
        )
        markup = (
            here
            + "<p>Compare this host’s assignment with <b>"
            + escape(storage["identity"])
            + "</b>.</p>"
            + (commands(cmd) if cmd else "")
            + "<p>"
            + detail
            + "</p>"
        )
        if protocol == "NFS":
            markup += (
                "<p><b>Storage owner · NFS server</b> · In the approved export configuration select the local directory behind <b>"
                + escape(storage["identity"])
                + "</b>. Compare this host’s grant with the observed source IP.</p>"
                + commands(
                    'sudo exportfs -v\nread -r -p \'Local Engine export directory: \' dir\ndf -B1 --output=avail -- "$dir"\nsudo stat -Lc \'uid=%u gid=%g mode=%a\' -- "$dir"\nsudo getfacl -n -p -- "$dir"\nnamei -l -- "$dir"'
                )
                + "<p>In <b>Effective export client / UID:GID mapping policy</b> record this client’s grant, security flavor, mapped service identity, effective ACL rights and parent traversal. On an appliance read the equivalent export access and identity-mapping views.</p>"
            )
        if part == "access":
            observed = {
                "NFS": "findmnt -t nfs,nfs4 -o SOURCE,TARGET,FSTYPE,OPTIONS",
                "iSCSI": "sudo iscsiadm -m session -P 3\nsudo multipath -ll",
                "FC": "sudo multipath -ll\nlsblk -o NAME,TYPE,WWN,SIZE",
            }
            markup += (
                "<p><b>Return to the selected physical host</b>. Confirm the reporting hostname before reading its managed connection.</p>"
                + where(plan, role)
            )
            markup += commands(observed[protocol]) if protocol in observed else ""
            markup += "<p>In <b>Storage → Domains → Engine domain</b> match the active domain’s ID and backing with the existing managed connection on this host. Capture this host’s own evidence. No manual mount, login or formatting is part of verification.</p>"
        else:
            markup += "<p>Before bootstrap verify the owner’s dedicated assignment. After deployment select the existing Engine domain. Record the observation time, reviewer and this host’s method. Use the observation IDs from this host in E04.</p>"
        return markup
    if stage not in ("she-first-deploy", "host-enroll", "host-storage-complete"):
        return ""
    if check == "P02":
        return (
            here
            + commands(
                "getenforce\nfips-mode-setup --check\nsystemctl is-enabled firewalld\nsystemctl is-active firewalld\nchronyc tracking\nip -br address\nip route show"
            )
            + (
                commands(
                    'id -u vdsm\ngetent group kvm\nread -r -p \'Chosen appliance extraction directory: \' dir\ndf -B1 --output=avail -- "$dir"\nnamei -l -- "$dir"\nsudo -u vdsm sh -c \'test -r "$1" && test -w "$1" && test -x "$1"\' sh "$dir"\nprintf \'Access check exit: %s\\n\' "$?"'
                )
                if stage == "she-first-deploy"
                else "<p>Use current E01/E02 and <b>Storage → Domains → Engine domain</b>. Match the guest FQDN, build, placement and actual export or LUN. Recheck management reachability using the source-specific A observations.</p>"
                + (
                    commands("id -u vdsm\ngetent group kvm")
                    if stage == "host-storage-complete"
                    else ""
                )
            )
        )
    if check == "P03":
        return (
            here
            + "<p>Select this physical host’s original precheck receipt. Confirm the same target and profile, preserve its actual run times and findings, then enter the collection time and rationale for this new review.</p>"
        )
    return ""


CHOICE_HELP = "<p>From IPAM record the two physical addresses and reserved guest IP. Record the intended management network, CPU baseline, cluster, data center, compatibility, authentication and each host’s qualified agent build. The bootstrap wizard creates or selects placement. For the sample reuse that placement. Capture the VM, Engine-domain, host and placement IDs from trusted deployment/Manager records as they become available. Click <b>Record intended choices</b> and recheck any observations marked stale.</p>"
CHOICES = fields.CHOICES | {
    "engine_id": "After bootstrap copy the actual hosted Engine VM UUID from Manager inventory. Leave blank before creation.",
    "domain_id": "After bootstrap copy the Engine storage domain UUID from Storage → Domains or the Manager API.",
    "auth_mode": "For a new hosted Engine choose Keycloak in the native wizard and enter Keycloak here.",
}
DEPLOYMENT = fields.DEPLOYMENT | {
    "engine_id": "Copy the actual Engine VM UUID from Compute → Virtual Machines or authorized GET /ovirt-engine/api/vms.",
    "build": "Copy the ovirt-engine RPM version-release observed inside the Engine VM.",
    "vm_id": "Match the hosted Engine VM UUID with its boot disk and the Engine storage domain in the portal.",
    "domain_id": "Copy the ID of that existing domain from Storage → Domains or authorized GET /ovirt-engine/api/storagedomains.",
    "identity": "Copy the actual server:/export or target/LUN identity backing that domain.",
    "p04_prepare": "Use this host’s current Engine prepare observation ID displayed above.",
    "p04_access": "Use this host’s current Engine access observation ID displayed above.",
    "detected": "Confirm this same existing Engine storage is detected through this host.",
    "participant_ids": "Map each HA host-id and hostname to its independently verified E03 Manager host UUID. Enter one Manager UUID per line.",
    "owner": "Select host01 or host02 from the one live, healthy VM status stanza and compare the portal’s running host.",
    "health": "Use the owner stanza’s engine-status health and vm values plus current portal status. Use healthy for a matching vm=up/health=good and portal Up. Preserve stale, unknown or contradictory results.",
    "role": "Confirm this reporting host participates in hosted Engine HA. An ordinary KVM host fails this check.",
    "fresh": "Verify current, advancing status for both participants. Record reporter, times and update indicators in method/rationale.",
    "local_maintenance": "Enter Yes or No from the reporting host’s maintenance flag.",
    "global_maintenance": "Enter the cluster-wide maintenance state observed for this collection.",
}


def first_host_action(session):
    plan = session.plan
    guest = escape(target_name(plan, "engine-vm"))
    return (
        where(plan, "host01")
        + "<p>On host01 run this command once. It uses the address family of the reviewed management addresses.</p>"
        + commands(
            "sudo hosted-engine --deploy --4"
            if ip_address(session.choices["engine_address"]).version == 4
            else "sudo hosted-engine --deploy"
        )
        + "<ol><li>Compare the planned management interface, bridge, reachable gateway and same-subnet test address with R11/R21. Verify console recovery before accepting bridge changes.</li>"
        + "<li>For the qualified RPM appliance leave the custom OVA path empty. Enter the approved vCPU count. At a memory prompt in MiB multiply the approved GiB by 1024 (16 GiB → 16384 MiB). Confirm the disk prompt’s displayed GB unit against the approved size with the storage owner. Confirm data center, cluster, host01 identity and management network from Intended choices.</li>"
        + f"<li>Set the new Manager FQDN to <b>{guest}</b>. Enter its reserved MAC and static address/prefix, gateway and DNS, or the approved MAC-bound DHCP reservation. Keep the host01 address on host01. At the guest hosts-file prompt use the site-approved choice; check that DNS resolves both names independently.</li>"
        + "<li>Select Yes for Keycloak on this new Engine. Use the approved guest root SSH policy, public key and notification settings. Enter guest root and Manager credentials only at native prompts. Verify the final answers before applying.</li>"
        + "<li>Choose the dedicated Engine storage protocol and match its export/version or target and WWID with R22 and host01 P04. Confirm exclusive ownership before creation. Leave VM-data for later.</li></ol>"
        + "<p>Wait for completion of the move to shared storage. Record actual start/end, deployment outcome, created VM/domain and host identities plus a private event/log reference. For partial completion preserve the actual result and investigate with the SC before any retry. Update Intended choices with assigned IDs. Verify E01, E02, host01 E03, then host01’s post-deploy P04 and E04. Host01 is already enrolled.</p>"
    )


def guest_repositories(plan):
    return (
        where(plan, "engine-vm")
        + "<p>After the transfer to shared storage, open a console inside this Engine VM and read its configured content.</p>"
        + commands("dnf repolist --all\ndnf repolist --enabled")
        + "<p>Compare with the separate guest manifest. For public yum, enable a missing approved repository definition using its exact ID below. On ULN or a managed mirror ask the content owner to apply the equivalent guest channels. A missing definition or unknown ID needs owner review.</p>"
        + commands(
            'read -r -p "Qualified guest repository ID: " repo\ncase "$repo" in ""|[!a-zA-Z0-9]*|*[!a-zA-Z0-9._-]*) echo "Check the approved repository ID" ;; *) sudo dnf config-manager --enable "$repo" ;; esac'
        )
        + "<p>Recheck from inside the guest and capture the effective repository IDs and qualification reference in E01 method/rationale.</p>"
        + commands("dnf repolist --enabled")
    )


def verification(session, key):
    code, host = key.split("|")
    if code == "E04":
        storage = next(
            r for r in session.plan["resources"] if r["id"] == "engine-storage"
        )
        rows = []
        for part in ("prepare", "access"):
            k = f"host-storage-complete|P04|{host}|engine-storage|{part}"
            row = session.b.observations.get(k)
            rows.append(
                (
                    part,
                    row["id"] if row else "Missing",
                    session.b.result(k)[0] if row else "NOT TESTED",
                )
            )
        return (
            where(session.plan, host)
            + "<p>In B select <b>Verify attached host storage</b> for this host. Record its own Engine prepare and access checks. Return to <b>Deploy and verify → Reconcile preparation</b>. Compare the managed backing with <b>"
            + escape(storage["identity"])
            + "</b>, then match the VM’s boot disk/domain under <b>Compute → Virtual Machines → HostedEngine → Disks</b> and <b>Storage → Domains</b>.</p>"
            + fields.table(
                ("This host’s P04", "Linked observation ID", "Current result"), rows
            )
        )
    if code == "E05":
        return (
            where(session.plan, host)
            + commands("sudo hosted-engine --vm-status")
            + "<p>Where the installed tool documents JSON support, confirm local and global flags from its complete status record.</p>"
            + commands(
                "hosted-engine --vm-status --help\nsudo hosted-engine --vm-status --json"
            )
            + "<p>Read the complete output on this reporting host. Pair each <b>Host ID</b> and <b>Hostname</b> with its E03 host row. Copy the two Manager host UUIDs, one per line. HA numeric IDs identify slots in the HA display. "
            "Read <b>Status up-to-date</b> and timestamps. In the stanza whose Hostname matches this reporter, use its Maintenance flag for local maintenance. Inspect the global maintenance banner or, on a qualified build supporting JSON, the global maintenance flag in the complete status output. Repeat the command after an update interval to confirm freshness. For <b>Engine health</b> enter <b>healthy</b> when exactly one owner reports vm=up and health=good, both reporters agree, and the following portal view matches: <b>Compute → Virtual Machines → HostedEngine</b>, status Up and running host. "
            "A non-owner may show its local VM down while reporting healthy participation. Missing fields, stale data, two owners or disagreement need investigation with the SC. Do not infer health from a score or force failover. "
            "Repeat E05 from the other physical host’s own console. Record each collection time, reporting hostname and basis for matching the same Engine VM and domain. Click <b>Record independent observation</b>.</p>"
            + "<p>When E01, E02 and both hosts’ E03–E05 rows pass, click <b>Save new local record</b> and <b>Export static report</b>. Copy the saved JSON path into the reopen field. History is retained; current verification after reopening requires a fresh cycle. Practice results remain labeled Practice only.</p>"
        )
    return ""


def installed_state(session):
    return (
        where(session.plan, session.target)
        + commands(
            "cat /etc/os-release\nuname -m\nuname -r\nsudo grubby --default-kernel\ncat /proc/sys/kernel/random/boot_id\ndnf repolist --enabled\ndnf module list --enabled\ndnf history list"
        )
        + "<p>Read back the current host manifest and original package/boot receipts. Record actual installed package rows, origins and original transaction times. Reconcile the original P03 receipt separately with a new observation time.</p>"
    )
