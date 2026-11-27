"""Display-only steps for the standalone Manager and already-clear KVM host."""

from html import escape
import re
from shlex import quote
from urllib.parse import urlsplit

from standalone_field_help import NOW, details, table
from standalone_guide import commands
import standalone_live_migration_guide as migration
import standalone_template_vm_guide as guest

HANDOFF = """<p><b>Continue the Task 21 VM on host02.</b> In Live migration verify the destination guest results, settle drafts and select Host maintenance → Continue qualified live migration. With a saved migration JSON, enter its full path in Record path below, click Open record, inspect the historical preview, then click Continue qualified schema7 preview. Start a new maintenance cycle with fresh host readings and two new observers.</p>
<p>If the migration handoff is stale, open that same record in Live migration and inspect the due checks. Renew guest evidence there while upstream storage remains current. Follow the Live migration recovery instructions if upstream evidence has expired. The aged Task 21 example can reach the 4 MiB record limit during a full upstream renewal. Preserve the original and stop at that limit. Use the actual customer clock for observations.</p>"""

HOST_ID = "hostname -f\ncat /proc/sys/kernel/random/boot_id\n" + NOW
HOST_PATHS = """findmnt -rn -t nfs,nfs4 -o SOURCE,TARGET,FSTYPE,OPTIONS
ip -br link
ip -br address
ip -d link show
bridge link show
lscpu
awk '/^(MemTotal|MemAvailable):/ {print $1, $2 * 1024, "bytes"}' /proc/meminfo"""
TOOL_VERSION = "python3 --version\ncurl --version\nping -V\nchronyc tracking"
STAGES = (
    "Compare the migration handoff below with the live Manager. Record the plan only after reconciling both hosts and the guest.",
    "Record a baseline cycle. Collect HM01–04, HM09, HM10 and HM12. Review and report fresh file and endpoint probes, collect HM11 and each required HM13, then aggregate HM05. After entry repeat HM01–04 and HM07 in a maintenance cycle. After Activate repeat HM01–04 and HM08–13 in a returned cycle.",
    "Choose the action and target, then Prepare review draft. Check scope, exact prerequisite references and expiry. Enter your reviewer and rationale, Record review, then Show reviewed steps immediately before acting. For a file probe enter a new simple artifact basename. For an endpoint probe enter its planned endpoint ID.",
    "Select action and its original review, then Prepare actual report draft. Record one request ID, actual start, native task/event or collector ID, evidence reference, details and returned IDs. While pending, use partial and leave end uncollected. For later progress select action-progress and the original action. Preserve earlier effects and record the actual end and observed terminal state. Under monitor-status select each original monitor separately.",
    "Once HM07 passes in the maintenance cycle, review Activate and report its actual outcome. Start the returned cycle after observing host01 Up. Collect the same two host paths and fresh guest results. A known monitoring loss after entry can allow one normal return following fresh safety checks. Preserve the gap and any remaining stops.",
    "Inspect HM08 for host return, HM09–13 for the guest and HM14 for the sampled window. Open the retained history to inspect missing samples or interruptions even when the final endpoint responds. Click Save JSON, then Export HTML. To resume, enter the JSON path and click Open record. The attempt and original coverage cutoff stay in history. Reopen requires fresh current checks.",
)
FIELDS = {
    "HM01": [
        (
            "Context / historical qualification",
            "Compare deployment, cluster and both Manager host IDs with the qualified migration handoff. Record expected and observed identities, comparison, evidence location and review time.",
        )
    ],
    "HM02": [
        (
            "Hosts → host ID, state, boot ID",
            "Compute → Hosts → open host01, then host02. Read the ID and current Status. In a read-only shell on each named host match hostname -f and copy its own boot_id. Add one row per host.",
        ),
        (
            "Workloads / complete / SPM host ID",
            "In each host’s details open Virtual Machines and select Pinned to Host. Reconcile that list with running workloads and Compute → Virtual Machines including Down VMs. Inspect assigned/pinned hosts under the VM’s Host settings. Record the test VM ID, Up, current host and guest boot. Use an empty host01 workload list only after reconciling all assignments. If anything else is pinned, unknown or present, mark complete mismatch or unavailable, retain its identity in the evidence and stop. Copy the actual SPM host from Compute → Hosts.",
        ),
    ],
    "HM03": [
        (
            "Host checks → storage refs / network refs",
            "For each named host compare Storage → Domains → data domain, Active and Manager ID, with that host’s mounted NFS SOURCE and TARGET. Capture the export and mount options. In Compute → Hosts → host → Network Interfaces inspect the logical network, NIC/bond, VLAN and sync state. Compare link and VLAN output on that same host. Keep each row’s own references and current evidence.",
        ),
        (
            "Management / capacity / eligibility / path / source qualification",
            "Record each host’s available management path, healthy storage and synchronized VM network in its management comparison and evidence. From the peer’s Manager General/Statistics and cluster policy compare usable memory bytes and CPU to the required headroom. Record actual capacity, compatibility, maintenance eligibility and build. A missing mapping, unexpected workload or unclear reservation holds the review.",
        ),
    ],
    "HM04": [
        (
            "Manager / SPM",
            "From an independent management workstation sign in to the planned Administration Portal and read current Hosts and Events. Compare actual URL, Engine identity, SPM holder and task state with the intended duties. When host01 is in Maintenance confirm duties on the eligible peer. On standalone keep Engine VM, HA and global mode uncollected.",
        )
    ],
    "HM05": [
        (
            "Identity ref / guest refs",
            "Use current HM09, HM10, HM11, HM12 and one HM13 per required endpoint from this baseline. Verify the owner and ID against recorded evidence. Retain the original migration and boot.",
        )
    ],
    "HM06": [
        (
            "Monitors → test and manager",
            "Use separate original monitor action refs. Copy each first successful row’s index, scheduled_at, observed_at, result and latency_ms. Confirm the response actually arrived before entry. Record a current active monitor-status for each action with its most recently observed sample. A collector PID alone cannot establish success.",
        )
    ],
    "HM07": [
        (
            "Entry / state / inventory / child refs / SHE ref / SPM",
            "Wait for actual Maintenance in Compute → Hosts and terminal Events. Record the original entry action, Maintenance, this cycle’s HM02 and HM04, actual SPM and peer state. Leave child refs empty for the verified already-clear route. Preserve Preparing for Maintenance or uncertainty as progress.",
        )
    ],
    "HM08": [
        (
            "Activation / state / inventory / host checks / SHE ref",
            "Wait for actual Up in Compute → Hosts. Copy the activation action, returned HM02 and HM04 and both host enrollment refs. Confirm fresh returned HM03, host01 data and VM network mappings, host02 Up and unchanged guest placement.",
        )
    ],
    "HM09": [
        (
            "Binding / identity / state",
            "Compute → Virtual Machines → test VM → General, Disks and Network Interfaces. Match VM, host02, boot disk, vNIC and profile to the saved binding. In the running guest copy its hostname and boot_id. Compare with the original boot; record the actual VM status.",
        )
    ],
    "HM10": [
        (
            "Storage values",
            "In the running guest map the portal disk ID/serial to lsblk, filesystem UUID, mount, type and options from findmnt, virtual size and available bytes from df. Reconcile the intended writable test parent and mapping before a file-probe review.",
        )
    ],
    "HM11": [
        (
            "Probe ref / storage probe values",
            "Record the exact newly reviewed file action. Copy its printed directory, filename, written/read bytes, expected/readback SHA-256, filesystem UUID, start/end and comparison. Retain the native evidence reference.",
        )
    ],
    "HM12": [
        (
            "Network values / DNS values",
            "Compare Manager NIC and profile with guest MAC, carrier, MTU, addresses/prefixes, route and resolvers. For every planned question copy the query ID/name/type, responding server, status and returned answers from dig.",
        )
    ],
    "HM13": [
        (
            "Endpoint ID / probe ref / endpoint values",
            "Use the matching fresh endpoint action and intended endpoint. Record VM/boot, interface/source, destination/family, route, method, start/end and the actual replies, counts or service response against the planned criterion.",
        )
    ],
    "HM14": [
        (
            "Coverage → one series per original target",
            "Copy the two original action refs, actual end, comparison and limitations. Paste each collector’s JSON sample lines in its own box. Omit the header and footer. Keep failure and missing rows. A stopped collector cannot attest to later slots.",
        ),
        (
            "Postreturn refs / cutoff at",
            "Use returned HM08–12 and every required HM13. Copy the latest collection time among those checks. Compare both original monitors through this fixed cutoff, including clock uncertainty. A working endpoint now cannot fill an earlier gap.",
        ),
    ],
}
BLOCK_DEVICE = """read -r -p 'Approved test parent on the guest filesystem: ' parent
read -r -p 'Filesystem block device or its /dev alias: ' dev
if [ -b "$dev" ]; then
  printf 'Block device: %s\\n' "$dev"
  readlink -e -- "$dev"
  findmnt -T "$parent" -o TARGET,SOURCE,MAJ:MIN,UUID,FSTYPE
  lsblk -bps -o NAME,TYPE,MAJ:MIN,SERIAL,WWN,SIZE,UUID -- "$dev"
else
  printf 'Unverified: %s does not resolve to a block device.\\n' "$dev"
fi"""

READINGS = {
    "HM02": (HOST_ID,),
    "HM03": (HOST_PATHS,),
    "HM09": (guest.BOOT,),
    "HM10": (guest.DISK, BLOCK_DEVICE),
    "HM12": (guest.NET, guest.DNS),
}
COLLECTOR_READ = """python3 - "$work/samples.jsonl" <<'PYTHON'
import json, sys
from pathlib import Path
rows = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
print("Start and PID:", rows[0])
samples = [row for row in rows if "index" in row]
print("First success:", next((r for r in samples if r["result"] == "success"), None))
print("Latest sample:", samples[-1] if samples else None)
print("End:", rows[-1].get("ended_at"))
PYTHON"""
CHECK_COLLECTOR = """read -r -p 'PID from this observer’s original start header: ' pid
ps -p "$pid" -o user=,pid=,etime=,args=
tail -n 2 -- "$work/samples.jsonl"
read -r -p 'After one planned interval, press Enter: ' reply
tail -n 2 -- "$work/samples.jsonl" """
SAMPLE_ROWS = """python3 - "$work/samples.jsonl" <<'PYTHON'
import json, sys
with open(sys.argv[1]) as stream:
    for line in stream:
        if "index" in json.loads(line):
            print(line.rstrip())
PYTHON"""

EXAMPLES = {
    "HM02": "host01.example.test · Maintenance · zero assigned workloads",
    "HM03": "host02 · storage:/poc · nfs4 · rw · VM network on VLAN 60",
    "HM09": "synthetic-test-vm · host02 · original boot ID",
    "HM14": "host01 Up · final endpoint passed · Manager sample 7 missing",
}


def plan_help(s):
    binding = s.binding()
    hosts = {target["id"]: target["fqdn"] for target in s.upstream.base.plan["targets"]}
    manager_hosts = s.seed.plan["context"]["host_ids"]
    connections = ""
    for role, host_id in zip(("host01", "host02"), manager_hosts):
        connections += (
            "<p><b>"
            + role
            + "</b> · "
            + escape(host_id)
            + " · "
            + escape(hosts[role])
            + ". From your workstation, use an approved read-only login. Run the host readings in that session.</p>"
        )
        connections += commands(
            "printf 'Approved host login: '; IFS= read -r login\n"
            + 'ssh -l "$login" -- '
            + quote(hosts[role])
        )
    fields = [
        (
            "Test binding / selected / peer",
            f"Migration recorded {binding['vm_id']} on {binding['host_id']} with boot {binding['boot_id']}. Confirm host01 has no assigned or pinned workloads and host02 still runs this VM. Choose already-clear.",
        ),
        (
            "Host boots",
            "Use each host’s own authorized shell. Match hostname -f with the planned FQDN and copy its boot UUID beside the corresponding Manager host ID.",
        ),
        (
            "Manager target",
            "Verify the inherited E01 HTTPS portal from an independent management-side observer. Record the service method, exact expected HTTP status and evidence after qualifying TLS, DNS, route and access.",
        ),
        (
            "Two observation protocols",
            "For test, use the planned guest endpoint and guest interface. For manager, use an independent Linux observer outside both hosts and the guest. Record actual tool versions, interface, UTC source and measured clock uncertainty in milliseconds. Qualify exact success criteria independently.",
        ),
        (
            "Interval / sample cap / duration / status horizon",
            "Enter milliseconds, count, milliseconds and milliseconds respectively. Allow the full maintenance cycle plus the final sample. Example: 5000 ms, 120 slots and 600000 ms, with a separately qualified 60000 ms collector status horizon. Record new status readings before reviews expire.",
        ),
    ]
    return details(
        "Task 22 · Plan the already-clear host cycle",
        table(("Plan field", "Where to get the value"), fields)
        + connections
        + commands(HOST_ID)
        + commands(TOOL_VERSION),
    )


def observation(check):
    body = table(("Notebook field", "Read and capture"), FIELDS[check])
    body += "".join(commands(code.strip()) for code in READINGS.get(check, ()))
    if check == "HM10":
        body += "<p>In the guest, enter the verified absolute device or alias shown after Block device into <b>device</b>. Match the block device’s MAJ:MIN to the mounted filesystem from findmnt, its UUID to <b>filesystem uuid</b>, and its lsblk parent serial or WWN to the portal disk. Enter TARGET in <b>mount</b>, FSTYPE in <b>filesystem type</b> and cite the comparison in <b>mapping method</b>. Keep a failed type check, different volume or unresolved alias unverified.</p>"
    if check in ("HM06", "HM14"):
        body += (
            "<p>Run in each original observer shell. Use that observer’s printed private work directory. Verify PID ownership, progress and timestamp before reporting active.</p>"
            + commands(COLLECTOR_READ)
        )
        if check == "HM06":
            body += (
                "<p>Verify the owner, PID, original monitor.py path and target arguments. Compare the last index and observed time before and after one planned interval. Use stopped for a confirmed exit or footer, and unknown if the process identity or progress cannot be confirmed.</p>"
                + commands(CHECK_COLLECTOR)
            )
        if check == "HM14":
            body += (
                "<p>After the original collector ends, paste the following output into the corresponding target’s sample box.</p>"
                + commands(SAMPLE_ROWS)
            )
    if check in EXAMPLES:
        body += "<p>Example only · <samp>" + escape(EXAMPLES[check]) + "</samp></p>"
    if check in ("HM10", "HM11", "HM12", "HM13"):
        for name in {
            "HM10": ("TV06",),
            "HM11": ("TV07",),
            "HM12": ("TV08", "TV09"),
            "HM13": ("TV10",),
        }[check]:
            ids = {
                "TV05": "HM09",
                "TV06": "HM10",
                "TV07": "HM11",
                "TV08": "HM12",
                "TV09": "HM12",
                "TV10": "HM13",
            }
            rows = [
                (
                    label,
                    re.sub(r"\bTV(?:05|06|07|08|09|10)\b", lambda m: ids[m[0]], text),
                )
                for label, text in guest.STEPS[name][3]
            ]
            if name == "TV07":
                rows[0] = (
                    rows[0][0],
                    "Copy the HM10 disk ID and filesystem UUID. Copy the printed New file path into file path and its new parent into directory. Keep the path with the probe action’s evidence.",
                )
            body += table(("Guest field", "Output to capture"), rows)
    return (
        "<h4>"
        + check
        + " · Collect current evidence</h4>"
        + body
        + "<p>Enter actual observed at, method, reviewer, rationale and a sanitized evidence reference. Record unavailable or mismatch when the observation is incomplete.</p>"
    )


def action_steps(s, action, scope):
    target = escape(scope["selected_host_id"])
    if action in ("enter", "activate"):
        verb, state = (
            ("Maintenance", "Maintenance") if action == "enter" else ("Activate", "Up")
        )
        return (
            "<p><b>Administration Portal → Compute → Hosts</b>. Select the row with ID <b>"
            + target
            + "</b>. Open <b>Management → "
            + verb
            + "</b>. Verify the host again. "
            + (
                "Enter the agreed reason if the build offers it and retain it in the action details. Confirm with OK once."
                if action == "enter"
                else "Confirm once if prompted by this build."
            )
            + " Follow Events and Tasks for this host. Capture the native operation ID, request/start, observed transitions (Preparing for Maintenance on entry or Unassigned during activation if shown) and actual end. Wait for <b>"
            + state
            + "</b>. "
            "In the action report copy the actual returned host ID and terminal state. Add the observed host-mode effect with resource ID, state, evidence, effective time if known and observation time. Verify the test VM remains Up on its peer.</p>"
        )
    if action == "file-probe":
        return migration.file_probe_steps(
            s.template.plan["guest"], scope["artifact_id"], "HM10", "HM11"
        )
    if action == "endpoint-probe":
        return guest.action_steps(
            "guest-connectivity-probe", s.template.plan, scope, endpoint_check="HM13"
        )
    if action != "monitor":
        return "<p>The already-clear walkthrough has no VM evacuation step.</p>"
    target = scope["target"]
    protocol = s.protocol_for(target)["protocol"]
    if target == "test":
        intent = s.template.plan["guest"]
        endpoint = next(
            e for e in intent["endpoints"] if e["id"] == protocol["endpoint_id"]
        )
        return migration.guest_monitor_steps(
            protocol, intent, endpoint, "maintenance entry"
        )
    url = urlsplit(s.plan["manager_target"]["url"])
    if not url.hostname or url.username or url.password or url.query or url.fragment:
        return "<p>Qualify a credential-free Manager service URL and bounded collector for this build before entry.</p>"
    name = url.hostname
    route = (
        "getent ahosts "
        + quote(name)
        + "\nread -r -p 'Reviewed Manager IP from those answers: ' dst\nip route get \"$dst\""
    )
    endpoint = {"destination": name, "port": url.port or 443}
    # Recheck the operator-selected address against this observer's exact DNS answers at launch.
    setup = migration.collector_setup(
        protocol, endpoint, [], "https", path=url.path or "/", dns_name=name
    )
    return (
        "<p><b>On the independent management-side Linux observer, in Bash</b>, reconcile the Manager DNS answer with the approved management address. Verify the route device equals "
        + escape(protocol["interface"])
        + ". Qualify a TLS HEAD request for "
        + escape(url.geturl())
        + " and the exact expected response. For a different service method use the separately qualified collector.</p>"
        + commands(route)
        + setup
        + "<p>Keep this Manager observer’s own directory. Copy the header start/PID, first successful row, subsequent status and final footer. Use the original directory for HM14.</p>"
        + commands('cat -- "$work/samples.jsonl"\ncat -- "$work/errors.log"')
    )


def bind_observation(s, payload, endpoint):
    """Fill only existing identities and journal links. Observations are entered by the admin."""

    check, value = payload["check"], payload["values"]
    if not s.plan or not s.cycle:
        return
    refs = []

    def include(ref):
        if ref and ref not in refs:
            refs.append(ref)
        return ref

    def observed(code, key=None):
        row = s.current(code, key)
        return include(s.ref(row["id"])) if row else None

    def operation(name, target=None, ep=None):
        row = next(
            (
                r
                for r in reversed(s.actions.values())
                if r["action"] == name
                and (not target or r["scope"]["target"] == target)
                and (not ep or r["scope"]["endpoint_id"] == ep)
            ),
            None,
        )
        if row:
            ref = include(s.ref(row["id"]))
            include(s.ref(s.action_state(ref)["latest"]["id"]))
            return ref

    for row in s.observations.values():
        if row["cycle_ref"] == s.cycle_ref and row["check"] != check:
            include(s.ref(row["id"]))
    if check == "HM02":
        for host, row in zip(s.plan["context"]["host_ids"], value["hosts"]):
            row.update(host_id=host, state="Unknown", boot_id=None)
    if check == "HM03":
        for row, (host, host_refs) in zip(value["host_checks"], s.host_refs().items()):
            row.update(host_id=host, **host_refs)
    if check == "HM05":
        identity = observed("HM09")
        if identity:
            value["identity_ref"] = identity
        value["guest_refs"] = [
            ref
            for ref in [observed(c) for c in ("HM10", "HM11", "HM12")]
            + [
                observed("HM13", e["id"])
                for e in s.template.plan["guest"]["endpoints"]
                if e["required"]
            ]
            if ref
        ]
    if check in ("HM06", "HM14"):
        key = "monitors" if check == "HM06" else "coverage"
        for target, row in zip(("test", "manager"), value[key]):
            row["target"] = target
            ref = operation("monitor", target)
            if ref:
                row["action_ref"] = ref
        if check == "HM14":
            observed("HM06")
            value["postreturn_refs"] = [
                ref
                for ref in [
                    observed(c) for c in ("HM08", "HM09", "HM10", "HM11", "HM12")
                ]
                + [
                    observed("HM13", e["id"])
                    for e in s.template.plan["guest"]["endpoints"]
                    if e["required"]
                ]
                if ref
            ]
    if check in ("HM07", "HM08"):
        for key, ref in (
            ("inventory_ref", observed("HM02")),
            ("she_ref", observed("HM04")),
            (
                "entry_ref" if check == "HM07" else "activation_ref",
                operation("enter" if check == "HM07" else "activate"),
            ),
        ):
            if ref:
                value[key] = ref
        if check == "HM08":
            value["host_checks"] = [
                dict(
                    owner=s.upstream.base._data["record_id"],
                    id=s.upstream.base.observations["E03|" + label]["id"],
                )
                for label in ("host01", "host02")
            ]
    if check == "HM09":
        value["binding"] = s.binding()
    if check in ("HM11", "HM13"):
        if check == "HM13":
            value["endpoint_id"] = endpoint
        ref = operation(
            "file-probe" if check == "HM11" else "endpoint-probe",
            ep=endpoint if check == "HM13" else None,
        )
        if ref:
            value["probe_ref"] = ref
    payload["dependency_refs"] = refs
