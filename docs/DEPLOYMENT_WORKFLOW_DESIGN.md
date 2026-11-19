# Deployment workflow and evidence design

19 November 2026 · Approved design baseline · Implemented; local synthetic validation recorded

This designs the notebook conversation around the [native deployment walkthrough](NATIVE_DEPLOYMENT.md). It extends the supplied-evidence experience without adding host connections or execution. The administrator performs native actions and records observations; the SC qualifies variations and facilitates support. Existing A/B behavior remains the accepted baseline. This design does not itself change runtime behavior or claim live deployment validation.

## Scope and implementation boundary

The bounded outcome is the intended Manager and cluster verified, with host01 and host02 enrolled and operational. For SHE, verify the Engine VM, both participants and each host's effective Engine-storage access. VM-data, VM networks, templates, test workloads, migration, maintenance and scripts remain visible later requirements.

The current [B implementation](../notebooks/preparation_model.py) already records native action outcomes and lifecycle effects. Its [strict schema 3 reader](../notebooks/preparation_records.py) accepts fixed fields and known stage/check/source bindings. P02 contains some Engine/cluster/host facts; the linked [deployment model](../notebooks/deployment_model.py) now adds the independent verification set, typed object identities and deployment issue bindings. The [schema 4 reader](../notebooks/deployment_records.py) handles these additions separately; writing them into schema 3 would still make an invalid record.

Three approaches were assessed as editorial design choices:

| Approach | Consequence |
| --- | --- |
| Put all deployment facts in B action `details` | Preserves current schema, but cannot reliably validate independent postconditions, stale identities or per-host completion. Suitable only for current manual notes. |
| Redefine B as the complete deployment checkpoint | Conflates readiness with post-action verification and risks requiring created objects before their creation. Rejected. |
| Add a linked deployment-verification layer | Retains B gates and receipts while adding explicit outcomes and postconditions. Approved and implemented with schema 4 and explicit historical compatibility. |

No new topology interview is needed. Reuse the plan, original A/precheck receipts, current A dependencies, source qualifications and existing B stages. Refer to the later layer as **Deploy and verify** in the customer UI; internal schema/step IDs belong in record details.

## Conversation and stage sequence

1. **Review the next change.** Show the selected topology, exact target, current B stage, blocking qualifications and native procedure card. Readiness must be current for that action, not an overall B storage-complete result.
2. **Prepare your action record.** Preserve the passing B review with plan/profile/source/rule revisions and actual review time. Confirm the planned target, required access and non-secret choices. Explain changes and recovery access before the administrator leaves the notebook.
3. **Record what happened.** Enter actual start/end times, result and observed identities. Never issue a target command or auto-open an operational reference. Failed, partial or uncertain outcomes remain useful records and block dependent work.
4. **Verify the result.** Collect only the postconditions now due. Show planned versus observed identities, independent host evidence and explicit pending obligations. The native outcome and verification outcome remain separate.
5. **Investigate discrepancies.** Preserve original evidence, append corrections and require fresh rechecks. The procedure card links to its failure branch; a button cannot turn a comment into resolution.
6. **Continue or save.** A verified Engine permits the next named host's B readiness review. Later stages require both hosts. Save incomplete work with visible gaps; reopen as historical/stale until a new cycle and current evidence are supplied.

| Design step ID | Entry and native action | Postconditions required before its handoff |
| --- | --- | --- |
| D01 `standalone-setup` | Current B `engine-deploy` for dedicated Engine; administrator follows setup card. | D03 Engine verification and intended cluster binding. Host01 and host02 remain unenrolled. |
| D02 `first-she` | Current B `she-first-deploy` for host01; administrator follows first-host card. | D03 plus bootstrap host01 identity/status and due Engine-domain creation/access evidence. Do not create a second host-enroll event for host01. |
| D03 `engine-verify` | A reported setup result; observation-only step on the Engine/portal. | Verified endpoint, build/service, trust/authentication, cluster/CPU/compatibility and current dependency reconciliation. A partial/uncertain setup never becomes complete merely through login. |
| D03P `placement-configure` (conditional) | E01 Engine verification current; planned new data center/cluster and qualified placement choices reviewed. Administrator creates only those intended objects. No action if matching existing placement is selected. | Record actual configuration outcome/object IDs; invalidate E02 and affected B enrollment reviews, then collect fresh E02 and current dependencies. This new action type is specified here; it is not an existing B action. |
| D04 `host-enroll` | D03 current; B `host-enroll` for the named pending host. Standalone repeats for each host; SHE uses additional-SHE host02. | Correct host identity, cluster, enrollment result, operational state, installed platform/agents and management connectivity. Additional SHE also owes existing-domain detection/access and intended role. |
| D05 `she-participation` | Both SHE host records and their Engine-storage evidence; read-only native status observations. | Coherent current view of one Engine VM, both intended participants and matching Engine storage. Not failover acceptance. |
| D06 `deployment-review` | All applicable current verification rows; no unresolved deployment issue. | Bounded deployment segment complete, with later PoC obligations explicitly pending. |

These D IDs identify the approved workflow; E01–E05 are implemented independent checks and E06 is their derived review. They are not new B stages. Standalone has no D02/D05; its two hosts have independent D04 records. For SHE, D03/E01 bind to the existing stable plan target `engine-vm` and its `fqdn`, plus the host01 deployment attempt; no new node or invented plan field is needed. The B `engine_fqdn` observation field is separate from that planned target. Standalone uses target `engine`.

D03 first verifies the Engine, then observes existing placement. If a new object is required, branch to D03P and return to D03/E02 for postchecks before D04. The D03P pre-action review preserves current E01, planned object choices, applicable current A/B dependencies and the qualified CPU/network/security/compatibility profile. Missing or conflicting prerequisites block creation. Record actual times, operator, effects and resulting IDs; failed/partial/uncertain creation blocks enrollment. Do not map this write to `engine-deploy` or fabricate a B action. The deployment journal retains its receipt and actual outcome separately from B actions. No rename, move or compatibility upgrade is implied.

## Minimal typed evidence

Every observation includes a unique ID; D step/check and subject; action/receipt reference; plan/profile/source/rule snapshot; actual observation, supplied and interpreted times; cycle; observation location/method; origin; outcome; reviewer; rationale; and optional issue reference. Required unavailable facts remain unknown. Do not store credentials or inline answer files. Object IDs/addresses are operational data, not reusable examples.

| Evidence group | Required planned-versus-observed fields | Interpretation |
| --- | --- | --- |
| E01 Engine | FQDN/address; standalone-node or Engine-VM identity; actual Engine build and OS; service state; authenticated portal endpoint and authentication mode; certificate/CA identity and trusted verification method. | All agree with the qualified profile and intended endpoint. A service process, login page, or successful authentication alone is insufficient. |
| E02 placement | Data-center/cluster IDs and names; CPU architecture/baseline; compatibility; management-network binding; actual data-center state and reason for a deferred state. | Identity/configuration must match. A standalone Uninitialized data center can be a documented storage-pending condition, never an overall operational pass. |
| E03 host | Stable planned host ID and observed Manager host ID; FQDN/address; actual OS/running kernel/builds; cluster ID; enrollment event; status and management path observations. | Evaluate host01 and host02 independently. Missing, duplicate or mismatched identity blocks even if another host is Up. |
| E04 SHE Engine storage | Engine VM/domain IDs; resource/export or target/LUN identity; native creation/detection event; each host's B P04 prepare/access observation references and qualified path policy. | First creation differs from additional-host detection. Current effective access must be demonstrated on both hosts. Never create a substitute domain to satisfy a mismatch. |
| E05 SHE participation | Reporting host; reported participant IDs; freshness; Engine owner/VM/health; maintenance states; observed role and supporting status evidence. | Correlate both views with Engine/host/domain identities. The non-owner need not report a local running VM. Unknown/stale/conflicting evidence blocks. No fixed score or failover promise. |
| E06 handoff | Applicable E01–E05 results; open issues; pending VM-data/network/workload/migration/maintenance/script deliverables; administrator/SC review attribution. | Computed from current evidence, not a user “PoC complete” checkbox. |

Native interpretation comes from the [walkthrough](NATIVE_DEPLOYMENT.md), with its dated primary-source catalog. E01–E06 and their aggregate rules are approved project acceptance rules, not Oracle product certification. No stored PASS or declared success overrides conflicting fields or source qualifications.

## Receipts, event timing and invalidation

Preserve immutable A and precheck receipts; current dependencies remain separate. Before the external action, capture an immutable B stage review containing every required observation ID, qualified snapshot, assessment time, expiry and unresolved-obligation summary. At action start, that receipt must still apply to the exact target and unchanged facts. Capture actual action facts even if the administrator returns after the cycle expires.

A reported completed action is historical fact, not current readiness. If its prerequisite receipt was missing, expired before start or bound to another plan, retain the report as **unqualified action** and block handoff pending investigation. If completion was valid but later observations expired, preserve completion and mark verification stale. Do not falsify a failed/partial outcome just to fit a current UI guard.

The preserved `PreparationSession.record_action` API checks the current summary when recording a completed action and invalidates B afterward. The new deployment layer separately persists pre-action reviews and qualifies them at the actual action start. Qualified completed outcomes retain original prerequisite references when reflected into B lifecycle history; they do not pass through B's present-time action guard. Current evidence still governs the next handoff. Historical schema 3 meanings remain unchanged, and no external action is replayed. Record actual outcomes through Deploy and verify; do not edit session JSON.

| Change | Current interpretations to invalidate; immutable history retained |
| --- | --- |
| Topology or planned Engine identity | All deployment verification and dependent host/HA/storage bindings; the old environment is historical, not silently reassigned. |
| Engine rebuild, certificate/authentication or cluster identity change | E01/E02 and dependent host/HA conclusions; reconcile existing membership before any further action. |
| Host-specific platform/network/enrollment change | That host's E03 and dependent E04/E05; shared changes invalidate both. Retain prior host01 evidence when only host02 is re-observed, but do not imply it became fresh. |
| Shared storage/domain/path or policy change | Both hosts' affected P04 and E04/E05. Domain identity change requires lifecycle investigation, not automatic reattachment. |
| Source/rule qualification change | All affected receipts/interpretations; same calendar date is not the same revision. Old receipts remain evidence of the earlier review only. |
| Save/reopen, expiry or clock ambiguity | Require a new current cycle and fresh affected observations. Reopening, rereading or editing expiry cannot refresh collection time or lower an invalidation boundary. |

Actual change time, observation time and record-entry time are distinct. Required postconditions must postdate their action/change. Evidence entry alone must not invent a physical change after the just-collected observation. Future/reversed/missing-timezone timestamps block. Preserved history is never rewritten to satisfy a newer cycle.

Receipt qualification uses effective change times, including changes reconciled after the action started. A change at or before the start disqualifies the earlier receipt; a later change preserves the valid-at-start outcome while requiring fresh current verification. Unchanged reconciliation or recollection does not invent a change. If a batch contains revisions whose earlier timing cannot be established, preserve the actual outcome as unqualified instead of assuming the last recorded change was the only one. Repeated invalidations propagate even at equal timestamps, as do relevant B and current A cycle/revision changes; original observations remain historical evidence.

SHE first deployment makes host01 Engine-storage obligations due; additional-SHE enrollment makes host02's due. VM-data remains pending until its own attachment. Evaluate the applicable Engine-storage rows independently without calling B's all-resource `host-storage-complete` stage passed. A known failure is not “not due yet.”

## Issue handling and completion labels

Extend the [B issue contract](CHECKPOINT_B_DESIGN.md#issue-correction-and-recheck-record) to bind E01–E06/D steps as well as existing B observations. Keep expected/observed facts, impact, owner, source/support reference, actual correction attempts and fresh recheck links. A deployment issue may invalidate related B readiness; display that dependency rather than creating two unconnected issue histories.

Use the same transitions: Open → Investigating → Correction recorded → Awaiting recheck → Resolved. Each correction keeps its actual target, times, outcome and changed dependencies. Failed attempts remain. Resolution requires current passing evidence for every affected required binding; repeat resolution is idempotent. Later staleness reopens the current verification requirement without erasing its historical resolution.

Customer labels distinguish **Action not performed**, **Action failed/partial/uncertain**, **Verification incomplete**, **Blocked**, **Stale**, and **Deployment segment verified — administrator-supplied evidence**. A wholly synthetic record says **Practice only**; any mixed provenance prevents a real readiness/completion claim. Aggregate provenance includes historical actions, receipts, issues and corrections, not just active rows.

The final review shows the selected architecture, actual Engine/cluster/host bindings, due checks, independent host/storage rows, action history, unresolved/resolved issues and remaining PoC work. The administrator can save a truthful incomplete result. No direct-host controls, credential fields, automatic remediation or generated installation script appear in this phase.

## Persistence and compatibility

The implementation uses a new schema 4 envelope, preserving schema 3's fixed contract. It contains the preserved valid B record plus a `deployment` group for the D/E observations, immutable pre-action reviews, typed identity/choice snapshots, action reports, issue links/history and current cycle/invalidation metadata. Historical B records and their original source/rule meanings remain intact.

Import rules:

- Schema 1 stays historical preview; schema 2 stays historical A. Schema 3 opens as historical B; explicit continuation creates empty deployment fields and a new cycle. It cannot invent E01–E06 or certified prior readiness. Existing B events can be referenced as historical receipts, not upgraded into a missing pre-action review.
- Validate the candidate completely before replacing active work. Preserve existing session/drafts on error. Reject unknown shapes/enums/source revisions, duplicate IDs/keys, nonfinite numbers, invalid timing, unsupported topology/role/subject combinations, dangling/cyclic references, and cross-record or cross-host bindings. Recompute applicability/status; never trust stored aggregates.
- Retain a 4 MiB serialized UTF-8 ceiling and depth 24 for the entire envelope. Limits across embedded B plus deployment: 200 current A, 200 current P and 100 current E observations; 1,000 historical observations; 100 snapshots; 500 action/receipt events combined; 200 issues with 500 transitions total; 200 obligations. IDs/times remain at most 100 characters; ordinary text remains bounded at 2,000 unless an existing smaller bound applies. Validate expanded/escaped serialized size before writing. Reaching a bound stops mutation without silently dropping history.
- The current B reader must continue rejecting schema 4. Do not export a misleading “downgraded” schema 3 with deployment proof removed. A separately labeled historical B-only export may be offered later; it cannot claim deployment completeness.
- Saving creates a new local record. Export static escaped HTML with readable tables and wrapping long IDs/references; no scripts, remote assets or automatic opening of evidence references. Mark observation/assessment times and historical status prominently. Operational files remain outside the shareable repository.

The schema 4 implementation stores the initial valid B record and an append-only deployment journal. Validated replay derives current B, reviews, outcomes, observations, issues and cycle state; saved aggregate results are never trusted. The implementation and its offline/native validation are summarized in the [README](../README.md#deploy-and-verify). The schema 3 importer retains its original contract.

Within schema 4, embedded preparation and evidence timestamps cannot postdate their containing initial record or reconciliation event. Referenced snapshots must already exist when an observation, action or issue transition relies on them. Future verification-cycle expiry is permitted. These additional chronology checks apply to schema 4 construction and replay; they do not change historical schema 3 validation.

## Synthetic acceptance scenarios

These are the approved design acceptance scenarios. The [validation record](../README.md#deploy-and-verify) distinguishes offline tests, direct native entries, fixture-assisted native exercises and human report review; none establishes live OLVM readiness.

| Scenario | Required result |
| --- | --- |
| Standalone with qualified synthetic OL8 baseline | D01/D03 then two separate D04 results; no SHE E04/E05; Practice only; VM-data and subsequent PoC work still pending. |
| Same-major SHE practice path | D02 supplies bootstrap event; no duplicate host01 enrollment; host02 uses existing domain; both Engine-storage bindings and one Engine VM owner verified. |
| First SHE versus additional-host storage | First-creation freshness evidence remains historical; additional-host detection cannot demand a new empty domain or accept a different resource. |
| One Up host; wrong second host/cluster | Identity mismatch blocks even with recorded success; no copied peer result. |
| Owner reports healthy; peer reports no local Engine VM | Accept only if current reports consistently identify one healthy owner and both intended participants; no two-Up requirement. |
| Uninitialized standalone data center before storage | Retain named pending-storage condition; allow bounded Engine/host review, never claim operational data center or overall PoC. |
| Setup claims completion but TLS/login/service wrong | E01 fails or blocks; subsequent host action is withheld. Preserve the action report. |
| Conditional new placement versus existing matching placement | Creation uses D03P with its own receipt/outcome, invalidates affected E02/B reviews and requires fresh postchecks; reuse performs no write. Partial creation blocks enrollment. |
| Action returns after expiry | Retain actual outcome; valid-at-start receipt does not supply fresh postconditions. Missing/invalid-at-start receipt yields an unqualified action, not fabricated failure/success proof. |
| Failure, correction, fresh recheck, then re-open | History remains immutable; resolution needs fresh bound evidence; reopen stale; repeated resolve adds no duplicate transition. |
| FQDN/domain/cluster/source change | Invalidate dependent results; old receipts cannot silently match new identities. |
| Schema 1/2/3 import; malformed schema 4 | Historical preview/explicit empty continuation only; bad imports preserve active work and drafts. Test limits, references, chronology and mixed provenance. |
| Save/restart/export with long identifiers | Exact round-trip history; fresh-cycle requirement; readable wrapped tables and escaped content. Source notebook remains cleared. |

## Open qualifications and next boundary

The walkthrough's version/security/storage conflicts remain explicit stops. The simple setup choices, new verification layer and schema 4 were approved on 19 November 2026. The implementation reconciles pre-action receipt timing, deployment issue bindings and preserved B lifecycle behavior; local synthetic validation is recorded in the README. The corrected notebook experience was accepted on 19 November 2026 for this bounded local synthetic scope. Live pilot execution, script design/implementation and later PoC administration remain separate work.
