# Native live migration walkthrough

21 November 2026 · Approved native walkthrough · Notebook implemented and locally validated with synthetic evidence

Move the intended running Oracle Linux test VM from its **observed current host**
to the other intended KVM host, then verify its identity, storage and connectivity.
This is a teaching continuation of the [template/VM walkthrough](NATIVE_TEMPLATE_VM.md),
for standalone Manager and two-host SHE. The administrator performs each native
step; the SC coaches and facilitates support. The [record design](LIVE_MIGRATION_WORKFLOW_DESIGN.md)
is approved; schema7 is implemented after the accepted schema6 dependency.
The notebook is accepted for bounded local synthetic use. No target execution has been performed.

## Qualification and boundaries

Use the current Oracle sections catalogued as S49–S54 in [Sources](SOURCES.md#live-migration-primary-sources),
plus S19/S27/S28/S40/S42–S47. Review the actual Manager, host OS/kernel, cluster
compatibility/CPU baseline, guest and installed tooling versions before use.
The source review on 20 November 2026 is not qualification of those combinations.
Luna supplies teaching context, not universal release or SHE support evidence.

This exercise moves a running VM's host placement while retaining its shared disk
and logical network identities. It does not move disks between domains, convert a
VMware VM, evacuate a host or establish workload availability. Retain the approved
one-disk, one-filesystem, one-NIC test path. Extra devices, passthrough, vGPU or
unknown policies stop for a separately qualified variation. Do not change policy,
CPU configuration, networks or firewalls merely to enable the demonstration.

For SHE, identify the separate Engine VM and domain, current Engine host and both
HA participants. Reserve capacity for their existing duties while assessing the
test VM's destination. Keep Engine availability and management/storage access under
observation. The selected VM must never be the Engine VM. This walkthrough supplies
no Engine move, HA/failover or maintenance procedure.

## 1. Identify the intended move

In **Template and test VM**, finish the ten guest and infrastructure checks and leave
the test VM running. In **Live migration**, select **Continue qualified template/VM**.
For a saved VM record, use **Record path → Open record → Continue qualified schema6 preview**.

If only VM evidence is due, reopen the saved JSON in **Template and test VM**,
open a fresh verification cycle and collect the due observations. The published
Task 20 practice example retains an earlier file-probe issue. If its resolution
is stale, select **Native reviews, outcomes and bindings → Recover ended probe**,
choose the original file probe and issue, and review a fresh file probe with a new
request ID. Record its actual result and new TV07 reading, then record the
correction and resolve the same issue with the recheck. Collect fresh network
and DNS readings, review the endpoint probe and record TV10. When all ten checks
pass, continue the current record. Preserve the original creation, boot and action times.

If earlier storage or deployment evidence has also expired, follow the notebook’s
**My saved VM checks have expired** instructions using the matching saved ancestors.
Reconciliation embeds additional history. The published practice record can exceed
4 MiB on this route. If the workbook reports that limit, preserve the records and
review the stop with your SC. Use actual collection times in a customer environment.

**Purpose:** distinguish the actual running VM from a similarly named VM, and
choose the peer host intentionally. In the Administration Portal, inspect the VM,
its host, cluster and attached objects. Retain Engine/DC/cluster IDs, template and
version ancestry, VM ID, guest identity and boot ID, both host IDs, disk/domain/
backing ID, NIC/MAC/profile/network ID and the intended DNS questions/endpoints.
Names are display labels. Obtain boot identity using the already qualified guest
method from the template/VM segment; a portal name or uptime alone is insufficient.

Show a planned source → destination diagram only after actual source selection:
standalone Engine remains external to the two hosts; SHE shows its separate Engine
VM at its observed placement. Label this an intent diagram until the move is
observed. Keep original creation and start evidence unchanged.

Stop on wrong identity, unexpected placement, missing ancestry, an existing active
operation or stale baseline. Inspect the authoritative VM details and Events and
recollect facts before review. Do not invent a new VM start to refresh evidence.

## 2. Establish current prerequisites

**Purpose:** avoid asking the destination to run a VM it cannot accommodate.
Collect each row independently, with time, reviewer and sanitized evidence refs.
An unknown or mismatching row blocks the migration review.

| Inspect | Required supplied evidence and stopping boundary |
| --- | --- |
| Manager and hosts | Engine reachable; both intended hosts Up in the intended cluster; no unresolved host/VM/storage task. Current deployment and whole storage/network summary are qualified. |
| CPU and cluster | Installed builds, CPU vendor/type/baseline and cluster compatibility support this move; same vendor alone is not proof. Record the source-qualified comparison against actual host details. |
| Capacity | Destination currently has sufficient usable CPU and unused memory for this VM, accounting for existing reservations, workloads and SHE duties. A historical inventory is not current headroom. |
| VM eligibility | VM running on the source, manual migration permitted, destination eligible under pinning, scheduling and affinity rules; inspect devices and migration policy. A missing or disabled destination is a stop, not a reason to bypass a constraint. |
| Shared storage | Both hosts independently have current access to the exact VM disk's active data domain/backing. One host's successful probe cannot establish peer access. No disk/domain move is planned. |
| VM networks | Exact NIC/profile/logical-network/VLAN and host mappings usable on both hosts; required networks operational. Current host evidence and guest baseline are both needed. |
| Migration path | Inspect the actual assigned migration-network role, interfaces, routing and approved connectivity evidence between hosts. Qualify MTU/firewall/settings for the installed build; a role label or configured rule alone does not prove effective reachability. |
| SHE protection | Test VM differs from Engine; Engine availability/placement, HA participants, domain separation and capacity remain qualified. Stop if the proposed move would compromise those duties. |

Oracle's VM administration text describes management-network connectivity; its
architecture guide also defines a configurable migration-network role (S49/S50).
Resolve the actual path from this environment's configuration and build rather than
assuming a dedicated network or that every deployment uses only ovirtmgmt.
S52 documents host migration ports; use the exact current table for qualified
connectivity assessment, not a blanket firewall-opening recipe.

## 3. Establish guest baseline and bounded observation

**Purpose:** compare the same guest before and after the move, with honest limits.
Refresh the qualified guest checks from the template/VM segment: OS/hostname/boot
identity, disk-to-filesystem correlation and mounted filesystem, NIC/MAC/address/
route, configured resolver and agreed endpoint results. Preserve their original
collection times and source-host placement. Reuse historical creation/start facts,
not expired source-host observations.

Before reviewing migration, agree a bounded observation protocol: exact VM/boot,
interface and endpoint, installed tool/version/options, sampling interval, maximum
sample count/duration, clock source/offset uncertainty, result semantics and where
the sanitized observation record will be retained. Use an existing qualified guest
connectivity method (S45). The standalone notebook displays a guest-side, bounded
ICMP or HTTPS example after the monitor review. Qualify the installed options,
clock uncertainty and endpoint criterion before running it.
The endpoint must be an agreed off-guest target; loopback or the guest's own address
does not demonstrate traversal of the VM network. The standalone example plans
60 samples at five-second intervals over at most five minutes. Allow enough
time inside the cap for the final probe to finish. Monitoring must start and show an initial
positive sample before migration review; final monitoring evidence is not a
prerequisite for that review.

Keep the observation session independent of a console that may disconnect during
migration. Record its actual start/end, each sample's scheduled/observed time and
success/failure/missing result. If the collection method cannot survive the access
path changing, select a qualified alternative before proceeding. Missing samples
stay missing. A console disconnect alone does not establish a guest restart or a
service outage; Oracle lists a VNC/noVNC migration issue in S53.

A one-second ICMP sample observes only that exchange. Record sample failures and
missing intervals, longest consecutive failure span, timing resolution and clock
uncertainty. Label any calculated span as a sampled observation, not exact service
downtime. Successful samples cannot exclude shorter interruptions or establish
application consistency. No observations means continuity is unknown.

## 4. Review and perform one native migration

**Purpose:** perform the reviewed move once and preserve its actual effects.
Review the exact VM/source/destination, eligible prerequisite refs, monitoring
start and baseline, and a finite expiry. If anything changed, recheck first. Record
the immutable pre-action receipt before the administrator starts the action.

On the qualified installed portal, use **Compute → Virtual Machines**, select the
identified running test VM, then **Migrate**. Choose **Select Destination Host**
and the intended peer host, inspect the final VM/host choices and confirm **OK**
(S49). If controls or available destinations differ, stop and qualify the installed
route. Do not accept an automatic destination that differs from the reviewed one.

Record actual start, native request/task/event identifiers, displayed progress,
reported outcome and any observed effects, even if prerequisites were missed.
Actual success does not retroactively create a valid review. Continue observing
through completion; portal progress alone does not prove guest continuity.
An ongoing report is part of this same operation, not permission for another move.

## 5. Establish destination and guest results

**Purpose:** verify the running guest after the move, not just the task status.
After authoritative task completion, independently inspect the same VM ID and
actual Host field and record fresh collection times. Require the intended peer,
running state, same template ancestry, same boot identity, disk/domain/backing and
NIC/profile/network. An unexpected host, reboot or changed identity remains a
failed demonstration even if the VM is now reachable.

Recheck the destination guest's filesystem mapping and perform the same approved
small unique-file write/readback method using a **new** probe artifact and reviewed
probe receipt. Preserve the earlier artifact/evidence; no cleanup is included.
A cached readback proves only the bounded write/read observation, not storage
persistence, durability or performance. Recheck current interface/address/route,
configured-resolver DNS answers and each agreed endpoint with fresh scoped probe
receipts. Host-side connectivity cannot replace guest results.

End the bounded observation window after positive post-move evidence or at its
agreed cap. Retain losses, missing spans and uncertainty. Distinguish: completed
move; preserved observed boot identity; bounded observation coverage and recorded
interruptions; and current destination storage/network results. These are separate
claims. Missing coverage cannot be converted into zero downtime by later success.

## 6. Stop, diagnose and resume evidence collection

| Observed situation | Bounded response |
| --- | --- |
| Still progressing or stalled | Keep original operation open. Inspect VM/host placement, portal Events and task progress with actual times. Do not launch a second or reverse migration. |
| Failed, cancelled or unknown | Record outcome and all observed placement/guest effects. Cancellation or error is not evidence of rollback. Reconcile current state with operation-specific evidence. |
| Late final report | Link it to the exact original native operation and previous report, retaining start and effects. It may resolve an ongoing report, but cannot fix an expired/missing review or promote earlier observations. |
| Conflicting completion/host/boot reports | Keep both. Mark disputed facts unknown, stop actions and collect authoritative evidence. Do not use the latest row as an automatic winner. |
| Guest loss, changed boot, unexpected host/object | Preserve failure, current state and possible effects. Stop the success claim; SC facilitates a separately qualified recovery. No force, power operation or guessed rollback is supplied. |
| Incomplete destination probe | Preserve its attempt and issue. Resolve actual effects and qualify a fresh scoped probe under the evidence design; no migration retry is implied. |

Read-only diagnosis may correlate portal Events, Engine `engine.log` and the relevant
hosts' `vdsm.log` around the operation (S28), using bounded sanitized references.
Keep actual log payloads in approved operational storage. Do not collect unrestricted
bundles or credentials in the notebook. Source/build-specific recovery remains a
stop until qualified; the host-maintenance cancellation recipe is not a general
manual-migration rollback procedure.

Resume **collection/reporting of the same operation** after resolving the identified
uncertainty. This bounded design records one migration attempt, including failed
or unqualified attempts. A retry or reverse move is a separate reviewed operation
requiring a later continuation design; it is not needed for this criterion. The
next planned-host-maintenance walkthrough remains separate. Handoff/scripts and
real deployment validation remain deferred/TBD. This document has not demonstrated
migration in a live environment.
