"""Field-level reading aids for the manual three-node walkthrough."""

from datetime import timedelta, timezone
from html import escape

from standalone_guide import commands


def details(title, body):
    return f"<details><summary>{escape(title)}</summary>{body}</details>"


def table(headers, rows):
    headings = "".join(f'<th scope="col">{escape(h)}</th>' for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table>"


def field_map(fields, tips):
    return details(
        "What goes in each field?",
        table(
            ("Notebook field", "Source and value to enter"),
            ((label, tips[key]) for key, label in fields),
        ),
    )


NOW = "date -u '+%Y-%m-%dT%H:%M:%S+00:00'"
BOOT = """date -u --date="@$(awk '$1 == "btime" {print $2}' /proc/stat)" '+%Y-%m-%dT%H:%M:%S+00:00'"""
TRANSACTION = (
    "dnf history list\n"
    "read -r -p 'Matching transaction ID: ' txn\n"
    'LC_ALL=C TZ=UTC dnf history info "$txn"'
)
TIME_GUIDES = {
    "cycle": (
        "Enter the agreed observation window",
        NOW,
        "Start and expiry come from the window agreed with your SC. On the admin workstation, run this to read the current UTC clock. Paste that line as the start only if the window opens now. For expiry enter the agreed later instant in the same format, including its offset. Observations must fall before expiry.",
    ),
    "observed": (
        "Capture the actual observation time",
        NOW,
        "Run at collection on the selected node, or on your synchronized admin workstation as you inspect the portal or site records. Paste the entire output line, including +00:00. When entering an original observation later, use its documented collection time. When you recheck a precheck receipt now, enter the time of this new reconciliation here. Keep the original run start and end in their own fields.",
    ),
    "action": (
        "Capture actual action start and end",
        NOW,
        "Use the administering terminal immediately before the native action and again when its outcome is known. Paste the first complete line in start and the second in end. For an earlier action, use the original timed receipt. Leave unknown or future times blank and keep the outcome unresolved.",
    ),
    "correction": (
        "Capture actual correction start and end",
        NOW,
        "Use the administering terminal at the beginning and end of the correction. Paste the two complete lines into the matching start and end fields. For an earlier attempt use its timed record. Leave times blank for an unperformed correction.",
    ),
    "run_start": (
        "Capture the original precheck start",
        NOW,
        "On the selected node, run immediately before the original vendor precheck. Paste its complete line in Original precheck start. On reconciliation choose the original receipt and preserve its timestamps.",
    ),
    "run_end": (
        "Capture the original precheck end",
        NOW,
        "On the same node, save the precheck exit status first. Then run this command and paste the complete line in Original precheck end. On reconciliation preserve the original receipt. An unknown original time keeps the check unresolved.",
    ),
    "boot_at": (
        "Read the start time of this boot",
        BOOT,
        "Run on the selected Oracle Linux node. This converts the kernel’s btime in seconds since the Unix epoch to UTC. Paste the complete line for the boot whose ID you just collected. For a different boot use its own dated evidence.",
    ),
    "installed_at": (
        "Read the preparation package transaction time",
        TRANSACTION,
        "On the selected Oracle Linux node find the transaction that installed the Manager’s Engine package or the host’s preparation packages. Verify the version and architecture in Packages Altered, and Success in Return-Code. Leave blank while the Engine install is outstanding or its end time is unknown.",
    ),
    "kernel_prepared_at": (
        "Read the earlier kernel transaction time",
        TRANSACTION,
        "On the dedicated OL8 Manager or first SHE host find the successful UEK preparation transaction before the required boot. Verify the kernel packages in Packages Altered. The later Engine or bootstrap tool/appliance install has its own transaction and time. Leave blank for the RHCK route or unknown history.",
    ),
}


def time_help(kind):
    title, cmd, note = TIME_GUIDES[kind]
    if kind in ("installed_at", "kernel_prepared_at"):
        # DNF4 uses locale %c with no zone in the C locale, plus a duration.
        clock = "13:42:10" if kind == "kernel_prepared_at" else "14:03:12"
        example = (
            f"<p>Synthetic DNF4 output · <samp>End time       : Wed Nov 25 {clock} 2026 (22 seconds)</samp></p>"
            f"<p>Enter <samp>2026-11-25T{clock}+00:00</samp>. The command forces UTC. "
            "Use the calendar date and clock time, omitting the End time label and parenthesized duration. "
            "If using a saved listing, confirm its original timezone before converting.</p>"
        )
    else:
        example = (
            "<p>Example timestamp format · <samp>2026-11-25T14:03:12+00:00</samp></p>"
        )
    return details(
        title,
        "<p>" + escape(note) + "</p>" + commands(cmd) + example,
    )


def sample_sheet(now):
    now = now.astimezone(timezone.utc).replace(microsecond=0)
    return details(
        "Practice by hand · sample build sheet and first check",
        "<p>Use these fictional values in a blank standalone plan. Leave the scenario loader alone for this exercise. "
        "For a customer, use their approved build sheet, reservations and qualification record.</p>"
        + table(
            (
                "Role",
                "Stable inventory ID",
                "Planned FQDN",
                "Reserved management IP for later",
            ),
            (
                (role, "sample-" + role, role + ".example.test", "192.0.2." + str(ip))
                for role, ip in (("engine", 10), ("host01", 11), ("host02", 12))
            ),
        )
        + "<p>Assume Oracle Linux 8.10 Minimal Install on all three. For each node select "
        "<b>Planned Oracle Linux major</b> 8 and <b>Planned kernel family</b> UEK R7. Keep the IPs for DNS checks and Deploy and verify.</p>"
        + table(
            ("Field", "Enter or select"),
            (
                ("Qualified Engine package build", "4.5.5-1.71"),
                ("Planned cluster compatibility", "4.7"),
                ("Security profile", "standard"),
                (
                    "Profile/source qualification reference",
                    f"Synthetic site qualification {now.date().isoformat()} · three OL8.10 Minimal nodes, UEK R7, practice only",
                ),
                (
                    "vm-data · Prepared resource identity",
                    "nfs01.example.test:/exports/olvm-vm-data",
                ),
                ("Storage protocol", "NFS"),
                ("iSCSI target identity (if selected)", "Leave empty for NFS."),
            ),
        )
        + "<p>Click <b>Apply plan changes</b> first. Then enter the window below and click <b>Apply verification cycle</b>. "
        "These practice times are relative to when you selected the topology. If the window has expired, choose new boundaries around your actual practice session.</p>"
        + table(
            ("Window field", "Sample entry"),
            (
                ("Verification cycle name", "Standalone practice"),
                (
                    "Cycle start · ISO time with timezone",
                    (now - timedelta(minutes=5)).isoformat(),
                ),
                (
                    "Cycle expiry · ISO time with timezone",
                    (now + timedelta(hours=4)).isoformat(),
                ),
            ),
        )
        + "<p>Open <b>2 · Checks</b>. Select <b>Plan, identity and access</b>, then <b>R01</b> for the plan. Compare each inventory ID and FQDN above with the corresponding role you entered.</p>"
        + table(
            ("R01 field", "Enter or select"),
            (
                ("Evidence origin", "synthetic — select this first"),
                (
                    "Role, FQDN and stable inventory identities verified",
                    "Yes, after all three rows match",
                ),
                (
                    "Actual observation time · ISO with timezone",
                    "Run the date command beside this field as you compare the rows. Paste the entire line.",
                ),
                ("Manual review conclusion", "PASS"),
                ("Reviewer", "Practice admin"),
                (
                    "Evidence-based rationale / issue / correction owner",
                    "All three role, inventory ID and FQDN pairs match the synthetic build sheet.",
                ),
            ),
        )
        + "<p>Click <b>Record and evaluate</b>. Expect <b>PASS</b> for R01 and <b>Practice only — readiness not established</b> in the review. R02 and the node checks still need their own evidence.</p>",
    )


# Keys follow the existing catalogs. Use labels from the live form so the lookup
# stays aligned with the selected role and any conditional fields.
READINESS = {
    "inventory_confirmed": "Compare the three build-sheet rows against Plan and the console/asset inventory. Yes requires all three role, stable ID and FQDN matches.",
    "qualification": "Copy the dated decision or reference for this exact Engine build, OS/kernel per role and cluster compatibility from the SC/content owner.",
    "qualified": "Select Yes after the SC has reconciled every planned combination with the role sources and available content.",
    "login_ok": "After the SSH host identity matches, compare the id -un output (one account name) with the approved login. Select Yes for a successful matching login.",
    "privilege_ok": "Read the single numeric result from sudo id -u. Successful approved elevation returns 0 → Yes.",
    "console_ok": "From the out-of-band console sign in, verify the selected machine and confirm recovery access. Record this result separately from SSH.",
    "minimal": "Read the original install/build record for this inventory ID. Select Yes if its base environment was Minimal Install.",
    "provenance": "Copy a short installer/build reference, DNF history transaction IDs and any reviewed changes since installation.",
    "roles_ok": "Compare installed roles, enabled services and watchdogs with the approved role list. Select No for a conflict and Unknown for an unresolved item.",
    "distro": 'From /etc/os-release take ID without quotes. ID="ol" → ol.',
    "os_version": 'From /etc/os-release take VERSION_ID without quotes. VERSION_ID="8.10" → 8.10.',
    "architecture": "Copy the single uname -m token, e.g. x86_64.",
    "kernel": "Match uname -r and its owning RPM against the qualified kernel matrix. Choose the family (e.g. UEK R7). Keep the full build for B.",
    "physical": "Match the machine serial in the hardware console to the asset record and confirm physical placement. Use systemd-detect-virt as a cross-check.",
    "virtualization": "Verify VT-x/AMD-V is enabled in firmware and vmx or svm is present in the lscpu Flags row.",
    "nx": "Confirm the nx flag in lscpu Flags and the corresponding firmware setting.",
    "cpu_vendor": "In lscpu, Vendor ID GenuineIntel → Intel and AuthenticAMD → AMD.",
    "cpu_baseline_ok": "Compare both enrolled candidates’ CPU models/features with the cluster baseline approved by the virtualization owner.",
    "cores": "Multiply Socket(s) by Core(s) per socket in lscpu. Two sockets × eight cores → 16 physical cores before reservations. Enter available cores as a number.",
    "ram_gib": "From free -b read the available column on Mem:. Divide by 1073741824. Example 34359738368 bytes → 32.",
    "disk_gib": "From df -B1 read Available on eligible writable local filesystems. Count each distinct filesystem once. Divide bytes by 1073741824 and enter only the number.",
    "nic_gbps": "Read ethtool Speed on the active management link. 10000Mb/s ÷ 1000 → 10. Unknown speed leaves the field unresolved.",
    "required_ram_gib": "Copy the workload owner’s chosen RAM budget in GiB, as a number.",
    "required_disk_gib": "Copy the workload owner’s disk budget in GiB, as a number.",
    "capacity_ok": "With the SC compare available resources on the surviving host with the agreed migration and maintenance workload.",
    "boot_device": "Start with findmnt SOURCE for /. Trace it through lsblk PKNAME to the backing disk and copy its controller/WWN or stable inventory reference.",
    "local_boot": "Confirm the traced boot disk is local in the storage-controller inventory. A SAN-backed root is a different route.",
    "layout_ok": "Compare df mount points and available space with the role’s allocation sheet. Mark Yes only when all required filesystems qualify.",
    "fqdn": "Copy the entire hostname -f result, e.g. host01.example.test. Check this actual name against the plan.",
    "forward_ok": "Compare dig A/AAAA answer addresses from the required vantage points with the reservation. Select Yes for the matching configured address families.",
    "reverse_ok": "Compare dig -x PTR answer with the planned FQDN (DNS may print a trailing dot). Check from each required resolver.",
    "unique": "Have the DNS owner confirm unique forward/reverse reservations and that the DNS service survives this PoC being offline.",
    "source": "In chronyc sources copy Name/IP address from the selected * row. Omit the selection marker.",
    "synchronized": "Verify a selected source, a recent reference time and synchronized tracking state. An absent source or Not synchronised cannot support Yes.",
    "policy": "Enter the site limit, metric, units and actual chronyc tracking value. Example: absolute limit 5 ms, System time 0.000400 seconds slow = 0.4 ms.",
    "offset_ok": "Compare the absolute measurement in the same units with the stated site limit.",
    "network_plan": "Record the management NIC from ip -br link, address/prefix from ip -br address, default gateway, MTU, VLAN and switch port from the network plan.",
    "paths_ok": "Compare each required link/path with the owner’s design, including planned redundancy. Select Yes only for the verified paths on this target.",
    "endpoints": "Enter the source IP/interface, destination, protocol/port, test and result for each due endpoint. The worked example above maps a route and TCP listener result. For DNS copy R09 forward/reverse answers and for NTP copy the selected source and synchronization evidence from R10.",
    "access_ok": "Yes requires success for every currently required service from its required source. Select No for an observed failure. Select Unknown if evidence is missing and no failure has been observed. Keep each result in the endpoint list.",
    "rules_ok": "With the firewall owner compare directional flow and port rules, zones and upstream ACLs with the approved future service list.",
    "fips": "Use the enabled/disabled result of fips-mode-setup --check. Disabled → No. Compare with the selected security profile.",
    "ipv6": "On the Manager compare system-wide and active management-interface disable_ipv6 values. Both 0 means enabled. Leave the host-only disabled control alone.",
    "security": "Record getenforce output, active firewalld zone/rules and the security owner’s approved policy reference.",
    "policy_ok": "Select Yes when crypto, SELinux, firewall state and who manages proposed changes reconcile with security policy.",
    "manifest": "Copy exact enabled repo IDs and the reviewed transaction/source reference. Describe the authorized public yum, ULN or mirror route for this role.",
    "origins_ok": "Have the content owner reconcile installed package source/channel IDs with the allowlist. Unknown origins stay unresolved.",
    "content": "From the Available Packages rows record package, version-release and repo ID, node, route and dated metadata observation. Include the content owner’s dependency listing.",
    "complete": "Confirm candidates, dependencies and required module metadata with the content owner for this role and exact build.",
    "capacity_gib": "Copy usable capacity allocated to vm-data from the storage owner, in GiB. Divide a byte allocation by 1073741824.",
    "required_gib": "Copy the independent template and test-VM budget in GiB as a number.",
    "assignment": "Record export path or LUN WWID, storage owner and both approved client/host mappings.",
    "shared": "Verify the same vm-data identity is assigned to both named hosts.",
    "host_identity": "NFS: copy only hostname -f for this client. Put the route interface and source address from ip route get in paths. iSCSI: copy the value after InitiatorName=. FC: copy each HBA port_name WWPN.",
    "mapping": "Match this client address/initiator/WWPN with the storage owner’s export or mask. Record the server and export or the target and LUN WWID.",
    "infrastructure_ok": "Compare this host’s active path and storage mapping with the assigned endpoint. Repeat independently for its peer.",
    "access_policy": "Record allowed NFS clients, rights and applicable UID/GID mapping from export policy, or approved initiators from array masking.",
    "permissions_ok": "Verify the effective export/array permissions with the storage owner for this host.",
    "exclusive": "Confirm with the storage owner that the resource has no conflicting domain or consumer.",
    "paths": "List each actual client NIC/HBA, endpoint, switch/fabric and path state alongside expected fault domains.",
}


def readiness_map(code, fields):
    tips = READINESS
    if code == "R15":
        tips = dict(
            tips,
            access_ok="Verify access from the selected node using the qualified content route and current metadata.",
        )
    return field_map(((key, label) for key, label, _ in fields), tips)


PROFILE = {
    "os_version": "From the approved build sheet copy major.minor for this node, e.g. 8.10.",
    "architecture": "Copy the manifest architecture, e.g. x86_64.",
    "kernel": "Copy the exact bootable release string from the approved image/package manifest, including architecture. UEK R7 alone is a family.",
    "packages": "Content owner’s approved RPM listing → Add row for each package. Example: ovirt-engine 0 4.5.5 1.71 noarch → name ovirt-engine, epoch 0, version 4.5.5, release 1.71, architecture noarch. In source enter the exact approved repository/channel ID for that package. Use the actual architecture, release suffix and epoch from the manifest.",
    "repositories": "Copy each approved effective repository/channel ID from the content owner’s manifest on a separate line. Omit display names.",
    "modules": "From the content manifest enter each required module and stream/state on its own line, using the same representation for the observed state. Leave empty when none apply.",
    "qualification": "Copy the dated approval or source reference for this role, release and exact package set.",
    "content_route": "Copy the approved delivery route, e.g. public yum, ULN or a named internal mirror, from the content owner.",
    "security": "Enter standard or FIPS as approved by the security owner and recorded in Plan.",
    "selinux": "Copy the qualified SELinux mode from policy, e.g. enforcing.",
    "firewall": "Copy the expected boot-enablement state of firewalld from policy, e.g. enabled. Record its running state separately in services.",
    "services": "Add one row per required service in the role policy. For example name firewalld.service, expected active.",
    "paths": "Copy the network owner’s required source, destination, service and direction for this role.",
    "source_snapshot_id": "Keep the supplied source snapshot ID for this catalog revision.",
}
for key in (
    "guest_os",
    "guest_build",
    "appliance",
    "guest_cpu",
    "guest_ram",
    "guest_disk",
):
    PROFILE[key] = "SHE guest/appliance field. Keep its standalone default."


PREPARATION = {
    "uid": "Copy the numeric output of id -u vdsm on this host.",
    "gid": "Copy the third colon-separated field from getent group kvm on this host.",
    "os_version": READINESS["os_version"],
    "architecture": READINESS["architecture"],
    "running_kernel": "Copy all of uname -r on this node, including architecture and UEK suffix when present.",
    "installed_kernel": "From grubby --default-kernel copy everything after /boot/vmlinuz-. Compare this build and the running build separately with the qualified manifest.",
    "packages": "Synthetic RPM row: ovirt-engine 0 4.5.5 1.71 noarch. Matching DNF4 Packages Altered row: Install ovirt-engine-4.5.5-1.71.noarch @ol8_ovirt45. Click Add row. Enter name ovirt-engine, epoch 0, version 4.5.5, release 1.71, architecture noarch, source ol8_ovirt45. Remove the single DNF display prefix @ from a verified repository ID. Preserve actual version/release suffixes. If the origin is missing, unknown or unverified, leave it unresolved and consult the content owner.",
    "repositories": "From dnf repolist --enabled copy only the repo id column, one ID per line.",
    "modules": "From dnf module list --enabled take each module name and enabled stream. Enter one per line in the qualified manifest’s format. Preserve a different observed stream.",
    "installed_at": "Copy the successful package transaction’s completion time. See the command beside this field.",
    "reboot_required": "Use the role/kernel preparation instructions and approved change. OL8 Manager requires a reboot. Verify the selected KVM host’s route separately.",
    "reboot_completed": "Compare boot IDs from before and after the required reboot. Confirm the approved running kernel and enter the actual outcome.",
    "boot_id": "Copy the entire UUID printed by cat /proc/sys/kernel/random/boot_id on the node.",
    "boot_at": "Enter the start of the boot identified above, using the command beside the field.",
    "action_reference": "Copy the approved non-secret change record or transaction reference for this node and attach secure evidence there.",
    "kernel_prepared_at": "Use the earlier successful UEK transaction for the qualified OL8 Manager. See the command beside this field.",
    "engine_install_state": "Match rpm -q ovirt-engine with DNF history. Choose Confirmed not started only when both establish no install/attempt. Choose Installed for verified completion, Failed or uncertain for a failed or ambiguous attempt.",
    "minimal_provenance": "Reopen this node’s original R04 install evidence and match its stable inventory ID.",
    "role_separation": "Compare current workloads/services and target identity with the authorized Manager or KVM role in Plan.",
    "changes_reviewed": "Review actual package transactions and service/network changes against the approved action with the SC.",
    "security": "From observed FIPS state and reconciled policy enter standard or FIPS. Keep conflicts visible.",
    "services": "Add one row per manifest unit. Enter the exact unit name, its expected policy state, then the single output token from systemctl is-active for this unit, e.g. firewalld.service | active | inactive.",
    "paths": "From the required viewpoints recheck the R11/R12 endpoint routes/services. Record source NIC/address, destination, protocol, port and observed result.",
    "selinux": "Use getenforce on this node. For a lowercase policy, Enforcing → enforcing and Permissive → permissive.",
    "firewall": "Copy the token from systemctl is-enabled firewalld, e.g. enabled or disabled. Use is-active separately in services.",
    "continuity": "Name the retained R04 install reference, subsequent authorized transactions and the fresh A check references that reconcile each affected dependency.",
    "engine_fqdn": "For host enrollment read the verified E01 name from the dedicated Manager’s hostname -f. Do not enter the selected host’s name here.",
    "engine_build": "From the dedicated Manager’s E01 RPM evidence copy version-release, including any suffix.",
    "data_center": "In Compute → Data Centers select the intended data center. Copy its actual identity from fresh E02 and include its name/ID.",
    "cluster": "In Compute → Clusters select the intended cluster in that data center. Copy its actual identity from E02 and include name/ID.",
    "compatibility": "From that cluster’s General view copy the compatibility level, e.g. 4.7.",
    "ipv6": "Use the Manager’s global and active interface disable_ipv6 readings. Select Yes when both are 0 and IPv6 is available.",
    "tool": "Copy the owning RPM name/version-release from rpm -qf on the path returned by command -v olvm-pre-check.py.",
    "invocation": "Record the exact invoker/command used plus a non-secret run reference from this target.",
    "run_start": "Use the first timestamp captured before invoking the tool on this target.",
    "run_end": "Use the final timestamp after the same invocation returned and its exit status was captured.",
    "exit_status": "From Precheck exit status: 0 copy only 0. Enter the actual integer even if nonzero.",
    "findings": "Add a row for every actual finding. In category enter the check name, in severity its PASS/WARN/FAIL, in observed the exact short finding and in disposition the reviewed explanation and source. Preserve warnings and failures individually.",
    "receipt_id": "Select Original run / no earlier receipt for the first invocation. For a reconciliation select this target’s earlier observation ID from the picker; keep its original run facts.",
    "reconciliation": "Record which dependencies changed since the original run, the disposition of findings and the current supporting observations.",
}

CHOICES = {
    "auth_mode": "New standalone setup in this walkthrough requires Keycloak. Enter Keycloak when approved. If the site requires legacy AAA or has yet to decide, record the actual decision or leave it unresolved and pause before setup. Review that conflict with your SC and identity owner.",
    "ca_identity": "Copy the issuing CA’s SHA-256 fingerprint from the independent site trust record, matching the observed field’s representation. If the CA is created during setup, collect it from a trusted channel after setup.",
    "dc_name": "Copy the intended data-center name from the placement decision; preserve case.",
    "cluster_name": "Copy the intended cluster name under that data center; preserve case.",
    "cpu": "Copy the exact common CPU baseline approved for both host models.",
    "compatibility": "Copy the qualified cluster compatibility level from Plan, e.g. 4.7.",
    "network": "Copy the approved management logical network name, e.g. ovirtmgmt.",
    "placement_mode": "From the placement owner’s decision enter existing to reuse the confirmed objects or new for approved creation.",
    "engine_id": "Use the dedicated Manager node’s independent asset/inventory ID, e.g. sample-engine.",
    "domain_id": "SHE only. Leave empty for this standalone deployment.",
}
for role, ip in (("engine", 10), ("host01", 11), ("host02", 12)):
    CHOICES[role + "_address"] = (
        f"From IPAM copy the reserved management IP for {role}, without a prefix. Practice: 192.0.2.{ip}."
    )
for key, obj in (
    ("dc_id", "data center"),
    ("cluster_id", "cluster"),
    ("host01_id", "host01"),
    ("host02_id", "host02"),
):
    CHOICES[key] = (
        f"Use the Manager-assigned UUID for this {obj} from its trusted creation/registration or inventory record. Leave blank until assigned. Independently read it back in the postcheck."
    )
for role in ("host01", "host02"):
    CHOICES[role + "_agent"] = (
        f"From the qualified content manifest for {role} copy the VDSM version-release, including any release suffix."
    )

DEPLOYMENT = {
    "fqdn": "Copy the complete hostname -f line on the selected target and verify it agrees with the Manager object or canonical portal.",
    "address": "Under the actual management NIC in ip -br address, copy the assigned IP without /prefix. Example: 192.0.2.11/24 → 192.0.2.11. Compare with the reservation.",
    "engine_id": "Copy the dedicated node’s current identity from its independent asset/console record, e.g. sample-engine.",
    "build": "Copy the single version-release line from the ovirt-engine RPM query on the dedicated Manager.",
    "os_version": READINESS["os_version"],
    "service": "Copy the systemctl is-active ovirt-engine.service result when active or inactive. For an unclassified state enter unknown and record the actual detail in rationale.",
    "portal": "After verifying the portal opens, use its canonical Manager HTTPS address and path only, e.g. https://engine.example.test/ovirt-engine/.",
    "auth_mode": "From the confirmed realm/provider during portal sign-in enter Keycloak or legacy AAA.",
    "ca_identity": "Copy the observed issuing CA’s SHA-256 fingerprint from the verified chain, using the same representation as Intended identities. For the default CA use the trusted Manager console command above. Custom web certificates require their actual issuing CA.",
    "trust_verified": "Select Yes only after independent comparison of the issuing CA with the approved trust record and verification of the portal hostname and chain.",
    "dc_name": "Compute → Data Centers → selected row → Name. Preserve exact case.",
    "cluster_name": "Compute → Clusters → selected row → Name. Confirm its parent data center.",
    "dc_id": "From the selected data-center object details or read-only API copy datacenter id, excluding quotes; match the name.",
    "cluster_id": "Copy the cluster UUID from the selected object’s Manager details/API. For E03 use the host’s cluster link ID. Keep it distinct from the host UUID.",
    "cpu": "Compute → Clusters → selected cluster → General → CPU type. Copy the displayed baseline.",
    "compatibility": "From the selected cluster’s General view copy its compatibility level, e.g. 4.7.",
    "network": "From the cluster’s Logical Networks view copy the network with the management role.",
    "dc_state": "In Compute → Data Centers copy Up or Uninitialized if shown. Use unknown and describe the discrepancy for any other state.",
    "storage_pending": "For Uninitialized confirm in Events and Storage that pending VM-data storage is the sole cause. For Up choose No.",
    "manager_host_id": "Compute → Hosts → selected host, or its read-only API host element → id. Copy that host’s UUID. The plan’s sample-host01 asset ID is a different identifier.",
    "kernel": "From this host copy the entire uname -r output. The field needs the full build instead of the UEK family.",
    "agent_build": "Copy the single version-release line from this host’s VDSM RPM query, including the release suffix.",
    "status": "Copy the selected host’s current Compute → Hosts status as Up, Installing or NonOperational. Use unknown for an unclassified value and explain it.",
    "management_verified": "Compare this host’s management NIC/network and fresh Engine communication in General, Network Interfaces and Events. Verify each host independently.",
}


REVIEW_HELP = "<p>Choose the evidence origin first. Use <b>synthetic</b> for practice and <b>administrator-supplied</b> for your observations. In the review outcome select your actual conclusion. Enter the person who verified it in <b>Reviewer</b>. In <b>rationale</b> record the comparison and any missing, failed or conflicting facts.</p>"
METHOD_HELP = "<p>For the observation method and location enter the console, portal page or source record and the selected target/interface. For a recheck copy the existing issue ID. Leave the issue reference empty on an original observation.</p>"
ACTION_HELP = "<p>Use the native completion record or Events entry. In the identity field copy the actual affected node or assigned object ID. Choose the outcome that occurred and record the effect or failure plus its non-secret evidence reference.</p>"
ISSUE_HELP = "<p>Select the affected checks. Enter the expected fact from the qualified plan and the observed discrepancy from this target. Identify the blocked action, responsible owner and supporting record. For a correction select or copy the original issue ID. Record the approved proposal, actual target, work performed, result and dependencies that need rechecking, as applicable. Resolve only after fresh matching observations.</p>"
