"""Display-only OLVM OVA and guest walkthrough for the schema 6 workbook."""

from html import escape
from shlex import quote

from standalone_field_help import NOW, details, table
from standalone_guide import commands

HANDOFF = (
    "<p>Continuing the standalone or two-host SHE walkthrough? Finish both hosts in <b>Storage and networks</b>, "
    "settle its drafts, then select <b>Continue Storage and networks</b> here. For a saved storage JSON, "
    "paste its full JSON path in <b>Local record path</b>, click <b>Open / preview record</b>, then "
    "<b>Continue saved storage record</b>. A saved template/VM JSON opens directly.</p>"
    "<p>Back in a fresh workbook after the earlier window expired? Open <b>Storage and networks → Record path</b>, "
    "paste the same saved storage JSON and click <b>Open / preview record</b> there. Click <b>Refresh assessment</b> to identify "
    "which hosts or upstream checks are due. Where their windows expired, open the matching earlier records in A, B and Deploy and verify, "
    "renew the required evidence there in dependency order and reconcile preparation/deployment. In Storage and networks click "
    "<b>Reconcile deployment</b> when the linked deployment has changed, then <b>Verification cycle → Begin fresh cycle</b>. "
    "Recollect the due host/domain/network rows under <b>Verify independent observations</b> and check the current summary. "
    "Return to this same Template and test VM record, click <b>Verification cycle → Reconcile Storage and networks</b>, then open its fresh cycle. "
    "Keep the earlier receipt and actual operation times.</p>"
    "<p>On the long two-host SHE practice record, renewing A, B and deployment can reach the 1,000-observation limit "
    "at <b>Reconcile deployment</b>. If that happens, stop before import. Keep the original JSON, save the renewed "
    "upstream records separately and review the handoff with your SC. A separate PoC starts with its own plan and current evidence.</p>"
)

STAGE_STEPS = (
    "Use Intended plan to check the inherited IDs and enter the artifact, sizing and guest plan. "
    "Record qualified plan, open Verification cycle and choose Open fresh cycle. Under New observation, record TV01 and TV02.",
    "Under Native reviews, outcomes and bindings select import-template. Enter the plan’s import request ID, reviewer and rationale. "
    "Refresh prerequisite status and Record prerequisite review to see the Manager steps. After import, record the outcome, bind the template and collect TV03.",
    "Select create-test-vm and use the plan’s separate VM request ID. Review, create, record, and bind the new VM. "
    "Record TV04 while it is still stopped.",
    "Select start-test-vm with a new request ID. Review, start, record and bind the current boot. In New observation collect TV05 and TV06. "
    "Review guest-file-probe before creating the test file, then record TV07. Collect TV08 and TV09 before reviewing guest-connectivity-probe separately for each endpoint and recording TV10.",
    "Expand Retained evidence and Native executions to trace the archive digest → template ID/version → new VM ID → current host/boot. "
    "Verify TV01–TV10 including every DNS question and endpoint, and inspect earlier failures, issues and new passing rechecks. "
    "Leave the VM running. Click Save new record for JSON and Export HTML for the review copy. "
    "Reopening the JSON preserves original actions and times and opens a fresh verification obligation. Synthetic data remains Practice only.",
)

PLAN = (
    (
        "Context",
        "Expand Selected topology and intended resources. Compare Engine, data center, cluster, both host IDs, NFS backing and VM-data domain, network and vNIC profile with the storage and networking handoff. Keep their original IDs. If a check is due, renew the affected host’s evidence in Storage and networks, then use Verification cycle → Reconcile Storage and networks on this record.",
    ),
    (
        "Artifact",
        "Open the Oracle catalog below. Select the x86_64 OLVM .ova row for the agreed Oracle Linux release. Copy its listing URL, linked README URL, filename/build and the SHA-256 on the same row. Use the README’s release and architecture. Enter the publisher’s exact size in bytes only if published. Leave expected bytes uncollected otherwise. A missing publisher checksum stops this route.",
    ),
    (
        "Staging host ID / staging path / route",
        "Use the KVM host ID from Context and the full absolute filename on its local filesystem. Use the site-approved transfer method. Select direct-template-import only after checking this artifact and installed Templates importer together. Keep the qualification reference. The OL8 candidate README describes a VM import, which yields a different object.",
    ),
    (
        "Sizing / identity",
        "Record the selected template name/version policy, a distinct VM name and separate import and VM request IDs. From the qualified image and cluster enter vCPU, RAM in bytes (GiB × 1073741824), BIOS/UEFI, disk-only boot, thin/clone choice, interface and disk profile ID. Check target domain and capacity for the chosen allocation.",
    ),
    (
        "Guest",
        "Agree the expected hostname, release string, first-boot method/status, agent policy, and authentication method. Enter secrets only in the native secure flow. Set static CIDRs or DHCP allowed ranges, intended DNS server(s), query ID/name/type/answer(s), and endpoint ID/destination/family/method/port and exact success criterion. Select an endpoint outside the guest. Enter NIC MTU, route policy, and an existing writable test parent on the intended boot filesystem.",
    ),
    (
        "Test size and qualification",
        "For the marker below enter 23 bytes including its newline. The bounded route has one VM, disk, filesystem and NIC. Record source/build compatibility, reviewer and rationale. If the OVA/importer combination, resource size or mapping is uncertain, pause here with your SC.",
    ),
)
SOURCES = (
    '<p><a href="https://yum.oracle.com/oracle-linux-templates.html">Oracle Linux image catalog and image READMEs</a> · '
    '<a href="https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-vm-tasks.html">OLVM Administrator’s Guide, Virtual Machines</a> · '
    '<a href="https://docs.oracle.com/en/learn/olvm-install/">Oracle installation lab</a></p>'
)


def clock_help(note):
    return details(
        "Read the timestamp for this field",
        commands(NOW) + "<p>" + escape(note) + "</p>",
    )


SHE_PLAN = (
    (
        "Manager VM and Engine domain",
        "In Compute → Virtual Machines open HostedEngine and read its VM ID and Host. In Storage → Domains read the dedicated Engine domain ID. Compare both with Context. Reserve those objects for the Manager.",
    ),
    (
        "VM data and VM network",
        "Open the separate Active NFS VM-data domain. Match its backing export and ID. Under Network → Networks → the VM network → vNIC Profiles match the profile ID. Use these for the template and the new VM.",
    ),
    (
        "Network isolation and marker",
        "Use an unused guest IP. Leave network isolation uncollected for shared or unverified address space. VLAN alone cannot establish isolation. For verified isolation record both routing domains, VM network ID, management network, network reviewer and evidence. Confirm DHCP exclusions and check the actual lease. Use the supplied worked marker (23 bytes including newline) or qualify a custom marker’s byte count, trusted SHA-256 and source before testing.",
    ),
    (
        "Execution locations",
        "Manager package checks run inside the Manager VM. Stage the OVA on the selected physical host. Run HA commands independently on host01 and host02. Open the distinct test VM’s Console for guest checks. Identify each shell with hostname -f.",
    ),
)


def staging_help():
    return (
        "<h4>Stage the OVA on the enrolled import host</h4><p>On the selected KVM host, sign in as the approved transfer account. "
        "Enter the existing approved staging parent and keep the new directory path.</p>"
        + commands("""hostname -f
printf 'Absolute approved staging parent: ' && read -r parent
if [[ "$parent" == /* && -d "$parent" && -w "$parent" ]]; then
  mktemp -d -- "$parent/olvm-ova.XXXXXXXX"
else
  printf '%s\\n' 'Stop and verify the staging parent.'
fi""")
        + "<p>Download the selected Oracle OLVM OVA on the workstation. In macOS Terminal or Linux Bash supply the SSH account, enrolled host and new directory. Confirm the SSH host identity.</p>"
        + commands("""printf 'Absolute local OVA path: ' && read -r archive
printf 'SSH user@staging-host: ' && read -r target
printf 'New remote directory: ' && read -r stage
if [[ "$archive" == /*.ova && -f "$archive" && -n "$target" && "$target" != -* && "$stage" == /*/olvm-ova.* ]]; then
  scp -- "$archive" "$target:$stage/"
else
  printf '%s\\n' 'Stop and check the filename, host and directory.'
fi""")
        + "<p>On the staging host, the owner may use this POSIX ACL procedure if the site has approved it and existing ancestors already permit traversal. "
        "Grant only the qualified importer search on the new private directory and read on this OVA. Enter the approved paths and the actual importer account.</p>"
        + commands(r"""(
  set -e
  read -r -p 'New private staging directory (absolute): ' stage
  read -r -p 'Exact staged OVA filename (basename): ' name
  read -r -p 'Qualified importer account: ' importer
  [[ "$stage" == /*/olvm-ova.* && -d "$stage" && ! -L "$stage" && -O "$stage" ]] || {
    printf '%s\n' 'Stop: enter the new private directory owned by the staging account.' >&2
    exit 1
  }
  [[ -n "$name" && "$name" != */* && "$name" == *.ova && -n "$importer" ]] || {
    printf '%s\n' 'Stop: enter an OVA basename and the qualified importer account.' >&2
    exit 1
  }
  ova="$stage/$name"
  [[ -f "$ova" && ! -L "$ova" && -O "$ova" ]] || {
    printf '%s\n' 'Stop: the staged OVA must be a regular file owned by the staging account.' >&2
    exit 1
  }
  uid=$(id -u -- "$importer")
  namei -l -- "$ova"
  setfacl -m "u:$uid:--x" -- "$stage"
  setfacl -m "u:$uid:r--" -- "$ova"
  getfacl -n -- "$stage" "$ova"
  sudo -u "$importer" -- test -r "$ova"
  printf '%s\n' 'Importer can traverse the path and read the OVA.'
)""")
        + "<p>Stop on an empty entry, failed check, unsupported ACL, inaccessible ancestor or unexpected owner. Keep the current ACL evidence and ask the staging owner to qualify the path. Repeat TV01 using the staged file.</p>"
    )


def plan_help(she=False):
    return details(
        "Plan the OVA and guest with your SC",
        table(
            ("Plan field", "Where the value comes from"),
            PLAN + (SHE_PLAN if she else ()),
        )
        + (staging_help() if she else "")
        + SOURCES,
    )


OVA = """hostname -f
read -r -p 'Full absolute path of the staged OVA: ' ova
realpath -e -- "$ova"
basename -- "$ova"
stat -Lc '%s' -- "$ova"
sha256sum -- "$ova" """

READABLE = r"""read -r -p 'Qualified importer OS account: ' importer
sudo -u "$importer" -- test -f "$ova" && sudo -u "$importer" -- test -r "$ova" && printf '%s\n' 'Importer can read the file'"""

DISK = """read -r -p 'Existing approved guest test parent (absolute path): ' parent
findmnt -T "$parent" -o TARGET,SOURCE,FSTYPE,OPTIONS,UUID
lsblk -bp -o NAME,TYPE,PKNAME,SERIAL,WWN,SIZE,FSTYPE,UUID,MOUNTPOINT
df -B1 --output=avail -- "$parent" """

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

MARKER = r"""(
  set -e -o pipefail -C
  umask 077
  read -r -p 'Verified absolute guest test parent: ' parent
  if [[ "$parent" != REVIEWED_PARENT || ! -d "$parent" ]]; then
    printf '%s\n' 'Stop: the directory must match the reviewed test parent.' >&2
    exit 1
  fi
  date -u '+%Y-%m-%dT%H:%M:%S+00:00'
  dir=$(mktemp -d --tmpdir="$parent" olvm-poc.XXXXXXXX)
  file="$dir/probe.txt"
  printf 'New file: %s\n' "$file"
  marker='OLVM PoC storage check'
  expected=$(printf '%s\n' "$marker" | sha256sum)
  printf '%s\n' "$marker" > "$file"
  observed=$(sha256sum -- "$file")
  printf 'Expected: %s\nObserved: %s\n' "$expected" "$observed"
  wc -c < "$file"
  cat -- "$file"
  [[ "${expected%% *}" = "${observed%% *}" ]]
  printf '%s\n' 'Digests match'
  date -u '+%Y-%m-%dT%H:%M:%S+00:00'
)"""

CUSTOM_MARKER = r"""(
  set -e -o pipefail -C
  umask 077
  parent=REVIEWED_PARENT
  expected=TRUSTED_SHA
  size=QUALIFIED_SIZE
  read -r -p 'Absolute guest path to the qualified source marker: ' source
  [[ -d "$parent" && "$source" == /* && -f "$source" && ! -L "$source" && -r "$source" ]] || {
    printf '%s\n' 'Stop: check the approved parent and the source marker.' >&2
    exit 1
  }
  [[ $(stat -Lc '%s' -- "$source") == "$size" ]] || { printf '%s\n' 'Source marker size differs.' >&2; exit 1; }
  source_digest=$(head -c "$((size + 1))" -- "$source" | sha256sum)
  [[ ${source_digest%% *} == "$expected" ]] || { printf '%s\n' 'Source marker digest differs.' >&2; exit 1; }
  date -u '+%Y-%m-%dT%H:%M:%S+00:00'
  dir=$(mktemp -d --tmpdir="$parent" olvm-poc.XXXXXXXX)
  file="$dir/probe.txt"
  printf 'New file: %s\n' "$file"
  head -c "$size" -- "$source" > "$file"
  observed=$(sha256sum -- "$file")
  bytes=$(wc -c < "$file")
  printf 'Expected: %s\nObserved: %s\nBytes: %s\n' "$expected" "$observed" "$bytes"
  [[ $bytes -eq $size && ${observed%% *} == "$expected" ]] || { printf '%s\n' 'Readback differs.' >&2; exit 1; }
  date -u '+%Y-%m-%dT%H:%M:%S+00:00'
)"""

NET = """ip -br link
read -r -p 'Guest interface matching the portal MAC: ' iface
ip link show dev "$iface"
ip -o address show dev "$iface"
ip route show table all dev "$iface"
ip -6 route show table all dev "$iface"
nmcli -f IP4.DNS,IP6.DNS device show "$iface"
cat /etc/resolv.conf"""

DNS = """read -r -p 'Approved fully qualified DNS name: ' qname
read -r -p 'Planned query type (A or AAAA): ' qtype
dig +time=3 +tries=1 +noall +comments +answer +stats "$qname" "$qtype" """

PATH = """read -r -p 'Verified guest interface: ' iface
read -r -p 'Agreed nonlocal endpoint IP from the plan or DNS answer: ' dst
ip -br address
case "$dst" in
  *:*) ip -6 route get "$dst" ;;
  *)   ip -4 route get "$dst" ;;
esac"""

ICMP = """ping -n -c 3 -W 2 -I "$iface" "$dst" """
HTTPS = r"""read -r -p 'Approved HTTPS hostname: ' name
read -r -p 'Approved HTTPS port: ' port
read -r -p 'Approved HTTPS path beginning with /: ' urlpath
address=$dst
[[ "$dst" != *:* ]] || address="[$dst]"
curl --noproxy '*' --interface "$iface" --resolve "$name:$port:$address" \
  --connect-timeout 3 --max-time 8 --head --silent --show-error \
  --output /dev/null --write-out '%{http_code} %{remote_ip} %{local_ip}\n' \
  "https://$name:$port$urlpath" """

BOOT = """hostname -f
cat /etc/oracle-release
uname -m
uname -r
cat /proc/sys/kernel/random/boot_id"""

# Each example is displayed as sample output, separately from runnable commands.
STEPS = {
    "TV01": (
        "On the selected KVM staging host, open Bash. Match hostname -f to the host in Manager. Use the publisher’s exact file on its approved staging path. In the same shell, check access under the importer account identified for this installation.",
        (OVA, READABLE),
        "Fictional staging output: kvm01.example.test · /srv/poc/lab.ova · lab.ova · 1073741824 · [64 lowercase hex characters]  /srv/poc/lab.ova",
        (
            (
                "filename / build / architecture / format",
                "Use basename and the corresponding Oracle OLVM listing/README. If the file resolves through a symlink, verify and record the qualified canonical path.",
            ),
            (
                "actual bytes / staging path / staging host id",
                "Copy the single stat integer, the full verified path, and the Manager ID for the observed host. The hostname helps identify the host; the ID comes from Manager.",
            ),
            (
                "expected digest / observed digest",
                "Paste the catalog OVA SHA-256 into expected digest and the first 64-hex token of sha256sum into observed digest. Keep both when they differ.",
            ),
            (
                "readable / evidence manifest",
                "Select readable only on confirmed importer access. Compare expected publisher facts with the local file, enter the result, reviewer, rationale and sanitized refs. If any command fails, retain the failure or unavailable result. A checksum mismatch stops import. Obtain corrected bytes through the approved staging process, repeat TV01 at its new collection time and inspect both rows in history. If a review was already recorded before the mismatch and import has not started, set a new unused import request ID in Intended plan, record the plan, refresh any checks marked due, and record a new review. Record any import already attempted with its original request, actual outcome and times.",
            ),
        ),
    ),
    "TV02": (
        "On the standalone Manager read the Engine package. On each enrolled KVM host read its host/VDSM build and memory. Run the last command on the staging host in the shell where ova names the verified file. Then inspect Manager’s cluster, domain, hosts and importer preview.",
        (
            "rpm -q ovirt-engine",
            "hostname -f\nrpm -q vdsm\nawk '/^MemAvailable:/ {printf \"%.0f\\n\", $2 * 1024}' /proc/meminfo",
            'df -B1 --output=avail -- "$ova"',
        ),
        "Fictional readings: last df line 21474836480 → staging available bytes; host01 memory 8589934592 → host available memory bytes under host01’s actual ID.",
        (
            (
                "engine build / host builds",
                "Copy full package-version lines and the ID of each host. In Compute → Clusters open the selected cluster and check compatibility level, guest architecture and firmware support.",
            ),
            (
                "capacity / cpu policy",
                "Use free staging bytes and current Storage → Domains → selected VM-data domain free capacity. Convert displayed units to bytes, conservatively accounting for rounding. Enter required staging and domain budgets from the qualified archive, virtual disk/clone and reserve decision. Compare each host’s available memory with the site’s required budget after reserves; MemAvailable alone does not include placement policy. Record CPU/reserve comparison and sources.",
            ),
            (
                "contained vms / route / access",
                "Compute → Templates → Import → select the retained data center, Virtual Appliance (OVA), staging host and File Path → Load. Inspect the verified file’s source object list before submitting anything. Require one appliance, one boot disk and one NIC. Record count, direct-template-import, tested importer access and qualification refs.",
            ),
            (
                "availability label / stopped label / running label / guest compatibility",
                "Confirm the installed build’s usable-template, stopped-VM and running-VM labels (e.g. OK, Down, Up). Compare the exact README, guide, Engine/host builds and qualified image route, sizing and capacity. Unresolved or absent evidence holds the review.",
            ),
        ),
    ),
    "TV03": (
        "After a successful import report, open Compute → Templates → select the imported template/version → General, Disks and Network Interfaces. Inspect Tasks and Events for this import.",
        (),
        "Fictional portal values: template tpl-07, version 1, OK, disk tpl-disk-07, domain data-01, no pending jobs or errors.",
        (
            (
                "template id / version / status",
                "Copy native inventory identity, actual selected version and exact status. First enter template ID and version under Actual resource binding and record it. Leave VM, host and boot fields uncollected.",
            ),
            (
                "artifact digest / disks / pending jobs / errors",
                "Trace the import to the exact TV01 SHA-256. Add the one template disk ID, domain ID, interface, serial if exposed, and virtual size in bytes. Count relevant unfinished tasks and errors. Compare template NIC mapping with the planned network/profile, note the mapping in comparison rationale and evidence refs. A Locked/importing template is still pending.",
            ),
        ),
    ),
    "TV04": (
        "Open Compute → Virtual Machines → select the newly created VM. Check General, Disks and Network Interfaces. Confirm the exact creation task and template version before starting the guest.",
        (),
        "Fictional portal values: vm-12 from tpl-07 version 1; Down; disk vm-disk-12, NIC nic-12, MAC 02:00:00:00:00:12.",
        (
            (
                "vm id / template id / template version / creation action ref",
                "Bind the new VM ID and its disk and NIC under Actual resource binding, retaining the template identity. For creation action ref copy the notebook owner and event ID for create-test-vm from Native executions. Preserve the separate Manager task ID in returned task IDs.",
            ),
            (
                "creation status / current status / sizing",
                "Enter the observed stopped state at creation and current state separately. Verify vCPU, memory bytes, firmware, disk boot order, allocation/clone mode, disk interface and disk profile from actual VM settings.",
            ),
            (
                "disks / nics / ancestry method",
                "Enter actual VM disk ID, domain ID, serial, interface, virtual bytes; VM NIC ID, lowercase colon-separated MAC, VM network ID and vNIC profile ID. Compare expected source template/version with creation task and inventory. Preserve the ancestry evidence reference.",
            ),
        ),
    ),
    "TV05": (
        "In Compute → Virtual Machines select this VM, inspect Status and Host and open Console. Log in to the guest with the approved method. In guest Bash run the identity commands. If the plan uses cloud-init or an agent, check their status using the applicable commands separately.",
        (BOOT, "cloud-init status --long", "systemctl is-active qemu-guest-agent"),
        "Fictional console output: guest01.example.test · Oracle Linux Server release 8.10 · x86_64 · kernel release · boot UUID.",
        (
            (
                "vm id / host id / portal state / boot id",
                "Use the selected VM ID, actual running host ID and exact running label in Manager. Copy the full boot UUID from the last identity command. Bind this VM/host/boot with the original start-test-vm action ref, then record TV05.",
            ),
            (
                "console usable / login usable / hostname / os release / architecture / kernel",
                "Set each checkbox from actual access. Paste the four preceding guest identity lines, in order. Agree the exact Oracle release text in the plan before collection.",
            ),
            (
                "initialization status / agent status",
                "Enter the observed status token for the planned method (e.g. done or active) and its sanitized reference. For image defaults use its qualified first-boot check; optional unobserved agent status stays uncollected. Keep errors and investigate before guest tests.",
            ),
        ),
    ),
    "TV06": (
        "Inside the running VM identify the mount containing the approved test parent. Trace the findmnt source through lsblk partitions or LVM to the single boot disk and match portal serial/WWN or another qualified attachment identifier.",
        (DISK,),
        "Fictional mount: /data /dev/vda2 xfs rw,relatime <filesystem-UUID>. lsblk links vda2 to vda and its portal-matched serial.",
        (
            (
                "disk id / domain id / device / serial / mapping method",
                "Get native disk and VM-data domain IDs from VM → Disks. Copy the guest device path backing the filesystem, correlate its parent and actual serial/attachment evidence. Document the comparison. An equal size or filesystem UUID alone is insufficient.",
            ),
            (
                "mount / filesystem uuid / filesystem type / mount options / available bytes",
                "Use findmnt TARGET, UUID, FSTYPE and each comma-separated option as a separate list item. For free bytes copy the df integer. Stop for read-only, temporary, ambiguous or multi-disk storage.",
            ),
        ),
    ),
    "TV07": (
        "Use the guest-file-probe review under Native reviews, outcomes and bindings. Its reviewed command creates a private directory and writes the known marker once. Record that native outcome before entering the observation.",
        (),
        "Marker output: 23 bytes; the expected SHA-256 for the exact example bytes is 3cbb49387d3ad08654866095b395410d6d767a62625e1331cf9f4635a744ac33.",
        (
            (
                "disk id / filesystem uuid / directory / file path",
                "Copy the mapped TV06 IDs. From New file copy the actual path to file path and the native outcome’s returned file paths. Enter its new parent in directory.",
            ),
            (
                "byte count / expected digest / observed digest / write ok / read ok",
                "Copy wc’s integer, the first hex token of Expected and the first hex token of Observed separately. Compare cat output with the exact marker. Check each successful operation only from its result. Preserve a short write, mismatch or error and use the recovery instructions.",
            ),
            (
                "started at / ended at",
                "Use the original two clock readings for this probe. If execution stopped early, record the actual error and time when known. This tests a small write/read on this boot.",
            ),
        ),
    ),
    "TV08": (
        "Inside the guest, match the MAC printed by ip link to the VM NIC in Manager. Use that interface in the rest of this session. For the planned remote destination also inspect the selected route as described in TV10.",
        (NET,),
        "Fictional output: ens3, mtu 1500, link/ether 02:00:00:00:00:12, inet 192.0.2.12/24, default via 192.0.2.1 dev ens3.",
        (
            (
                "nic id / profile id / network id / mac / interface",
                "Use the VM NIC, vNIC profile and logical network IDs from VM → Network Interfaces. Copy link/ether MAC in lowercase and the matched guest interface name.",
            ),
            (
                "addresses / mtu / dns servers",
                "Copy each actual CIDR, the link mtu integer, and active DNS IPs on that NIC. Compare with the planned static or DHCP constraints and resolver path. Include relevant IPv4 and IPv6 addresses.",
            ),
            (
                "routes / route comparison",
                "Record the route entries for this NIC. Use the selected prefix (default = 0.0.0.0/0 or ::/0), via gateway or uncollected for on-link, dev interface, actual table (main when omitted in ordinary main-table output) and family. Compare with the plan’s route policy and reference the evidence.",
            ),
        ),
    ),
    "TV09": (
        "Run a DNS query through the guest’s configured resolver for each planned question. Use the qualified fully qualified name, including its final dot, and its actual record type.",
        (DNS,),
        "Fictional output: status: NOERROR; service.example.test. 60 IN A 192.0.2.80; SERVER: 192.0.2.53#53.",
        (
            (
                "question id / resolver / response status / answers",
                "Select the plan’s question ID. Copy SERVER’s address without the port, header status and each matching A/AAAA answer IP. Document the default resolver path; if the responder is a local stub, record its actual address and reference the forwarding evidence. This check remains held when that responder differs from the planned resolver. Keep the original result and qualify the actual configured path with the DNS owner before a fresh check.",
            ),
            (
                "configured path used",
                "Select this only for the normal configured-path query. A query with @server can diagnose an unexpected answer but cannot establish which resolver the guest uses by default.",
            ),
        ),
    ),
    "TV10": (
        "For each planned external-to-guest endpoint, inspect all guest addresses and the selected route first. Use the exact planned IP or a matching answer from the configured DNS path. Confirm that the destination is remote, the source belongs to the matched NIC and the selected path agrees with TV08. Review guest-connectivity-probe for this endpoint before sending the probe.",
        (PATH,),
        "Fictional route lookup: 192.0.2.80 dev ens3 src 192.0.2.12. The matching connected prefix in TV08 is 192.0.2.0/24.",
        (
            (
                "endpoint id / destination / source address / interface / route",
                "Copy the endpoint ID and destination as planned (name or IP), actual src and dev from route get, and the matching TV08 routing-table entry including prefix, gateway, table and family. If a name has multiple answers qualify the actual address used. A loopback or guest-local destination cannot demonstrate network traversal.",
            ),
            (
                "method / port / attempts / successes / response / comparison",
                "Record the reviewed method. ICMP uses no port. Copy transmitted and received packet counts and summarize the measured result. For a service use its port, attempts, verified replies and actual protocol response. Compare against the exact planned criterion and cite the output.",
            ),
            (
                "started at / ended at",
                "Use actual readings around this specific probe. Record an outcome and a TV10 row for every endpoint. Preserve failures and their corrections in the record.",
            ),
        ),
    ),
}


def she_checks(check, hosts):
    if check == "TV02":
        return (
            "<p><b>SHE capacity</b> · In Compute → Virtual Machines → HostedEngine read allocated memory and actual Host. "
            "In Compute → Hosts → each physical host → General compare available memory and CPU with the agreed guest placement and failover budget. "
            "Read the current Host on HostedEngine and compare both host reports in SN04. Enter manager owner and copy its configured memory in bytes into manager memory bytes. Compare with the bootstrap P01 Manager RAM (GiB × 1073741824). On the current owner the Manager already consumes memory. On the peer add its full allocation to the guest budget. "
            "Under Capacity use both actual host IDs for available and required bytes. Include the test guest, any additional Engine reserve and site headroom "
            "in each required figure. Use CPU policy for the comparison and evidence. Select SHE reserve qualified after both hosts can meet their budgets.</p>"
        )
    if check == "TV06":
        return (
            commands(BLOCK_DEVICE)
            + "<p>Set device is block only when the block-device test succeeds. Copy lsblk MAJ:MIN for the filesystem device into device maj min. Copy findmnt MAJ:MIN for the test parent into mount maj min. A qualified alias resolves to the same device. Retain the portal serial or attachment mapping through its parent disk.</p>"
        )
    if check == "TV03":
        return "<p>In Compute → Templates → selected version → Network Interfaces, copy the VM network ID into network id and the vNIC profile ID into profile id. Compare each disk’s domain with Context → data domain id.</p>"
    if check == "TV05":
        return "<p>In Compute → Virtual Machines open the new VM by its recorded VM ID. Record its Host independently of HostedEngine’s current owner. Use its Console for every guest command.</p>"
    if check == "TV10":
        parts = [
            "<h4>Verify the SHE pair after the endpoint probe</h4><p>In Compute → Hosts record each host’s State. In Compute → Virtual Machines open HostedEngine and compare its ID and current Host. Check its dedicated domain ID under Storage → Domains.</p>"
        ]
        for role in ("host01", "host02"):
            parts.append(
                f"<p><b>{role} · {escape(hosts[role]['fqdn'])}</b> · Open Bash on this physical host and run</p>"
            )
            parts.append(
                commands(
                    "hostname -f\nsudo hosted-engine --vm-status\ndate --iso-8601=seconds"
                )
            )
        parts.append(
            "<p>In each host’s group paste its hostname into client fqdn, and copy its portal state. Locate the single up/good Engine entry among current participant records and select its matching owner. "
            "Enter the confirmed Manager VM ID and Engine domain ID. Record healthy current and both maintenance flags as observed. Paste the final date line into that reporter’s collected at. "
            "Set New collection time after both readings. If the hosts disagree, retain both readings and investigate with your SC before closing the guest check.</p>"
        )
        return "".join(parts)
    return ""


def observation(check, hosts=None):
    intro, blocks, example, rows = STEPS[check]
    if hosts and check == "TV02":
        intro = intro.replace(
            "standalone Manager", "Manager VM (use its own Bash shell)"
        )
    return (
        f"<h4>{check} · Collect the evidence</h4><p>{escape(intro)}</p>"
        + "".join(commands(block.strip()) for block in blocks)
        + "<p><b>Example only</b> · <samp>"
        + escape(example)
        + "</samp></p>"
        + table(("Field in New observation", "Output or portal value to enter"), rows)
        + (she_checks(check, hosts) if hosts else "")
        + "<p>Enter the actual collection time, method, reviewer, rationale and sanitized evidence references. "
        "Select Record observation. For TV09 or TV10 select the specific Question or endpoint first, including when the reading is unavailable. If a value is unknown, record unavailable and the reason.</p>"
    )


def action_steps(action, plan, scope, *, endpoint_check="TV10"):
    if action == "import-template":
        artifact = plan["artifact"]
        return (
            "<p><b>In Manager</b> open Compute → Templates → Import. Set Data Center and Host to the reviewed identities. "
            "Choose Virtual Appliance (OVA). In File Path enter <code>"
            + escape(artifact["staging_path"])
            + "</code> on that host. Click Load, select the one verified appliance, move it right and click Next. "
            "Review Clone and General, Network Interfaces and Disks. Match the cluster, VM-data domain, logical network "
            "and vNIC profile to Context. If your build expects a directory, select the verified filename from that directory. "
            "Stop for a different object, mapping or unsupported control. Record the start time and click OK once.</p>"
        )
    if action == "create-test-vm":
        return (
            "<p><b>In Manager</b> open Compute → Virtual Machines → New VM (New on some builds). "
            "Choose the intended cluster, registered template and exact version. Set Name to <b>"
            + escape(plan["vm_name"])
            + "</b>, choose the qualified Oracle Linux x64 OS and select the verified VM-network vNIC profile for nic1. "
            "In Show Advanced Options verify System CPU/memory, firmware and boot from disk. Under Resource Allocation "
            "review thin provision or clone, the actual storage allocation and disk profile. Under Initial Run "
            "enter the planned hostname, addressing, DNS and authorized authentication in the native secure fields. "
            "Review Host placement and available capacity. Record the time and click OK once. Wait for the new VM to show the qualified stopped state.</p>"
        )
    if action == "start-test-vm":
        return (
            "<p><b>In Manager</b> select the distinct stopped VM in Compute → Virtual Machines. Confirm its ID and template version. "
            "Use Run, or the qualified Run → Run Once → Initial Run → Use Cloud-Init route for the selected image. "
            "Check the initial-run settings, record the time, and submit once. Watch Tasks/Events, Status and the actual Host. "
            "Open Console and use the qualified noVNC or native viewer. Bind the guest’s observed boot ID and actual host to this start event before TV05.</p>"
        )
    if action == "guest-file-probe":
        marker = plan["guest"].get("marker")
        if marker and marker["kind"] == "qualified-custom":
            return (
                "<p>In the new guest’s Bash console use the independently qualified source marker from <b>"
                + escape(marker["qualification_ref"])
                + "</b>. Verify the TV06 filesystem and current VM and boot. The block checks the source against the reviewed count and digest before creating one private file. Record its actual path, byte count, Expected and Observed values and both timestamps in TV07.</p>"
                + commands(
                    CUSTOM_MARKER.replace(
                        "QUALIFIED_SIZE", str(plan["guest"]["probe_bytes"])
                    )
                    .replace("TRUSTED_SHA", marker["expected_sha256"])
                    .replace("REVIEWED_PARENT", quote(plan["guest"]["test_directory"]))
                )
            )
        if plan["guest"]["probe_bytes"] != 23:
            return "<p>The example marker requires 23 bytes. Use a separately agreed marker of exactly the reviewed size on the verified filesystem.</p>"
        parent = plan["guest"]["test_directory"]
        return (
            "<p><b>In the guest’s Bash console</b> match the VM, boot ID and TV06 filesystem again. "
            f"Use the reviewed existing parent <code>{escape(parent)}</code>. "
            "This writes one 23-byte marker. Keep the new path as evidence. A shell error stops this block; "
            "record the failing command, effect and actual end time.</p>"
            + commands(MARKER.replace("REVIEWED_PARENT", quote(parent)))
        )
    if action == "guest-connectivity-probe":
        endpoint = next(
            e for e in plan["guest"]["endpoints"] if e["id"] == scope["endpoint_id"]
        )
        instructions = (
            "<p><b>In guest Bash</b> use the "
            + escape(endpoint_check)
            + " route lookup below. Confirm the approved remote address, interface and source before sending. The selected destination is <b>"
            + escape(endpoint["destination"])
            + "</b>. The reviewed success criterion is <b>"
            + escape(endpoint["expected"])
            + "</b>.</p>"
            + commands(PATH.strip())
        )
        test = ICMP if endpoint["method"] == "icmp" else HTTPS
        note = (
            "Use the bounded ICMP check and compare transmitted/received counts."
            if endpoint["method"] == "icmp"
            else "Use the following only for an approved HTTPS HEAD check with a matching hostname, port, path and response criterion. Check certificate validation, HTTP status, remote and local IP. For a different service, obtain the exact protocol-specific probe and expected response from its owner."
        )
        return (
            instructions
            + "<p>"
            + note
            + " Read the clock immediately before and after the probe.</p>"
            + commands(NOW)
            + commands(test.strip())
            + commands(NOW)
        )
    return ""


EVENT_HELP = {
    "action": "Use Native outcome → Record native event once for this request. Check receipt ref, scope and request ID. Enter actual start, actual end when known, outcome, observed effects with times and object IDs, returned native IDs (including task IDs), details and evidence refs. For import record template ID/version and disk ID. For creation record source template/version, distinct VM ID, disk and NIC IDs. For start record VM ID; for a file return the new path; for network use the selected endpoint ID in the probe effect. Record only objects already observed. An unfinished job uses partial or unknown and no invented end.",
    "action-progress": "Select Same-operation progress for the original native action. Verify action ref and previous report ref. Compare the Manager task ID and original objects in operation match. Carry forward known effects and IDs, then add the verified end time, new effects, returned IDs and outcome. Record native event. An ongoing job stays on this one execution. Inspect partial/failed import, creation or start with your SC before further changes.",
    "bind": "Choose Actual resource binding after recording the outcome. Fill actual native IDs in binding, enable collected optional fields, add the originating notebook action under action refs and record its observed effective time, reviewer, rationale and evidence. Use the owner and event ID from the retained action. First bind the template/version; after creation retain those and add the VM/disk/NIC; after start retain all those IDs and add the observed boot UUID and host ID with the start action ref. Click Record native event before the corresponding postcheck.",
    "correction": "For an ended failed file/endpoint probe, open Issue draft. Select the original action as Issue subject, select TV07 or TV10 and keep Blocks current acceptance selected. Record issue. Under Native reviews choose the same action and endpoint/obligation, select the original under Recover ended probe and supply a new request ID. Review, perform a fresh probe and record its outcome and new observation. Use a fresh private directory for the file. Choose Correction attempt, enter issue ref, fresh action ref, actual attempted time, result, decision and evidence; click Record native event.",
    "resolve": "Choose Resolve with fresh rechecks. Enter the original issue ref, correction ref, and new passing observation ref(s) with their notebook owner and event IDs. Add the reviewer and rationale, then Record native event. Verify both the original failure and the new result in Retained evidence.",
}
