"""Operator instructions for one administrator-run live migration. Display only."""

from html import escape
from ipaddress import ip_address
from pathlib import Path
import re
from shlex import quote

from standalone_field_help import NOW, details, table
from standalone_guide import commands
import standalone_template_vm_guide as tv

HANDOFF = """<p><b>Start with your running Oracle Linux test VM.</b> In Template and test VM check that TV01–TV10 pass, settle drafts and leave the VM Up. Select Live migration → Continue qualified template/VM. For saved JSON, enter its path in Live migration → Record path → Open record → Continue qualified schema6 preview. For the two-node SHE walkthrough, use the Task 25 save with the guest on host02 and the Manager on host01. The practice buttons open separate examples.</p>
<details><summary>I already moved the VM and the maintenance handoff says STALE</summary>
<p>Open the completed migration JSON here. Check the VM ID, its original boot and its recorded destination.
If storage has expired, click <b>Save retained storage JSON</b>, open that file in <b>Storage and networks</b>,
and follow its instructions to renew A, B, deployment and each host’s storage and network readbacks.
Save the renewed storage JSON. Here select <b>upstream-refresh → Schema5 record path → Record exact schema5 refresh</b>.</p>
<p>Record a new <b>destination</b> cycle within the current upstream horizon. Recollect LM01–03 on the Manager and both hosts.
Verify the guest’s actual host, boot and attached storage in LM06–07. Review a new file probe, capture its outcome and record LM08.
Collect LM09, then review a fresh endpoint probe and record LM10 for each endpoint. Keep the original migration task and LM11 samples.
Click <b>Save JSON</b> and open this new path in <b>Host maintenance → Open record → Continue qualified schema7 preview</b>.</p></details>
<details><summary>My saved VM checks have expired</summary><p>Open the schema 6 JSON in Template and test VM → Local record path → Open / preview record. Read its blockers. This loads the VM tab only. For each due upstream dependency, use that deployment’s matching saved records in the same workbook:</p>
<ol><li>Checkpoint A → Saved local record → choose its schema 2 file → Reopen selected. Apply a new observation window and collect the due A rows.</li>
<li>Checkpoint B → Open local record with the matching schema 3 file. Settle A/B drafts, select Refresh current A dependencies, start a fresh cycle and collect due preparation facts.</li>
<li>Deploy and verify → Open record / preview with the matching schema 4 deployment. Select Reconcile preparation. Renew the verification cycle and collect Manager, placement and each host’s due facts.</li>
<li>Storage and networks → Record path → Open / preview record with the matching schema 5 file. Select Reconcile deployment, then Verification cycle → Begin fresh cycle. Recollect the due domain, network and separate host mappings.</li>
<li>Back in Template and test VM → Verification cycle, select Reconcile Storage and networks, then Open fresh cycle. Recollect due TV01–TV10, including fresh reviewed file and endpoint probes for this boot. Keep the original import, creation and start receipts.</li>
<li>Use Continue qualified template/VM in Live migration, or save the renewed schema 6 JSON and use Open record → Continue qualified schema6 preview there. If a migration record already contains an attempt, reopen that migration JSON and update current facts on its existing history.</li></ol>
<p>If only guest evidence has expired and storage/network facts still qualify, stay in Template and test VM: Open fresh cycle, recollect the due checks, then continue. Embedded snapshots preserve history. Retrieve matching saved ancestor files with your SC if they are missing. If reconciliation reports the 4 MiB file limit or another record budget, stop and preserve the original files and timestamps. The saved Task 20 practice record fits within its original window; after upstream expiry embedding another full snapshot exceeds that file budget. Full upstream renewal of the long Task 25 SHE example also reaches the 1,000-observation limit during deployment reconciliation. Preserve the original and the renewed upstream files for your SC. A new issue or a new record cannot certify the old execution. A synthetic replay at its recorded time demonstrates practice behavior only. Customer evidence uses the actual current clock.</p></details>"""

HOST = """hostname -f
rpm -q vdsm
lscpu
awk '/^MemAvailable:/ {printf "%.0f bytes\\n", $2 * 1024}' /proc/meminfo
findmnt -rn -t nfs,nfs4 -o SOURCE,TARGET,FSTYPE,OPTIONS
ip -br address
ip -o link show"""

PEER = """read -r -p 'Local migration IP from this host in Manager: ' local_ip
read -r -p 'Other host migration IP from Manager: ' peer_ip
ip route get "$peer_ip" from "$local_ip" """

LISTENER = """hostname -f
ss -lnt
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --list-all-zones"""
BOUND_TCP = """read -r -p 'Approved TCP port with a verified peer listener: ' port
nc -n -v -z -w 3 -s "$local_ip" "$peer_ip" "$port" """

CLOCK = tv.clock_help(
    "Use UTC with its offset. Enter observed at from the actual observation, started at and ended at from the native execution, and expires at from the agreed evidence window. Preserve fractional seconds from the monitor log."
)

STAGES = (
    "Compare the inherited identities below. In observation protocol choose one planned remote endpoint, interface and qualified method. Record tool version, interval and limits, clock source and measured uncertainty in milliseconds. Record plan.",
    "Set phase to baseline, use the real start time and an agreed unexpired horizon, then Record cycle. Open Establish guest baseline and collect LM01, LM02 and LM03 for both hosts, followed by LM04 in the guest.",
    "Choose the observation below. Record reviewed comparisons from new output. Each comparison takes expected, observed, result, reviewer, rationale and evidence refs. Keep each host’s reading with its own ID and collection time. Record unavailable when an observation is missing.",
    "Select the action → Prepare review draft. For file-probe enter a fresh unique basename in scope → artifact id. For endpoint-probe enter the selected guest endpoint ID. Check review times, enter reviewer and rationale, then Record review. Select Show reviewed steps immediately before acting.",
    "After a terminal placement report, use Check both hosts → destination → Record cycle. In Establish guest baseline recollect LM01–03, then LM06, LM07, LM08, LM09 and LM10 for every endpoint. Close the original monitor and record LM11. A console drop alone establishes neither reboot nor guest outage.",
    "Read the migration outcome and observed destination, boot preservation, sampling coverage and interruptions, and destination storage/DNS/endpoint results separately. Select Save JSON and Export HTML. Reopen retains the original operation and requires fresh current checks. The Host maintenance tab validates its own aggregate limits when opening a qualified current record. If it reports a limit, retain the migration JSON and HTML for SC review.",
)

HOST_ROWS = (
    (
        "host facts → host id / state / observed at / eligibility",
        "One row per actual host. Copy its Manager ID and state, the UTC collection time, and its build, CPU, capacity and device/policy evidence into that host’s eligibility comparison. Record expected, observed, result, reviewer, rationale and sanitized reference for that specific host.",
    ),
    (
        "source state / destination state",
        "Compute → Hosts → open each actual host → General. Copy Status (Up) into its own field. In rationale/evidence refs label each result with host ID, FQDN, actual time and sanitized Manager reference.",
    ),
    (
        "cluster cpu",
        "Compare both hosts’ Cluster with Compute → Clusters → selected cluster → General. Compare CPU type, architecture and compatibility level with both hosts’ lscpu Architecture, Vendor ID, model and flags plus installed VDSM builds. Record the agreed baseline and both observed IDs/builds.",
    ),
    (
        "capacity",
        "In Compute → Hosts → destination → General/Statistics check schedulable CPU and available RAM against the VM vCPU, memory and site reserve. Record required and available bytes (GiB × 1073741824), CPU headroom and time. MemAvailable is a host cross-check. Check source capacity independently.",
    ),
    (
        "policies devices",
        "Compute → Virtual Machines → this VM → Edit → Host and resource allocation. Inspect permitted hosts, migration mode, CPU pinning, affinity, passthrough/vGPU and cluster scheduling policy. Close without saving. Record what makes the specific peer eligible. A missing or ineligible destination holds the review.",
    ),
)

GUEST_ROWS = {
    "LM07": ("TV06",),
    "LM08": ("TV07",),
    "LM09": ("TV08", "TV09"),
    "LM10": ("TV10",),
}


def source_card(session):
    seed = session.seed
    b = seed.binding
    c = seed.plan["context"]
    peer = next(h for h in c["host_ids"] if h != b["host_id"])
    guest = seed.plan["guest"]
    rows = [
        (
            "VM / template / version",
            f"{b['vm_id']} / {b['template_id']} / {b['template_version']}",
        ),
        ("Source → selected peer", f"{b['host_id']} → {peer}"),
        ("Guest hostname / original boot ID", guest["hostname"] + " / " + b["boot_id"]),
        (
            "Disk / data domain",
            b["disks"][0]["disk_id"] + " / " + b["disks"][0]["domain_id"],
        ),
        (
            "NIC / MAC / profile / network",
            " / ".join(
                b["nics"][0][key]
                for key in ("nic_id", "mac", "profile_id", "network_id")
            ),
        ),
    ]
    if session.she_walkthrough:
        owner = seed.current("TV02")["values"]["manager_owner"]
        rows.extend(
            [
                (
                    "Protected Manager VM / retained owner / Engine domain",
                    f"{c['she_engine_vm_id']} / {owner} / {c['she_domain_id']}",
                ),
                (
                    "Test VM memory / resident Manager memory (bytes)",
                    f"{seed.plan['sizing']['memory_bytes']} / {seed.current('TV02')['values']['manager_memory_bytes']}",
                ),
            ]
        )
    for ep in guest["endpoints"]:
        rows.append(
            (ep["id"], f"{ep['destination']} · {ep['method']} · {ep['expected']}")
        )
    return table(("Intended or historical field", "From this VM’s record"), rows)


def budget_help(s):
    if not s.she_walkthrough or s.migration():
        return ""
    used, cap, remaining_rows = s.monitor_budget()
    maximum = max(0, cap - used - remaining_rows)
    return (
        f"<p><b>Observation budget</b> · {used} of {cap} used. Reserve at least {remaining_rows} more rows for the clean route. "
        f"This leaves at most {maximum} guest sample slots before additional corrections, renewed observations or the file-size limit. "
        "Before starting, agree a sample count and interval that cover the expected move with suitable resolution and margin for corrections. "
        "If that cannot fit, keep the source and review the stop with your SC. If a real run reaches a limit, retain the entire original log and the latest saved JSON. Never trim or resample an observed run to make it fit.</p>"
    )


def plan_help(s):
    return (
        source_card(s)
        + budget_help(s)
        + """
<p><b>Inside the Oracle Linux guest</b> inspect the installed tool and clock. On Manager and both hosts check their UTC clocks and synchronization separately. Compare against a common time source with your SC. Record the worst justified uncertainty including sampling jitter. A “synchronized” flag alone supplies no numeric bound.</p>"""
        + commands(
            "python3 --version\nping -V\ncurl --version\nchronyc tracking\n" + NOW
        )
        + """
<p>The supplied guest collector uses Python 3.6+ and Linux iputils ping, or curl for a qualified HTTPS HEAD response. Example interval: 5000 ms. Read the proposed sample count and duration on this plan. Check that the window covers the expected move, with room for the last response. Qualify your endpoint and timeout before reviewing this action. For other tools/methods record their build, exact agreed protocol and equivalent slot evidence.</p>"""
    )


def observation(s, check):
    body = []
    rows = []
    if check == "LM01":
        body.append(
            "<p>In Manager open Compute → Virtual Machines → this VM → General, Disks and Network Interfaces. Match VM ID, template/version, host, boot lineage, disk/domain and NIC/profile with Identify move. "
            + (
                "Inside the separate Manager VM"
                if s.she_walkthrough
                else "On the standalone Manager"
            )
            + " run:</p>"
            + commands(
                "hostname -f\nrpm -q ovirt-engine\nsystemctl is-active ovirt-engine\n"
                + NOW
            )
        )
        rows = [
            (
                "identity / engine health",
                "Enter observed Manager ID, VM relationships and service state (active) alongside the reachable portal/build. Cite both sources. The form attaches the original certificate and current upstream reference."
                + (
                    " Compare the expected and observed Manager owner, VM ID, domain and both participants in SHE duties."
                    if s.she_walkthrough
                    else " Leave SHE duties uncollected."
                ),
            )
        ]
        if s.she_walkthrough:
            hosts = s.upstream.plan["hosts"]
            for role in ("host01", "host02"):
                body.append(
                    "<p><b>On "
                    + role
                    + " · "
                    + escape(hosts[role]["fqdn"])
                    + "</b>, open its own authorized Bash session. Run:</p>"
                    + commands("hostname -f\nsudo hosted-engine --vm-status\n" + NOW)
                )
            rows.extend(
                [
                    (
                        "host01 and host02 → client fqdn / collected at / portal state",
                        "Use hostname -f and the final date reading from that physical host. In Compute → Hosts open the matching host and copy Status. Use separate sessions and collect both again in the destination cycle.",
                    ),
                    (
                        "owner / manager vm id / engine domain id",
                        "Match the one HA entry showing a running healthy Engine to its Hostname. Map it to host01 or host02. In Compute → Virtual Machines open the HostedEngine row and copy its VM ID and Host. In Storage → Domains copy its Engine domain ID. Verify that the test VM uses its separate VM-data domain.",
                    ),
                    (
                        "healthy current / local maintenance / global maintenance",
                        "Check both participant entries for current timestamps and Host status up-to-date. Read Engine status for the owner: vm up and health good. Copy local maintenance for this client and the shared global maintenance state. If an entry is stale, two owners claim the Engine or a maintenance state is unknown, record the discrepancy and stop the move.",
                    ),
                ]
            )
    elif check == "LM02":
        body.append(
            "<p><b>On each KVM host</b> run the block separately. Match hostname to the corresponding Manager host before recording the readings.</p>"
            + commands(HOST + "\n" + NOW)
        )
        rows = list(HOST_ROWS)
        if s.she_walkthrough:
            sizing = s.seed.current("TV02")["values"]
            rows.extend(
                [
                    (
                        "guest memory bytes / manager memory bytes",
                        "Open Compute → Virtual Machines → each VM → General or System and read the current allocation. Convert MiB × 1048576 or GiB × 1073741824. Compare the guest allocation to its retained plan and the Manager allocation to TV02.",
                    ),
                    (
                        "host facts → available memory bytes / reserve bytes",
                        "For each physical host enter usable headroom in bytes after existing workloads and reservations. Cross-check Manager’s host statistics with the MemAvailable reading. Record any additional site headroom to protect in reserve bytes. Keep the IDs, time, failover budget and decision in eligibility. The notebook adds the incoming guest on its peer and reserves Manager memory on the host without the Manager. A resident allocation is already reflected in free headroom.",
                    ),
                ]
            )
            for role, host in zip(
                ("host01", "host02"), s.seed.plan["context"]["host_ids"], strict=True
            ):
                guest = s.seed.plan["sizing"]["memory_bytes"]
                manager = (
                    sizing["manager_memory_bytes"]
                    if role != sizing["manager_owner"]
                    else 0
                )
                reserve = (
                    sizing["capacity"]["host_required_memory_bytes"][host]
                    - guest
                    - manager
                )
                rows.append(
                    (
                        role + " · retained additional reserve",
                        f"{reserve} bytes from TV02. Enter at least this amount, raising it for current site requirements.",
                    )
                )

    elif check == "LM03":
        body.append(
            "<p>Storage → Domains → selected VM-data domain: check Active, attachment and NFS backing. Compute → Hosts → each host → Network Interfaces: check logical network, profile mapping, physical NIC/bond, VLAN and MTU. In Network → Networks and cluster network assignments identify the actual migration role. Run on each host toward its peer:</p>"
            + commands(HOST + "\n" + PEER.strip())
        )
        body.append(
            "<p>At the receiving peer, check the selected listener and applicable zone/rule. Match its local address and port in ss to this planned path. With your SC confirm the approved service, installed nc source-bind options, upstream ACLs, and endpoint matrix from Checkpoint A → R12. Run the second block on the sending host only for that approved listening service. Swap sender and receiver and repeat for the reverse direction.</p>"
            + commands(LISTENER + "\n" + NOW)
            + commands(NOW + "\n" + BOUND_TCP.strip() + "\n" + NOW)
            + "<p>Capture sender ID/local IP, receiving peer/port, protocol, interface/zone, timestamps and connection result for each direction. A successful TCP handshake tests that tuple. Dynamic migration listeners can be absent before use; retain unavailable and obtain qualified path evidence. Leave firewall, ports and listeners as configured.</p>"
        )
        rows = [
            (
                "host checks → host id / storage refs / network refs",
                "Compare each host’s findmnt SOURCE and filesystem type with the same domain/export, and its NIC/MTU/address with Manager. Verify the supplied SN01, host-specific SN02/03 and P04 access, SN05/06, host-specific SN07/08 and SN09/10 references. Preserve each owner/id pair.",
            ),
            (
                "direction checks → from host / to host / local ip / peer ip / interface / observed at / path",
                "Enter the sending and receiving Manager IDs. Copy the verified migration IPs, route dev and UTC reading. In path compare that approved tuple, service, rule and connection output with the intended route. For the reverse row collect a new reading at the other host; its local IP is the first peer and its peer is the first local IP. One verified direction leaves the check incomplete.",
            ),
            (
                "migration path",
                "Record local and peer migration IPs, route dev/src, observed role, MTU and site-approved effective connectivity evidence in both directions. Capture the source host and time for each. A route alone is insufficient. If the installed path or its approved test is unknown, collect unavailable and resolve with the network owner.",
            ),
        ]
    elif check in ("LM04", "LM06"):
        body.append(
            "<p><b>Inside the identified VM console</b> capture these current readings. In Compute → Virtual Machines select the same VM ID and read Status and Host. Check Disks and Network Interfaces alongside the guest output.</p>"
            + commands(tv.BOOT + "\n" + NOW)
        )
        if check == "LM04":
            body.append(
                commands(tv.DISK.strip())
                + commands(tv.NET)
                + commands(tv.DNS.strip())
                + commands(tv.PATH.strip())
            )
            old = s.seed.current("TV07")
            if old and old["values"]:
                path = quote(old["values"]["file_path"])
                body.append(
                    "<p>Inside this guest read the earlier marker on the matched filesystem:</p>"
                    + commands(f"sha256sum -- {path}\nwc -c < {path}")
                )
            rows = [
                (
                    "guest refs / identity / boot id",
                    "Compare hostname, release, architecture, kernel and the final boot ID to the seed. Cite current qualified TV05–10 including every DNS question and endpoint. Compare the existing marker digest/size and NIC/route/DNS with source evidence. If the seed readings have gone stale, collect baseline LM07–10 (including new reviewed probes), then use those refs for LM04.",
                )
            ]
        else:
            rows = [
                (
                    "state / actual host id / boot id",
                    "Strictly after task completion and its effects, copy Up and the actual Manager host ID. Copy the guest’s current boot ID including any difference. Compare VM ID and template lineage. Retain an observed boot change even if the guest later responds.",
                ),
                (
                    "identity / mappings / migration ref",
                    "Compare the same disk/domain and NIC/MAC/profile/network in the new placement. Cite the original migration action plus its latest report as dependencies, and enter the original action ref under migration ref.",
                ),
            ]
    elif check == "LM05":
        rows = [
            (
                "monitor ref / first sample",
                "From the running guest log copy the first successful row’s index, scheduled_at, observed_at, result and latency_ms exactly. Use the original monitor action ref. Record only after that sample was observed and while the approved monitor is running. A launch PID or failed first exchange alone does not qualify migration.",
            )
        ]
        if s.she_walkthrough:
            rows.append(
                (
                    "observer → client fqdn / source address / guest address / run id / started at / first reply at",
                    "Read the separate workstation log. Match its hostname and route src to the observer, its destination to the test guest and the first timestamped positive reply to the actual collection. Use the same unique run ID for LM11.",
                )
            )
    elif check == "LM11":
        rows = [
            (
                "samples / ended at",
                "Record every scheduled slot in order, including the LM05 row unchanged. Copy the collector’s final ended_at to same-monitor action-progress and LM11. A missed slot has result missing, observed_at and latency_ms uncollected. A negative probe has result failure with observed_at and no latency. If the collector disappears, preserve the gap and record the actual known cutoff; leave an unknown end uncollected in the action report.",
            ),
            (
                "coverage / limitations",
                "Compare guest and Manager clocks, uncertainty and interval against actual migration start/end. Require positive samples before and after. Report failures, missing slots, and longest sampled failure span separately from destination endpoint success. This measures only the selected exchange during the observed window.",
            ),
        ]
        if s.she_walkthrough:
            rows.append(
                (
                    "observer → last reply at / ended at / sent / received / complete log",
                    "Copy the last positive reply from the independent workstation and the actual end, then both packet counts from its final summary. Bind these to the original observer run, source and guest. Record loss even if later tests pass.",
                )
            )
    else:
        for tvcheck in GUEST_ROWS[check]:
            intro, blocks, example, tips = tv.STEPS[tvcheck]
            if tvcheck != "TV07":
                body.append(
                    "<p><b>In the guest on its current host</b></p>"
                    + "".join(commands(b.strip()) for b in blocks)
                )
            body.append(
                "<p><b>Example only</b> · <samp>" + escape(example) + "</samp></p>"
            )
            for label, tip in tips:
                if tvcheck == "TV07" and label.startswith(
                    "disk id / filesystem uuid / directory"
                ):
                    continue
                tip = (
                    tip.replace("TV06", "LM07")
                    .replace("TV08", "LM09")
                    .replace("TV10", "LM10")
                )
                if (
                    tvcheck == "TV07"
                    and label
                    == "byte count / expected digest / observed digest / write ok / read ok"
                ):
                    tip = "Use wc’s integer and the separate expected and observed SHA-256 tokens. Compare cat output to the marker. Record actual write/read results and preserve any failure with its time and evidence."
                rows.append((label, tip))
        if check == "LM07" and s.she_walkthrough:
            body.append(commands(tv.BLOCK_DEVICE))
            rows.append(
                (
                    "device is block / device maj min / mount maj min",
                    "Use the block-device test, lsblk MAJ:MIN and findmnt MAJ:MIN on the running guest. Match the original filesystem UUID, type, mount, disk serial and VM-data domain. A matching device alias may differ.",
                )
            )
        if check == "LM08":
            rows.append(
                (
                    "disk id / filesystem uuid / directory / file path",
                    "Use the LM07 mapping, the new private directory and full reviewed basename printed by the file probe. Copy the two actual probe times from its action. Collect LM08 strictly after the end.",
                )
            )
        if check == "LM10":
            rows.append(
                (
                    "probe ref / dependency refs",
                    "Use this endpoint’s reviewed action and its latest report. Choose each planned endpoint separately and record fresh results after its actual end.",
                )
            )
    return (
        f"<h4>{check} · Run and capture</h4>"
        + "".join(body)
        + table(("Notebook field", "What to enter"), rows)
        + CLOCK
    )


REPORT_HELP = """<p><b>Record what happened.</b> Select Record event → action, choose the matching review under Existing review / action and click Prepare actual report draft. Enter one unique request ID, actual started at, native operation ID, VM/boot/host IDs as observed, details and sanitized evidence refs. Use partial with end uncollected while running. Click Record action once. For a placement still in progress leave returned host ID uncollected.</p>
<p>For the same request select action-progress → the original action → Prepare actual report draft. Match the task/monitor ID and preserve earlier effects. Enter actual end, reported at, outcome and returned identities. For a completed move add a placement effect: resource id = VM ID, value = observed peer ID, effective at = known move time, observed at = Manager reading. Record action-progress. Keep uncertain times uncollected where allowed. After errors record the original failure and work with your SC.</p>"""


def monitor_steps(s, scope):
    ep = next(
        e for e in s.seed.plan["guest"]["endpoints"] if e["id"] == scope["endpoint_id"]
    )
    return guest_monitor_steps(
        s.plan["observation_protocol"], s.seed.plan["guest"], ep, "the move"
    )


def collector_setup(p, ep, addresses, method, path=None, dns_name=None):
    interval, count, cap = (
        p[k] for k in ("interval_ms", "max_samples", "max_duration_ms")
    )
    if interval < 2000 or (count - 1) * interval + 1600 > cap:
        return "<p>This example needs ≥2000 ms intervals and 1600 ms inside the duration cap after the last slot. Qualify a suitable protocol before launching a monitor. Re-record changed intent and obtain fresh reviews.</p>"
    script = (
        Path(__file__)
        .with_name("standalone_migration_monitor.py")
        .read_text(encoding="utf-8")
        .rstrip()
    )
    invocation = f'python3 -u "$work/monitor.py" {method} {quote(p["interface"])} "$dst" {interval} {count} {cap}'
    if not addresses and not dns_name:
        return "<p>Qualify the same-family DNS answers for the reviewed endpoint before using this collector.</p>"
    invocation += "".join(" --allowed-ip " + quote(ip) for ip in addresses)
    if dns_name:
        invocation += ' --allowed-ip "$dst"'
    if method == "https":
        invocation += f' --name {quote(ep["destination"])} --port {ep["port"]} --path "$urlpath" --status "$status"'
    setup = """work=$(mktemp -d) && (
  set -e
  umask 077
  printf 'Keep this directory: %s\\n' "$work"
  cat > "$work/monitor.py" <<'OLVM_MONITOR'
""" + script + "\nOLVM_MONITOR\n"
    if dns_name:
        setup += (
            "  getent ahosts "
            + quote(dns_name)
            + """ | awk '{print $1}' | grep -Fx -- "$dst" >/dev/null || exit 1
"""
        )
    if path is not None:
        setup += (
            "  urlpath="
            + quote(path)
            + "\n  read -r -p 'Reviewed HTTP status: ' status\n"
        )
    elif method == "https":
        setup += """  read -r -p 'Reviewed HTTPS path beginning with /: ' urlpath
  read -r -p 'Exact reviewed HTTP response code: ' status
"""
    setup += f"""  nohup {invocation} </dev/null >"$work/samples.jsonl" 2>"$work/errors.log" &
  printf 'Collector PID: %s\\n' "$!"
)"""
    return commands(setup)


def guest_monitor_steps(p, guest, ep, before):
    method = "icmp" if p["method"] == "icmp" else "https"
    try:
        addresses = [str(ip_address(ep["destination"]))]
    except ValueError:
        addresses = [
            a
            for question in guest["dns_questions"]
            if question["name"].rstrip(".").lower()
            == ep["destination"].rstrip(".").lower()
            and question["type"] == ("A" if ep["family"] == "ipv4" else "AAAA")
            for a in question["expected_answers"]
        ]
    setup = collector_setup(p, ep, addresses, method)
    if not setup.startswith("<pre"):
        return setup
    return (
        "<p><b>Inside this VM’s Bash console</b> verify the boot and resolve the reviewed destination "
        + escape(ep["destination"])
        + " through the planned resolver. Use the authorized numeric address of that endpoint in the route check. Verify dev equals "
        + escape(p["interface"])
        + " and src belongs to the guest. The collector makes one exchange per scheduled slot. "
        + (
            "Use the HTTPS example only for a qualified TLS HEAD test with a DNS hostname, port, path and exact status. For another service, use its separately qualified bounded collector. "
            if method == "https"
            else ""
        )
        + "Capture the first successful slot before reviewing "
        + escape(before)
        + ".</p>"
        + commands(tv.PATH.strip())
        + details("Start the reviewed guest monitor in the same shell", setup)
        + "<p>The private directory and nohup allow reconnection to this guest. For a new console set work to the printed directory. Run:</p>"
        + commands('cat -- "$work/samples.jsonl"\ncat -- "$work/errors.log"')
        + "<p>The header supplies started_at and PID. Each row gives its scheduled time, actual probe start, result and latency (ICMP round trip or HTTPS transaction milliseconds). A probe failure and an unobserved slot are different. The collector stops at the agreed sample cap. Keep its footer as the actual end, even if the operation is still running. If a process is suspended or killed, retain gaps and qualify coverage accordingly. Sanitize the retained evidence.</p>"
    )


def observer_steps(s):
    """Independent observer traffic has its own direction and evidence reference."""
    from ipaddress import ip_interface

    latest = s.current("LM09", phase="baseline")
    network = (
        latest["values"]["network_values"]
        if latest and latest["values"]
        else s.seed.current("TV08")["values"]
    )
    dst = str(ip_interface(network["addresses"][0]).ip)
    flag = "-6" if ip_address(dst).version == 6 else "-4"
    return (
        "<p><b>On an independent Oracle Linux observer workstation</b> verify the current guest address and qualify inbound ICMP and its route with the SC. Run this in a separate terminal before migration. The UTC stamps and native iputils reply times identify this observer’s exchanges. Retain the log if the monitor stops early.</p>"
        + commands(
            "umask 077\nobserver_log=$(mktemp) && {\n"
            "  printf 'Observer log: %s\\n' \"$observer_log\"\n"
            "  { hostname -f\n"
            f"    ip {flag} route get {dst}\n"
            "    date -u '+start %Y-%m-%dT%H:%M:%S.%N+00:00'\n"
            f"    LC_ALL=C ping {flag} -n -D -O -i 2 -c 150 -w 300 {dst}\n"
            "    date -u '+end %Y-%m-%dT%H:%M:%S.%N+00:00'\n"
            '  } 2>&1 | tee "$observer_log"\n}'
        )
        + "<p>Watch the first actual reply in that terminal. In a second Bash terminal convert its bracketed Unix time. Repeat for the last actual reply after the move. Ignore outstanding-request lines when identifying replies.</p>"
        + commands(
            "read -r -p 'Reply timestamp without brackets: ' epoch\ndate -u -d \"@$epoch\" '+%Y-%m-%dT%H:%M:%S.%N+00:00'"
        )
        + "<p>LM05 → observer: enter hostname -f, route src, the guest address and a unique run ID for the retained log. Copy start and the first reply UTC. LM11 → observer: identify that same run and endpoints, copy last reply UTC, end UTC and the transmitted/received packet counts. Mark complete log only when you have the entire run and final summary. The guest collector’s JSON samples belong in LM11 → samples. Keep the independent observer log under its own evidence reference.</p>"
    )


def action_steps(s, action, scope):
    if action == "monitor":
        if s.she_walkthrough:
            used, cap, other_rows = s.monitor_budget()
            budget = budget_help(s)
            if s.plan["observation_protocol"]["max_samples"] > cap - used - other_rows:
                return (
                    budget
                    + "<p>The reviewed fixed-count collector would exceed this budget. Stop before starting either monitor. Revisit the plan before starting and obtain fresh reviews for a site-qualified window, or preserve the record for SC review.</p>"
                )
            return budget + monitor_steps(s, scope) + observer_steps(s)
        return monitor_steps(s, scope)
    if action == "migrate":
        return (
            "<p><b>In the qualified OLVM Administration Portal</b> open Compute → Virtual Machines. Select the running VM "
            + escape(scope["vm_id"])
            + " on "
            + escape(scope["host_id"])
            + ". Click <b>Migrate → Select Destination Host</b>, select <b>"
            + escape(scope["destination_host_id"])
            + "</b>, check the VM and chosen host once more, then click <b>OK</b> once. If the peer or installed labels differ, stop before confirming. Open Tasks and Events for this VM. Capture the native task/event ID, actual start, progress and end. Then independently open the VM’s General view and read Status and Host.</p>"
        )
    if action == "endpoint-probe":
        return tv.action_steps(
            "guest-connectivity-probe", s.seed.plan, scope, endpoint_check="LM10"
        )
    return file_probe_steps(s.seed.plan["guest"], scope["artifact_id"], "LM07", "LM08")


def file_probe_steps(guest, artifact, mapping_check, probe_check):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}", artifact or ""):
        return "<p>The example accepts a simple reviewed basename. Qualify the file path before performing this probe.</p>"
    marker = guest.get("marker") or {}
    if marker.get("kind") == "qualified-custom":
        substitutions = {
            "QUALIFIED_SIZE": str(guest["probe_bytes"]),
            "TRUSTED_SHA": marker["expected_sha256"],
            "REVIEWED_PARENT": quote(guest["test_directory"]),
            '"$dir/probe.txt"': '"$dir"/' + quote(artifact),
        }
        script = re.sub(
            "|".join(map(re.escape, substitutions)),
            lambda m: substitutions[m[0]],
            tv.CUSTOM_MARKER,
        )
        return (
            "<p>In the test guest verify the mapped filesystem and use the qualified custom source marker. Record the new path, bytes, trusted digest, readback and timestamps.</p>"
            + commands(script)
        )
    if guest["probe_bytes"] != 23:
        return "<p>Use the site-qualified marker of the reviewed byte count on the mapped filesystem. The following built-in marker requires 23 bytes.</p>"
    parts = {
        "REVIEWED_PARENT": quote(guest["test_directory"]),
        '"$dir/probe.txt"': '"$dir"/' + quote(artifact),
    }
    script = re.sub("|".join(map(re.escape, parts)), lambda m: parts[m[0]], tv.MARKER)
    return (
        "<p><b>Inside the guest</b> confirm the VM, current host, boot ID and "
        + mapping_check
        + " filesystem. Write and read this new reviewed marker, keep the printed private path and copy the times, digest and byte count to the action report and "
        + probe_check
        + ".</p>"
        + commands(script)
    )
