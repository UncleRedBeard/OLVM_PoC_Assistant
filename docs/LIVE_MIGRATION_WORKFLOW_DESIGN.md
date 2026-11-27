# Live migration notebook design

21 November 2026 · Approved design · Schema7 implemented and locally validated with synthetic evidence

This companion to the [native walkthrough](NATIVE_LIVE_MIGRATION.md) defines an approved
**Live migration** continuation after the implemented and locally validated
[template/VM contract](TEMPLATE_VM_WORKFLOW_DESIGN.md). The new schema7 modules and
six-stage notebook segment implement this contract and are accepted for bounded local synthetic use.
Schemas1–6 retain their existing semantics. The rules below are approved project
design choices, not Oracle requirements or evidence of live operation.

## Interaction and bounded outcome

Use **Identify move → Check both hosts → Establish guest baseline → Review and
migrate → Verify destination → Review evidence**. Show the selected standalone/SHE
diagram, intended source/destination and separately observed placement. The Engine
and, for SHE, Engine VM/domain remain distinct. Ask only for missing intent and
qualification. The administrator executes native actions; the SC coaches.

Each stage explains purpose, prerequisites, native step, expected observation and
stop/resume boundary. Keep retained observations/actions/issues visible beside
separate blank new-entry forms. Surface original collection, supply, start, end
and effect times. A changed host must not demand a fabricated second start action.

Completion means supplied, qualified evidence for one intended test-VM host move,
same observed boot identity, bounded continuity observations and fresh destination
guest verification. Observed sampling failures may accompany a completed move;
show **completed with observed interruptions**, never an unqualified availability
claim. Missing coverage, reboot or guest loss blocks the continuity criterion.
Practice/mixed evidence always says **Practice only**. No full PoC, application,
HA/failover, maintenance, durability or real-environment acceptance follows.

This revision allows **one native migration attempt per deployment/VM lineage**,
including failed, unknown and unqualified attempts. It supplies same-operation
progress and corrective guest probes, but no migration retry/reverse operation.
Starting a new envelope cannot reset that limit: compare retained lineage/VM history,
and require operator disclosure of intervening actions. The notebook cannot detect
undisclosed external actions and must state that limit. A separately reviewed
continuation supporting another move is a future dependency decision.

## Types, owners and event envelope

Reuse the exact ID, Ref, Time, Text, Evidence, Digest, Comparison, Context,
GuestIntent and Binding value constraints from the approved schema6 design.
Native identities are not journal refs. All objects have exact listed keys,
finite numbers, strict primitive types, no duplicate/unknown keys or secret/log
payloads. All refs resolve to earlier events of the required owner/type; names
never resolve identity. Null is allowed only where explicitly stated.

Schema7 envelope is exactly `{schema, record_id, created_at, base, live_migration}`:
`schema` integer7, fresh unique `record_id`, `created_at` a Time, immutable `base`
exact schema6, and `live_migration={ruleset, sources, events}`. `ruleset` is
`live-migration-1`; `sources` is the ordered nonempty unique list of catalogue IDs
used by source qualifications, maximum60. Each event is exactly
`{id, seq, kind, at, origin, payload}`: unique ID, consecutive positive integer seq,
nondecreasing supply Time at/after creation, origin administrator/synthetic, and
closed kind/payload below. Whole-history provenance includes every nested record,
event, issue and correction; synthetic or mixed anywhere makes Practice only.

Record owner uniqueness spans the entire retained tree. Repeated snapshots may
repeat an owner only as a verified same-owner append-only extension of that exact
record, preserving all prior IDs/bytes. A schema7 owner may never equal any retained
owner; collisions between unrelated records reject import. Refs include owner and
ID and cannot point to a future event, another VM or a same-name object.

| Kind | Exact payload and constraints |
| --- | --- |
| `plan` | `{context, seed_binding_ref, creation_ref, start_ref, source_host_id, destination_host_id, vm_id, observation_protocol, qualification_refs, reviewer, rationale}`. Context and immutable VM/ancestry/disk/NIC identity agree with seed6; source/destination are distinct members of its two-host set. creation/start refs name qualified historical actions, plus their effective completed reports through dependency resolution. Source is observed, not default host01. |
| `cycle` | `{plan_ref, started_at, expires_at, upstream_ref, phase, placement_generation}`. phase baseline/destination, integer generation>=0; start at/after plan and creation, expires strictly later; expiry no later than all current upstream verification horizons. Reopen requires a new cycle. |
| `upstream-refresh` | `{record}` exact schema5 append-only snapshot continuing the latest schema5 owner/prefix retained in seed6 or preceding refresh. No schema6 refresh or recursive schema7. |
| `observe` | `{check, subject, plan_ref, cycle_ref, binding, dependency_refs, observed_at, method, reviewer, rationale, outcome, values, evidence_refs}`. Binding is full schema6 Binding with nonnull VM/boot/host and exactly one disk/NIC; subject is the schema7 owner or exact action ref. outcome observed/failed/unavailable; values null only for unavailable with reason in rationale. method portal/host-cli/guest-cli/console/dns-query/qualified-service. |
| `review` | `{action, plan_ref, cycle_ref, scope, prerequisite_refs, recovery_of, reviewed_at, expires_at, reviewer, rationale}`. action monitor/migrate/file-probe/endpoint-probe. recovery_of null except explicit probe recovery `{action_ref, issue_ref, correction_ref}`; strict expiry and immutable exact scope; prerequisite refs capture the actual passing set at this sequence. |
| `action` | `{action, receipt_ref, scope, request_id, started_at, ended_at, outcome, effects, returned, details, evidence_refs}`. Same action/scope as receipt when qualified; request ID unique; ended_at nullable only while unresolved; outcome succeeded/partial/failed/unknown/cancelled. Actual attempts are retained even when unqualified. |
| `action-progress` | `{action_ref, previous_report_ref, reported_at, ended_at, outcome, effects, returned, operation_match, details, evidence_refs}`. Original operation only; operation_match Comparison must match for attribution, otherwise retain disputed report and block qualification. Previous report is the latest prior report of this action. |
| `change` | `{targets, effective_at, reason, evidence_refs}`. Nonempty typed prior refs to affected plan/check/action/resources; effective_at Time or null for unknown. Changes include observed placement, boot, mapping, capacity/policy, path and source qualification changes. |
| `issue` | `{subject_refs, blocking, summary, evidence_refs}`. Nonempty typed refs; blocking boolean; known failed/unqualified/unknown obligations always block regardless of this flag. |
| `correction` | `{issue_ref, action_refs, description, evidence_refs}`. Describes observed correction, not authorization; all native effects must have retained action/change evidence. Empty action_refs only for read-only evidence correction. |
| `resolve` | `{issue_ref, correction_ref, recheck_refs, rationale}`. Only fresh qualified rechecks of every affected obligation can resolve a blocking issue; immutable old outcomes remain. |
| `reopen` | `{reason}`. Invalidates all current cycles, receipts and observation projections without renewing timestamps or historical start qualification. |

`ObservationProtocol` is exactly `{endpoint_id, interface, method, tool_version,
qualification, interval_ms, max_samples, max_duration_ms, clock, uncertainty_ms}`.
Endpoint ID belongs to seed GuestIntent; method icmp/qualified-service, tool and
interface nonempty Text, qualification Comparison, clock nonempty Text. Integers:
interval1000–60000ms, samples2–600, duration2000–600000ms, uncertainty0–600000ms.
Duration covers the intended samples. A nonmatching tool/method qualification
blocks monitor review. This is a measurement cap, not a promised migration duration.

`Scope` is exactly `{vm_id, boot_id, host_id, destination_host_id, disk_id,
filesystem_id, endpoint_id, protocol_ref, artifact_id}`. For migrate, source host,
destination and protocol_ref required, disk/filesystem/endpoint/artifact null.
For monitor, source host, endpoint and protocol_ref required, other optional-target
fields null. For file-probe, current host/disk/filesystem/new artifact ID required,
destination/endpoint/protocol null. For endpoint-probe, current host/endpoint
required, destination/disk/filesystem/protocol/artifact null. Every field appears;
VM/boot always required. The monitor host is **start placement**, not a requirement
that all samples remain on that host. Its original scope spans the one intended
migration; a different VM/boot or unplanned move is not covered. Scope must match actual target or remain unqualified.

`Effects` is an array0–20 of exactly `{kind, effective_at, observed_at, resource_id,
value, evidence_refs}`. kind placement/boot/disk/network/guest/unknown; value Text,
effective_at nullable unknown, observed_at Time. `Returned` is exactly
`{native_operation_id, vm_id, host_id, boot_id}`; each nullable until known under
the action-specific temporal rules below. VM, boot and native operation identities
are immutable once known; evolving placement is not one of those identities. Native ID may be unavailable, but then
matched attribution requires explicit operator comparison of VM, exact direction,
start/time range and unique operation evidence; ambiguous attribution remains
unknown and blocks progression. Unqualified actions may have receipt_ref null;
record them without fabricating a receipt. No other action field is silently null.

`Returned.host_id` has one fixed meaning per action, never "current host at this
report":

- **migrate:** actual resulting placement at the operation's terminal end. It is
  null on every nonterminal partial/unknown report, even when the current host is
  known. On succeeded/failed/cancelled terminal reports, supply the actual end-host
  only if authoritatively observed, otherwise null with uncertainty retained.
  Even if ended_at is known on a partial/unknown report, keep host_id null, retain
  placement Effects and block success until a matched succeeded/failed/cancelled
  report resolves the outcome; known ended_at remains immutable.
  A later matched report may fill that null with evidence about the **same end
  instant**. Succeeded qualification requires this host to equal the intended peer;
  failure/cancellation may truthfully end on either host but never satisfy LM06.
- **monitor:** host at monitor start, equal to scope.host_id when qualified. It
  remains that host across the intended migration; samples and timed placement
  Effects carry subsequent location, including the destination.
- **file-probe / endpoint-probe:** actual host at probe start, equal to the reviewed
  scope.host_id when qualified. Subsequent movement is an Effect/change that
  invalidates affected probe evidence, not a replacement returned host.

For every action, timed `Effects` record independently observed placement as
`{kind: placement, resource_id: <VM ID>, value: <actual host ID>, effective_at,
observed_at, evidence_refs}`. Different host values at distinct supported times
can describe movement; conflicting assertions about the same instant, impossible
ordering or an unplanned destination remain conflicts. Unknown effective times
retain uncertainty and cannot qualify the intended transition. Reporting source
placement is corroboration of the starting state, not another placement change.
Once a returned host is known, another host asserted for that same fixed start/end
instant is a conflict; do not silently replace it. A later external move must be
recorded as a separate change and cannot rewrite this operation's end placement.
Wrong VM/boot/task attribution always remains unqualified. A reboot's observed
new boot belongs in Effects/change; replacing Returned.boot_id cannot conceal it.

Probe scope is additionally bound by the receipt's immutable plan_ref to the exact
seed GuestIntent.test_directory and probe_bytes, and by its prerequisite identity/
network observation refs to the exact current NIC ID/MAC/profile. Validate these
same fields at review, actual start, report and adapted guest check; a compatible
path label or endpoint alone is insufficient. File artifact identifies the unique
file within that directory, with bytes within the reviewed bound. No current-row
lookup may silently substitute revised intent or a different NIC.

`SeedCertificate` is exactly `{owner, cutoff_seq, evaluated_at, dependency_refs}`:
owner equals base6 record_id, cutoff_seq its final retained sequence, evaluated_at
exactly schema7 created_at, refs the complete earlier TV observations/actions/latest
reports and upstream facts consumed by the TV11 derivation. Recompute TV11 against
immutable base6 at that instant; missing dependencies, mismatches or nonpassing
result reject creation of an action-capable continuation. This is a certificate
of a derived result, not a fabricated TV11 event. Pure historical previews need
no certificate; LM01 must contain the validated certificate before action review.

New three-node standalone records use `live-migration-standalone-2`. Their
certificate can hold up to 2,500 distinct owner/event pairs across the source
journals. Each pair must resolve against the retained snapshots. Individual
observations retain their 100-reference limit and the file limit remains 4 MiB.
The original migration ruleset retains its 100-reference certificate. Opening a
saved standalone record for further work appends a reopen event identifying
the new rules for subsequent evidence. Historical events replay at their original
rules and timestamps. SHE retains its existing ruleset.

## Checks and exact evidence

Current observations bind to the plan, current cycle and placement generation.
The operation-history exceptions for LM04/05 and LM11 below are explicit. Collection
must be within the cycle and after relevant latest effective change (strictly after
for equal-time changes), and no later than supply time. Require actual VM/boot/host,
disk/NIC IDs and exact questions/endpoints. Native IDs and enum values are checked;
source/operator judgments use Comparison with match required, not parsed prose.
Missing/unavailable → UNKNOWN; explicit failure/mismatch → FAIL; expired/reopened/
changed dependency → STALE; unqualified required action → UNQUALIFIED. Only fully
matched, current, qualified evidence derives PASS. There is no editable pass field.

| ID | Exact values and dependencies |
| --- | --- |
| LM01 | `{upstream_ref, seed_certificate, identity, engine_health, she_duties}`; seed_certificate is the exact validated historical readiness certificate below; three Comparison values, she_duties null only standalone. Whole current schema5 summary and retained schema6 blockers must pass; original creation/start qualification remains historical. |
| LM02 | `{source_state, destination_state, cluster_cpu, capacity, policies_devices}`; states exactly Up, other fields Comparison. Host/build/CPU/capacity/policy/device evidence independently names both hosts. Depends LM01. |
| LM03 | `{host_checks, migration_path}`; host_checks exactly two entries `{host_id, storage_refs, network_refs}`, each nonempty exact current SN/P04 refs appropriate to that host; migration_path Comparison covering actual path/role/settings/reachability. Depends LM01/02. |
| LM04 | `{guest_refs, identity, boot_id}`; guest_refs exact current qualified TV05–TV10 evidence set, or fresh source-local LM07–LM10 evidence under baseline phase; identity Comparison and boot equals seed bound current boot. Depends LM01–03. |
| LM05 | `{monitor_ref, first_sample}`; first_sample a Sample with success result, collected after qualified monitor start and before migration review. Same protocol/VM/boot/source. Depends LM04 and original qualified monitor action/report available at observation sequence. Expected ongoing monitor is allowed here. |
| LM06 | `{migration_ref, state, actual_host_id, boot_id, identity, mappings}`; state Up, intended destination, unchanged boot, identity/mappings Comparison. Depends latest succeeded qualified migration report and current LM01–03 infrastructure; collect strictly after known completion/effects. |
| LM07 | `{phase, storage_values}`; phase baseline/destination, storage_values exact TV06 values and disk correlation rules from schema6. Depends LM04 seed identity for baseline initialization, or LM06 destination; special baseline initialization uses current seed VM/boot identity directly, not LM04 itself. |
| LM08 | `{phase, probe_ref, storage_probe_values}`; exact TV07 values and fresh qualified file-probe action/latest succeeded report; depends same-phase LM07. New artifact per attempt, no deletion. |
| LM09 | `{phase, network_values, dns_values}`; exact TV08 values and one exact TV09 value per intended DNS question; all seed GuestIntent comparisons apply. Depends current identity anchor (seed baseline or LM06 destination). |
| LM10 | `{phase, endpoint_id, probe_ref, endpoint_values}`; exact TV10 values for this endpoint; depends same-phase LM09 and its qualified endpoint-probe/latest succeeded report. One row per required endpoint; no one-endpoint proxy. |
| LM11 | `{monitor_ref, samples, ended_at, coverage, limitations}`; samples2–600 Sample values, coverage Comparison, limitations Text. Depends original qualified monitor, final succeeded report and LM05/06; window starts before migration start and ends after completion plus post-move positive sample. Missing scheduled samples or unbounded clock uncertainty fail coverage; record failures without concealing them. |
| LM12 | Derived only; no observe event permitted. Qualified historical ancestry/start, completed qualified migration, current LM01–03/06 and destination LM07–10, historically qualified LM11 coverage, same boot, no unresolved blockers, all-history provenance. Source LM04/05 remain frozen at-start prerequisites, not current destination obligations. |

On the current standalone path, LM02 adds one `host_facts` row per host with its
ID, state, independent collection time and eligibility comparison. LM03 adds
`direction_checks` for each direction. Each row binds source and peer IDs, local
and peer addresses, interface, collection time and path comparison. Both rows
must describe the same pair of distinct unicast addresses in opposite directions.
The monitor interface must match the qualified source guest NIC. Its first
positive reply, including measured latency and clock uncertainty, must precede
both the migration review and actual start. LM10 applies the standalone guest
route, address-family and service-response checks used by Task 20.

After migration completion, create a **destination** cycle at the new generation,
with fresh upstream horizons, before LM06 and destination LM07–10. LM01–03 may be
recollected in that cycle without any guest postcondition; migration review is no
longer offered. A baseline cycle cannot supply destination rows. LM06 can be
collected before cycle expiry and strictly after migration completion; no LM06
requirement gates cycle creation. Derive each row's generation from its referenced
cycle and verify it against the effective state at collection and evaluation.

LM04/05 used for actual-start qualification are frozen historical prerequisites.
LM11 is **operation-history coverage**, not a current-placement observation: its
cycle_ref is the original baseline cycle, binding the monitor's original source
identity. Its samples are permitted to span baseline/destination cycles and the
known planned placement change; original cycle expiry/reopen does not erase them.
LM11 may be supplied after that cycle ends, preserving actual sample times. Require
original monitor/migration qualification, bounded protocol, matched operation and
sample chronology, not current-cycle freshness. Recompute historical qualification
for late effective changes and conflicts. Reopen requires fresh destination
LM01–03/06–10 but retains qualified LM11 history; it cannot repair missing coverage
or reboot. LM12 evaluates LM11 through this historical path only.

`Sample` exactly `{index, scheduled_at, observed_at, result, latency_ms}`: consecutive
index1..N, result success/failure/missing; observed_at null only missing, latency
finite>=0 only success, otherwise null. Scheduled instants follow protocol interval;
observed instants ordered and within qualified timing tolerance/uncertainty.
No sample collected before its action may qualify. Missing slots are explicit,
including an aborted tail up to the agreed stop; no silent truncation to hide gaps.
Only slots inside the bounded declared window count. The schedule starts at the
monitor's actual started_at, with scheduled_at for index n equal to start plus
(n-1)*interval. A declared early stop ends the schedule at its reported ended_at;
it must still span migration completion and a post-move positive sample. Otherwise
coverage fails. LM11 ended_at equals the final monitor report ended_at, and its
first_sample entry at the LM05 index must be byte-identical to LM05's first_sample.
The final series includes every scheduled slot through stop, including explicit
missing entries. A successful monitor report means the qualified collection
completed and its results were retained, **not** that every sample succeeded or
that a tool returned zero. Interpret exit/loss semantics using protocol qualification;
collection failure remains failed/unknown, not a successful monitor with hidden gaps. Coverage
comparison states clock alignment between native operation and samples, resolution
and tolerance; match requires the window demonstrably spans start/end despite
uncertainty. Loss counts and longest sampled failure spans are derived, not exact
outage estimates. A failed probe sample does not alone mean migration failed.

Baseline LM07–10 may refresh source checks without reopening schema6. This is an
explicit approved schema7 adapter: import the **value validators and semantic rules**
of TV06–10, replacing current placement and own action refs only, never writing
schema6 events or pretending its current TV11 was renewed. At continuation creation,
require current schema6 TV11 before any monitor/migration review. Later baseline
refresh uses historical qualified VM/start plus current schema5 and own fresh guest
checks. Post-move requires only destination-phase rows. TV ancestry and original
start receipts remain tied to their original pre-action bindings.

## Action gates and chronology

Review uses only already available facts. No future destination result gates a
migration. No actual report can manufacture an earlier review. Every review has
reviewed_at<=event.at<=actual start and start<expires_at; expiry is at most its
cycle and every current dependency horizon. Evaluation freezes the exact refs and
facts available at review/start, then applies any later-known effective changes.
A change effective at/before start disqualifies the affected start; unknown effective
time does too. Changes strictly after start stale current evidence but do not erase
historical qualification. Supply time is never substituted for effect time.

| Action | Required at review and actual start |
| --- | --- |
| monitor | Current LM01–04; exact agreed protocol; no migration attempt; qualified current source VM/boot/endpoint and baseline connectivity. |
| migrate | Current LM01–05; same qualified active monitor with first success, no known stopped/failed observation, no previous migration attempt or other unresolved native mutation; exact source/peer and VM/boot; no blocking issue. |
| file-probe | Current LM01–03, current seed source identity before migration or LM06 after it, same-phase LM07; unique artifact and exact filesystem/disk. LM08 result is not a prerequisite. |
| endpoint-probe | Current LM01–03, source identity or LM06 as above, same-phase LM09 and exact endpoint; LM10 result is not a prerequisite. |

For initial source baseline refresh, inherited current TV05 identity can seed LM07
and LM09; if it has expired, collect a new identity Comparison with observed boot,
VM and source as part of LM01 before probes. It cannot replace a historical qualified
start. Thus LM04 aggregates baseline results without gating the probes needed to
produce those results. A schema7 reopen similarly permits fresh current identity
and infrastructure collection before probes; it does not renew prior observation
times or reauthorize migration.

Expected active monitor is the sole nonterminal-operation exception to migration
review. At destination probing, the same qualified monitor may still be active;
this is also permitted without waiving any migration completion or placement gate.
No other unresolved action is exempt. Monitoring is bounded; if it expires before
migration completes, keep the gap and fail coverage, not automatically restart it.
All monitor samples are evaluated against original qualification and actual scope.

An action's progress chain changes only reports about the **same native execution**.
Original action, receipt, scope, request/start and established effects remain.
New knowledge may fill null identity/end/effect times with explicit evidence;
contradictory known values for the same defined identity/instant remain a conflict.
In particular, migration Returned.host_id stays null on partial/unknown reports;
a terminal action-progress uses the terminal-end rule above. Source and
destination placement observations belong in timed Effects, not successive
reassignments of that returned result. Partial/unknown may become succeeded,
failed or cancelled with matched attribution; terminal duplicates are corroboration,
not new execution. Conflicting terminals block; issue resolution must reconcile
with authoritative evidence and cannot simply erase an unfavorable report.

Every action-dependent observation references the original action and its latest
report available at that observation's sequence. Later success cannot promote an
earlier observation tied to partial/unknown/unqualified evidence. Add a new observe
event, preserving actual collection time and enforcing phase/cycle/effect rules.
A valid-at-start late report can resolve its original operation after receipt expiry;
it does not renew current facts. If the action lacked a valid review, even a succeeded
report remains unqualified and prevents LM12.

For each report require started_at<=ended_at<=reported_at<=event.at when ended_at
is known; the initial action uses event.at as reported_at. A nonterminal report may
have null end. A final report requires end. Progress reported_at is nondecreasing.
An effect's known effective_at<=observed_at<=that report's supply time; action
attribution additionally requires effective_at>=actual start (earlier changes are
separate change events). Samples satisfy scheduled/observed times within the monitor
execution window, using the qualified uncertainty tolerance; monitor report end
covers all collected observations. A collection interval whose clock uncertainty
prevents ordering before/after migration cannot qualify coverage. These constraints
apply to late reports without replacing actual times by report times.

A failed/unknown/cancelled migration consumes the one attempt. Authoritative final
state can resolve uncertainty without making it a successful demonstration.
Observe actual placement even when wrong/unqualified; never assume source rollback.
Native partial effects and outstanding issues block future actions. No recovery
mutation or power operation is offered by this revision.

Failed file/endpoint probes may use the schema6 **fresh-probe recovery** pattern
as an approved schema7 design: first establish actual effects and current safe
mapping, open an issue, record a scoped correction; a new review may exempt only
that exact predecessor probe/issue from the history blocker. The review's
recovery_of must point to that permitted terminal predecessor (failed or succeeded-unqualified)
file/endpoint action, its blocking
issue and the earlier correction. Partial/unknown predecessors must first receive
an authoritative terminal report and resolved-effects evidence; succeeded but
unqualified predecessors require a separately recorded correction and may be
exempted solely for this same probe obligation, never promoted to qualified. All other prerequisites
and blockers apply. New attempt must have a distinct request/receipt, same obligation
and new file artifact where applicable. Its qualified succeeded report and fresh
recheck permit issue resolution. Never exempt a migration, monitor, identity,
unknown mapping or unrelated action; retain original failure and qualification.

## Placement, invalidation and upstream projection

Generation starts0. A reported migration start invalidates source current guest
rows for future destination use and puts placement in transit/unknown, regardless
of claimed success. Increment generation on the first start and on each distinct
observed placement/boot/mapping change; duplicate corroboration does not increment.
Conflicting/unknown-time effects mark affected current facts unknown until resolved.
Migration reports never directly pass LM06. A fresh independently collected LM06
establishes actual placement; qualified intended completion permits its destination
projection while retaining seed6 unchanged. Wrong-host observations are retained
in evidence but cannot satisfy destination or silently alter the intended plan.

Establish the reported destination effect/change and its generation **before**
creating the destination cycle. LM06 corroboration of that same placement does not
increment generation. If LM06 first discovers a new/different placement, retain
that observation as change evidence, increment generation and invalidate its cycle;
it cannot pass in that cycle. Create a fresh cycle and recollect LM01–03/06 before
probing. Thus an LM06 pass never changes the generation it is required to match.

LM04/05 at-start facts are historical after migration and remain available for
qualification, not displayed as current destination evidence. All destination
rows must reference the new generation. A different boot invalidates guest checks
and fails continuity permanently for this attempt; a new successful boot is not
an ordinary live-migration completion. Reopening can renew current destination
checks; it cannot make a previously failed coverage/boot history disappear.

Refresh5 must preserve the full schema5 summary, including issues, incomplete and
unqualified actions, not merely passing SN rows. It cannot bypass schema6 retained
blockers. Approved adapter dependency: replay retained effective-time upstream
changes against the exact historical schema6 creation/start prerequisite refs and
schema7 receipts. Preserve original historical judgments plus newly derived
qualification. Effective<=start or unknown changes disqualify affected starts even
when reported later; unrelated later changes do not invent a new creation/start
requirement. This read-only adapter is implemented in the new migration modules;
it is not a change to schema6.

Plan revisions before migration invalidate affected receipts/checks and require new
review; changing VM, seed ancestry or topology needs a separate qualified lineage.
After any migration attempt, freeze intended direction/VM/boot/protocol. Observed
unexpected facts are changes/results, not plan edits that redefine success.

## Persistence and transactional behavior

Actual schema5 readers impose depth24 before dispatch. Implemented schema6 defines
depth29/4MiB. Use a separate schema7 reader with root-depth30:
immutable seed6 starts at depth1 (1+29=30); direct schema5 refresh at
`live_migration.events[n].payload.record` starts at depth5 (5+24=29). No recursive7,
full6 refresh or repeated wrapping. Validate extracted6 and every extracted5 with
their original limits/semantics; do not pass the new envelope to old read_payload.

Retain bounded regular-file/no-symlink reads, UTF-8/duplicate-key/finite-number
checks, exact shapes and detached replay. Actual input and canonical indented UTF-8
serialization must each be<=4MiB. All actual times bounded by one fixed validation
instant; base history must be<=outer creation, each refresh history<=refresh supply,
and action/effect/sample collection<=supply. Future explicit expiries only are
allowed within qualified horizons. Validate empty-envelope creation too.

Whole-record caps retain schema6 totals: events2500; action reports plus receipts500;
observations/history1000; snapshots plus receipts100; issues200; corrections/
resolutions500. Count **every serialized occurrence**, including repeated seed and
refresh histories. New action-progress counts as a report, upstream-refresh as a
snapshot, review in both applicable receipt budgets, every observe as observation,
and each monitor Sample additionally as observation/history. Count LM+TV+SN+deployment
current rows<=100; B/P04 adapter observations and obligations each<=200. Old embedded
limits still apply independently. Protocol sample caps cannot override aggregate
budgets. No hidden uncounted kind or deduplication of serialized history.

Construction, append, save and import preflight all budgets and replay in a detached
candidate. Rejection preserves active record, selection and all drafts. A valid
schema6 may have insufficient room; explain the exceeded budget and keep immutable
preview, never drop history or increase old limits. Do not promise all valid6 fits.
Schemas1–6 open only as historical previews; explicit Continue qualified6 creates
an empty7 with new owner, no fabricated plan/check/receipt. A writable7 reopen appends
reopen and requires a fresh cycle/current observations (historical LM11 is retained); if no budget, preview only.

Independent drafts: plan, cycle, review/action, progress, observation, issue,
correction/resolution and import. Submission clears only its own draft; selection
changes and failed imports preserve all others. Save/export/continue requires explicit
record or discard of pending edits. History panels retain original facts while
new observation editors have blank collection time and no inherited result.
Escape all text in UI/HTML; wrap long IDs; show intended/actual placement, original
start history, qualified-versus-actual actions, all reports, gaps/failures/uncertainty,
origins, issues and stale rows. No populated customer data in reusable artifacts.

## Required acceptance scenarios

These are required implementation checks for **both standalone and SHE**.
The original design task performed no execution. The implementation passed local
synthetic and native VS Code acceptance on 21 November 2026. Native interaction,
readable HTML reports and independently replayed JSON/HTML exports complement
the offline tests; no live OLVM operation is established by these results.

| Scenario | Expected result |
| --- | --- |
| Source is either host; qualified move | Actual peer placement, unchanged boot, preserved original creation/start, fresh destination checks; no fabricated restart. SHE Engine remains separate and available. |
| Guest reboots or disappears | Actual outcome visible; continuity/LM12 fails even if later running and reachable. |
| Missing/expired/unknown prerequisite or capacity/CPU/device incompatibility | Review blocked; actual unreviewed action still recordable but unqualified. |
| Wrong VM/host/disk/profile/endpoint or stale peer evidence | No name-based matching or reuse of other-host evidence; affected checks fail/stale. |
| Baseline refresh and destination probes | No circular LM04 or LM12 gate; exact probe scopes/receipts required, every endpoint independent. |
| Ongoing → delayed complete | One execution; same-operation attribution; old partial observations remain unqualified; new postchecks required. |
| Partial source → completed peer | Start T1 on H1, VM V/boot B/task M. Partial at T2: returned `{native_operation_id:M, vm_id:V, host_id:null, boot_id:B}`, placement Effect V→H1 observed T2. Matched succeeded final at T4: same V/B/M, returned host H2 at terminal end T3, Effect V→H2 effective T3. Prior H1 effect remains; no identity conflict. New destination cycle and independent LM06/guest evidence still required. A final H3, changed V/B/M, or conflicting H1/H2 end-at-T3 assertions blocks qualification. |
| Failed/cancelled/stalled/uncertain move | Preserve effects and unknown placement; no assumed rollback, retry or reverse review. |
| Valid late report versus expired receipt at start | First retains historical qualification; second remains unqualified despite actual success. |
| Equal-time, unknown-time and late upstream changes | Affected starts disqualified; current facts stale; unrelated history preserved. |
| Duplicate or conflicting reports | Duplicates corroborate; contradictions block and remain visible. No last-row-wins. |
| Sampling loss versus missing coverage | Losses reported as sampled interruptions; missing/uncertain window blocks continuity; no zero-downtime inference. |
| Console disconnect with guest observation intact | Console event retained independently; does not itself prove reboot or application outage. |
| Probe failure/correction/recheck | Narrow explicit recovery only; new qualified probe and artifact; original outcome retained. |
| Save/import/reopen | Strict shapes/refs/chronology, original timestamps, stale current evidence, no automatic replay of native action. |
| Owner collision, forward ref, unknown kind, future time, over-budget tree | Transactional rejection; old schemas unchanged, every repeated snapshot/sample counted. |
| Synthetic issue in otherwise real history | Whole record remains Practice only across export/reopen. |
| Independent drafts and long escaped text | Unrelated draft survives submission/import failure; history and new forms distinct; export readable. |
| Fresh envelope after prior attempt | Does not reset lineage attempt limit; disclose external-history verification limits. |

The notebook integrates this migration segment after the accepted template/VM work.
Planned host maintenance remains a separately approved design awaiting implementation.
Customer handoff/scripts and real deployment validation remain deferred/TBD.
