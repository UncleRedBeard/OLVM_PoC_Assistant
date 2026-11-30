# Native planned host maintenance walkthrough

22 November 2026 · Approved walkthrough · Notebook accepted for bounded local synthetic use

Complete one selected-host maintenance cycle after the [live-migration exercise](NATIVE_LIVE_MIGRATION.md).
The administrator performs native actions and supplies observations; the SC coaches.
This is the same bounded outcome for standalone Manager and two-host SHE: account
for workloads, withdraw one host, return it, then verify host and guest operation.
Patching, reboot, forced failure, fencing, HA/failover testing, host removal, policy
changes and destructive cleanup are excluded. Scripts/handoff and live validation
remain deferred. The seventh notebook tab implements the [evidence contract](HOST_MAINTENANCE_WORKFLOW_DESIGN.md);
local synthetic validation and hub acceptance are complete. No target execution is implied.

## Continue the three-node standalone exercise

With the saved guest running on host02, open **Host maintenance** and choose **Continue qualified live migration**. For a saved migration JSON use **Record path → Open record → Continue qualified schema7 preview**. Read the host IDs and guest boot in **Select host**. In **Compute → Hosts**, open each host’s **Virtual Machines** tab and select **Pinned to Host**. Reconcile all assignments before recording host01 as already clear. Record an unexpected assignment as a mismatch and retain its identity and evidence.

Use the **Observation** picker for the command blocks and field-by-field capture instructions. During the baseline cycle record both hosts and the guest, then review two fresh monitors. Run the test observer inside the guest and the Manager observer on a separate management-side system. Use a separate action and original collector ID for each. Read **Show reviewed steps** immediately before performing a reviewed action.

After the entry request, verify host01 in Maintenance with empty inventory and the same VM on host02. Record the maintenance cycle before reviewing normal Activate. When the Manager reports host01 Up, open the returned cycle and collect fresh host paths, guest boot, filesystem readback, network, DNS and endpoint evidence. Paste the original sample rows for each target under HM14. **Save JSON** and **Export HTML** preserve the current record. Reopening the JSON keeps the attempt and the coverage cutoff and requires new current observations.

## Continue the two-node SHE exercise

Open **Host maintenance → Record path → Open record** with your migration JSON. For a current deployment choose **Continue qualified schema7 preview**. To rehearse an older, wholly synthetic SHE migration with the test guest and Manager both on host01, choose **Practice on saved timeline**. It starts at the last recorded migration event and locks new evidence to synthetic. Set **Practice time → Apply practice time** before supplying each simulated action or observation. Real deployments use the current clock and require fresh evidence.

1. In **Select host** verify the immutable IDs. Select host02, its peer host01, and **already-clear**. In **Compute → Hosts → host02 → Virtual Machines** inspect current residents and **Pinned to Host**, including Down VMs. In **Compute → Virtual Machines** verify that the original test VM and HostedEngine VM both run on host01. Capture each VM ID and boot ID from its own guest. An unexpected assignment or different owner holds entry.
2. Open a baseline cycle. Follow HM01–04 and HM09–13 to capture both hosts’ identity, both shared domains, effective VM networking, combined capacity, original guest boot, filesystem marker and required endpoints. In a console on **each KVM host**, run the following block. Enter the first line in that client’s FQDN field, the time in its collected-at field, and the HA output in the host01 or host02 row. Cross-check the owner, local and global modes, portal state, Manager VM and Engine-domain IDs. Verify independent Manager access. HM04 includes guidance for each named reporter.

   ```bash
   hostname -f
   date --iso-8601=seconds
   sudo hosted-engine --vm-status
   ```

3. Begin separate guest and Manager monitors using **Prepare review draft → Record review → Show reviewed steps** for each. Capture the positive first samples and the two current collector statuses. Review entry, then select **Compute → Hosts → host02 → Management → Maintenance** and confirm once. Capture the task ID, timestamps, actual Maintenance state and local HA exclusion. In a new maintenance cycle confirm host02 empty and the same two VMs on host01. During exclusion a managed mount or HA service can be unavailable. Use the installed build’s qualified read-only evidence and preserve any unknown result. A non-owner’s local VM-down stanza alone cannot establish the Manager’s health. Inspect the owner on host01 and the independent endpoint. [Oracle host administration](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-host-tasks.html) · [Upstream local HA behavior](https://www.ovirt.org/documentation/administration_guide/#setting-local-maintenance-mode)
4. Once HM07 qualifies, select and review **Activate**. In **Compute → Hosts** select the same host02, choose **Management → Activate** and record the actual outcome. Once host02 shows **Up**, start the returned cycle. Capture both Up hosts, local/global modes off, HA participation and storage/network readbacks on both hosts. Verify the Manager and the original guest on host01, including guest boot, disk, filesystem and marker, DNS and each endpoint. Preserve missed or failed samples from both original monitors through the final guest checks. Select **Save JSON** and **Export HTML**. **Open record** on the saved JSON uses the current clock and retains the actions and original coverage cutoff.

The new SHE continuation validates the embedded migration against its own 1,000-observation limit. The new maintenance segment has a separate 1,000-observation limit. It charges every new occurrence, including copied snapshots, samples and both named HA readings. The entire JSON still has a 4 MiB limit. Other record-wide caps apply across the complete history. If a limit prevents further work, keep the last complete file and original observations for review.

## Reopen after an overnight break or a size warning

For a completed migration, open its JSON in **Host maintenance** and choose **Continue qualified schema7 preview**. A message listing stale migration checks means the current handoff needs fresh evidence. Follow the [next-day migration steps](NATIVE_LIVE_MIGRATION.md#resume-the-day-after-a-completed-migration). After renewal, verify the selected host, the peer, and the original guest and boot. In the standalone exercise select host01 while the guest runs on host02. In the SHE exercise select host02 while the guest and Manager run on host01.

The JSON file limit is **4,194,304 bytes**. Choose **Save JSON** and keep the path shown after a successful save. If **Record** rejects a new entry at the size limit, its draft is still on screen. Copy the new observations into your issue notes before restarting. If **Save JSON** reports a failure, use the last successful JSON path shown in the message. An HTML export is a report for reading.

To recover, restart the project kernel, run the notebook, paste that JSON path into **Host maintenance → Record path** and select **Open record**. Compare the host, VM and last recorded event with your notes. If there is room for a reopen event, the record opens for further work. A full file can open as a read-only history. Keep that JSON and the new observations together for the SC. If this maintenance session has no saved JSON yet, retain its upstream migration JSON.

## Sources and qualification

See S55–S59 in [Sources](SOURCES.md#planned-host-maintenance-primary-sources),
inspected 20 November 2026. Oracle's Hosts and Virtual Machines administration
sections establish the ordinary portal route and migration restrictions. Oracle's
SHE deployment page points to the oVirt documentation index; its Administration
Guide section 3.1.1 supplies detailed local-maintenance behavior. That upstream
explanation is **not** qualification of an installed Oracle build. Before acting,
confirm the installed Engine/VDSM/hosted-engine HA versions, matching host OS
release, applicable UI behavior, Engine relocation and local-mode restoration.
If that linkage cannot be established, stop the affected SHE step with the SC.
Do not substitute a command sequence borrowed from Engine upgrade instructions.

Approved simple path: exactly the existing test VM, plus the distinct Engine VM
on SHE, on the two intended hosts. Unexpected VMs (including stopped/pinned or
externally managed entries), extra devices, Gluster, unsupported CPU/policies or
unaccounted inventory stop this bounded exercise. Never shut down a workload to
make a row pass. A short local inventory is not proof of the complete inventory:
inspect both host detail views and the relevant Manager VM inventory, reconciling
all entries, task IDs and observed placement.

## 1. Select the host and explain the next move

Select a host by immutable ID, not by a default host01 label. Record selected host,
peer, cluster, current host modes, SPM owner, test-VM ID/boot/disk/NIC and actual
placement. On SHE also record Engine VM ID, boot identity, actual host, health,
HA participants and local/global maintenance state. Verify Manager access using
the established endpoint. Distinguish the prior migration from this new operation.

| Current placement | Approved route and evidence |
| --- | --- |
| Test VM on selected host; automatic migration qualified | Maintenance entry may evacuate it. Review its eligibility and peer capacity before entry; emptiness is a postcondition. |
| Test VM on selected host; manual-only migration qualified | Review and perform one separate test-VM migration to the peer first, then verify actual placement and fresh guest checks. Re-inventory before entry. |
| Test VM already on peer | Preserve its prior migration evidence; record no new test-VM move. Fresh complete inventory establishes that it does not need evacuation. |
| SHE Engine on selected host | Qualified portal entry must also produce observed Engine relocation and selected-host local HA maintenance. Capacity includes Engine and test VM together. |
| SHE Engine already on peer | Verify it remains healthy there; do not manufacture a migration record. Selected-host local HA maintenance still needs evidence. |

An already-clear host can complete this maintenance cycle: label evacuation
**already clear, no new move required**, link the prior placement evidence, and
still demonstrate entry, return and all fresh checks. It is not an additional
live-migration demonstration. This is the approved interpretation of the bounded
criterion, not a claim that an empty-host request moved workloads.

## 2. Qualify both hosts and preserve a working peer

Collect independent, current evidence for both hosts: cluster/CPU compatibility,
installed-build eligibility, migration path, shared domain access, required network
mapping/persistence and management reachability. Retain each host's own references;
a peer's passing storage row cannot stand in for the selected host. Recheck capacity
for the combined surviving workload and Engine overhead. Both hosts start Up and
no unrelated operation or unresolved native effect may be active.

For each possible mover, inspect device, affinity, pinning and migration policy.
Automatic and manual eligibility are different. A manual-only VM requires the
separate manual route; a nonmigratable VM stops the exercise. Do not change policy,
detach a device or infer compatibility from matching vendor names. Keep a usable
Manager, console/diagnostic access, storage and an eligible peer throughout.

For SHE, prove the peer can host the Engine, with current HA health, shared Engine
storage and capacity. Global HA maintenance must be off. The approved portal path
uses its build-qualified local-maintenance side effect; do not also issue local
CLI commands as an unrecorded second operation. Global maintenance disables the
cluster's HA monitoring and is not a shortcut for withdrawing this one host.
No simultaneous peer withdrawal is permitted.

Before any expected VM movement, establish the original identity and small guest
checks from the prior segment. Agree a bounded existing observation method, using
the [migration monitoring limits](LIVE_MIGRATION_WORKFLOW_DESIGN.md#checks-and-exact-evidence).
Collect a first positive off-guest sample before action review and preserve gaps,
clock uncertainty and loss. Monitor Manager availability separately on SHE; a
reachable guest is not evidence of a reachable Engine. These observations cannot
establish uninterrupted service between samples.

Immediately before reviewing and starting migration or maintenance entry, confirm
both original collectors are still active within their qualified sample/duration
bounds, with fresh positive samples and current status evidence. Sampling cadence
and the reviewed collector-status freshness window are different: the approved
schema8 default allows60 seconds for qualified status evidence even with1-second
samples, always capped by the original monitor deadline and known stop/failure.
An expired review needs new status and review, never automatic renewal. A successful
finished collector is no longer active, even though its first sample remains valid
history. Stop before mutation if either collector has ended, expired or become
unknown; do not restart it or reuse an expired review to hide the gap.

## 3. Optional separate test-VM evacuation

Only the manual route selected above offers this step. Use the qualified native
**Migrate → Select Destination Host → intended peer** route from S56. Preserve
its own review, task, start/end and progress. Independently verify the same VM/boot
on the peer, unchanged mappings and fresh guest filesystem/DNS/endpoint checks;
reconcile the selected-host inventory before entry. An error, unknown effect or
wrong destination stops the cycle. This is a new maintenance-scoped operation,
not a reuse/retry of the previous exercise's one-attempt receipt.

The simple SHE route does not offer a separate manual Engine migration. If the
qualified portal behavior cannot safely handle its initial placement, stop for a
separately sourced variation. Do not treat the Engine as another ordinary test VM.

## 4. Enter and observe maintenance

Under S55, select **Compute → Hosts → selected host → Management → Maintenance**
and confirm after reviewing the exact target and optional reason. Do not select
Gluster bypass options. The request can initiate evacuation and SPM transfer;
observe **Preparing for Maintenance** followed by **Maintenance**. VDSM remaining
running is compatible with maintenance. A submitted request is not completion.

Correlate every maintenance-triggered VM move to this entry operation. Retain child
native task IDs and timed effects; do not invent a separate administrator Migrate
request for each automatic move. Independently check complete selected-host inventory,
actual peer placement and unchanged identities. Unexpected movers or destinations
are retained as failures, never silently added to the plan.

For SHE verify the selected host's local maintenance is effective, peer HA duties
remain available, Engine is healthy on the peer and Manager access works. If Engine
started on the selected host, correlate and verify its observed move and boot identity;
if it started on the peer, retain that fact without inventing movement. Use the
installed, qualified status/portal method with exact host IDs and collection times.
The upstream behavior described in S58 is a prerequisite to qualify, not a substitute
for these observations. A test-VM-only empty list does not prove Engine evacuation.

Accept the maintenance observation only after all intended workloads are accounted
for off the host, no unresolved mover remains, required peer/SPM/Manager duties are
available and topology-specific host/HA states match. Retain the original successful
entry qualification even though the selected host is intentionally no longer Up.
No maintenance work or reboot is performed in this exercise.

## 5. Return and verify service

Normal return under S55 is **Compute → Hosts → selected host → Management → Activate**.
Observe **Unassigned** then **Up**; do not infer effective readiness from the request.
VMs and SPM need not return to their original host. No return migration is required.
This bounded path expects the test VM and SHE Engine to remain on the peer; an
unexpected later move is recorded and stops for qualification, not silently accepted.
For SHE, qualify and observe removal of selected-host local HA maintenance, healthy
participation on both hosts, global mode still off and continued Engine availability.
Do not assume host activation and HA restoration are the same observation.

If monitoring is lost only after a qualified entry that subsequently completed
successfully, first re-establish current safety facts with read-only checks. The
host may still undergo its one normal Activate when evacuation is resolved,
Maintenance is confirmed and Manager/Engine, peer, storage/network and HA duties
are currently safe. Record **returned; continuity evidence incomplete** as needed;
returning the host cannot repair the missing observation interval. This is not an
exception for failed/uncertain entry, unknown loss timing, actual Manager loss or
other unresolved native effects; those remain at the recovery stop.

Collect fresh per-host management/storage/network evidence and current peer capacity,
Manager access, SPM eligibility/owner and qualified Engine placement/health. Recheck
test-VM identity/boot/actual host, disk/filesystem mapping, a new bounded file probe,
DNS and every agreed endpoint. Preserve earlier interruptions and any unexpected
placement or restart. Finish bounded monitoring and report coverage and limitations;
missing coverage, reboot or uncertain placement cannot become an unqualified
continuity result. All topology-specific restoration obligations must be satisfied.

## Stop, diagnose and retain the actual outcome

Use read-only Events, host/VM status and qualified Engine/VDSM/HA diagnostics (S59).
Keep sanitized references to relevant operation IDs and times, not raw logs in the
shareable notebook. Distinguish controller report from independently observed state.

| Observation | Boundary |
| --- | --- |
| Evacuation or Engine relocation failed/unknown | Retain actual placements, tasks and HA modes; stop. No repeated entry or improvised migration. |
| Preparing state persists, peer loses readiness or Manager becomes unreachable | Preserve uncertainty and observation gaps; SC-assisted diagnosis. Do not assume timeout rolled anything back. |
| Source unexpectedly rebooted, a VM restarted or identity changed | Record the effect; this no-reboot cycle cannot pass by recollecting only healthy rows. |
| Activate is requested after confirmed successful maintenance | Normal return is in scope with its own current review and observed results. |
| Entry failed or a migration remains unresolved | Oracle describes an Activate/Cancel Migration recovery sequence in S55. It is not normal return or proof of rollback; that recovery mutation is outside this bounded path and needs separate qualification. |
| Return or HA restoration failed/partial | Retain all effects and stop; no force, mode reset, power operation or repeated request by implication. |

Completion is one supplied-evidence maintenance/return cycle, not patching,
resilience testing, both-host maintenance, full PoC acceptance or live validation.
