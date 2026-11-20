# Storage and VM networking notebook design

19 November 2026 design approval · 20 November 2026 implementation and bounded local synthetic acceptance

This design extends the accepted [deployment experience](DEPLOYMENT_WORKFLOW_DESIGN.md) with the [native storage and networking walkthrough](NATIVE_STORAGE_NETWORKING.md). It covers a dedicated standalone Engine with two hosts and two-host SHE. The administrator performs native actions and supplies observations; the notebook neither connects to targets nor executes commands. The existing schema 4 implementation remains unchanged.

## Outcome and boundary

The approved completion label is **VM-data and host VM-network checks satisfied — supplied evidence**. Require the intended active data domain, independent effective access from both hosts, intended network/profile/cluster associations, synchronized and persistent host mappings, preserved management connectivity and current upstream dependencies. Synthetic evidence yields **Practice only**; mixed origins cannot establish real completion.

Keep template import, test-VM creation, guest addressing/DNS/connectivity, VM I/O, live migration, planned maintenance demonstration and required scripts visibly pending. Network-procedure maintenance is a separately qualified prerequisite, not completion of the later demonstration. SHE retains independent Engine-domain and participant obligations.

## Administrator interaction

1. **Continue deployment:** select the current deployment record and review exact Engine, data-center, cluster and both host identities. An unresolved upstream edit blocks review until explicitly reconciled. Historical records may be inspected without replacing active work.
2. **Plan storage and networks:** carry forward existing assignments. Ask only for missing intent or bindings: new versus matching existing objects, VM-data protocol/resource, selected operation host, network/profile and each host mapping. Show discovered/supplied inventory beside the plan; never silently choose protocol, VLAN, addressing or bonding.
3. **Review the next native action:** show purpose, target, affected dependencies, source/build qualifications, expected result, stop and recovery access. Display a prerequisite receipt with issue/expiry time and evidence revision. It is a review record, not execution authorization or a connection to OLVM.
4. **Record the actual outcome:** enter actual start/end, completed/partial/failed/unknown outcome, returned identifiers and observed effects. Record late and unqualified outcomes honestly. Do not erase a failed action or create an action for a read-only refresh.
5. **Verify:** collect domain and independent host observations, then network/profile and independent host mappings. Display expected versus observed values, method, collection time, provenance and outstanding evidence. One host's success never updates the other host's time or result.
6. **Investigate and recheck:** open a bound issue, preserve the failure, record correction attempts, and link fresh rechecks. Only successful current rechecks can resolve it. Recovery must be qualified before a further mutation.
7. **Review and files:** show readiness by object and host, stale reasons, actual actions versus qualified actions, unresolved qualifications and later obligations. Save an immutable-history JSON record and escaped HTML; customer-specific files stay outside source control. Save/export requires applying or explicitly discarding unfinished drafts.

## Identity and plan contract

All bindings use opaque IDs plus human-readable labels. Labels are never identity. Carry forward upstream target/resource IDs; replacing a host, Engine, domain backing resource or topology creates a new revision and invalidates the affected dependency closure.

| Plan object | Required fields and consistency |
| --- | --- |
| Base | Topology; Engine/data-center/cluster IDs; host01/host02 target IDs and FQDNs; upstream record ID and revision digest; exact software qualification references |
| VM-data | Existing resource ID; protocol; intended domain name and observed domain ID when known; data-center ID; execution host; allocation/ownership reference; protocol identity below |
| Protocol identity | NFS server/export; iSCSI portal set, target IQN and stable LUN IDs; FC stable LUN IDs and each host HBA/assignment references. No credentials. Reject duplicates, overlapping allocations and contradictory protocol fields. SHE target separation must be explicit. |
| Logical network | Stable local plan ID and eventual observed network ID; data-center/cluster IDs; VM role; VLAN integer or explicit untagged; MTU; required/default-route choices; physical-switch qualification reference |
| Profile | Intended/observed profile ID, associated network ID and qualified policy reference; distinguish existing inspection from creation |
| Host mapping | Host ID, network plan ID, physical NIC or bond ID, bond members/mode if applicable, VLAN/MTU, addressing policy, management dependencies, persistence and synchronization requirements |
| Recovery | Per-host console access observation and time, recovery owner/procedure reference; maintenance qualification where required, including SHE Engine placement/capacity dependencies |

Plan IDs and observed IDs are separate until reconciled. An observation with a different ID fails; it must not silently rebind the plan. Duplicate domain events or host/network mappings are rejected. Secret fields are not accepted; references point to approved external evidence locations.

## Native actions and receipts

The approved action catalog is `domain-create`, `domain-attach`, `domain-activate`, `network-define`, `cluster-network-assign`, `profile-configure`, `host-network-apply`, `host-network-sync`, and `host-network-persist`. Actions other than the documented new-domain route require a qualified build/state-specific procedure. Existing matching configuration can be verified without a fabricated creation action. A real native combined operation remains one event with multiple observed effects.

Each action binds an ID, type, plan revision, targets/resources, procedure/source qualification, operator, origin, actual start/end, supplied-at time, outcome, details and optional receipt ID. Origins use the existing accepted provenance vocabulary; unsupported values are rejected. Domain actions also bind execution host and observed domain ID; host-network actions bind exactly one host/mapping. Effects record `created`, `attached`, `active` or network changes as **observed**, **not observed**, or **unknown**, with actual effect times and external evidence references; they are operator-reported effects, not passing postchecks or independent invented operator actions. Later observation events reference the earlier action ID, avoiding a forward-reference cycle. Any previously recorded observation referenced by an action must already exist and remain separately attributable. Creation alone cannot count as attachment or activation.

A receipt binds its issue/expiry, exact next action/targets, plan and upstream generations, observation IDs, source/ruleset revision and applicable qualification decisions. Qualification is evaluated at actual action start: receipt issued no later than start, start before expiry, evidence current and prerequisite state valid then. End must not precede start; reported time must not precede end. Expiry during a legitimately started action does not rewrite its history, but postconditions still require fresh evidence. No receipt can be minted retrospectively to qualify a completed action.

Late reports preserve completed/failed/partial/unknown outcomes independently from qualification. Missing/expired receipts, earlier effective prerequisite changes or ambiguous change timing yield **unqualified actual outcome**. They cannot unlock an action-derived prerequisite by assertion. Resolve through qualified recovery or independently verified existing-state continuation, with explicit provenance, without backdating a receipt.

### Action-specific prerequisite gates

Receipts evaluate the chosen action's prerequisites, never require its own future postconditions. Upstream A/B/deployment dependencies must be current; retain the accepted standalone pending-VM-data placement allowance only until actual attachment, rather than blocking the first domain action on an initialized data center.

| Next action | Additional prerequisites; postconditions owed afterward |
| --- | --- |
| New domain | Existing B storage-attach preparation gate for both intended hosts, exact unused/authorized assignment and protocol qualification. Managed attachment-created access remains not due; afterward SN01–SN04 and per-host P04 are due. |
| Separate attach/activate or recovery | Specifically qualified current native state/procedure and intended existing domain/resource; do not require the intended resulting attachment/active state before the action. Record known failure/issue and qualified recovery purpose explicitly; afterward verify all affected storage checks. |
| Network/cluster/profile definition | Qualified physical plan and exact intended identities; existing storage/deployment dependencies current. Do not require the new network/profile to already exist; afterward SN05/SN06 are due. |
| Host mapping/sync/persist | SN01–SN03 and SN05/SN06 current; SN04 reviewed with only the explicit transient-state allowance below; both hosts' current storage access, qualified mapping, freshly verified management and console baseline, and actual maintenance/return prerequisites where applicable. For host02, host01's latest mapping/postconditions must pass first. Afterward the affected SN07/SN08 and SN09/SN10 are due. |

For this action review only, SN04 may carry a named transient exception for the affected host's qualified maintenance state or the specifically identified new Required network awaiting its first mapping. This is not an SN04 pass or segment completion. Record the exact state/cause, affected host(s), approved sequence and expected exit condition. All other placement failures block. Verify management, console, storage and necessary peer capacity/Engine availability despite the transient state; if those cannot be established, stop. Where assigning Required would disrupt the peer, qualify staged assignment or a supported availability-preserving sequence before proceeding. Fresh operational return, synchronization, persistence and management/storage postchecks are mandatory before host02 changes and at completion.

A qualified correction can review an action despite its explicitly bound failed/stale postcheck; it cannot waive unrelated prerequisites, identity/ownership uncertainty or management/recovery access. Source qualifications and maintenance facts include observed state, time, origin and evidence reference, not a reviewer checkbox alone. Actual maintenance changes remain externally performed and recorded by reference; no new maintenance demonstration or execution control is introduced.

## Evidence matrix

These are approved project checks, not vendor check IDs. Every row carries observed-at/supplied-at, cycle/generation, source/method, expected/observed values, origin, reviewer and rationale. Methods must be qualified for the installed build; unavailable effective-access evidence remains missing or blocked rather than guessed.

| ID | Binding and observations | Pass boundary / dependencies |
| --- | --- | --- |
| SN01 | VM-data resource and domain: ownership/allocation, exact backing identity, Data function, protocol, domain/DC IDs, operation outcome and task state | Match plan, no overlap or unresolved native failure; domain attached and active in intended DC. Separate operation from current state. |
| SN02 | host01 + VM-data: managed domain/device/export association, effective connection, authorization and qualified paths | Current independent P04 prepare/access evidence and intended binding; active domain alone insufficient. |
| SN03 | host02 + VM-data: same fields, independently collected | Same standard as SN02; peer evidence cannot substitute. |
| SN04 | Data center/cluster/hosts after storage: actual state and outstanding conditions | Required operational placement state; earlier pending-storage allowance expires after attachment. SHE Engine-domain and participants remain current. |
| SN05 | Logical network + cluster: observed IDs, VM role, VLAN/MTU, Attach/Required/default-route choices | Match qualified plan and cluster association. A defined but unattached network fails. |
| SN06 | vNIC profile: observed profile/network IDs and relevant policy | Correct association and qualified intended settings; name alone insufficient. |
| SN07 | host01 mapping: actual NIC/bond membership/mode, VLAN/MTU, addressing, synchronized and saved state | Match intended host/network, persistence verified, host operational and current recovery prerequisite. A successful dialog is not effective evidence. |
| SN08 | host02 mapping: same fields independently | Same standard as SN07; no peer timestamp renewal. |
| SN09 | host01 management and storage after mapping: trusted Engine reachability, actual route/interface identity, current storage access | Preserve planned management path and both applicable storage roles; observed after the latest affecting action. |
| SN10 | host02 management and storage after mapping: same fields independently | Same standard as SN09; missing Engine/console path blocks further change. |

Guest connectivity and migration are explicit **Later — not verified** obligations, excluded from this segment's denominator but never displayed as passed. P04 access can be **Not due yet** only before its creating event under existing B semantics; known failure is never deferred. Segment checks use **Pass**, **Fail**, **Blocked**, **Missing**, or **Stale**. Fail is a known mismatch; blocked names an unresolved qualification/dependency; missing lacks evidence; stale retains previously collected evidence invalidated by time/cycle/revision. Show all reasons rather than hiding a known failure behind another status. Completion requires every applicable segment check passing and no unresolved blocking issue.

## B and deployment integration

The current B implementation recognizes one shared `storage-attach` action for a VM-data resource; effective access is independently owed by each host. The deployment schema 4 action catalog is fixed and does not accept the new actions above. Do not insert schema 5 events into a schema 4 journal or duplicate a domain operation per host.

The approved schema 5 design uses an immutable schema 4 seed and a separate extension journal. On replay, a **derived preparation view** overlays qualified attachment facts and newly collected P04 observations without altering the seed. One projection key is `(extension action ID, resource ID, domain ID)`; duplicate keys are rejected. A completed, qualified domain action with observed intended attachment supplies one shared attachment fact. It does not supply access observations, activation success or a successful domain check. Failed/partial/unknown actions expose due obligations and failures without a completed attachment fact, consistent with attempted B attachment semantics. Activation alone cannot attach an unknown domain.

For a preexisting domain, an explicit `existing-state` event binds fresh SN01 and per-host P04 evidence plus qualification/provenance. The schema 5 overlay can recognize this existing attachment without fabricating a historical B action; this is a new adapter rule, not a change to historical schema 3 interpretation. Collect raw bound P04 observations first without treating them as passing. In a detached candidate, provisionally apply the existing-attachment fact, then evaluate SN01 and both hosts' P04 preparation/access requirements atomically. Commit that fact only if all pass; otherwise retain the raw observations and failed attempt without an attachment qualification. This avoids requiring an attachment-qualified P04 result before attachment can be recognized. The UI must identify **verified existing state**, not **qualified native action**. Unqualified recorded mutations must be resolved by an issue and this explicit fresh-state route or a qualified recovery; never silently promoted.

The adapter must evaluate existing P04 preparation/access requirements and host-storage completion using shared attachment facts and independent host evidence. It cannot directly append unsupported fields or fake events to `PreparationSession`. Persist raw extension facts, not the derived view. On import replay them using the exact schema 5 ruleset. Export back to schema 3/4 is unsupported; retain original historical records separately. Re-evaluate placement without the pre-storage allowance once attachment is observed, regardless of whether the action was qualified.

## Schema 5 persistence and replay

New envelope keys are exactly `schema`, `record_id`, `created_at`, `base`, and `storage_networking`. `schema` is integer 5. `base` is a complete strict schema 4 record. `storage_networking` contains exactly `ruleset`, `sources`, and `events`. The implementation pins its extension ruleset and source revision in `storage_network_catalog.py`; unknown revisions are rejected.

Every extension event has exactly `id`, `sequence`, `kind`, `at`, `origin`, and `payload`. For every kind, including issue/correction/resolve and administrative lifecycle events, `origin` is required and must be exactly `synthetic` or `administrator-supplied`, matching the accepted schema 4 vocabulary. Missing or unsupported origin is rejected; it is never inferred from the seed or current UI mode. IDs are globally unique; sequence is a strictly increasing integer starting at 1 and determines equal-time order. `at` is ingestion time, nondecreasing and no later than import time. Payloads are discriminated by kind and reject unknown fields. Origin mentioned in the action, observation, cycle or existing-state descriptions denotes this common event field, not a second payload field. Payload-level `origin`, `provenance` or aggregate labels are forbidden redundant fields and rejected even if matching; no conflict-precedence rule exists. Nested schema 4 snapshots retain their own validated origins unchanged. Approved payload contracts:

| Kind | Required payload / replay effect |
| --- | --- |
| `plan` | Full typed plan above, revision, previous revision or null, effective-at, reason; monotonic revision and dependency invalidation |
| `base-reconcile` | Complete replacement schema 4 snapshot, previous digest, new digest, effective change times/revision map, rationale; preserve earlier snapshots in journal and validate with existing schema 4 rules |
| `cycle` | Cycle ID, name, start, expiry, reason; start <= event time < expiry, bounded by upstream qualified horizon; increments evidence generation without renewing observations |
| `review` | Immutable receipt fields above; all referenced evidence must exist at review time |
| `action` | Native outcome fields above; references an existing plan and optional prior receipt; preserve actual and reporting chronology |
| `observe` | Check ID, object/host/resource bindings, typed expected/observed fields from matrix, times, cycle/generations, method/reviewer/rationale; references actual action when relevant |
| `existing-state` | Resource/domain IDs, plan revision, qualification reference, fresh SN01/P04 references, rationale; explicit existing-state adapter, no native action synthesized |
| `invalidate` | Affected bindings, effective-at, reason and prior generation; increment generation even at equal timestamps |
| `issue` | Issue ID, affected bindings/checks, expected/observed condition, impact, owner, opened-at and blocking flag |
| `correction` | Issue ID, actual attempt start/end, outcome/details, optional native action reference; no automatic resolution |
| `resolve` | Issue ID and fresh successful recheck IDs, rationale; reject already-resolved or incomplete/stale references |
| `reopen` | Previous record digest and new cycle ID; preserves history and forces fresh observations |

Before validating the seed or any event, require a valid timezone-bearing outer `created_at` no later than the fixed validation/import time (`created_at <= now`). This independent envelope check also applies when `events` is empty; a future envelope cannot make its future seed valid by supplying a later validation boundary. Equality with now is allowed.

All observation times and action start/end times are no later than their event's ingestion time. Prerequisite references cannot point forward in sequence; post-action observations cannot predate the effect they verify. The initial base is validated with the envelope created_at as the validator's now boundary; its own creation and all embedded facts must be no later than that boundary. The first extension event must be at or after envelope creation. Reconciled base snapshots are validated with the enclosing event time as now, never wall-clock import time, including embedded A/B chronology using the corrected schema 4 validator. Expiry timestamps may legitimately be future; they are not observation times. Verify SHA-256 digests over canonical sorted-key UTF-8 JSON with fixed compact separators; hashes identify bytes/state, not authenticity. Enforce unique record/event/object IDs, reference types, valid timestamp zones, finite scalar values and exact schemas before committing candidate state.

Retain the existing 4 MiB UTF-8 input cap, depth 24, string cap 2,000 characters and current stricter per-field limits. Each embedded base must meet all existing schema 4 limits. Across base snapshots and extension, cap serialized journal events at 2,500, native actions plus receipts at 500, current deployment/segment observations at 100, current A observations at 200, current B/adapter observations at 200, historical observations at 1,000, snapshots plus receipts at 100, issues at 200, correction/resolution transitions at 500 and derived B obligations at 200. Count repeated serialized snapshots toward aggregate historical budgets and the byte cap; a reconciliation does not reset limits. These aggregate schema 5 budgets are approved stricter continuation limits, not a reinterpretation of valid historical records. Reject overflow transactionally; do not prune history silently. Preserve the full original and start a separately qualified continuation when needed.

Parse and replay into a detached candidate, validating every transition and derived dependency. Swap active record only after complete success. A failed import leaves the active record and unsaved form unchanged. Previewing schema 1–4 remains historical; schema 4 can seed an explicitly requested schema 5 draft with an empty extension and no invented evidence. Earlier schemas require their existing explicit continuation path through B/deployment first. Unknown schemas/rules/source revisions are rejected, not coerced. Reopening schema 5 adds a new cycle/reopen event and never refreshes old times. Recompute provenance from immutable history on every replay: union all validated origins in the initial seed, every retained reconciled snapshot, and every extension event, including receipts, issues, corrections, resolutions, invalidations and reopen/cycle events. The derived label is **Synthetic — Practice only** for synthetic-only history, **Mixed — Practice only** when both origins occur, and **Administrator-supplied** only when all retained origins are administrator-supplied. No caller-provided aggregate label is trusted or persisted as authority. An administrator-supplied resolution, later fresh observation, replacement snapshot or new cycle cannot remove an earlier synthetic origin. Per-event labels remain visible alongside the record-wide label in UI, JSON history and HTML exports; synthetic/mixed history blocks a real completion claim even if all current checks pass.

## Invalidation and freshness

Preserve original observations and receipt history. Track both effective change times and monotonically increasing dependency generations, following corrected schema 4 behavior. A late-known change effective before action start invalidates qualification then; a later change stales current checks without rewriting the earlier legitimate receipt. Equal-time revisions invalidate by generation, not timestamp comparison alone. Unknown timing is conservative and cannot establish a prior valid state.

- Topology/Engine/DC/cluster or upstream compatibility changes invalidate the dependent segment and review receipts. Changed host identity invalidates that host plus shared placement/segment completion.
- Domain backing/protocol/ownership changes invalidate SN01–SN04 and affected management/storage checks; no earlier resource's evidence transfers.
- Network/profile/cluster changes invalidate SN05/SN06 and both affected host mappings. A host-only mapping change invalidates that host's mapping, management and storage dependencies; retain the peer's original time, but re-evaluate shared dependencies.
- Every network mutation invalidates affected postconditions at actual start, including failed/partial/canceled changes. Never infer rollback. Loss of management blocks subsequent host changes.
- Freshness requires the current cycle and generation, observation after the latest affecting effect, and the same explicit review horizon used by the upstream qualified session. An absent horizon blocks review. Do not invent a universal operational TTL; receipt expiry may be no later than the earliest dependency expiry.
- Issue resolution requires current checks bound to the corrected identities and observed after the actual correction. Reopening, a new cycle or a comment alone cannot clear failure.

## Implementation acceptance scenarios

These are the implementation acceptance requirements. Local model, import and widget tests cover the bounded supplied-evidence behavior. Both topology paths, direct product entries, fixture-assisted lifecycle checks, main-notebook diagrams, restart/reopen and explicit historical continuation passed native VS Code validation on 20 November 2026. Four initial static reports were manually confirmed readable. The corrected implementation passed 175 tests and focused native revalidation and was accepted on 20 November 2026 for bounded local synthetic use. The [validation record](../README.md#storage-and-vm-networking) distinguishes direct entry from fixture-assisted repetition and retains the supplied-evidence limits.

| Scenario | Required observable result |
| --- | --- |
| Standalone and SHE happy paths | One domain operation; both independent hosts; SHE Engine storage retained; bounded completion and later obligations visible |
| NFS, iSCSI and FC bindings | Wrong export/IQN/LUN, duplicate/overlapping allocation and shared SHE iSCSI target block; no silent protocol switch |
| Domain create without active attachment | Actual outcome preserved; SN01/placement incomplete; no fabricated extra action or per-host creation |
| Host asymmetry | host01 passing and host02 missing/failing remain distinct; rechecking host02 does not renew host01 |
| Preexisting objects | Read-only evidence route creates no native history; wrong observed IDs fail rather than rebinding |
| Network definition without cluster/profile | SN05/SN06 incomplete despite host link Up; differing host VLAN/MTU or unsaved/unsynced mapping fails |
| Management disruption or canceled partial apply | Actual failure retained; dependent storage stale and next host change blocked; no rollback assertion |
| Maintenance/console qualification absent | Native review blocked; SHE Engine displacement unresolved, no bypass by disabling verification |
| Receipt expiry and delayed reporting | Valid-at-start late report preserved; expired-at-start/missing review unqualified; no retrospective receipt |
| Late effective change and equal-time revision | Action qualification and current evidence invalidate correctly; unchanged neighbor remains attributable |
| Future or malformed nested chronology | Transactional rejection preserves active record/draft; future expiry remains permitted |
| Empty-extension envelope chronology | Future created_at is rejected even with an otherwise-valid seed and no events; preserve active record/draft. created_at equal to now or earlier is accepted when all other bounds hold; legitimate future receipt/cycle expiry remains allowed and does not permit future observations. |
| Synthetic issue/correction on administrator-supplied seed | Issue alone or correction alone introduces Mixed — Practice only; administrator-supplied resolution and fresh passing observations cannot erase it. Save/replay/reopen and JSON/HTML export preserve origins and the mixed label; real completion remains blocked. Synthetic-only history remains Practice only. |
| Missing, unsupported or redundant provenance | For every event kind, reject missing/unknown origin and payload origin/provenance/aggregate fields (matching or conflicting); reject malformed nested origins. Transactional rejection preserves active record/draft; valid common origin plus independently validated nested snapshot origins is accepted and aggregated. |
| Failed correction / fresh successful recheck | Failed attempt cannot resolve; only bound fresh passing rechecks resolve once, history retained |
| Save/restart/reopen, limits and historical imports | Same IDs/times/history, new cycle requires evidence; oversize/unknown rules rejected; no loss of draft or unsupported migration |
| HTML and provenance | Escape markup in every user field; wrap long IDs; show timing, qualifiers, issues and per-host status; synthetic/mixed data never real-ready |
| No guest exists | Host-side segment may complete; guest connectivity, VM I/O, migration and maintenance demonstration remain unverified |

Design approval does not authorize target execution. The local notebook implementation retains all source/build/state qualifications. Native synthetic acceptance, script design and live pilot acceptance remain separately reported work.
