"""Customer-side instructions for continuing a standalone NFS deployment."""

from html import escape

from storage_network_catalog import canonical_protocol

from standalone_field_help import NOW, details, table, time_help
from preparation_model import vm_data_nfs as applies
from standalone_guide import commands, where

HANDOFF = """<h3>Continue with shared VM storage</h3>
<p>Keep this deployment open. In <b>Checkpoint A → 2 · Checks</b>, recollect the due host and plan dependencies for both hosts after the latest enrollment. Include the VM-data rows for host01 and host02. In B click <b>Refresh current A dependencies</b>. Keep the original R04 build record. In <b>Checkpoint B</b> select <b>Prepare native storage attachment</b>
for <b>host01 / vm-data</b>. Complete P01–P04, then select <b>host02 / vm-data</b> and repeat
from that host. These rows establish readiness to use the assigned export before OLVM connects to it.
Keep the original installation times and boot identity when reviewing earlier work.</p>
<p>In <b>Deploy and verify → Fresh cycle and linked preparation → Reconcile preparation</b>, bring
both sets of checks into the current deployment. Recheck any stale Engine, placement or host rows against
the portal using the original action IDs. Once both distinct hosts show Up, open <b>Storage and networks →
Continue current deployment</b>. If you already continued this record, click <b>Reconcile deployment</b>
instead. Check the displayed Engine, data center, cluster and both host IDs against Deploy and verify.</p>"""

SHE_HANDOFF = """<h4>Continue the saved two-host SHE deployment</h4>
<p>In <b>Storage and networks</b> enter your saved deployment JSON path, click <b>Open / preview record</b>,
then <b>Continue historical deployment</b>. The linked A, B and deployment tabs show the same
two hosts, the Manager VM and its dedicated Engine domain. Compare their IDs with the saved report.
In a later session, review the expiry in each tab. Begin a current cycle in A for expired dependencies,
recollect the due host, Manager VM and plan rows, refresh A in B, then review each required B check.
Use the original precheck run and its boot witness when reconciling an earlier installation.
Reconcile preparation in Deploy and verify and begin a current deployment cycle if prompted. Recollect
E01–E05 from the portal and both hosts, using the original completed action IDs. For E04 select each host’s
own fresh Engine-domain P04 preparation and managed access IDs. Click <b>Reconcile deployment</b>
in Storage and networks, begin a fresh storage/network cycle when due and collect new observations.
The original bootstrap and enrollment each happened once.</p>"""

SHE_WINDOW = """<p><b>To prepare the selected host</b>, start with both hosts Up, both domain paths working and
access to each independent recovery console. In <b>Compute → Hosts → peer → General</b> check available CPU and memory
against <b>Compute → Virtual Machines → HostedEngine → General</b>. Confirm that the peer is an eligible
SHE participant on the qualified release, has working HA services, Engine storage and migration network, and can absorb the Manager and any running workload.
Record the normal SN04 and both SN09/SN10 observations. Stop if either HA view is old, the owners disagree, the peer lacks capacity,
or Manager or console access is uncertain. The sample initially runs the Manager on host01.</p>
<p>With the SC and site change owner, select <b>Compute → Hosts → selected host → Management → Maintenance → OK</b>.
Watch Tasks/Events and the actual HostedEngine host. When the selected host reaches Maintenance, repeat the
two HA reads and confirm one healthy Engine on the Up peer. Record a new SN04 for that window.
Use <b>Capture prerequisite review</b> only when the observed identities and owner agree. After mapping and
Activate, wait for Up and repeat both HA reads, management and storage checks. Observe the actual owner again
before host02. For the host02 window, verify that host01 can carry the Manager, then wait for both HA views
to show it healthy on host01 before applying host02's mapping.</p>"""


def she_ha_evidence(plan):
    parts = [
        "<p><b>Manager portal</b> · Open Compute → Data Centers, Clusters and Hosts. Copy both object IDs and both host states. "
        "In Compute → Virtual Machines → HostedEngine confirm the Manager VM UUID and its current host. In Storage → Domains verify the dedicated Engine domain UUID and state. "
        "Use authorized read-only Manager object details/API for UUIDs if the portal hides them. Record the actual VM-data UUID separately in SN01.</p>"
    ]
    for host in ("host01", "host02"):
        parts += [
            where(plan, host),
            commands(
                "sudo hosted-engine --vm-status\nsystemctl is-active ovirt-ha-agent ovirt-ha-broker\nfindmnt -rn -t nfs,nfs4 -o TARGET,SOURCE,OPTIONS\ndate --iso-8601=seconds"
            ),
            f"<p>Fill the <b>{host}</b> fields from this terminal. Client FQDN comes from hostname -f. Match the single up/good VM entry’s hostname to host01 or host02 for owner. "
            "Match its identity and Engine-domain backing to the portal UUIDs. Select healthy current only when both participant records are up to date, exactly one VM is up/good and the portal confirms its placement. "
            "Read local maintenance for this participant and global maintenance for the cluster. Verify peer eligibility, available capacity and HA service state for this host. Paste the last date output into its HA time field.</p>",
        ]
    return (
        "".join(parts)
        + "<p>In normal operation use cause none, affected hosts empty, sequence ref and exit condition none, maintenance ref/time empty. During a window select cause maintenance, enter only the affected host, its Maintenance event time, actual sequence/task reference, the matching planned maintenance reference and exit condition. Observe Manager and peer availability. Set New collection time after both host readbacks.</p>"
    )


CLIENT = """rpm -q nfs-utils
id -u vdsm
getent group kvm
read -r -p 'Approved NFS server FQDN: ' server
getent ahostsv4 "$server"
read -r -p 'Confirmed NFS server IPv4 address: ' server_ip
ip route get "$server_ip" """

OWNER = """read -r -p 'Assigned local export directory: ' export_dir
sudo exportfs -v
namei -l -- "$export_dir"
sudo stat -Lc '%u:%g %a %n' -- "$export_dir"
sudo getfacl -n -p -- "$export_dir"
df -B1 --output=avail -- "$export_dir" """

MOUNT = "findmnt -rn -t nfs,nfs4 -o TARGET,SOURCE,FSTYPE,OPTIONS\nnfsstat -m"
LINK = """ip -br link
ip -d link show type vlan
ip -br address
ip route show default
read -r -p 'Confirmed Manager IPv4 address: ' engine_ip
ip route get "$engine_ip" """

PREP_FIELDS = (
    (
        "identity / server export / protocol",
        "Copy the assigned server:/export from the storage owner, compare it to Checkpoint A, and enter the complete identity in both text fields. Enter NFS.",
    ),
    (
        "host identity",
        "Paste only the complete hostname -f output from the selected host. Put the interface and src address from ip route get in paths. Compare that source to the export rule.",
    ),
    (
        "ownership / policy / identity mapping",
        "Enter the owner’s allocation reference and new-domain intent. Before creation obtain unused status; after creation reconcile ownership to the assigned domain UUID. Copy the matching effective client/rights and mapped UID:GID, including directory rights/ACL and ancestor traversal.",
    ),
    (
        "reachable / path policy / paths",
        "Verify the required NFS service from this client using the site-approved NFS-version-specific endpoint tests. Reuse the method in Checkpoint A R12. Enter the qualified path count, client interface/source, server endpoint and observed result. A route or DNS lookup alone cannot establish reachability.",
    ),
    (
        "capacity / nfs version",
        "From the owner’s allocation/quota and the bytes available on the exported filesystem, enter usable whole GiB (bytes divided by 1073741824, rounded down, limited by the allocation). On each host compare it to required_gib in Checkpoint A R16 for vm-data. Qualify a missing budget with the workload owner. Copy the qualified server/client NFS version. After attachment compare to vers= in the managed mount.",
    ),
)

ACCESS_FIELDS = (
    (
        "identity / protocol / host identity",
        "Enter the assigned export and NFS. For host identity paste only hostname -f from this client. Enter the interface and src address in paths.",
    ),
    (
        "server export / nfs version",
        "Copy SOURCE and vers= from the matching findmnt row. Resolve a displayed server IP or alias with the storage owner before binding it to the planned identity. Preserve the displayed value and reconciliation in the method.",
    ),
    (
        "connected / connection",
        "Select Yes only for this host's Manager-managed mount. Record the actual TARGET, SOURCE, FSTYPE and OPTIONS. Check the domain UUID against Manager details. A missing row keeps this host incomplete.",
    ),
    (
        "authorized / identity mapping",
        "Reconcile client address, granted export/ACL and mapped UID:GID with the storage owner, the actual mount options, and current Manager/VDSM access results for this host. An rw option alone cannot establish authorization.",
    ),
    (
        "paths match / paths / domain",
        "Compare every observed usable path to the site policy. Record the actual client interface/source and server endpoint, plus the domain UUID from Storage → Domains. Investigate access/path errors in Events for this host and domain.",
    ),
)


def assignment_matches(storage):
    """Some historical plans used an opaque allocation reference for identity."""
    identity = storage["identity"]
    return ":/" not in identity or canonical_protocol(
        "server_export", identity
    ) == canonical_protocol(
        "server_export", storage["server"] + ":" + storage["export"]
    )


def p04(plan, host, part, *, before=False):
    body = where(plan, host) + commands(CLIENT.strip())
    if part == "prepare":
        sample_ip = "192.0.2.11" if host == "host01" else "192.0.2.12"
        body += (
            "<p><b>Same KVM host · approved NFSv4 TCP endpoint only</b>. With the storage owner’s confirmed server address from the previous block, "
            "test its approved listening TCP port from this shell. For a different version/transport use the independently qualified service list.</p>"
            + commands("""read -r -p 'Approved NFS TCP port: ' port
nc -vz -w 3 "$server_ip" "$port" """.strip())
            + "<p><b>Fictional result</b> · <samp>Ncat: Connected to 192.0.2.20:2049.</samp> Record the client, server, TCP/2049 and actual result in paths. "
            "This checks the listener; export permissions come from the owner’s effective policy.</p>"
            + "<p><b>NFS storage owner · Linux NFS server</b>. On the server verify the directory and its ancestors, effective client rules, "
            "owner, mode, ACL and quota. For an appliance ask its owner for the corresponding export and capacity view.</p>"
            + commands(OWNER.strip())
            + "<p><b>Fictional output</b> · <samp>36</samp> and <samp>kvm:x:36:</samp> give UID and GID 36. "
            f"A route ending <samp>dev ovirtmgmt src {sample_ip}</samp> identifies the {host} client. "
            "The final numeric line <samp>214748364800</samp> is 200 GiB if the allocation permits it.</p>"
        )
    else:
        body += (
            "<p><b>Same named KVM host · after attachment</b>. Inspect the connection that Manager established.</p>"
            + commands(MOUNT)
            + "<p><b>Fictional output excerpt</b> · <samp>/rhev/data-center/mnt/… nfs01.example.test:/exports/olvm-vm-data nfs4 rw,…,vers=4.1,…</samp>. "
            "Copy the complete local row. A mounted export on host01 supplies no host02 evidence.</p>"
        )
    return (
        body
        + (
            where(plan, host)
            + "<p>Back on this KVM host, use its own client identity and observation time. "
            "Keep the dedicated Engine export and UUID separate from the VM-data export and UUID.</p>"
            if plan["topology"] == "she"
            else ""
        )
        + table(
            ("Field", "Where the value comes from"),
            PREP_FIELDS if part == "prepare" else ACCESS_FIELDS,
        )
        + (
            "<p>Click <b>Record and evaluate check</b>. Complete this B stage separately on host01 and host02. "
            "Managed access is collected later, after the domain action.</p>"
            if before
            else "<p>Click <b>Record observation</b>. Copy the new observation ID from Retained evidence for this host's SN02 or SN03.</p>"
        )
    )


def preparation(session, key):
    stage, check, host, _, part = key.split("|")
    if stage != "storage-attach" or not applies(session.plan):
        return ""
    if check == "P04":
        return p04(session.plan, host, part, before=True)
    text = {
        "P01": "Reopen this host’s verified enrollment P01 and original DNF transaction. Compare installed packages, repositories, kernel and current boot against the same manifest. Use the original transaction and actual boot time.",
        "P02": "Review the earlier enrollment P02 with the current Engine, cluster and service states. Enter the integer printed by id -u vdsm in UID; the third colon-separated token printed by getent group kvm goes in GID. Record actual client path and export-owner authorization.",
        "P03": "Select this host’s matching original precheck from Original precheck receipt. Review its actual run times, finding rows and exit status against the current storage preparation and dependencies. Enter a fresh collection time and rationale for this review.",
    }
    shell = {
        "P01": "uname -r\ncat /proc/sys/kernel/random/boot_id\nsudo grubby --default-kernel\ndnf repolist --enabled\ndnf history list\nrpm -q vdsm nfs-utils",
        "P02": CLIENT.strip()
        + "\ngetenforce\nsystemctl is-enabled firewalld\nsystemctl is-active firewalld",
        "P03": "hostname -f\ndate --iso-8601=seconds",
    }
    return (
        where(session.plan, host)
        + "<p>"
        + (
            (
                "Use the original host01 bootstrap P01. In DNF history inspect the kernel and appliance transactions separately. "
                "Copy their End times into kernel preparation and installation respectively, the boot ID from /proc, and boot time from uptime -s with the host offset. "
                "An unchanged boot retains its original ID and time. "
                if check == "P01" and host == "host01"
                else ""
            )
            if session.plan["topology"] == "she"
            else ""
        )
        + text[check]
        + "</p>"
        + commands(
            shell[check]
            + (
                "\nuptime -s\ndate +%:z\nread -r -p 'DNF transaction ID: ' tx\ndnf history info \"$tx\""
                if check == "P01" and session.plan["topology"] == "she"
                else ""
            )
        )
        + "<p>Click <b>Record and evaluate check</b>. Keep the original host preparation and enrollment actions in history.</p>"
    )


ROUTE = """<b>From two Up hosts to shared storage and VM networking</b>
<ol><li>Record the qualified plan below. Use Evidence origin <b>synthetic</b> when entering the practice example.</li>
<li>Review <b>domain-create</b> for the chosen Host to Use, carry out the single portal task, record its actual outcome
and bind its returned ID in the plan. Verify SN01, P04 prepare and access on each host, SN02/SN03, then SN04.</li>
<li>For a new, uncreated VM network, review <b>network-define</b> and record its outcome. For an existing or already created network, open <b>Network → Networks</b>, select the matching network and inspect its cluster assignment and vNIC profiles. Bind the observed network and profile IDs and verify SN05/SN06. Review a separate assignment or profile change only for a verified difference.
Binding the network ID on both mappings makes both managed-access rows due again. Recollect P04 access separately on each host and enter the new IDs in SN02/SN03. Recheck SN04 and collect baseline SN09/SN10 before placing either host into maintenance.</li>
<li>Review and apply the mapping on host01, record its operational return and fresh host01 checks, then repeat for host02.
Finish when SN01–SN10 all pass and issues are resolved. Save the record and export the report for the next template step.</li></ol>
<p>Qualify portal controls on the installed build with your SC.
<a href="https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-storage-tasks.html">Oracle storage</a> ·
<a href="https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-admin-networks.html">Oracle networks</a> ·
<a href="https://www.ovirt.org/documentation/administration_guide/">Upstream Administration Guide</a></p>"""


def plan_card(topology="standalone"):
    return details(
        "Enter the storage and network plan by hand",
        f"<p><b>Fictional {'two-node SHE' if topology == 'she' else 'standalone'} example.</b> Use this example only for practice. For a customer, "
        "read the allocations with the storage and switch owners; confirm that both hosts' switch ports carry the approved tag. "
        "Check each current management path and independent recovery console before planning a change.</p>"
        + table(
            ("Plan section", "Source → fields"),
            (
                (
                    "Storage",
                    "Keep vm-data-plan, new, vm-data, NFS and the carried data-center ID. Example name poc-data, operation host host01, server nfs01.example.test, export /exports/olvm-vm-data. Identity is the complete server:/export from A. Leave domain ID and all block-storage fields empty. Enter the allocation ticket and set unused authorized only after the owner confirms exclusive unused backing.",
                ),
                (
                    "Network",
                    "Keep vm-network-plan, new, and the carried data-center/cluster IDs. Example name poc-vm, VM role Yes, VLAN 120, MTU 1500 bytes, Required No and default route No. Leave network ID empty. Enter the approved switch-port, tagging and MTU record in physical ref. An untagged plan uses the word untagged.",
                ),
                (
                    "Profile",
                    "Keep vm-profile-plan and new for the planned profile. Leave profile ID and network ID empty until observed. Policy ref identifies the intended profile policy, e.g. standard VM access, no mirroring, per the approved design.",
                ),
                (
                    "Qualification",
                    "Enter the exact installed Manager build and portal version, qualified NFS procedure, qualified network apply/persistence procedure and named console recovery owner in the four corresponding fields.",
                ),
                (
                    "Host01 and host02 mapping",
                    "Keep each host’s own Manager ID. Example dedicated NICs enp2s0 on host01 and enp3s0 on host02. For these individual NICs leave members and mode empty. Use VLAN 120, MTU 1500, addressing none and leave network ID empty until returned. Copy the actual management interface and route from the approved baseline, exactly as you will compare them later.",
                ),
                (
                    "Host change references",
                    "For each host enter its procedure ref, maintenance required Yes, maintenance ref, and engine capacity ref for the verified peer/Engine and workload capacity. The required hba assignment text for NFS can say N/A – NFS. Never enter a fictitious HBA. VLAN-over-bond needs a separately qualified procedure.",
                ),
            ),
        )
        + "<p>Click <b>Record qualified plan</b>. The three local plan IDs identify notebook objects. "
        "After an operation, enter actual Manager-issued IDs in the matching plan fields (network ID also in profile and both mappings), "
        "click <b>Record qualified plan</b> again, and recollect any rows marked stale.</p>",
    )


def host_mapping(plan, host):
    nic = "enp2s0" if host == "host01" else "enp3s0"
    return (
        where(plan, host)
        + commands(LINK.strip())
        + (
            "<p>In <b>Compute → Hosts → selected host → Network Interfaces</b>, match the assigned logical network to its actual physical interface. "
            f"In the fictional individual-NIC example <samp>{nic}.120@{nic} … mtu 1500</samp> and <samp>vlan protocol 802.1Q id 120</samp> "
            f"mean {host} parent NIC {nic}, MTU 1500 bytes and VLAN 120. "
            "Use the boot protocol and host address view to confirm the VM network has no host addressing. "
            "Read the in-sync indicator and the saved configuration for the qualified build; check host Up in Compute → Hosts.</p>"
        )
    )


def evidence(plan, key):
    if key.startswith("P04|"):
        _, host, part = key.split("|")
        return p04(plan, host, part)
    host = "host01" if key in ("SN02", "SN07", "SN09") else "host02"
    if key in ("SN02", "SN03"):
        return (
            f"<p><b>{host} · bind the two current observations</b>. In Retained evidence and history find "
            f"<b>P04|{host}|prepare</b> and <b>P04|{host}|access</b>. Copy their separate observation IDs into "
            "<b>prepare ref</b> and <b>access ref</b>. Enter this host’s Manager UUID, vm-data resource ID, "
            "actual domain UUID and verified export identity. A peer's receipt or the earlier B preparation cannot supply either reference. "
            "If managed access is missing, leave this host incomplete and inspect its own route, mount and owner rule.</p>"
        )
    if key in ("SN07", "SN08"):
        return (
            host_mapping(plan, host)
            + "<p>Copy host ID and network ID from the matching Manager objects. Enter the physical NIC, members (one per line) and bond mode if applicable, VLAN, MTU and addressing. Confirm synchronized, persistent and operational independently. Keep a wrong observed VLAN even if the plan shows the expected tag.</p>"
        )
    if plan["topology"] == "she":
        if key == "SN04":
            return she_ha_evidence(plan)
        if key in ("SN09", "SN10"):
            return (
                where(plan, host)
                + commands(
                    LINK.strip() + "\n" + MOUNT + "\nsudo hosted-engine --vm-status"
                )
                + (
                    "<p>Match the client FQDN, Manager VM UUID and host UUID against the portal. Enter the management route and interface from ip route get and confirm Manager communication. "
                    "Log in through this host’s independent recovery console. Compare its VM-data SOURCE and dedicated Engine backing separately to the two domain UUIDs and latest E04. "
                    "For SAN Engine storage use its qualified E04 device paths. Inspect Events for each domain and host, test Manager portal access, "
                    "confirm peer Up and one healthy Manager in both HA reports. Set each flag from its own observation and copy the tested recovery reference.</p>"
                )
            )
    if key in ("SN09", "SN10"):
        return (
            where(plan, host)
            + commands(LINK.strip() + "\n" + MOUNT)
            + (
                "<p>Copy this host UUID and the dedicated Engine ID; use the route's <samp>dev</samp> interface and actual route against the management baseline. "
                "Check Manager communication, log in to the independent console, inspect this host’s VM-data mount and portal events, "
                "confirm peer Up and the Manager available. Set each matching field from its own result. "
                "For engine storage on standalone, confirm the dedicated Manager has no SHE Engine domain dependency; "
                "record that qualification in the method when marking the applicable storage requirement satisfied. Copy the verified recovery procedure reference into recovery ref.</p>"
            )
        )
    return {
        "SN01": "<p><b>Manager → Storage → Domains → selected domain</b>. Compare the domain ID and export path, Data function and NFS type. Inspect its Data Center view for the selected data-center ID, attachment and Active status. In Tasks / Events inspect the final state and warnings. Enter resource ID vm-data, observed identity, allocation ref and any overlap. Use finished only for a finished task. If the portal omits UUIDs, use authorized read-only Manager API GET /ovirt-engine/api/storagedomains and match the actual object, backing and ID.</p>",
        "SN04": "<p><b>Compute → Data Centers, Clusters and Hosts</b>. Copy the data-center and cluster UUIDs, actual data-center status and both host states. At normal return record Up for each verified Up row, cause none, affected hosts empty, sequence ref and exit condition none; leave maintenance-only fields empty. Confirm peer and dedicated Engine availability. During the selected host’s qualified window record cause maintenance, just that host role in affected hosts, the maintenance task/sequence ref, exit condition, plan maintenance ref, and actual time the host entered Maintenance. The peer must be Up. The transient row stays incomplete for the final handoff.</p>",
        "SN05": "<p><b>Network → Networks → selected logical network</b>. Copy its network ID and data-center ID, VM Network setting, VLAN tag (or untagged) and effective MTU in bytes. In <b>Compute → Clusters → intended cluster → Logical Networks → Manage Networks</b> check cluster ID, Attach and Required. Check the default-route role. Enter the actual flags; the sample has Attach Yes, Required No, default route No. For a hidden ID use authorized GET /ovirt-engine/api/networks and match its data-center link.</p>",
        "SN06": "<p><b>Network → Networks → selected network → vNIC Profiles</b>. Select the intended profile and match its policy, actual profile UUID and parent network UUID. If needed, inspect authorized GET /ovirt-engine/api/vnicprofiles and its network link. Enter those IDs and the matching qualified policy ref. A matching display name alone is insufficient.</p>",
    }[key]


HOST_PREP = """<p>To prepare the selected host, first verify SN01–SN06 and SN09/SN10, confirm the independent console,
workload capacity and the dedicated Manager. Before host02, verify host01's operational return in SN04,
mapping in SN07 and management/storage in SN09. Follow the site's approved maintenance procedure.
In <b>Compute → Hosts → selected host → Management → Maintenance</b> confirm the selected host and wait for
Maintenance. Record its Tasks/Events time and the peer's continued Up state in SN04, then capture the host action review.</p>"""


def review_card(session, action, host, gaps):
    if session.plan is None:
        return "<p>Record the qualified plan to review this action.</p>"
    if (
        action.startswith("domain-")
        and host != session.plan["storage"]["operation_host"]
    ):
        return "<p>Select the Host to Use recorded in the storage plan.</p>"
    if gaps:
        message = (
            "<p><b>Before this action</b></p><ul>"
            + "".join("<li>" + escape(gap) + "</li>" for gap in gaps)
            + "</ul>"
        )
        if action.startswith("host-") and gaps == [
            "Qualified observed maintenance is required by the native host-network procedure."
        ]:
            message += SHE_WINDOW if session.she_host_walkthrough() else HOST_PREP
        return message + ACTION_FIELDS
    return (
        "<p>Enter the review owner and rationale, then click <b>Capture prerequisite review</b> to see the reviewed portal steps.</p>"
        + ACTION_FIELDS
    )


def action_card(action, host, *, existing_profile=False, she=False):
    if action == "domain-create":
        return """<p><b>Manager · Storage → Domains → New Domain</b>. After capturing the review, enter
        the approved name and data center, choose Data, NFS, the selected Host to Use and the exact
        server:/export in Export Path. Recheck the owner's unused allocation before OK. Follow Tasks and
        Events to the actual result. Enter the assigned domain UUID and record created, attached and active
        separately with their observed times and references. This is one operation for both hosts.
        If inactive or partially attached, inspect the existing domain with the SC. Repeating New Domain
        risks consuming the backing again. Bind the returned domain ID in Plan and collect SN01, both hosts’
        post-create P04 prepare and access, SN02/SN03 and normal SN04 before reviewing network creation.</p>"""
    if action == "network-define":
        roles = (
            "In Cluster select Attach and leave Required clear. Leave Default Route clear."
            if she
            else "In Cluster set Attach and Required as approved."
        )
        return f"""<p><b>Manager · Network → Networks → New</b>. In General select the approved data center,
        enter the name, set VM Network, VLAN and MTU to the recorded plan. {roles}
        In the fictional example VM Network and Attach are selected, VLAN is 120, MTU is 1500 bytes and Required is clear. Preserve the existing management
        and default-route roles. Inspect the vNIC Profiles selection and intended profile policy.
        After review click OK and inspect the actual network, cluster assignment and profile.
        Enter the returned network UUID and, if created automatically, the observed profile UUID.
        Record the network effect and describe the observed assignment/profile within this same outcome.
        Bind the IDs in Plan, including network ID on both mappings and the profile. Recheck both P04 access rows and their SN02/SN03 references, SN04, SN05/SN06 and SN09/SN10.</p>"""
    if action == "cluster-network-assign":
        return "<p><b>Compute → Clusters → intended cluster → Logical Networks → Manage Networks</b>. Inspect Attach and Required. If definition already made the intended assignment, collect SN05. When a separate change is needed, capture its review, change just the approved roles, click OK and record its actual outcome and freshly checked SN05/SN06.</p>"
    if action == "profile-configure":
        control = (
            "select the matching profile → Edit"
            if existing_profile
            else "first inspect the profiles on this network. Choose New only after confirming that the intended profile is absent and approved for creation"
        )
        return (
            "<p><b>Network → Networks → selected network → vNIC Profiles</b>. If the intended profile matches, record SN06 directly. For a separately reviewed change, "
            + control
            + ". Confirm the network and approved policy, click OK and record the actual ID and effect. Recheck SN05/SN06.</p>"
        )
    if action.startswith("host-"):
        return (
            f"<p><b>Manager · {host}</b>. Open <b>Compute → Hosts → selected host → Network Interfaces → Setup Host Networks</b>. "
            + {
                "host-network-apply": "Drag only the intended VM logical network to its dedicated NIC. Use its pencil to inspect VLAN, MTU and Boot Protocol None for the sample.",
                "host-network-sync": "Inspect the out-of-sync indicator and actual difference. Use Sync network only for this qualified mismatch.",
                "host-network-persist": "Use the build-qualified Save network configuration control if saving is a separate operation.",
            }[action]
            + " Select Verify connectivity between Host and Engine. Confirm with OK. Record whether saving was part of Apply "
            "or a separate observed action and retain its result. Stop for unexpected changes, uncertain persistence or loss of management. "
            "When the qualified checks allow, select Management → Activate, wait for Up, and inspect Tasks and Events. "
            "Refresh this host's P04 access and SN02 or SN03, normal SN04, mapping and management/storage rows. "
            "Finish host01's fresh checks before host02. A host02 mismatch stays visible until corrected and recollected.</p>"
        )
    return "<p>Stop at the actual state of this existing domain. Qualify the installed build's attachment or activation procedure with the SC before capturing a new review. Inspect Data Center association, Active state and both hosts afterward.</p>"


CYCLE_TIME = details(
    "Set the storage/network cycle expiry",
    "<p>Enter the cycle name and approved expiry with its UTC offset. To read the current UTC time on the admin workstation, run</p>"
    + commands(NOW)
    + "<p>Choose a future expiry within the approved window. Begin fresh cycle records the start when clicked.</p>",
)


ACTION_FIELDS = details(
    "What to capture before and after the portal action",
    "<p>Before the native change choose its action and host, enter the reviewer and rationale (exact prerequisites, "
    "procedure and recovery references) and click <b>Capture prerequisite review</b>. The receipt belongs to this host, "
    "action and plan revision. Verify the displayed match and validity at actual start. For a recovery action link the open issue ID.</p>"
    "<p>Afterward enter actual start/end, operator, observed outcome, Tasks/Events reference and the returned IDs. "
    "For each created/attached/active/network effect choose observed, not observed or unknown. For observed enter "
    "its actual timestamp within the action interval and a supporting reference. Keep unknown times empty. "
    "Click <b>Record actual native outcome</b>, then use the resulting action ID in related postchecks. Recollect after actual end.</p>",
)

RECOVERY = """<p><b>When a host fails a check</b> · For a missing host02 mount retain its P04 access result;
for the wrong host02 tag retain the actual SN08 VLAN. Under Issues and rechecks select affected keys, enter expected,
observed, impact and owner, and click <b>Open bound issue</b>. Confirm the correction with the storage or switch
owner and the SC. If another native operation is required, capture a recovery review for the affected host and record its
actual outcome. Copy the issue event ID into Correction issue ID, enter the actual start/end, result and details, then collect fresh observations from the affected host.
In <b>Resolve with fresh rechecks</b> enter the issue ID and the new observation IDs. Review both hosts and the retained
failed rows, then click <b>Save new record</b> and <b>Export HTML</b>. Synthetic records remain Practice only.</p>"""
