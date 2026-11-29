# Planned host maintenance notebook design

22 November 2026 · Approved schema8 contract · Notebook accepted for bounded local synthetic use

This companion to the [native walkthrough](NATIVE_HOST_MAINTENANCE.md) defines one
selected-host evacuation/maintenance/return cycle. Template/VM schema6 and migration
schema7 are implemented and locally accepted. The seventh notebook tab implements
this schema8 contract through new modules and composition, preserving all earlier
readers and models. Task16 local synthetic validation and hub acceptance are complete.

## User flow and bounded interpretation

**Select host → Qualify workloads and SHE → Review evacuation/entry → Observe
maintenance → Return host → Verify and review.** Keep the chosen topology diagram,
selected/peer identities, current placement and Engine duties visible. Explain
purpose, native action, expected facts and stopping point in each stage. Retained
evidence, actual actions and issues sit beside separate blank new-entry forms.
The administrator executes native actions; the notebook never connects to targets.

The approved route is portal maintenance with automatic evacuation, or one separately
reviewed manual test-VM evacuation when its policy is manual-only. Engine movement,
where required, is a correlated effect of build-qualified portal entry. No separate
Engine migration or local/global-mode CLI action is offered. Already-clear selected
hosts need no fabricated move. They still require observed maintenance and return;
report **already clear, no new evacuation** separately from a demonstrated new move.

This continuation explicitly permits the maintenance-scoped move after successful
schema7 migration; it does not relax schema7's one-attempt rule, reuse its receipt,
reset an earlier failure or invent a new VM start. At most one enter, one normal
activate, one manual test-VM move and one monitor per target belong to this cycle.
One entry may cause test-VM and Engine moves, each attributed to that entry, not
separate administrator actions. No retry/reverse move, second-host cycle, patch,
reboot, force, power operation, HA test or uncertain recovery mutation is offered.
A new envelope cannot reset known lineage attempt limits; inspect retained history
and require disclosure of outside actions, explicitly acknowledging that undisclosed
external actions cannot be detected by this notebook.

## Immutable seed and strict types

Reuse schema6 ID, Ref, Time, Text, Evidence, Comparison, Context, Binding and
GuestIntent exactly, and schema7 Sample and ObservationProtocol with the explicit
manager-target variation below. All shapes are closed: unknown/missing keys,
duplicate keys, nonfinite numbers, bool-as-int, invalid enums and forward/wrong-owner
refs reject. Null is permitted only where stated. Native IDs are not journal refs.
Evidence contains sanitized opaque references, not credentials or raw logs.

Envelope exactly `{schema, record_id, created_at, base, host_maintenance}`: integer8,
new owner ID, Time, immutable complete schema7 base, and extension exactly
`{ruleset, sources, events}`. Ruleset `host-maintenance-1`; sources ordered unique
catalogue IDs (1–70). Events exactly `{id, seq, kind, at, origin, payload}`: unique
ID, consecutive positive seq, nondecreasing supply Time at/after outer creation;
origin administrator/synthetic on every event including issues and lifecycle.
Owner uniqueness spans retained tree. Repeated snapshots may repeat an owner only
as verified same-owner append-only history, with prior event bytes unchanged.
Whole-history mixed/synthetic provenance always yields Practice only.

`SeedCertificate={owner, cutoff_seq, evaluated_at, dependency_refs}`: owner=base7 ID,
cutoff_seq=its final sequence, evaluated_at=outer created_at, exact complete earlier
refs consumed by derived LM12. Recompute LM12 at that instant; it must pass with no
unresolved inherited operation/blocker. Preserve original TV creation/start and LM
migration/monitor history. A certificate is not a fabricated LM12 event. Historical
preview needs none; action-capable continuation does. Later current checks use the
new adapter below, not a demand to rerun seed7's migration. Any retained earlier
failed/unqualified migration cannot be bypassed by a fresh8.

`Workload={role, vm_id, boot_id, host_id, state}`: role test/engine, state
Up/Migrating/Unknown/Down, boot_id nullable only when genuinely unknown (cannot pass
continuity), host_id nullable only uncertain. IDs bind to seed test/Engine identities.
`Inventory={hosts, complete, spm_host_id}`: exactly two `{host_id, state, boot_id,
workloads}` rows, host state Up/Preparing-for-Maintenance/Maintenance/Unassigned/
Unknown/NonResponsive, boot_id ID or null unknown, workloads0–2 Workload values.
complete Comparison reconciles host and Manager inventory, including stopped and
unexpected entries. No duplicate VM; known placement agrees with containing host.
Exactly one test VM and, on SHE, one Engine are accounted for across both hosts.
Unknown/missing/additional workload is retained in mismatch evidence and blocks;
never silently truncate it to fit the bounded allowed set. Unexpected IDs can be
retained in Comparison/evidence, but cannot become authorized movers by insertion.

`ManagerTarget={id, url, method, qualification}`: ID distinct from guest endpoint
IDs, HTTPS URL<=1000 characters without credentials, method qualified-service,
qualification Comparison. It matches the intended Engine endpoint from Context.
Monitoring uses an independent qualified observer, not a process lost when the
Engine moves. Protocol is schema7 ObservationProtocol; endpoint_id refers either
the chosen seed guest endpoint or this ManagerTarget. Same interval/sample/duration/
clock limits apply (1000–60000ms,2–600 samples,<=600000ms); no generic script implied.

`Plan={context, seed_certificate, selected_host_id, peer_host_id, route,
test_binding, engine, host_boots, manager_target, protocols, qualification_refs,
reviewer, rationale}`. Context/test Binding match seed7 actual end placement and
immutable ancestry/disk/NIC/boot, not seed6's original host. route automatic/manual/
already-clear concerns the test VM only. engine null standalone, otherwise exact
`{vm_id, boot_id, host_id, domain_id}` matching distinct Engine identity/domain and
current observed boot/host. host_boots exactly two `{host_id, boot_id}` current
nonempty boot IDs. protocols exactly test+manager `{target, protocol, status_horizon_ms}` rows.
Each protocols row additionally has status_horizon_ms: integer1000–120000,
approved default60000. This is a schema8-only qualified collector-status freshness
horizon, independent of sample cadence; it does not alter schema7 protocol fields.
Include its suitability in the plan's qualification_refs and HM03 source_qualification.
Selected/peer are the two distinct intended hosts. All initial states qualified.
Qualification refs are earlier retained source/check refs, not new free-text pass.

## Events and action scope

| Kind | Exact payload |
| --- | --- |
| plan | Plan above; before first native action only. |
| cycle | `{plan_ref, phase, started_at, expires_at, generation, upstream_ref}`; phase baseline/evacuated/maintenance/returned, integer generation>=0, strict horizon bounded by current dependencies. Reopen needs new cycle. |
| upstream-refresh | `{record}`; exact schema5, same-owner append-only continuation of latest retained5. No recursive8/full7/full6 refresh. |
| observe | `{check, subject_ref, plan_ref, cycle_ref, observed_at, method, reviewer, rationale, outcome, values, dependency_refs, evidence_refs}`; method portal/host-cli/guest-cli/qualified-service, outcome observed/failed/unavailable; values null only unavailable with reason. Binding is exact plan plus referenced current inventory/identity; no name-based lookup. |
| monitor-status | `{monitor_ref, observed_at, collector_state, latest_sample, evidence_refs}`; collector_state active/stopped/unknown, latest_sample schema7 Sample or null only stopped/unknown; exact retained monitor execution. This is a read-only observation, not a restart. |
| review | `{action, plan_ref, cycle_ref, scope, prerequisite_refs, monitor_status_refs, recovery_of, reviewed_at, expires_at, reviewer, rationale}`; exact passing prerequisites as available at sequence; monitor_status_refs exactly test+manager status refs for migrate-test/enter, empty otherwise; recovery_of null except scoped probe recovery below. |
| action | `{action, receipt_ref, scope, request_id, started_at, ended_at, outcome, returned, effects, details, evidence_refs}`; receipt nullable for actual unreviewed attempts, unique request, outcome succeeded/partial/failed/unknown/cancelled, end nullable only unresolved. |
| action-progress | `{action_ref, previous_report_ref, reported_at, ended_at, outcome, returned, effects, operation_match, details, evidence_refs}`; latest previous report in this exact execution, matched Comparison for attribution. |
| evacuation-report | `{entry_ref, previous_report_ref, vm_id, native_operation_id, started_at, ended_at, outcome, terminal_host_id, boot_id, effects, operation_match, evidence_refs}`; correlated child execution of enter, not another action. previous null first, otherwise latest same child; native ID nullable if qualified operator attribution explicitly resolves it. Terminal host null while partial/unknown, fixed end placement otherwise. |
| change | `{targets, effective_at, reason, evidence_refs}`; nonempty typed earlier resource/event refs, nullable effect time for unknown. |
| issue | `{subject_refs, blocking, summary, evidence_refs}`; nonempty refs; known failure/unknown/unqualified obligations block regardless of flag. |
| correction | `{issue_ref, action_refs, description, evidence_refs}`; actual correction evidence, not authorization; empty actions only read-only correction. |
| resolve | `{issue_ref, correction_ref, recheck_refs, rationale}`; qualified fresh rechecks cover every affected obligation; no erasing original outcomes. |
| reopen | `{reason}`; current cycles/receipts/checks stale, historical qualification retained subject to later effective changes. |

Actions are monitor, migrate-test, enter, activate, file-probe, endpoint-probe.
`Scope={selected_host_id, peer_host_id, target, vm_id, boot_id, source_host_id,
destination_host_id, inventory_ref, protocol_target, disk_id, filesystem_id,
endpoint_id, artifact_id}`. All keys present; null only unused fields below.
Selected/peer and exact plan are always bound. inventory_ref is current HM02.

- enter/activate: target host, VM/boot/source/destination/protocol/disk/filesystem/
  endpoint/artifact null; exact selected host is operation identity. Entry freezes
  its complete mover set and each initial VM/Engine binding through inventory_ref.
- migrate-test: target test, exact VM/boot/current selected source, peer destination;
  other optional fields null. Only manual route, before entry, once.
- monitor: target test/manager, protocol_target same target. Test VM/boot/source
  fixed at monitor start; manager VM/boot/source null. All destination/probe fields
  null. Start-placement scope intentionally spans this one cycle's intended moves.
- file-probe: target test, current VM/boot/source, exact disk/filesystem/new artifact;
  other optional fields null. Intent directory/bytes frozen through plan/seed guest.
- endpoint-probe: target test, current VM/boot/source/endpoint; remaining optional
  fields null. Reviewed current NIC/MAC/profile and GuestIntent frozen by refs.

`Returned={native_operation_id, host_id, vm_id, boot_id, terminal_state}`:
native ID nullable until known with explicit alternative attribution Comparison;
host_id always selected for enter/activate, initial scope source for test probes/
monitor, null for manager monitor, actual terminal placement for migrate-test
(null until terminal). VM/boot fixed scope identities where applicable, otherwise
null. terminal_state null unresolved; host action terminal Maintenance/Up or
observed other Inventory state, migration Up/Migrating/Unknown/Down, probes/monitor
completed/failed/unknown. Only required expected terminal values can qualify success.
Known VM/boot/native-operation IDs cannot change; host value refers to the fixed
start/end instant just defined, never successive current placement.

`Effect={kind, resource_id, effective_at, observed_at, value, evidence_refs}`;
array0–20 per report, kind placement/host-mode/local-ha/global-ha/boot/storage/
network/unknown, bounded Text value, nullable unknown effective time. Keep original
effects; later known times may fill null with evidence. Distinct timed placements
can describe movement, not conflict; contradictory same-instant assertions block.
Expected Engine/test evacuation belongs to the entry child chain; no separate
migrate-test record for it. Duplicate source/terminal corroboration adds no move.
The intended terminal test/Engine location is the peer; no return move is part of
this cycle. An unexpected later move is retained as a change and stops the bounded
path, not silently rebound as success. Wrong/missing/unattributed child, unexpected extra execution or mover blocks entry
qualification. Child reports do not independently prove emptiness or healthy HA.

## Checks, phases and noncircular gates

Every current observation uses the latest compatible plan/cycle/generation and
actual collection Time, strictly after relevant effects/changes (including equality).
Supply is no earlier than collection; current cycle horizon applies. Derived states:
missing/unavailable UNKNOWN; explicit mismatch FAIL; expiry/reopen/dependency change
STALE; missing/invalid required receipt UNQUALIFIED; only fully qualified facts PASS.
No editable pass field. Engine/global fields null only for standalone.

| ID | Exact values and dependencies |
| --- | --- |
| HM01 | `{seed_certificate, context, historical_qualification, upstream_ref}`; context/historical_qualification Comparison. Immutable historical certificate plus current identity and whole-history blocker projection; no new creation/start required. |
| HM02 | Inventory; complete match; every expected VM accounted for and each host's boot unchanged. Initial both Up; later phase must match legitimate transition. Depends HM01. |
| HM03 | `{host_checks, capacity, eligibility, path, source_qualification}`; two `{host_id, storage_refs, network_refs, management}` rows, exact current SN/P04 refs and management Comparison; other values Comparison. Eligibility covers each expected mover/route, cluster/CPU/device/policy and combined capacity. Depends HM01/02. |
| HM04 | `{manager, engine, ha, global_mode, spm}`; manager/spm Comparison. SHE engine exactly `{vm_id, boot_id, host_id, health}` with health Comparison; ha two `{host_id, local_mode, health}` rows with local_mode true/false and health Comparison; global_mode false required. Initially both local false; maintenance selected true/peer false with Engine peer; returned both false and Engine healthy on peer. Depends HM01/02/03. |
| HM05 | `{identity_ref, guest_refs}`; current qualified seed LM06–10 set or current HM09–13 set. Aggregated preaction guest baseline, not prerequisite to produce those fresh checks. Depends HM01–04. |
| HM06 | `{monitors}`; exactly test+manager `{target, action_ref, first_sample}` with positive schema7 Sample collected after qualified start and before mutating review. Depends HM05 and both original monitor starts. |
| HM07 | `{entry_ref, state, inventory_ref, child_refs, she_ref, spm}`; state Maintenance, exact succeeded qualified enter/latest report, current complete empty selected-host inventory, every expected move's succeeded attributed child or prior qualified manual move, current HM04 and spm Comparison. Phase maintenance only. |
| HM08 | `{activation_ref, state, inventory_ref, host_checks, she_ref}`; state Up, succeeded qualified activate/latest report, current HM02/03/04 and exact two host-check refs. Phase returned only. |
| HM09 | `{binding, identity, state}`; full actual test Binding, identity Comparison, state Up, original boot, expected current host/mappings. Depends current HM01–04; independent of HM05 and guest postchecks. |
| HM10 | `{storage_values}`; exact schema6 TV06 values/validators, current HM09 disk/filesystem identity. |
| HM11 | `{probe_ref, storage_probe_values}`; exact TV07 values, succeeded qualified fresh file probe/latest report and HM10. Unique artifact; no deletion. |
| HM12 | `{network_values, dns_values}`; TV08 and exact one TV09 per seed DNS question; depends HM09 and current NIC/mapping. |
| HM13 | `{endpoint_id, probe_ref, endpoint_values}`; TV10 per required endpoint, qualified fresh probe/latest report, current HM12. No one-endpoint proxy. |
| HM14 | `{coverage, postreturn_refs, cutoff_at}`; exactly test+manager `{target, action_ref, samples, ended_at, comparison, limitations}`. Historical qualified collection spanning first cycle mutation through completed return and postchecks, bounded Samples, final monitor succeeded report; depends frozen HM06, original operations and qualified HM08. |
| HM15 | Derived only; no observe permitted. Qualified historical seed/entry/maintenance/activation/coverage, current returned HM01–04/08–13, original test/Engine/host boots, all workloads accounted, no unresolved blocker, complete topology-specific restoration and all-history provenance. |

HM09–13 may refresh baseline before HM05, after manual evacuation before entry,
and after return; never require HM05/15 to collect them. HM09 establishes identity
independently. At entry start, baseline HM05/06 freeze as at-start history; no current
source-host guest check may stand in for destination verification. For manual route,
refresh HM09–13/HM05 after migration, while retaining the same active monitors.

| Action | Review and actual-start prerequisites |
| --- | --- |
| monitor | Baseline HM01–05 current, qualified target/protocol, no cycle mutation yet. The other qualified monitor may already be active. |
| migrate-test | Manual route, current HM01–06 and both currently available monitors as defined below, test actually on selected, no prior new move/entry, both hosts Up, no other unresolved operation except the two monitors. |
| enter | Current HM01–06 and both currently available monitors as defined below, eligible complete inventory, both hosts Up, peer/Manager protections. Automatic route permits test/Engine initially selected; no empty-host gate. Manual route requires its completed qualified move and fresh guest baseline; Engine still handled by qualified entry. Already-clear route requires test peer. No prior entry. |
| activate | Historical qualified entry and fresh maintenance HM01–04/07, all evacuation resolved, source actually Maintenance, peer/Manager/SHE protections current, no prior activate. Does not require normal selected-host Up, returned HM08, HM15 or still-active monitoring; only the narrow post-entry monitoring-loss return projection below may waive its monitoring blocker. |
| file-probe | Current HM01–04/09/10, exact filesystem/disk/GuestIntent and new artifact. Before mutations or after completed manual move/return; HM11 is not prerequisite. |
| endpoint-probe | Same phase rules, HM01–04/09/12, exact endpoint and current NIC/GuestIntent. HM13 is not prerequisite. |

### Current monitoring availability versus historical samples

HM06 preserves original qualified starts and first samples. It does **not** prove
that collection is still running. Migrate-test and enter require an independent
availability projection for **both** original monitors at review and actual start.
Each receipt binds exact earlier monitor-status refs. At gate time `t`, require:

- Original monitor action qualified, exact target/protocol/scope unchanged, no
  conflicting report, terminal report, known stop, collection failure or unresolved
  availability gap. A succeeded monitor is completed, not active.
- Latest status available at that sequence is active, with observed_at<=supply<=t.
  Its latest_sample is nonmissing, collected within the monitor window and no later
  than observed_at, no older at that status observation than interval_ms+uncertainty_ms;
  its result is success. Known loss also requires fresh normal
  guest/Manager prerequisites, not just a claimed live collector.
- Let deadline be the earlier of start+max_duration_ms and the last permitted
  scheduled sample start+(max_samples-1)*interval_ms. Require
  `t < deadline-uncertainty_ms` and
  `t < observed_at+status_horizon_ms-uncertainty_ms`. Nonpositive usable windows fail.
  Status freshness uses the separately qualified schema8 horizon, **not** the
  sampling interval. A current sample is evidence of collection at status observation;
  it does not force the administrator to click the native action within one sample.
  These supplied-evidence freshness bounds do not guarantee future collection or
  that the operation will finish inside the remaining observation budget.

Review expiry is additionally no later than both status/deadline horizons.
Reevaluate at actual start using exact frozen refs and all reports then available;
a new status does not silently renew an expired receipt. Obtain a fresh review
before an unstarted action when needed. For a concrete positive default: monitors
start T0 with1s sampling and a600s bound; status at T0+10s with a current positive
sample has a separately qualified60s horizon. With negligible clock uncertainty,
review at+20s and external native start at+40s can qualify, with expiry no later
than+70s and the unchanged monitor deadline. Start at/after+70s fails without a
new status and new review; a stop report effective+30s also disqualifies+40s even
if supplied later. No field update or status arrival silently renews the receipt.
A stopped, expired, unknown or early-complete
monitor blocks migration/entry even while HM06 remains valid history. No replacement
monitor or cap extension is offered by this cycle. Both original monitors must also
remain qualified/available for entry after a manual move; that move's valid historical
start does not confer permission to enter after collection ends.

Late reports use actual end/effect time: end/stop at or before mutation start
invalidates its monitoring prerequisite, including an equal-time stop. Unknown stop
time cannot qualify a historical start. An authoritatively timed stop strictly
after start preserves that start's qualification but may defeat coverage and block
a subsequent mutation. Supply time never substitutes for stop time. A valid final
monitor report supplied later does not retroactively make collection active past
its actual end. Record stopped/unknown status plus actual report/change evidence;
status observation time alone does not establish when collection stopped.

### Safe normal return after post-entry monitoring loss

If entry was historically qualified and completed successfully, all evacuation is
resolved and the host is independently confirmed in Maintenance, monitoring loss
strictly after entry start must not trap the host. A narrow **normal-return**
projection may exclude only these two original monitors' stopped/failed/expired/
missing-coverage obligations and their directly associated monitoring-only issues
from activation eligibility. It requires authoritative loss timing after qualified
entry start, exact monitor identity and no native side effects beyond observation.
All current Manager/Engine availability, peer/host identity, storage/network/capacity,
HA/SPM duties, resolved evacuation and qualified entry/maintenance facts still apply.
A monitoring gap is not evidence those current safety facts pass: recollect them.

Evaluate HM01–04/07 constituent facts under this exact return projection, retaining
monitoring failures in the ordinary rows/history. No user-chosen exemption list,
no promotion of those rows to globally PASS. This permits only the first normal
Activate and read-only observation of its outcome. It does not authorize a new
migration, entry, monitor restart or probe recovery, nor waive an unrelated issue.
Normal host return may be reported **returned; continuity evidence incomplete**;
HM14/HM15 remain failed/unknown as appropriate, and healthy return checks cannot
repair their lost interval. Completed monitoring is legitimate later history only
when its actual window really covers the required original cutoff.

If a late report instead disqualifies entry at start, entry/evacuation is failed or
uncertain, Manager/Engine is actually unavailable, or loss timing/effects are unknown,
this exception does not apply. Keep the separate source-qualified recovery stop;
normal Activate is not a generic failed-entry recovery or rollback operation.

During maintenance, use a **pure approved transition projection**, not schema5
summary=true: retain and display its selected-host normal-Up obligation as expected
maintenance, not PASS. The sole exemption is that selected-host Up predicate while
qualified enter/maintenance/activate is in progress. Do not exempt storage/network,
peer readiness, identity, Manager/Engine availability, unknown effects, unrelated
issues or other failed predicates. If a current schema5 row combines these predicates,
a new adapter must evaluate its constituent facts without treating the whole row as
passing. No arbitrary user-selected exemption list. Full normal checks are required
again for HM08/15. Expected local HA withdrawal is similarly allowed only selected,
only in the qualified maintenance interval; both participants restore for completion.
The schema8 adapter evaluates these facts without rewriting schema5 or creating a passing old summary.

Source state unknown/NonResponsive is not expected Maintenance. Ongoing or failed
entry cannot obtain a normal activation receipt through the exemption. Retain
externally attempted recovery as unqualified actual action; no automatic retry or
Activate/Cancel recovery route is adopted. Monitors are the only permitted parallel
operations. The monitoring-loss normal-return exception above cannot waive failed
mutation or topology protection, and never passes the overall cycle.

## Reports, generations and historical truth

Reviews use earlier available refs only: reviewed_at<=event.at<=actual start and
start<expiry; expiry no later than cycle/dependency horizons. Freeze exact scope
and prerequisite refs. At-start replay uses all later-known relevant changes:
effective<=start or unknown disqualifies affected starts; strictly later changes
stale current facts without rewriting historical qualification. Apply this rule
through retained schema5/6/7 ancestry with an approved read-only adapter. Preserve
old judgments and newly derived qualification separately; supply time is not effect
time. A successful result never creates missing review retrospectively.

Reports belong to one actual execution; match native ID or explicit unique
operator correlation of identities/direction/start/task evidence. Unknown attribution
blocks. Progress links latest prior report and preserves original request/scope/start.
For known ends: start<=end<=reported_at<=event.at; initial report uses event.at.
Report times nondecreasing. Effects obey start<=effective<=observed<=supply when
known; earlier states are observations, not claimed execution effects. Child moves
start/end within their parent entry execution; source placement before child start
is initial inventory, not a fabricated move. Late child reporting retains actual times.
Every dependent observation references original action plus latest report available
at that observation sequence; later success does not promote a prior partial check.
Add fresh observation with honest collection time. Contradictory terminals/known
identities remain blocking, not last-row-wins. Failed/unknown/cancelled attempts consume
scope; no repeated mutation. Late reports may reconcile the same execution only.

Generation starts0. Increment on first mutation start and each distinct effective
host-mode, boot, placement, HA, mapping or relevant upstream change. Process known
report effects before creating the next phase cycle; independent corroboration of
the same effect does not increment. A check discovering a new change records it,
invalidates its own cycle and cannot pass until a fresh cycle/recollection. Establish
maintenance or returned phase from qualified terminal reports and effects, then
collect HM07/HM08 independently. Neither check gates creation of its own phase.
Unknown/conflicting effects block phase advancement and action review.

HM07 becomes historical entry/withdrawal evidence after activation. Preserve its
qualification rather than requiring host still Maintenance at completion. HM06 and
HM14 are operation-history exceptions: original baseline cycle and start scope may
span generations/expiry; preserve actual samples and immutable protocol. On reopen,
revalidate historical collection and late changes, not current-cycle freshness.
Fresh returned HM01–04/08–13 can restore current evidence without another activation
or migration; fresh maintenance HM01–04/07 permits the single not-yet-started activate.
Reopen cannot repair a reboot, failed move or missing observation coverage.

HM14 uses schema7 Sample schedule/clock/coverage semantics: every scheduled slot
through declared stop, including missing tail, original first sample byte-identical
to HM06, collection success distinct from sample success. Sample times lie within
monitor execution, final end covers them, whole window spans earliest migrate-test
or enter start through activate completion and subsequent guest/host checks. Unknown
clock ordering/missing coverage blocks coverage. Loss remains visible and may yield
completed with observed interruptions; never zero-downtime guarantee. HM14.postreturn_refs names the exact original qualified returned-phase HM08–13 set
(including every DNS/endpoint obligation); cutoff_at equals its latest actual
collection time. Both monitor ends must be at/after cutoff_at; refs precede HM14
supply and all are qualified at that cutoff. Preserve those refs immutably. Fresh
observation on reopen does not require historical monitors to cover future checks;
use that original cutoff for coverage and separate newly current checks.

Narrow probe recovery inherits schema6/7 pattern as an approved design: review.recovery_of
exactly `{action_ref, issue_ref, correction_ref}` for a terminal failed or succeeded-
unqualified predecessor file/endpoint probe of the same obligation, with known safe
actual effects/mapping and earlier correction. Only this predecessor blocker is
exempted for a fresh scoped probe; no other history is waived. New receipt/request
and new file artifact, qualified success and fresh rechecks can resolve the issue.
No native maintenance/migration/monitor/Engine failure gets this exemption. All
issues/corrections retain original evidence and provenance.

## Persistence, budgets and interaction

Separate approved schema8 reader, root depth31: immutable7 begins at depth1, so
1+30=31; nested6 reaches depth2+29=31. Direct5 refresh in extension event record
starts depth5,5+24=29. No recursive8, full7/full6 refresh or in-place old-reader
relaxation. Extract and validate every5/6/7 against its original limits and enclosing
creation/supply instant. Earlier readers retain their own limits: schema6 depth29 and schema7 depth30, with
the older subtrees independently validated. The schema8 reader alone permits depth31;
never route8 through an earlier reader or increase its limit.

Retain regular-file/no-symlink/UTF-8/duplicate-key/finite-number checks and both raw
and canonical indented serialized size<=4MiB. Outer creation bounded independently,
including empty envelope; all base history<=creation, refresh history<=its supply,
actual times<=one fixed validation instant. Only qualified expiries may be future.
Every append/import/save/continue replays a detached candidate and all budgets before
commit; failure leaves active record, selection and every draft unchanged.

Keep aggregate limits across every serialized occurrence, including repeated nested
snapshots: events2500; actions/reports/receipts500; observations/history1000; snapshots/
receipts100; issues200; correction/resolve500; current HM+LM+TV+SN+deployment rows100;
B/P04 observations and obligations each200. Every monitor-status counts as event and observation/history (its embedded Sample
also counts); every evacuation-report counts as event
and action report; every review in applicable receipt budgets; every Sample and
Inventory workload/HA/host-check row additionally counts as observation/history.
Count all inherited receipts/reports/snapshots, never deduplicate serialized copies.
Each old embedded cap independently applies. A valid7 can lack space for8: preserve
read-only preview and explain capacity, never discard history or silently lift caps.

For the SHE host02 already-clear walkthrough, ruleset `host-maintenance-she-2` validates up to 1,000 observations in the immutable schema 7 seed using schema 7 accounting. All later observation occurrences, including both HM04 reporter rows and any new snapshots, share a separate bounded allowance of 1,000. The full record retains the 4 MiB byte limit and shared limits for events, actions, snapshots, issues and transitions. Existing rulesets retain their original counting and replay contracts.

Schemas1–7 open as immutable preview. Explicit Continue qualified7 creates a new
empty8; no invented plan/receipt/pass. Reopen appends reopen when capacity permits,
otherwise preview only. Drafts independent for plan/cycle/observation/review/action/
progress/monitor status/child report/issue/correction/resolve/import. Submission clears only its
own draft; navigation and failed imports preserve others. Save/export/continue
requires explicitly recording or discarding pending edits. Escape text and wrap IDs.
Show intended/actual placement, parent/child operations, host/HA phases, original
start/boot history, stale observations, actual versus qualified outcomes, gaps and
issues. Neither a stored report nor current healthy portal state proves continuity.

## Implementation acceptance matrix

All scenarios below are required implementation checks for **both topologies**.
Task16 records automated evidence separately from native VS Code interaction and
human report-readability observations; this contract alone does not establish a test result.

| Scenario | Required outcome |
| --- | --- |
| Occupied automatic entry | Review succeeds with eligible nonempty inventory; child moves attributed once; empty source and actual Maintenance independently required. |
| Manual-only test VM | Separate reviewed move, new destination guest evidence, then entry; no duplicate auto-move record. |
| Already-clear selected host | Explicit no-new-move classification; actual entry/return required; original migration history retained. |
| SHE Engine selected versus peer | First correlates its move and local-mode effects; second proves stable peer placement without fake move; both restore HA participation and Manager access. |
| Unknown extra/pinned/device-ineligible VM or insufficient peer capacity | Stop; no policy change, shutdown or silent exclusion. |
| Normal Maintenance → Activate → Up | Narrow expected-state gate allows one normal exit without requiring future postchecks; all normal predicates restored before completion. |
| Failed/unknown entry or child move | No normal Activate, retry or Cancel recovery by implication; preserve uncertainty/effects. |
| Ongoing → late completion; conflicting terminal | Same operation, original times/host semantics; conflicting identity/end facts block. |
| Partial H1 then terminal H2 placement | Initial placement in inventory/effects, terminal host fixed only at end; no false identity conflict. |
| Expired/unreviewed mutation; late/equal/unknown prerequisite change | Actual effect retained but qualification fails; no retrospective receipt. |
| Host/test/Engine reboot or unexpected move | Fail no-reboot/identity outcome permanently for this cycle; later health cannot erase it. |
| Default1s sampling with human interaction | Qualified60s status horizon: status+10s, review+20s, external start+40s can qualify within unchanged600s monitor cap; cadence does not impose a1s click deadline. |
| Stale status or late stop with human horizon | Start at/after status expiry fails; known stop before start invalidates even within60s; new status requires new review, never auto-renewal. |
| Active monitors at review and start | Current positive status and qualified bounded status horizon permit migration/entry; valid later completion preserves HM06 and may satisfy HM14. |
| Monitors finish before entry, or expire between review and start | Historical HM06 still retained; migration/entry review/start unqualified. No replacement or retrospective renewal. |
| Late monitor report ends at/before start versus strictly after | First disqualifies affected start; second preserves start only, blocks later entry if unavailable and requires honest coverage result. Unknown timing cannot qualify. |
| Monitoring lost after qualified successful entry | Fresh current safety facts allow first normal Activate through narrow monitoring-only projection; preserve lost coverage and failed/unknown HM14/HM15. |
| Monitoring lost with failed/uncertain entry or actual Manager loss | No normal-return exemption; retain source-qualified recovery stop. |
| Guest/Manager gaps, sampled loss, monitor time cap | Preserve separate coverage; no automatic monitor restart or availability overclaim. |
| Reopen during maintenance or after return | Fresh phase checks, historical HM07/14 retained; no replay/repeated entry/activation. |
| Fresh envelope after prior attempt | Known lineage attempt limit retained; outside-action disclosure limits explicit. |
| Probe recovery | Exact predecessor exemption only; distinct qualified probe and artifact; original issue history preserved. |
| Future time, wrong owner/ref, oversized or over-depth nested history | Transactional reject; every repeated snapshot/sample counted, old validators unchanged. |
| Synthetic issue in real-looking history; unrelated drafts | Practice only persists; draft isolation and escaped readable exports verified. |

The design was approved on 20 November 2026. Implementation, source/build
qualification and live deployment validation remain separate. This design completes neither the real maintenance
exercise nor the full PoC; handoff/scripts remain deferred/TBD.
