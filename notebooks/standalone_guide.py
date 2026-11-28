"""Display-only instructions for the three-node path; never execute target commands."""

from html import escape
import re

import readiness_model
from readiness_model import canonical_fqdn, stamp, validate_plan


def commands(lines):
    """Render a copyable shell block in the notebook's HTML widget."""
    # These fragments also appear outside the workbook's styled .poc container.
    return (
        '<pre style="box-sizing:border-box;max-width:100%;overflow-x:auto;'
        "white-space:pre;overflow-wrap:normal;word-break:normal;"
        "margin:0.75em 0;padding:0.75em 1em;border:1px solid #596875;"
        "border-radius:5px;background-color:#202a33;color:#f4f7fa;"
        'font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;">'
        '<code class="language-bash" style="font:inherit;white-space:inherit;'
        'color:inherit;background:transparent;border:0;padding:0;">'
        + escape(lines)
        + "</code></pre>"
    )


def target_name(plan, role):
    # Use the model's DNS validation, including when called on an imported plan.
    validate_plan(plan)
    return next(
        (canonical_fqdn(t["fqdn"]) for t in plan["targets"] if t["id"] == role), ""
    )


def where(plan, role):
    name = target_name(plan, role)
    if not name:
        return ""
    return (
        f"<p><b>Customer terminal · {escape(role)} · {escape(name)}</b><br>"
        "For a synthetic scenario, read these as examples and use practice evidence. For a customer deployment, "
        "use the authorized console or SSH session. First run these observations. "
        "Compare the returned name with this target and use the time for this collection. "
        "Stop on a different host. A terminal on the notebook server observes the notebook server. "
        "Use read-only access unless sudo or a change is explicitly shown. If a tool is absent, "
        "keep the affected evidence unknown and agree an equivalent observation with your SC.</p>"
        + commands("hostname -f\ndate --iso-8601=seconds")
    )


PLAN = """
<h3>Standalone walkthrough · one Manager and two hosts</h3>
<p>The dedicated Manager runs the Engine management service; the two KVM hosts run the VMs.
Keep the Deployment Companion open in your browser or VS Code. Run shell commands only in the
identified customer terminal. Use the default local record directory for synthetic practice.
Keep customer records in site-approved storage and enter short findings or protected references.
Passwords, keys, authenticated URLs, full logs and wizard answer files stay outside the notebook.</p>
<ol>
<li>Open the site build sheet, DNS/IP reservations and storage assignment with the infrastructure owners.
For engine, host01 and host02, enter each machine's stable asset/inventory ID and fully qualified DNS name.
Keep its reserved management address beside the name for DNS checks and the later Intended identities form.</li>
<li>Select the intended Oracle Linux major and running kernel family for each role. With the SC, qualify
the full Engine package version-release, cluster compatibility and security policy against the role sources.
Enter the exact build and compatibility, then the dated source or decision reference. An OL8 reference path
uses three OL8.10 Minimal nodes with UEK R7 after the site's exact Engine build and repositories are qualified.
For an OL9 Manager the package/precheck ordering requires build-specific resolution; keep that branch blocked.</li>
<li>For vm-data enter the assigned server/export or LUN WWID, select its protocol, and enter the target IQN
for iSCSI. Confirm storage is presented to both hosts. Reserve the VM and network capacity with their owners.
Creating a storage domain comes after this walkthrough.</li>
<li>Click <b>Apply plan changes</b>. Agree a cycle name and actual start/expiry with timezone with your SC;
click <b>Apply verification cycle</b>. Open <b>2 · Checks</b> and work through each check and target.
Choose administrator-supplied for real observations. Record the actual time, reviewer, conclusion and
reason, then click <b>Record and evaluate</b>. Missing facts stay blocked. After the Checkpoint A review,
open <b>Checkpoint B → Create B from current A</b>.</li></ol>
"""


# Each entry pairs the observation with the interpretation expected by the existing fields.
READINESS = {
    "R01": (
        "",
        "Match the Manager and both KVM roles to the three inventory IDs, DNS reservations and console labels on the build sheet. Select Yes only after all three match.",
    ),
    "R02": (
        "",
        "In Oracle's Engine and KVM requirements and the content owner's package listing, compare each planned OS/kernel, actual available Engine version-release and cluster compatibility. Put the dated source/build decision in Qualification; mark qualified only for a resolved combination.",
    ),
    "R03": (
        "id -un\nsudo id -u",
        "Use the normal login and approved elevation on this node. An interactive login and numeric 0 from the elevated check support separate login and privilege fields. Open the site's out-of-band console, identify the same node and verify login independently for Console. Omit credentials.",
    ),
    "R04": (
        "dnf history list\ndnf group list --installed\nsystemctl list-unit-files --type=service --state=enabled",
        "Read the OS build record or original installer package selection with the OS owner for Minimal provenance. Compare subsequent transactions and enabled services with the role's approved inventory. Record the build/transaction references and exceptions; an installed group alone cannot establish historical provenance.",
    ),
    "R05": (
        'cat /etc/os-release\nuname -m\nuname -r\nrpm -qf /boot/vmlinuz-"$(uname -r)"',
        "Copy ID (Oracle Linux is ol), VERSION_ID (major.minor) and the architecture. Match the running release and owning package against the qualified Oracle kernel release matrix to select UEK R6/R7/R8 or RHCK. Retain the full uname -r string for preparation. An installed kernel can differ from the booted kernel.",
    ),
    "R06": (
        "LC_ALL=C lscpu\nsystemd-detect-virt",
        "Compare the asset/firmware console's physical server and virtualization settings with the OS view. Use Vendor ID to select Intel/AMD, check vmx or svm and nx in Flags, and verify firmware virtualization and physical placement. Compare both CPUs with the planned cluster baseline; a flag alone cannot establish compatibility.",
    ),
    "R07": (
        "LC_ALL=C lscpu\nfree -b\ndf -B1 -T / /boot /var\nip -br link",
        "Use sockets × physical cores/socket from lscpu, MemAvailable/available bytes and available writable local space. Count each mounted filesystem once and divide bytes by 1073741824 for GiB. For the planned active management NIC read its negotiated speed using the command below (Mb/s ÷ 1000 = Gb/s). Enter the separate RAM/disk budgets from the workload plan; compare surviving-host headroom with the SC.",
    ),
    "R08": (
        "findmnt -T / -o TARGET,SOURCE,FSTYPE\nlsblk -o NAME,TYPE,PKNAME,WWN,SIZE,MOUNTPOINT\ndf -hT / /boot /var",
        "Trace the root device through LVM/RAID to its underlying device and storage-controller inventory. Enter the boot identity, classify local versus SAN, and check role allocation and available space. An ambiguous mapper name or missing WWN needs the storage owner.",
    ),
    "R09": (
        "",
        "Compare hostname -f and the forward address with the reserved FQDN/address from Plan. Look up the reserved address in reverse from this node and each required peer/admin resolver; use DNS tools for the A/AAAA and PTR answers. Record the returned FQDN and the forward, reverse and uniqueness decisions with the DNS owner. A local hosts-file answer cannot establish the DNS records.",
    ),
    "R10": (
        "chronyc sources\nchronyc tracking",
        "Copy the selected source (the * selection marker). Check the tracking Reference ID, reference time and Leap status for synchronization. Record the site offset metric, limit and units beside the actual measurement. For a policy on current system-clock correction use System time including seconds and direction. Synthetic example: 0.000400 seconds slow = 0.4 ms against a 5 ms absolute limit. Missing source, policy or comparable measurement leaves the check unresolved.",
    ),
    "R11": (
        "ip -br link\nip -br address\nip route show\nnmcli -f NAME,TYPE,DEVICE connection show --active\nip -details link show",
        "Compare management/uplink interface, link, address/prefix, route, MTU and any VLAN/bond members with the approved switch-port and network drawing. Put the mappings and intended guest/migration networks in Network plan. Confirm each required path with the network owner.",
    ),
    "R12": (
        "ip route show\nsudo firewall-cmd --get-active-zones\nsudo firewall-cmd --list-all-zones",
        "Record each due endpoint from the site's approved list and Oracle firewall table. Match the route, zone and upstream ACL with the network owner. For content include the R15 repository metadata/package result. Record future services separately for later verification.",
    ),
    "R13": (
        "fips-mode-setup --check\ngetenforce\nsudo firewall-cmd --get-active-zones\nsudo firewall-cmd --list-all-zones\nsysctl net.ipv6.conf.all.disable_ipv6 net.ipv6.conf.default.disable_ipv6",
        "Record observed FIPS and the approved security profile; compare SELinux/firewall/crypto configuration with policy. On the Manager check the effective management interface's IPv6 disable flag too (0 = enabled). The IPv6 field is optional on a KVM host. Escalate an affected OL9 FIPS Manager or conflicting settings before any changes.",
    ),
    "R14": (
        "dnf -C repolist --all\ndnf history list",
        "Compare exact enabled IDs/channels and package transaction origins with the approved public/ULN/mirror manifest. For the relevant transaction use dnf history info with its numeric ID. Enter the IDs and provenance reference; resolve prohibited or unknown content with the owner. A cache miss is missing evidence.",
    ),
    "R15": (
        "dnf repolist --enabled",
        "In the site's approved content service inspect role-specific release, Engine or KVM package candidates, dependencies and module metadata. Confirm access from this actual node; DNF queries can contact the service/update metadata. Enter returned versions, source IDs, route and observation time. If the release repository is intentionally enabled later, distinguish evidence from the content owner from actual node reachability.",
    ),
    "R16": (
        "",
        "Open the storage allocation record with its owner. Record vm-data identity, usable capacity in GiB, and the separate required GiB from the approved VM/template budget. Compare assignments to both host IDs before selecting Shared. Array raw capacity alone is insufficient.",
    ),
    "R17": (
        "",
        "Match this host's identity with the storage assignment. Record its initiator/client identity and the actual export or target/LUN mapping in the two fields. Repeat independently on the peer.",
    ),
    "R18": (
        "",
        "Open the storage owner's export policy or array host group/masking view; compare this host's exact identity and intended resource. Record effective authorization and ownership, and confirm exclusivity to this environment. Resolve unknown consumers before use.",
    ),
    "R19": (
        "",
        "Record this host's expected and observed storage paths and fault domains, comparing them with the storage/network plan. Capture present infrastructure evidence separately from sessions or mounts that OLVM will create later.",
    ),
}

PROTOCOL = {
    "NFS": (
        "ip -br address\nip route show\nread -r -p 'Reserved NFS server IP: ' server_ip\nip route get \"$server_ip\"",
        "On the NFS server have the owner inspect the exact export, allowed client subnets, NFS version, access options and usable space for that export. Match both client source addresses/routes. A listed export does not prove a managed mount.",
    ),
    "iSCSI": (
        "sudo cat /etc/iscsi/initiatorname.iscsi\nip -br address\nip route show\nlsblk -o NAME,TYPE,WWN,SIZE",
        "Copy only InitiatorName, portal, target IQN and assigned LUN WWID; match them in the array's initiator/host mapping and verify each approved path. Use existing client evidence; no login/discovery or CHAP secrets are needed here.",
    ),
    "FC": (
        "cat /sys/class/fc_host/host*/port_name\ncat /sys/class/fc_host/host*/port_state\nlsblk -o NAME,TYPE,WWN,SIZE",
        "Compare each HBA WWPN and port state with switch zones, array masking and the intended LUN WWID. Ask the owner to confirm each path and allocation. Never identify a LUN by its device name or capacity alone.",
    ),
}


TCP_CHECK = (
    "<p><b>TCP listener only</b> · On the required source node use the next block only for a site-approved, currently listening TCP destination. "
    "For DNS use the R09 A/AAAA and PTR answers from the required resolver and record the transport actually observed. A fallback to TCP leaves UDP success unconfirmed. "
    "For NTP use the R10 selected source and synchronized tracking from this node. Skip the TCP block for UDP.</p>"
    + commands(
        "read -r -p 'Approved TCP destination IP: ' addr\n"
        "read -r -p 'Approved listening TCP port: ' port\n"
        'nc -vz -w 3 "$addr" "$port"'
    )
    + "<p><b>Synthetic host01 example</b> · Route output <samp>192.0.2.20 dev enp1s0 src 192.0.2.11</samp>. "
    "TCP output <samp>Ncat: Connected to 192.0.2.20:2049.</samp> In the endpoint field enter "
    "<samp>host01 192.0.2.11/enp1s0 → 192.0.2.20 TCP/2049, connected</samp>. "
    "This verifies one TCP connection. Record a refusal or timeout against that flow. A service you have yet to test stays unknown.</p>"
)

NFS_PERMISSIONS = (
    "<p><b>NFS server · storage owner</b> · Match this host’s client address and the approved export. "
    "Enter its absolute local directory path from the export list. Inspect access ACLs and numeric identities "
    "on that directory. For an appliance use its export policy, effective security/ACL and identity-mapping views.</p>"
    + commands(
        "read -r -p 'Local export directory: ' export_dir\n"
        "sudo stat -Lc 'uid=%u gid=%g mode=%a path=%n' -- \"$export_dir\"\n"
        'sudo getfacl -n -p -- "$export_dir"'
    )
    + "<p><b>Synthetic host01 example</b> · The export allows <samp>192.0.2.11(rw,root_squash,no_all_squash)</samp>. "
    "The directory shows <samp>uid=36 gid=36 mode=770 path=/exports/olvm-vm-data</samp> "
    "and <samp>user::rwx, group::rwx, other::---</samp>. "
    "In <b>Protocol access/ownership policy</b> enter the client, export path, export options, effective VDSM UID 36 / KVM GID 36, mode and applicable ACL rights. "
    "Have the owner confirm traversal on required parent directories. With AUTH_SYS, root_squash maps root, while all_squash also maps UID/GID 36 to anonymous IDs. "
    "For all_squash verify anonuid/anongid and their effective rights. Account for ACL masks, named principals and the site's actual security flavor. "
    "Choose Yes for <b>Prepared protocol permissions</b> when the mapped identity has the required access under the actual policy. "
    "Choose No for a verified denial or Unknown when policy, mapping or permissions are missing. Verify exclusive use separately and repeat for host02.</p>"
)


def nfs_engine_permissions(plan):
    resource = next(r for r in plan["resources"] if r["id"] == "engine-storage")
    return (
        "<p><b>NFS server · storage owner</b> · Select the dedicated Engine export <b>"
        + escape(resource["identity"])
        + "</b>. Match this host’s client address and effective UID/GID mapping, including ACL masks and parent traversal.</p>"
        + commands(
            'read -r -p \'Local Engine export directory: \' dir\nsudo stat -Lc \'uid=%u gid=%g mode=%a\' -- "$dir"\nsudo getfacl -n -p -- "$dir"\nnamei -l -- "$dir"'
        )
        + "<p>Enter the effective grant and mapped rights under Protocol access/ownership policy. Confirm prepared permissions and exclusive assignment for this Engine export.</p>"
    )


def readiness(plan, key):
    code, role, resource = key.split("|")
    if not plan["topology"] or code not in READINESS:
        return ""
    cmd, capture = READINESS[code]
    if code == "R01" and plan["topology"] == "she":
        capture = "Compare each physical asset and FQDN with its console. For the future Manager compare its separate reservation ID and FQDN with IPAM/DNS. Verify the actual VM after bootstrap."
    location = (
        where(plan, role)
        if role != "plan"
        else "<p><b>Notebook and approved site records</b></p>"
    )
    if not location:
        return "<p>Apply the selected node’s confirmed FQDN in Plan before collecting this check.</p>"
    if code == "R03":
        name = target_name(plan, role)
        location = (
            "<p><b>Administrator workstation · macOS Terminal or a Bash shell</b>. "
            "Replace YOUR_LOGIN with your approved SSH account. The last argument is the selected node’s planned FQDN. "
            "Compare the host-key type and fingerprint with the independent record from your infrastructure owner "
            "before accepting a first connection. Stop if the key changed or you cannot verify it.</p>"
            + commands(f"ssh -l YOUR_LOGIN {name}")
            + f"<p>After login, run the next block in the remote shell. The first output line must be <samp>{escape(name)}</samp>. Stop on a mismatch.</p>"
            + location
        )
    if code == "R09":
        name = target_name(plan, role)
        cmd = f"dig +short {name} A\ndig +short {name} AAAA\nread -r -p 'Reserved IP address: ' addr\ndig +short -x \"$addr\""
    if code == "R07":
        cmd += "\nread -r -p 'Active interface name: ' nic\nethtool \"$nic\""
    if code == "R12":
        location += "<p>On the selected source node, use the site endpoint list to identify the approved destination IP, service and protocol. Inspect the route and local rules for that flow.</p>"
        cmd += "\nread -r -p 'Approved destination IP: ' addr\nip route get \"$addr\""
    if code == "R13" and role == "engine":
        cmd += "\nread -r -p 'Manager interface name: ' nic\ncat \"/proc/sys/net/ipv6/conf/$nic/disable_ipv6\""
    if code == "R15":
        release = next(t["os_major"] for t in plan["targets"] if t["id"] == role)
        if release in ("8", "9"):
            cmd += f"\ndnf --showduplicates list oracle-ovirt-release-45-el{release}"
            package = "ovirt-engine" if role == "engine" else "vdsm"
            cmd += f"\ndnf --showduplicates list {package}"
            capture += " Inspect Available Packages and its repository column. An Installed Packages row alone does not demonstrate a currently available candidate. If the node cannot see the planned repository yet, request its dated candidate/dependency listing before claiming availability."
    owner_check = ""
    if resource and role != "plan":
        protocol = next(r["protocol"] for r in plan["resources"] if r["id"] == resource)
        cmd, detail = PROTOCOL.get(
            protocol,
            (
                "",
                "Select the assigned protocol and apply the plan before collecting this evidence.",
            ),
        )
        capture += " " + detail
        if protocol == "NFS":
            owner_check = (
                "<p>On the Linux NFS server, ask the storage owner to list the exports.</p>"
                + commands("sudo exportfs -v")
            )
            if code == "R18":
                owner_check += (
                    NFS_PERMISSIONS
                    if resource == "vm-data"
                    else nfs_engine_permissions(plan)
                )
    return (
        location
        + (commands(cmd) if cmd else "")
        + (TCP_CHECK if code == "R12" else "")
        + owner_check
        + "<p><b>What to capture</b> · "
        + escape(capture)
        + "</p>"
    )


MANIFEST = """
<h3>Qualify the target before preparing it</h3>
<p>Select the Manager first, then qualify each KVM host. With the content owner open the approved
release manifest or channel/mirror inventory. Enter major.minor, architecture and the exact bootable
kernel build. For each required package click <b>Add row</b>, entering name, numeric epoch (0 when absent),
version, release, architecture and repository/channel ID. List effective repository IDs and module
states one per line. Copy the approved content route, dated qualification reference, security,
SELinux and firewall policy, required service names/states and network paths from the build and security plans.
Appliance/guest entries apply to SHE; leave the standalone defaults. Click <b>Apply qualified manifest</b>.
Apply the verification cycle before collecting observations. In <b>1 · Preparation checks</b>, choose
Prepare standalone Engine setup for engine, or Prepare host enrollment for the selected host.</p>
"""

PRECHECK_COMMANDS = """date --iso-8601=seconds
command -v olvm-pre-check.py
rpm -qf "$(command -v olvm-pre-check.py)"
sudo olvm-pre-check.py
precheck_rc=$?
printf 'Precheck exit status: %s\\n' "$precheck_rc"
date --iso-8601=seconds"""


def preparation(session, key):
    stage, check, role, _, _ = key.split("|")
    plan = session.plan
    if stage not in (
        "she-first-deploy",
        "engine-deploy",
        "host-enroll",
    ):
        return ""
    node = next(t for t in plan["targets"] if t["id"] == role)
    intro = where(plan, role)
    if not intro:
        return "<p>Resolve the target in Checkpoint A and refresh current A dependencies.</p>"
    now = readiness_model.utcnow()
    gaps = (
        session.qualifications()
        + session.lifecycle_gaps()
        + session.dependency_gaps(now)
    )
    if (
        session.pending
        or session._data["needs_new_cycle"]
        or not session.cycle["id"]
        or not stamp(session.cycle["start"]) <= now < stamp(session.cycle["expiry"])
    ):
        gaps.append("Settle pending edits and use a current preparation cycle.")
    if gaps:
        return (
            intro
            + "<p><b>Hold preparation.</b> Review the target in 2 · Manifest and cycle. Recollect the listed A observations and click Refresh current A dependencies for changed facts. An already completed action needs independent verification in Deploy and verify.</p><ul>"
            + "".join(f"<li>{escape(g)}</li>" for g in gaps)
            + "</ul>"
        )
    major = node["os_major"]
    engine = role == "engine"
    uek = node["kernel"].startswith("UEK")
    needs_boot = engine or uek
    steps = "<p><b>Order on this node</b> · Verify the content route, prepare packages and boot, collect the original vendor precheck (P03)"
    steps += ", install the approved Engine package, " if engine else ", "
    steps += "then record installed software (P01) and current dependencies (P02). Review each package proposal and stop on unexpected origins, versions or removals.</p>"
    if check == "P03":
        previous = session.observations.get(key)
        if previous and (
            session.result(key, now)[0] == "PASS"
            or (
                (engine or stage == "she-first-deploy")
                and not session.engine_install_outstanding(now)
            )
        ):
            return (
                intro
                + "<p><b>Review the existing precheck receipt.</b> For a current reconciliation select the same-profile original from Original precheck receipt. Keep its tool, start/end, exit and findings unchanged. Supply the actual time, current method and reason for this review. When a requirement failed or the qualified build changed, stop with the SC and determine the required correction and new original run.</p>"
            )
        if (
            engine or stage == "she-first-deploy"
        ) and not session.engine_install_outstanding(now):
            return (
                intro
                + "<p>Hold the first precheck. Record this node’s qualified boot and confirmed unstarted Engine or bootstrap package transaction under P01. If the install already happened or its effects are uncertain, reconcile the original evidence with the SC.</p>"
            )
        return (
            intro
            + steps
            + "<p><b>Vendor precheck · sudo, after applicable boot verification</b>. The check may refresh caches and perform a DNF dry run. If the executable/package is missing, stop for the content owner before invoking it. Run each line in the same shell; capture the exit status immediately.</p>"
            + commands(PRECHECK_COMMANDS)
            + (
                "<p>Enter the owning package version and exact invocation/reference, first and last timestamp, "
                "and numeric exit status. Add one Findings row per reported check with category, PASS/WARN/FAIL, "
                "observed text and disposition/source. Preserve every warning and failure. For an original run "
                "choose Original run / no earlier receipt and enter this run’s own times and findings. After a reboot while installation is pending, run a fresh precheck on the current qualified boot. For a later reconciliation select the original receipt and explain "
                "what changed, retaining its times. Set the actual collection time, origin, method, location, "
                "reviewer and outcome. Click <b>Record and evaluate check</b>. A summary line alone is insufficient.</p>"
            )
        )
    if check == "P02":
        if (
            not engine
            and major == "9"
            and plan["topology"] == "standalone"
            and next(t for t in plan["targets"] if t["id"] == "engine")["os_major"]
            == "8"
        ):
            intro += "<p>Hold this host's enrollment. S04 requires a repository-definition refresh on the OL8 Manager before it can add a later-major host. Have the SC qualify that procedure for this build.</p>"
        cmd = "getenforce\ngetenforce | tr '[:upper:]' '[:lower:]'\nfips-mode-setup --check\nsystemctl is-enabled firewalld\nsystemctl is-active firewalld\nsudo firewall-cmd --get-active-zones\nip -br address\nip route show"
        if engine:
            cmd += "\nsysctl net.ipv6.conf.all.disable_ipv6\nread -r -p 'Manager interface: ' nic\ncat \"/proc/sys/net/ipv6/conf/$nic/disable_ipv6\""
        return (
            intro
            + steps
            + commands(cmd)
            + (
                "<p>Reconcile Checkpoint A's Minimal build record, role and authorized changes against the transaction history. "
                "Enter the actual security policy. For a lowercase SELinux manifest enter the lowercase output (Enforcing becomes enforcing, Permissive becomes permissive). For other manifests match the documented spelling of the observed mode. In Firewall enter the boot-enablement output from is-enabled (for example enabled, disabled, or static). Use is-active for the observed running service state (for example active or inactive). Preserve any mismatch. For each required service, check its running state.</p>"
                + commands(
                    "read -r -p 'Required service unit: ' unit\nsystemctl is-active \"$unit\""
                )
                + "<p>Enter the service name, expected and actual state. Recheck the approved network paths from their original "
                "viewpoints. In Continuity identify the changes and current supporting observations. "
                + (
                    "For Manager IPv6 compare the global and management-interface results with enabled (0)."
                    if engine
                    else "In the verified Manager open Administration Portal → Compute → Clusters and Data Centers. Copy the actual Engine FQDN/build from E01, data center/cluster identity and compatibility from fresh E02; compare with this host's profile."
                )
                + " Record the observed facts, reviewer, collection time and method. Open an issue for a differing dependency.</p>"
            )
        )
    route = escape(session.profiles[role]["content_route"])
    profile = session.profiles[role]
    repo_ids = ", ".join(escape(r) for r in profile["repositories"])
    route_text = f"<p><b>Approved content route</b> · {route}. Compare effective IDs with <b>{repo_ids}</b> and the bootable kernel with <b>{escape(profile['kernel'])}</b>. For ULN or a managed mirror, have the content owner select this host and enable the qualified channels in the site's content service. In ULN use Systems → this node → Manage Subscriptions, add each qualified channel, and Save Subscriptions. Confirm effective IDs and availability from this node. For Oracle public yum, verify BaseOS is reachable and use the matching release RPM. Do not mix routes.</p>"
    changes = (
        "<p>On public yum only, list the repository definitions. On managed routes, use the qualified channel or mirror procedure.</p>"
        + commands("dnf repolist --all")
        + "<p>If the approved, defined BaseOS repository is disabled on public yum, enable it. If the ID or command is absent, stop for the content owner.</p>"
        + commands(f"sudo dnf config-manager --enable ol{major}_baseos_latest")
        + "<p>Once the approved content is available, install the matching release package and list the enabled repositories.</p>"
        + commands(
            f"sudo dnf install oracle-ovirt-release-45-el{major}\nsudo dnf clean all\ndnf repolist --enabled"
        )
    )
    # Show only literal IDs from the reviewed manifest; never interpolate
    # punctuation, shell options, wildcards or a missing repository definition.
    if all(
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", rid)
        for rid in profile["repositories"]
    ):
        changes += (
            "<p>On public yum, list the repository definitions again after installing the release RPM.</p>"
            + commands("dnf repolist --all")
            + "<p>Compare each exact manifest ID with its enabled/disabled status. For each defined, approved ID still marked disabled, run only its matching line below. Skip IDs already enabled. A missing definition or an unexpected extra repository needs the content owner. On ULN or a managed mirror, use the owner’s channel procedure.</p>"
        )
        changes += commands(
            "\n".join(
                f"sudo dnf config-manager --enable {rid}"
                for rid in profile["repositories"]
            )
        )
        changes += (
            "<p>List the enabled repositories again.</p>"
            + commands("dnf repolist --enabled")
            + "<p>Verify the effective IDs against the manifest before installing the next package. Capture the exact enabled IDs in P01.</p>"
        )
    else:
        return (
            intro
            + "<p>Hold preparation. Ask the content owner to verify the exact repository IDs in this target’s manifest.</p>"
        )
    if uek:
        changes += (
            "<p>On this qualified UEK route review and install the matching module package.</p>"
            + commands("sudo dnf install kernel-uek-modules-extra")
        )
    if engine and uek:
        changes += (
            "<p>On the dedicated OL8 Manager only, review and accept the approved update transaction.</p>"
            + commands("sudo dnf update")
        )
    if needs_boot:
        changes += (
            "<p>Before reboot, record the kernel transaction time if this route updated UEK. For an RHCK Manager leave the UEK transaction time empty. Record the current boot ID.</p>"
            + commands("cat /proc/sys/kernel/random/boot_id")
            + "<p>At the prescribed reboot point, save your work and confirm console recovery. Use the following systemd command only when authorized by the site's reboot procedure for this node.</p>"
            + commands("sudo systemctl reboot")
            + "<p>Reconnect to the same node. Check the identity, new boot ID, running kernel and default kernel.</p>"
            + commands(
                "hostname -f\ncat /proc/sys/kernel/random/boot_id\nuname -r\nsudo grubby --default-kernel"
            )
            + (
                "<p>Verify the new boot ID and qualified running kernel. In P01 record the boot and kernel transaction time, select Confirmed not started after checking the package state, and leave future installation facts empty. Record P03 next, then finish P01 with the later bootstrap tool/appliance transaction.</p>"
                if stage == "she-first-deploy"
                else "<p>Verify the expected identity, changed boot ID and qualified kernel, then record these facts in P01 before opening P03 for the precheck. Stop on an incorrect boot.</p>"
            )
        )
    else:
        changes += "<p>On an RHCK KVM host Oracle's UEK modules/reboot step does not apply. Inspect the current boot and any separately approved site change before recording whether a reboot was required.</p>"
    precheck = next(k for k in session.required() if "|P03|" in k)
    if key in session.observations:
        changes = "<p>Installed-state evidence already exists. Review completed transactions and their observed effects before making any further change.</p>"
    elif precheck in session.observations:
        changes = "<p>A vendor precheck was recorded for this node. Keep its package/boot history and verify its result before continuing.</p>"
    if engine and session.engine_install_ready(now):
        changes += (
            "<p>Only after the original OL8 precheck has been reviewed successfully, install the selected Engine build. Compare DNF's proposed version-release with the plan before accepting. Record the Engine transaction time separately from kernel preparation.</p>"
            + commands("sudo dnf install ovirt-engine")
        )
    elif engine:
        changes += (
            "<p>Before the first Engine installation, check whether the Engine package is already installed and compare the result with the approved transaction history.</p>"
            + commands("rpm -q ovirt-engine")
            + "<p>If installation is confirmed outstanding, record the boot and observed software in P01, select <b>Confirmed not started</b>, leave the future Engine installation time blank, then click <b>Record and evaluate check</b>. P01 stays incomplete. When a new precheck or evidence correction makes the P01 interpretation stale, confirm the unchanged boot and outstanding install in P01 and click Record and evaluate check again. Select P03, collect and record the original vendor precheck, then return to P01. If the install was attempted with uncertain effects, select <b>Failed or uncertain</b> and resolve the actual state with the SC. If installed, select <b>Installed</b> and record its actual transaction and packages.</p>"
        )
    elif stage == "she-first-deploy":
        changes += "<p>Review the original P03 precheck before installing the bootstrap software. Enter its findings first, then return to P01.</p>"
        if session.engine_install_ready(now):
            changes += (
                "<p>On host01 review the proposed setup tool and appliance transaction. Compare the full appliance NEVRA, source and guest contents with the approved manifest before confirming. Decline a different candidate and obtain the exact approved package from the content owner.</p>"
                + commands(
                    "sudo dnf install ovirt-hosted-engine-setup ovirt-engine-appliance"
                )
            )
        changes += (
            commands("rpm -q ovirt-hosted-engine-setup ovirt-engine-appliance")
            + "<p>Copy the setup tool version-release, exact installed appliance identity and its verified guest contents and sizing. Before installation, compare the RPM query and DNF history, select Confirmed not started only for a verified clean state, leave future tool, appliance and install time empty, and verify the boot ID, time and running/default kernel. For that partial P01 select <b>Review outcome → PASS</b> only for the verified boot and unstarted transaction. Enter your reviewer, method and rationale, then click <b>Record and evaluate check</b>. The P01 result stays <b>BLOCKED</b> until the setup tool and appliance are installed. P03 can now use that boot evidence. If the boot is unverified, choose BLOCKED or NOT TESTED and resolve it before P03. An attempted or ambiguous transaction requires Failed or uncertain and SC review. After installation select Installed, preserve the original boot/precheck and use the actual transaction end for installation time.</p>"
        )
    elif not engine:
        changes += "<p>The later enrollment installs VDSM. Leave enrollment-created packages, accounts and storage connections for their native steps.</p>"
    rpm = "rpm -q --qf '%{NAME} %{EPOCHNUM} %{VERSION} %{RELEASE} %{ARCH}\\n' "
    packages = [f"oracle-ovirt-release-45-el{major}"]
    if engine:
        packages.append("ovirt-engine")
    packages.extend(p["name"] for p in profile["packages"])
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", name) for name in packages):
        return (
            intro
            + "<p>Hold preparation. Correct the RPM name in the target manifest against the content owner's listing, then review the manifest again.</p>"
        )
    package_query = rpm + " ".join(dict.fromkeys(packages))
    return (
        intro
        + steps
        + route_text
        + (
            "<details open><summary><b>Package and boot changes · perform once, in order</b></summary>"
            + changes
            + "</details><p><b>Read back installed state</b> · after the prescribed steps</p>"
            + commands(
                'cat /etc/os-release\nuname -m\nuname -r\nsudo grubby --default-kernel\ncat /proc/sys/kernel/random/boot_id\ndate --date="@$(awk \'$1 == "btime" {print $2}\' /proc/stat)" --iso-8601=seconds\ndnf history list\ndnf repolist --enabled\ndnf module list --enabled\n'
                + package_query
            )
            + "<p>Record VERSION_ID, architecture, running build and the build after /boot/vmlinuz- in the default path. Query each additional manifest package by the same RPM format. Select the DNF transaction from history and check its source and time.</p>"
            + commands("read -r -p 'Transaction ID: ' txn\ndnf history info \"$txn\"")
            + "<p>Enter package rows, actual enabled repo IDs and applicable module states. For unknown origins, request owner review. Capture install time with timezone, reboot required/completed, actual boot ID/time and the change reference. "
            + (
                "After the Engine installation choose Installed. Use its transaction for installation time. For UEK supply the earlier kernel transaction time. For RHCK supply the observed reboot without inventing a kernel transaction."
                if engine
                else (
                    "Use the later bootstrap tool/appliance transaction end for installation time and the earlier UEK transaction for kernel preparation."
                    if stage == "she-first-deploy"
                    else "Use the relevant host preparation transaction for installation time."
                )
            )
            + " After updating final P01, return to P03, select the original receipt and record its current interpretation. If P01 is then stale, open P01, verify its unchanged facts and click Record and evaluate check again. On host01, complete any first-SHE Engine-storage P04 as well. When the initial preparation passes, click <b>Deploy and verify → Continue current preparation</b>. After preparing a host, return to the existing deployment record and click <b>Reconcile preparation</b>. For each postcondition marked stale, recheck the actual Engine, placement and any previously enrolled host; record current findings under the original action ID. Then review the next enrollment.</p>"
        )
    )


CHOICE_HELP = """
<p>Use the IP reservations for the Manager and each host. From the trusted build sheet record the
dedicated node's independent asset ID, planned authentication mode, intended
data center/cluster names, CPU baseline, compatibility, management network, and existing/new placement.
Use the qualified VDSM package version-release for each host. Enter the issuing CA fingerprint from
the site trust store or trusted Manager console. If setup creates that CA, obtain and enter the
fingerprint after setup, before verifying browser trust. Leave Manager-assigned IDs empty until they
exist. For a new object obtain its actual UUID from the creation record and match it independently in
the Manager's object detail or authorized read-only API. The Engine storage domain ID applies only to SHE.
Click <b>Record intended choices</b>. Changed choices invalidate current verification; collect fresh
postchecks in order, preserving earlier actions and receipts.</p>
"""


def deployment_action(session, action, role, gaps):
    plan = session.plan
    if action == "placement-configure":
        node = "engine" if plan["topology"] == "standalone" else "engine-vm"
    else:
        node = role
    header = (
        f"<p><b>Target</b> · {escape(node)} · {escape(target_name(plan, node))}</p>"
    )
    if gaps:
        return (
            header
            + "<p><b>Before this action</b></p><ul>"
            + "".join("<li>" + escape(g) + "</li>" for g in gaps)
            + "</ul>"
        )
    review = (
        "<p>Enter reviewer and rationale, then click <b>Capture pre-action review</b>. Keep the returned review ID. Check the target and review expiry at the actual start. On the authorized admin terminal, collect the timestamp with timezone at both the actual start and end of the action.</p>"
        + commands("date -u '+%Y-%m-%dT%H:%M:%S+00:00'")
    )
    if action == "standalone-setup":
        body = (
            where(plan, role)
            + commands("sudo engine-setup")
            + (
                "<p>For the qualified new standalone PoC, answer the wizard as follows.</p><ol><li>Cinderlib integration → <b>No</b>; configure Engine on this host → <b>Yes</b>; OVN provider → <b>No</b>.</li><li>Manager DNS name → the verified FQDN above. Keycloak single sign-on → <b>Yes</b>. Enter the administrator password only at the native prompt.</li><li>Configure the Data Warehouse on this Manager → <b>Yes</b>. Engine and history database locations → <b>Local</b>. For a new dedicated Manager with site approval for setup-managed PostgreSQL choose <b>Automatic</b>. Stop if an existing database or workload could be affected.</li><li>Use the approved console proxy, web certificate and firewall choices. If the security team manages the rules, coordinate its changes and confirm the listed ports from the administrator and host networks.</li><li>Compare the final summary with the approved plan, then press <b>Enter</b> to apply. Wait for the sign-in details. Record the outcome, dedicated node identity and a private log reference. If setup stops, retain the reported error and actual end time; review the protected log with the SC before retrying.</li></ol>"
            )
        )
    elif action == "first-she":
        from she_guide import first_host_action

        body = first_host_action(session)
    elif action == "placement-configure":
        c = session.choices
        body = (
            f"<p>In the trusted Administration Portal choose <b>Compute → Data Centers → New</b> if needed. Enter <b>{escape(c['dc_name'])}</b>, approved storage type, compatibility and quota, review, then OK. "
            f"For the cluster choose <b>Compute → Clusters → New</b>, select that data center and enter <b>{escape(c['cluster_name'])}</b>. Select network <b>{escape(c['network'])}</b>, CPU <b>{escape(c['cpu'])}</b> and compatibility <b>{escape(c['compatibility'])}</b>. Review virtualization, switch and firewall settings, then OK. Record resulting IDs, names and any partially created object. For an existing placement go directly to E02.</p>"
        )
    else:
        host = escape(target_name(plan, role))
        cluster = escape(session.choices["cluster_name"])
        body = (
            f"<p>In the trusted Manager open <b>Compute → Hosts → New → General</b>. Select data center <b>{escape(session.choices['dc_name'])}</b> and verified cluster <b>{cluster}</b>, enter the planned display name and hostname <b>{host}</b>, check the SSH port, then expand <b>Authentication</b>. For <b>SSH PublicKey</b>, copy the Manager public key displayed there. In a separate authorized root console, verify the target is <b>{host}</b>.</p>"
            + commands("hostname -f")
            + "<p>Compare the public-key fingerprint with the trusted Manager record. Prepare the authorized-keys file and list its fingerprints, preserving existing keys.</p>"
            + commands(
                "install -d -m 700 /root/.ssh\ntouch /root/.ssh/authorized_keys\nchmod 600 /root/.ssh/authorized_keys\nssh-keygen -lf /root/.ssh/authorized_keys"
            )
            + "<p>If the verified fingerprint is absent, open the authorized-keys file.</p>"
            + commands("vi /root/.ssh/authorized_keys")
            + "<p>In the editor press <b>G</b>, then <b>o</b>, paste the single public-key line, press <b>Esc</b>, enter <b>:wq</b> and press Enter. Where SELinux is in use, restore the file contexts.</p>"
            + commands("restorecon -v /root/.ssh /root/.ssh/authorized_keys")
            + "<p>List the fingerprints again and verify the Manager fingerprint.</p>"
            + commands("ssh-keygen -lf /root/.ssh/authorized_keys")
            + "<p>For the approved password route choose Password and enter the credential only in the trusted native portal. Keep keys and credentials out of this notebook. "
            + (
                "Select <b>Hosted Engine → Deploy</b> for host02 and verify the existing Engine domain. "
                if plan["topology"] == "she"
                else ""
            )
            + "Select <b>OK</b> in New Host. When <b>Power Management Configuration</b> appears, follow the site decision. To defer power management, select <b>OK</b> in that dialog. To enable it, select <b>Configure Power Management</b>, complete the approved fencing settings and select <b>OK</b>. Under <b>Compute → Hosts</b>, select this host and follow installation progress in the details pane while Status reads <b>Installing</b>. When the status becomes <b>Up</b>, independently verify the host identity and status in E03. Record the event reference, assigned host identity, timing and actual outcome. For an error retain the partial result and inspect Events. Do not submit a duplicate enrollment.</p>"
        )
    if plan["topology"] == "she" and action in ("first-she", "host-enroll"):
        body += "<p>After recording this outcome, open Checkpoint A and recollect the current dependencies for each affected physical host, the plan and Engine reservation. Preserve original Minimal Install evidence. In B click <b>Refresh current A dependencies</b>. Select <b>Verify attached host storage</b> for each enrolled host with affected Engine P04 rows, then <b>Reconcile preparation</b> in Deploy and verify. VM-data access may still be pending. Recheck any stale E01–E04 rows in order before the next review.</p>"
    return (
        header
        + review
        + body
        + "<p>In <b>Record native outcome</b> enter this review ID, actual start/end, outcome, actual object and effect. Then open <b>Verify independent postconditions</b> and select the matching binding. For the next host select its Prepare host enrollment stage in B. After each native change, recollect the current A dependencies listed for that target and plan, use B → Refresh current A dependencies, then Deploy and verify → Fresh cycle and linked preparation → Reconcile preparation. Retain the original installation provenance and precheck receipt. Repeat the final dependency review after host02 enrollment.</p>"
    )


def deployment_check(session, key):
    plan = session.plan
    check, role = key.split("|")
    engine_role = "engine" if plan["topology"] == "standalone" else "engine-vm"
    engine = target_name(plan, engine_role)
    if not engine or (check == "E03" and not target_name(plan, role)):
        return "<p>Apply the confirmed Manager and selected host identities in Plan before collecting this observation.</p>"
    if check == "E01":
        identity_source = (
            "VM UUID from Compute → Virtual Machines → HostedEngine or the authorized read-only Manager API"
            if engine_role == "engine-vm"
            else "node identity from the independent asset/console record"
        )
        body = (
            where(plan, engine_role)
            + commands(
                "ip -br address\ncat /etc/os-release\nrpm -q --qf '%{VERSION}-%{RELEASE}\\n' ovirt-engine\nsystemctl is-active ovirt-engine.service\nsudo openssl x509 -in /etc/pki/ovirt-engine/ca.pem -noout -fingerprint -sha256"
            )
            + (
                f"<p>From the administrator browser open <b>https://{escape(engine)}/ovirt-engine</b> → Administration Portal. Verify the certificate chain against the separately trusted CA (if a custom web CA is used, compare that issuing CA instead). Sign in using the approved realm, e.g. admin@ovirt for Keycloak, and confirm the portal opens. In Portal URL enter only the canonical HTTPS Manager address and portal path (for example <code>https://{escape(engine)}/ovirt-engine/</code>). Omit credentials, query strings, fragments and sign-in redirects. Record authentication mode, verified CA identity and trust method separately. Copy the name/address, {identity_source}, package build in the plan's format, VERSION_ID and service state. Inspect service status or Events on failure.</p>"
            )
        )
    elif check == "E02":
        body = "<p>In the authenticated Manager open <b>Compute → Data Centers → selected data center</b> and <b>Compute → Clusters → selected cluster</b>. Inspect General and Logical Networks. Copy both names and IDs, CPU baseline, compatibility, management network and actual data-center state. For an ID absent in the installed portal, use the site's authenticated read-only Manager API, GET /ovirt-engine/api/datacenters and GET /ovirt-engine/api/clusters; match the name, parent and id attribute. Capture only the selected values. Select storage pending only when Events and the storage view confirm this is the sole cause of Uninitialized. Stop for an unexplained state.</p>"
    else:
        body = (
            where(plan, role)
            + commands(
                "ip -br address\ncat /etc/os-release\nuname -r\nrpm -q --qf '%{VERSION}-%{RELEASE}\\n' vdsm"
            )
            + (
                f"<p>In <b>Compute → Hosts</b> select the row for <b>{escape(target_name(plan, role))}</b>. Check General, Network Interfaces and Events. Match Manager host UUID, cluster UUID, FQDN and resolved management IP against the enrolled object; when needed use authorized GET /ovirt-engine/api/hosts to locate the host id and cluster link. Copy VERSION_ID, running kernel, actual agent version-release and current portal status. Check management network/interface connectivity and current Manager communication before selecting Management path verified. Installing is still pending; NonOperational needs investigation.</p>"
            )
        )
    return (
        body
        + "<p>Use the matching native action ID, actual observation time, outcome, reviewer, location/method and rationale. Click <b>Record independent observation</b>. Review Engine and placement first, then host01 and host02 separately. If recording new assigned IDs invalidated an earlier check, re-observe it in order. Both host rows must show current Up with distinct identities in the same intended cluster; a missing peer keeps this walkthrough incomplete.</p>"
        + (
            "<p><b>Finish the walkthrough</b> · In Deploy and verify, confirm E01, E02 and both E03 rows are current and passing. Click <b>Save new local record</b> and <b>Export static report</b> using the approved record location. Keep the record ID and report reference. Synthetic evidence stays labeled Practice only.</p>"
            if key == "E03|host02" and plan["topology"] == "standalone"
            else ""
        )
    )
