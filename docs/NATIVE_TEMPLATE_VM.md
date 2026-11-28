# Native Oracle Linux template and test VM walkthrough

20 November 2026 · Approved walkthrough; exact environment qualification and live validation pending

This segment continues the [storage/network walkthrough](NATIVE_STORAGE_NETWORKING.md).
The administrator imports the intended Oracle Linux template, creates a new test VM
from it, boots it and verifies its guest storage and connectivity. The SC coaches
and facilitates investigation. The notebook records supplied evidence; it does not
connect to an Engine, host or guest or execute these actions.

The same guest outcome applies to standalone Manager plus two KVM hosts and to
two-host SHE. SHE additionally protects the Engine VM, its separate storage and
current management availability. A working guest on one host does not demonstrate
live migration, peer-host guest operation or the planned maintenance cycle.

## Continue a two-host SHE record

1. Open **Template and test VM**. For an active storage session select **Continue Storage and networks**. For a saved storage JSON enter the absolute path under **Local record path**, select **Open / preview record**, then **Continue saved storage record**. Expand **Selected topology and intended resources**. Match the Manager VM and Engine domain to their saved IDs, and locate the separate Active NFS VM-data domain, both host IDs, the VM network and vNIC profile.
2. Open **Intended plan → Plan the OVA and guest with your SC**. Use the catalog row and README for the selected OLVM OVA. Stage the file on the enrolled import host. **New observation → TV01** shows the importer access, file size and SHA-256 commands. Record any mismatch, then repeat with the corrected file. In **TV02** check the Engine package inside the Manager VM and run the host commands separately on both KVM hosts. Budget for the new VM and enough capacity for the Manager to run on either host.
3. Record the **import-template** review. The notebook shows the exact **Compute → Templates → Import** clicks for this plan. Inspect the disk destination and vNIC mapping before submitting. Follow the same task through completion. In **TV03** bind the returned template/version, verify its disk on VM-data and capture its VM network and profile IDs.
4. Review **create-test-vm**, create the VM from the bound template/version, then bind and verify the new VM while stopped. Review **start-test-vm** before clicking **Run**. In its **Console**, collect **TV05–TV10** against the observed VM, host and boot. Each check shows the command, expected evidence and destination field. Include the new private file write/readback, configured DNS and approved remote endpoint.
5. After the guest probe, open a separate shell on each KVM host. Compare both HA views with **Compute → Hosts** and the **HostedEngine** VM in Manager. Each reporter supplies its own FQDN, collection time, host state, Manager identity and owner. In **Review** verify the retained results, select **Save new record** for JSON, then **Export HTML**. Reopening the JSON retains the original VM and operation history and starts a new verification obligation.

Check the current evidence window before beginning. When the saved record is still current, continue directly in **Template and test VM**. If only storage needs renewal, open the same JSON in **Storage and networks**, begin a fresh cycle and recollect the due VM-data and network checks independently on each host. In the existing template session select **Verification cycle → Reconcile Storage and networks**, then open a fresh template cycle. Use the recorded tasks and the running VM to recheck current facts.

If readiness, preparation and deployment have also expired, renew those checks in order using actual collection times. The long Task 24 practice record already carries 941 observations against a 1,000-observation limit. One full renewal reached 1,007 when **Reconcile deployment** tried to append the new evidence to storage. If this limit appears, stop before import, retain the saved JSON, save the renewed upstream work separately, and review the record with your SC. A separate PoC can start from a fresh plan with its own current evidence.

## Evidence and approved simple path

Sources were inspected on 20 November 2026; see S38–S48 and the S36 refresh in
[Sources](SOURCES.md#template-and-test-vm-primary-sources). S40 is the current
OLVM Administrator's Guide, F52197-31, November 2026. Its generic instructions
require qualification against the installed Engine, host/VDSM builds and cluster
compatibility. A source review is not a successful import or an Oracle certification.

**Approved bounded path:** one Oracle-published, OLVM-targeted x86_64 OVA containing one VM,
imported through **Compute → Templates → Import**, then a distinct test VM created
from that registered template. Prefer one boot disk and one VM NIC for this bounded
exercise; additional devices require explicit checks for each. These PoC simplifications were approved on 20 November 2026; exact artifact and
sizing decisions still require qualification. The
notebook revision is bounded to one boot disk, one tested filesystem on
that disk and one NIC. Extra disks/NICs or a filesystem spanning multiple virtual
disks stop for a separately designed per-object variation.

The catalogue currently lists `OL8U10_x86_64-olvm-b287.ova` (S38/S39). It is a
candidate, not a selected or downloaded image. Its README describes 4 vCPU, 8 GB
RAM, a 37 GB sparse disk and UEK7, with BIOS/UEFI options. These are image
characteristics, not universal minimums, exact byte sizing or a promise of free
capacity. Capture actual virtual/allocated bytes and the qualified firmware choice.
Oracle Linux 9 or another build needs its own artifact manifest and qualification.
The node's Minimal Install baseline does not imply that the imported guest image
has identical packages or installation characteristics.

| Object | What it establishes | What it does not establish |
| --- | --- | --- |
| Downloaded OVA | A publisher artifact with configuration and disk content, if its exact bytes pass integrity checks. | A registered template or running guest. |
| QCOW2 disk | A virtual disk image for a separately qualified construction route. | The OVA configuration or an OLVM template. |
| Imported appliance VM | A VM created through the VM importer. | The required registered template or new VM created from it. |
| Registered template/version | A separately identified template available for the selected creation route. | A successfully booted test VM. |
| New test VM | A distinct VM whose creation and ancestry are evidenced. | Verified guest I/O, DNS or connectivity merely because it is Up. |

S40 and the public Oracle tutorial S36 document direct template import. The
artifact README S39 instead describes **Virtual Machines → Import**, which creates
a VM. Qualify the exact OVA/build and installed Templates importer before mutation.
If the direct route cannot be qualified, stop for a separately sourced intermediate
VM → suitable preparation/sealing → template procedure. Do not substitute the
imported appliance or copy the guide's older OL7 sealing commands into an OL8/9
procedure. No conversion or sealing route is adopted here.

## Shared entry conditions and operator roles

Carry forward the actual Engine identity, data center and cluster IDs, both host
IDs, VM-data domain ID/backing and logical network/vNIC profile IDs from current
storage/network evidence. Names help the administrator; IDs bind the evidence.
Verify current management access, both host states, independent domain access and
the intended host-network mappings. Resolve stale observations or open blocking
issues before the affected action. A passing supplied record does not establish
that the source/build qualifications have been resolved.

The administrator and SC settle and retain:

- Exact artifact filename/build, publisher URL, format, architecture, release,
  published checksum and README revision; supported guest/host/firmware combination.
- Intended staging host/path, native import route, new import request identity,
  intended template name/version policy and intended VM name/creation request.
- Destination template and VM disk domains, allocation/clone choices, sizing,
  boot firmware/order, interface and disk profile, VM NIC/profile and placement.
- Guest hostname, initialization method, authorized console/login method, intended
  addressing, DNS and named test endpoints with agreed reachability methods.
- Staging and storage headroom for transfer, template and VM allocation/growth,
  host CPU/memory headroom and any source/configuration-specific constraints.
  SHE must retain qualified capacity for its Engine duties and management access.

Do not put passwords, private/public keys, tokens, cloud-init user data or native
answer files in the notebook. Record only nonsecret decisions and sanitized
evidence references in approved customer storage. Do not infer addresses, DNS
servers, credentials, `eth0` interface names or a public Internet requirement.

Before each mutating action, record the current prerequisite review, intended
objects and actual start time. Afterwards retain completion/report times, task IDs,
returned objects, errors and observed effects even for partial or failed actions.
The [notebook design](TEMPLATE_VM_WORKFLOW_DESIGN.md) defines those approved record contracts. The schema 6 implementation passed offline tests and bounded synthetic native VS Code validation for both topologies on 21 November 2026.
An observed creation consumes its request; incomplete reporting is not permission
to repeat it. The following steps are instructions for a qualified future native
session, not actions executed during this documentation task.

## Step 1 — Qualify and stage the artifact

**Purpose and target:** establish what will be imported and where its exact bytes
are accessible. Work in the trusted publisher catalogue and on the selected
enrolled KVM staging host with approved access, not on the Engine VM by assumption.

**Prerequisites and action:** compare S38/S39 and the guest eligibility sources S41
with the installed environment; a portal OS option alone is not support evidence.
Record the candidate's exact digest from the publisher. Download/transfer only
that artifact to an approved unused path with sufficient space. On the staging
host, run `sha256sum '<qualified-absolute-OVA-path>'` and compare the full digest
with the trusted published value; shell placeholders must be replaced and safely
quoted before any use. No download or transfer command is prescribed here.

Check file size, ownership, directory traversal and importer read access. S39
specifies VDSM/KVM identity 36:36; verify actual applicable identities and minimum
necessary access before changing ownership/permissions. Do not use broad recursive
permission changes. Artifact access qualification is separate from domain access.

**Expected/evidence:** exact publisher/build/format/architecture, checksum algorithm,
expected and observed digest, actual bytes/path/host, source check time, supported
route and sanitized access/capacity observations (TV01/TV02). Source metadata or a
download's success message is insufficient without transferred-byte verification.

**Stop/investigate/resume:** wrong `kvm` QCOW2 versus `olvm` OVA, checksum mismatch,
missing integrity evidence, incompatible guest/firmware, uncertain contents,
unqualified access or inadequate space blocks import. Inspect metadata and transfer
results without importing; resume only with the intended verified artifact and
fresh capacity/access evidence. Retain the failed candidate evidence.

## Step 2 — Import and verify a registered template

**Purpose and target:** register the intended template in the trusted Manager's
Administration Portal. Prerequisites are current upstream evidence, TV01/TV02 and
an unused qualified import request. No template postcondition is required before
the first import review.

**Native action:** follow S40's template importer in the intended data center;
select OVA, the staging host and its absolute file location. Load and select only
the qualified appliance. Review the destination cluster, disk/domain and relevant
general/network settings exposed by that build before submitting. The S36 tutorial
corroborates this path; its defaults and OCI addresses are not project inputs.

**Expected/evidence:** monitor task/transfer progress and final availability. In
the Templates inventory, inspect the returned template ID/version, source-artifact
binding, disk IDs, destination domain and applicable profile/settings. S36's example
waits for template **OK**; qualify the actual build's final usable state. Record
that no relevant transfer/lock/error remains before VM creation (TV03). Preserve
both intended and returned IDs if they differ; never silently rebind the plan.

**Stop/investigate/resume:** a disk, imported VM, accepted task or partially loaded
appliance does not pass. On interruption, conflicting names/IDs, locked/failed
objects, wrong placement or insufficient space, retain task details and all
residual template/VM/disk objects. Inspect their current state and source-qualified
next steps with the SC. S43 lists multi-OVA and multi-VM-OVA issues; use one selected
appliance containing one VM, and qualify affected/fixed builds. There is no general
safe retry, rollback, delete or cleanup procedure established by this review.
Resume only after current effects and identity ownership are reconciled and the
specific continuation/recovery action is qualified. Do not create a second object
to hide the first failure.

An existing-template inspection may independently establish TV03 without inventing
an import action. Record why it is the intended Oracle artifact/template. The PoC
still needs a new test VM created from it; preexisting VM reuse is a scope decision,
not an automatic substitute for that criterion.

## Step 3 — Create the test VM from the template

**Purpose and target:** create a distinctly identified guest from the verified
template/version in the same intended Engine/DC/cluster. Prerequisites are current
TV01–TV03, unused VM-creation intent, capacity and qualified guest settings.

**Native action:** in **Compute → Virtual Machines → New VM**, select that template
and version; review the intended OS selection, sizing, firmware/boot, disks/domain,
allocation/clone choices and NIC/vNIC profile. Preserve the source-template and
disk ancestry appropriate to the chosen clone mode. Record initialization choices
before first start, using the installed build's qualified Initial Run/Run Once
controls. Keep secret authentication material in the native secure flow only.

**Expected/evidence:** a new VM ID distinct from the template and SHE Engine VM;
creation completes in the expected stopped state, with the intended ancestry and
actual disk/NIC IDs, MAC, domain/profile, boot flags and sizing (TV04). A matching
name alone does not prove identity or ancestry. Verify placement policy and actual
runtime placement separately; a stopped VM need not yet have a current running host.

**Stop/investigate/resume:** wrong template/version, unexpected duplicate/existing
VM, incorrect domain/profile/firmware or pending creation blocks first boot. Retain
the actual returned ID and task state. Read-only inventory/configuration inspection
precedes any correction. A source-qualified configuration correction or new
assignment must preserve the original mismatch; it must not fabricate successful
creation from the intended template. Any observed creation consumes that request.

## Step 4 — Boot, initialize and identify the guest

**Purpose and target:** start the newly created test VM and obtain a usable guest
session. Prerequisites are TV04, qualified first-boot settings, current host/storage/
network evidence and available host/SHE capacity. Guest postchecks are not boot
prerequisites.

**Native action:** use the qualified start/Run Once route and approved initialization
choices. Observe actual running host and boot generation. Open the console using
the qualified browser noVNC or native virt-viewer path (S42); trust the appropriate
Engine CA and qualify the actual client/proxy/host firewall path. Do not disable
certificate checks or change host networking to bypass a console problem.

**Expected/evidence:** confirm a usable login, intended guest hostname and actual
Oracle Linux release/architecture/kernel; inspect first-boot initialization outcome
and guest-agent state if used (TV05). Guest OS observations may use `/etc/os-release`
and `uname` (S47); `cloud-init status --long`, where available, is observational,
but its labels/exit meanings must match the installed version. Do not rerun or
clean initialization to obtain a passing status. Record the VM ID and a boot-session identity such
as its Linux boot ID, with host/time, so later observations belong to this guest
instance. Agent-reported addresses are supplemental, not connectivity proof.

**Stop/investigate/resume:** boot error, unusable console, wrong OS/identity, failed
initialization or unexpected host blocks guest acceptance. Inspect portal events,
console error and narrowly relevant sanitized guest status. S39 records historical
display-type issues; qualify the actual error/build before considering its VGA
remedy. S44 warns against start/shutdown of an illegal-state VM. Do not repeatedly
start, reinstall or alter the template. Resume with a qualified recovery decision
and fresh boot/identity checks; retain failed attempts.

## Step 5 — Verify guest storage and a small read/write result

**Purpose and target:** connect the intended OLVM disk/domain to the device and
filesystem actually used inside this running guest. Prerequisites are TV05 and
current disk/domain/host bindings. Inspect the intended attached disk; one passing
filesystem does not prove an unexamined disk. Additional disks or a multi-device
filesystem stop this bounded route for a separately qualified variation.

**Read-only action:** compare portal disk IDs, interfaces, virtual sizes and domain
with guest device identities, serial/WWN where exposed, partition/LVM relationships,
filesystem UUID and mount path/options. `lsblk` and `findmnt` are candidate native
inspection tools; S46 supports mount/UUID/usage inspection. Qualify exact installed
options first. Device names and equal sizes alone are weak identity evidence:
if a reliable mapping cannot be established, stop rather than assert an association.
Record the mapping method and sanitized output references (TV06). A copied
filesystem may retain its UUID; correlate actual guest device/serial or another
qualified attachment identity. Reject tmpfs or an unrelated/unmapped filesystem
as the test location. A root filesystem is eligible only if it is the intended
verified VM disk/filesystem.

**Minimal write/read action:** after a separate review, use an existing designated
test directory on the verified filesystem, with adequate space and approved access.
Create a new private directory with a unique name, then one new file within it;
write a small known nonsecret marker, then read
that file and compare its SHA-256 with the checksum of the exact expected bytes.
The bounded probe is at most 4 KiB per intended tested filesystem. Installed
`mktemp`, `printf` and `sha256sum` semantics/options must be verified before use;
the command references are S48. These are separate manual steps, not a delivered
installation or prerequisite script:

1. Run `mktemp -d --tmpdir='<approved-test-directory>' olvm-poc.XXXXXXXX`.
   Stop on error. Record the exact returned new directory; never guess its path.
2. Compute the expected digest using
   `printf '%s\n' 'OLVM PoC storage check' | sha256sum`.
3. Write once using
   `printf '%s\n' 'OLVM PoC storage check' > '<returned-new-directory>/probe.txt'`.
   Stop on any error; do not reuse an existing directory/file for a new probe.
4. Run `sha256sum '<returned-new-directory>/probe.txt'` and
   `cat '<returned-new-directory>/probe.txt'`; compare with the expected digest
   and exact marker including its newline.

The administrator substitutes safely quoted qualified paths before executing each
step and checks each result. This creates a directory and a small file and may
produce audit records; it does not overwrite a preexisting file.

Capture directory/mount/UUID/device/disk/domain identity, actual new file path, byte
count, expected/observed digest, command outcome and start/end/observation times
(TV07). A creation error, short write, read error or digest mismatch fails the
check. Do not target a raw device, existing file or shared customer workload path.
Leave the test artifact and its disposition recorded; this procedure contains no
deletion or destructive cleanup step.

**Proof limit and resume:** this checks a tiny write/read in the same running guest,
potentially served from cache. It does not prove flush durability, persistence
across reboot, throughput, redundancy, crash recovery or application consistency.
On failure, preserve the file/error and inspect identity, mount mode, permission,
capacity and relevant I/O errors. Resume only after a qualified correction and a
new separately identified successful check; a correction note alone cannot pass.

## Step 6 — Verify guest networking, DNS and intended connectivity

**Purpose and target:** prove the intended guest path, independently of host-side
mapping status. Prerequisites are TV05, current NIC/profile/network and host bindings,
approved endpoints and agreed methods. Keep the management plane unchanged.

**Native observations:** inspect the guest NIC/MAC and active connection, addresses
and prefix, link/MTU, relevant routes and DNS configuration. S45 supports read-only
`nmcli`/`ip` inspection; qualify installed commands and select the real interface,
not a copied tutorial name. Compare MAC with the portal NIC and profile. Distinguish
DHCP from static intent and record actual addresses in approved operational records
(TV08). A portal IP field or `nmcli` general connectivity label is not this check.

Use the intended resolver to query the agreed DNS name/type and compare its answer
with the expected result (TV09). Record resolver, question, answer, response and
method. A hosts-file/NSS lookup alone is not proof of DNS-server resolution. Acceptance
requires a query through the guest's configured resolver path as well as comparison
with the intended resolver/answer. An explicit `@server` query is useful additional
diagnosis but alone does not verify the default guest resolver path (S45). If a
query utility such as `dig` is unavailable, qualify an equivalent method before
continuing; do not silently install tools or bypass the selected resolver.

For every required endpoint, verify the actual route/interface and perform the
agreed bounded connectivity probe (TV10). Acceptance destinations must be outside
all of the guest's own local/loopback addresses, with traffic leaving the intended
NIC. Self-ping is diagnostic only: S45's example pings a newly assigned local
address, which supports syntax but cannot prove traversal of the VM network. Where ICMP is permitted, S45 illustrates
`ping -c 3 -I <interface> <endpoint>`; success proves that ICMP path only. For a
defined service endpoint, use an approved protocol-specific probe and expected
response; record exact destination/port and result. An ICMP failure alone cannot
establish service failure if ICMP is intentionally blocked. Absence of an agreed
method remains unverified, not an automatic pass. Public Internet is unnecessary
unless explicitly selected as a test requirement.

**Stop/investigate/resume:** wrong MAC/profile, address conflict, missing route,
unexpected DNS answer or failed required endpoint blocks the affected result.
Inspect guest configuration and upstream mapping/firewall evidence read-only;
preserve failures. Do not weaken firewalls, switch profiles or alter management
interfaces as a guessed remedy. Resume only after a qualified correction and fresh
bound rechecks. A move to the other host invalidates the relevant guest evidence;
testing that move belongs to the later migration segment.

## Segment review and remaining outcomes

The review must show the intended artifact and registered template/version, new
VM creation/ancestry, current boot and actual host, disk/filesystem checks, and
NIC/address/DNS/endpoint results. Show all failed, missing, stale or untested rows,
issues and actual partial effects alongside any successful rechecks. Distinguish
administrator-supplied observations from independent verification and practice.

This bounded result is **template and test-guest evidence complete** only when the
design's TV11 conditions are satisfied. It is not full PoC acceptance. Live
migration and post-move guest checks, the planned host-maintenance demonstration,
customer prerequisite and installation scripts, troubleshooting handoff and live
pilot acceptance remain pending. The notebook now includes this locally validated segment; synthetic notebook validation and live environment qualification remain distinct.
