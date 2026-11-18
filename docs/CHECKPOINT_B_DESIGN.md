# Checkpoint B notebook design

18 November 2026 · Approved design baseline · Local implementation available

This specifies the customer-run notebook conversation around [native preparation](NATIVE_PREPARATION.md). Checkpoint A and the Checkpoint B stage transitions/schema 3 are implemented in the integrated notebook. See the README for observed local validation and its limits; live deployment remains unverified. Approval retains the source and environment qualifications below. The administrator performs native actions outside the notebook and supplies observations. The SC coaches and helps qualify discrepancies. The notebook does not execute target connections, package operations, deployment, script generation or remediation.

Use the [readiness design](READINESS_DESIGN.md), [checklist](READINESS_CHECKLIST.md), and dated [sources](SOURCES.md#readiness-primary-sources) for the stable R01–R24/P01–P04 meanings. This approved design refines the earlier broad “all P04 before B” wording: some accounts/clients appear during enrollment, and managed connections/effective access appear during native storage attachment. It preserves those obligations while evaluating readiness for a named next action.

## Why B needs separate stages

Oracle's [S05: Prepare a KVM Host / Add a KVM Host](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-manager-install-kvm.html) places the vendor precheck before enrollment, discourages extra packages before enrollment, and states that enrollment installs VDSM and other required packages. Therefore a fresh host must not be blocked from enrollment solely because an enrollment-created account/client is absent. Installing extra packages or inventing accounts to satisfy a notebook gate is not a remedy.

For the first SHE host, [S12: Check host configuration / Install the engine](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-deploy-tasks.html) places precheck before deployment-tool/appliance installation and deployment. The Engine VM and its domain are created during deployment. In contrast, [S20: Install Additional Self-Hosted Engine Hosts](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-add-node.html) adds a prepared host through the existing Manager and detects the existing shared Engine domain. These are different lifecycle states, not interchangeable storage examples.

[S11: Attaching an NFS Data Domain / Attaching an iSCSI Data Domain](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-storage-tasks.html) establishes managed storage connections during attachment; iSCSI discovery/login is in steps 8–9. S12's CLI deployment step 17 likewise collects NFS connection settings or discovers iSCSI targets/LUNs. Therefore full P04 cannot gate the operation that creates its effective-access evidence. The designed `storage-attach` stage covers prerequisites only; native attachment remains a later administrator-run procedure, not implemented here.

```mermaid
flowchart TD
    A[Accepted A baseline and current dependencies] --> E[Standalone: engine-deploy review]
    A --> S[SHE: she-first-deploy review for host01]
    E --> ED[Administrator deploys Engine]
    S --> SD[Administrator deploys first SHE host and Engine]
    ED --> H[host-enroll review for each named host]
    SD --> H
    SD --> EC[Record Engine-storage attachment evidence]
    H --> EN[Administrator enrolls named host]
    EN -->|Resource awaits attachment| T[storage-attach review for pending resource]
    EN -->|Resource already attached| C
    EC --> T
    T --> AT[Administrator performs native storage attachment]
    AT --> C[host-storage-complete review per host and resource]
    C --> ALL{Both hosts and every assigned resource complete?}
    ALL -->|No| P[Show remaining host and resource obligations]
    P --> H
    ALL -->|Yes| L[Later VM and PoC acceptance]
```

Arrows represent tutorial handoffs, not notebook execution. First-SHE deployment and additional-SHE enrollment already attach/detect Engine storage; record that outcome without creating another Engine domain. `storage-attach` applies only to resources awaiting native attachment, such as VM-data. A failed completion check returns to correction/recheck, never automatic reattachment. The pending-host branch applies only to a host not yet enrolled; other gaps return to the appropriate attachment or evidence stage.

## Stage contracts and applicability

The administrator selects **Next action**, **Target host**, **Resource** where applicable, and, for enrollment, **Host role: ordinary KVM / additional SHE**. Only stages consistent with the topology and supplied lifecycle evidence are offered. A saved stage choice or claimed success never proves the prior action occurred.

| Stage ID and displayed result | Required observations now | Visible obligations outside this stage |
| --- | --- | --- |
| `engine-deploy`: Ready for standalone Engine setup | Dedicated Engine identity; qualified P01 package/precheck sequence; P02 prepared local dependencies/security; P03 required pre-install precheck receipt plus current dependency reconciliation. All affected source qualifications resolved. | No live Engine service before setup. P04 is NOT APPLICABLE to this Engine node because it is not a KVM storage consumer. Both hosts' P04 obligations remain pending in the deployment overview. |
| `she-first-deploy`: Ready for initial SHE deployment on named host | P01 host/tool/appliance versions; P02 extraction space and effective local VDSM/KVM directory permissions, current network/security and reserved Engine identity; P03 pre-tool preparation receipt; P04 preparation subset: assigned Engine-resource identity/ownership, configured server/array policy, required infrastructure/reachability and client prerequisites. Both physical hosts retain current required A infrastructure evidence. | Engine VM/service/domain are not required before creation. Deployment-created sessions/connections and effective storage access stay pending until that native operation; other-host and VM-data completion obligations also remain visible. No full P04, two-host failover or VM-data readiness claim. |
| `host-enroll`: Ready to enroll named host | P01 documented host preparation; P02 current Engine identity/build, selected data center/cluster and access path; P03 host pre-enrollment precheck. Current A infrastructure/ownership/policy evidence and every already-required storage prerequisite must hold. | Enrollment-created accounts/clients become due after enrollment. Attachment-created sessions/access become due after the corresponding attachment, not merely after enrollment. Both are **Not due yet**, not PASS or NOT APPLICABLE. Additional SHE names the existing Engine domain and intended HA role; it does not prepare a new empty domain. |
| `storage-attach`: Ready for named native storage attachment | Observed enrollment; current P01/P02 installed clients/accounts, security, Engine/cluster and access needed by the qualified attachment procedure; P03 receipt/current reconciliation; P04 preparation subset for the named host/resource: identity, ownership, effective configured server/array policy, infrastructure and available device/path observations. | The managed session/mount/connection and effective access created by native attachment remain pending. The result authorizes no notebook action and does not establish P04 complete. Each intended host retains its own completion obligations. |
| `host-storage-complete`: Storage checks complete for named host | Observed enrollment/deployment and applicable native attachment outcomes; current P01/P02 state; all P04 identity, managed connection, effective authorization and path observations for every assigned resource on this host. Reconcile prior P03 findings and affected dependencies. | An Up host or successful attachment through another host is insufficient. This is a post-attachment result, never a prerequisite to creating/attaching the domain. Existing domain identity and access are required; VM I/O and broader PoC acceptance remain later. |

First-SHE deployment still stops for missing required pre-action evidence, incorrect assignment, failed reachability, unqualified policy or unavailable required local permissions/clients. Do not defer those prerequisites to make the stage green. Defer only evidence that the documented native operation creates, with its operation and due event recorded. Do not invent manual discovery/login/mount/write actions to satisfy an early gate. Native selection must stop if detected storage does not match the qualified identity/ownership; no approval to erase or use an unknown LUN follows from preparation readiness.

Each P04 obligation has a stable identity `(P04, host, resource, subcheck)` and a computed due stage/event. Subchecks distinguish prepared identity/ownership/policy/client/infrastructure prerequisites from managed connection, effective authorization and current paths after attachment; domain identity applies after creation/attachment. The rule catalog determines timing, never a user “skip” control. An incorrect mapping, ownership conflict or observable required-path failure remains blocking; an absent not-yet-created session does not conceal such failures.

Maintain a deployment-wide obligation register. For SHE it includes host01 and host02 against both `engine-storage` and `vm-data`; for standalone it includes both hosts against `vm-data`. A stage can be ready with future obligations visible, but **P04 complete** requires every required subcheck for its host/resource. Partial progress must not render P04 PASS. **Both-host storage complete** requires both hosts' current completion records against the same qualified resource identities; it is never inferred from a shared assignment or one host's result.

The approved due-stage rules are concrete:

| Host/resource context | P04 subchecks due now | Required later evidence |
| --- | --- | --- |
| First-SHE deployment host / Engine storage | Qualified identity/ownership, configured server/array access policy, infrastructure/reachability, required local client/permissions and available native device/path observations. FC also needs initial new-domain/freshness evidence and correct HBA presentation. | Deployment-created connection/session, effective access/paths and created Engine-domain identity, after that operation. |
| First-SHE deployment host / VM-data | Current A infrastructure/assignment/policy dependencies; other preparation only if the qualified procedure consumes it. | Post-enrollment preparation at `storage-attach`, then managed connection/access/path and domain identity proof after native attachment. |
| Ordinary or additional-SHE host before enrollment / every assigned resource | Current A dependencies and available native observations. No invented enrollment-created account/client proof. | Accounts/clients after enrollment; managed connection/access after the corresponding native attachment. Additional-SHE Engine-domain detection during enrollment supplies an outcome to verify. |
| Enrolled host / resource awaiting attachment | Qualified preparation subset at `storage-attach`; missing known prerequisites block. | All operation-created connection/access/path and domain identity observations after attachment. |
| Enrolled/deployed host / attached resource | All due preparation and effective connection/access/path/identity observations, independently on this host. | No P04 deferral remains for this binding; other host/resource bindings and VM acceptance remain separate. |

For NFS, pre-action evidence includes export policy and identity mapping; the managed mount/connection and effective access are verified after attachment. For iSCSI, pre-action evidence includes portal/target/LUN assignment, initiator policy and required infrastructure; operation-created sessions and device access are verified afterward. FC requires configured/connected HBAs and appropriate presentation before native selection; managed domain access is verified afterward. Their exact expectations follow the qualified protocol manifest. Any timing exception changes the versioned rule and requires review; it is not an editable checkbox.

## Customer interaction

Keep the implemented **Plan**, **Checks**, and **Review and files** structure. Add stage selection and preparation cards within that flow; retain topology choice before its diagram. Show only the selected role/stage's detailed work, with an always-visible remaining-work summary.

1. **Continue from A.** Show the retained A baseline, topology, role/resource identities, source review, origin and cycle. Explain current gaps before offering preparation. Reuse known values; ask only for missing selections or changed facts.
2. **Choose the next action.** Show its target, what must exist now, what will be created later, and the linked native preparation section. Display unresolved source qualifications at the affected step.
3. **Read a preparation card.** Present purpose, target/interface, required access/inputs, native action reference, changes/side effects, expected observations, stop/recovery boundary and evidence to return. No “run on host” button. A recorded action outcome is not a readiness result.
4. **Record observations.** Select P01–P04, target and resource; see planned versus observed values and source-qualified expectations. Enter minimal structured observations, collection time, method, origin, reviewer and rationale; choose **Record and evaluate**.
5. **Review discrepancies.** Show each failed, missing, stale, unknown or unqualified item, correction owner, next evidence required and relevant native-runbook stop point. Never offer blanket PASS, warning suppression or a generic skip.
6. **Review the handoff.** Show the exact ready/not-ready stage, due-check progress, all future obligations and limitations. After the administrator performs the next action, collect its actual outcome before advancing the lifecycle.
7. **Save or export.** Retain the current gap-filled record. Unrecorded edits must first be recorded or explicitly discarded; plan/cycle changes must be applied. Navigation retains drafts and visibly invalidates their interpretations. Neither discard nor save restores an old readiness decision.

Customer headings explain actions in plain language; schema revisions and internal dependency keys belong in record details, not the main tutorial. Source links and a concise “why this is required” explanation remain available at each check.

## Labeled evidence fields

All rows share **Check**, **Next action**, **Target/role**, **Resource**, **Observed from**, **Method/reference**, **Actual observation time and timezone**, **Time basis**, **Evidence origin**, **Reviewer**, **Rationale**, and **Issue reference**. Supply and interpretation times are captured independently. No field defaults unknown evidence to yes. Optional fields appear only for their applicable role/protocol and carry explicit exclusion reasons.

| Check | Concrete additional fields and minimal supplied evidence | Interpretation boundary |
| --- | --- | --- |
| P01 — Prepared software | **Observed OS release/architecture**, **Running kernel build/family**, **Installed package name/version/release/architecture**, **Package source**, **Enabled repository/channel IDs**, **Module state where applicable**, **Reboot required/completed**, **Boot identity/time**, **Preparation action reference**. SHE adds **Tool version**, **Appliance full package identity**, **Guest OS/build evidence**, **Image origin**, **Selected guest resources**. | Compare actual state with the qualified role/stage manifest using RPM version semantics. Planned package names, successful transactions and installed-but-not-booted kernels are insufficient. Do not assert a live guest result from an appliance filename. |
| P02 — Current dependencies | **Service name/state**, **Effective account/group IDs**, **Directory/export identity and access evidence**, **Current firewall/SELinux/FIPS observations**, **Required path/service result**. Enrollment adds **Observed Engine FQDN/identity/build**, **Data center/cluster identity/compatibility**, **Intended host role**; completion adds **Manager host identity/status**, **Enrollment outcome/time** and **Attachment outcome/time**. | Require only services/accounts due now. First-SHE has planned Engine identity, not fabricated Engine service health. Later OL9 enrollment requires observed Engine/cluster qualification, not A's planned values. Package-created permissions remain due after their creation. |
| P03 — Vendor precheck | **Tool/package version**, **Target identity**, **Invocation/action reference**, **Run start/end**, **Exit status if available**, **Individual finding/category/severity**, **Observed value**, **Warning/failure explanation**, **Correction/recheck reference**. Keep a minimal relevant output excerpt or approved local evidence reference. | Metadata/cache refresh and dry-run update are side effects. Exit zero or the last PASS line cannot conceal other findings. Any failed requirement or unreviewed warning blocks. A reviewed warning needs source-backed applicability and fresh correction evidence where required; manual review cannot waive a known mismatch or unresolved source conflict. |
| P04 — Storage by host/resource | **Assigned resource identity/protocol**, **Host initiator/client identity**, **Observation interface**, **Expected/observed path policy**, **Effective visibility/access evidence**, **Ownership state**, **Lifecycle: intended new / existing domain**, **Due stage/event**, **Preparation dependency**, **Native attachment operation/reference**, **Completion evidence reference**. | Resource/host bindings must agree with R16/R22 and the current plan. Current resource access and permissions need evidence; array intent, a peer host's result or an Up status cannot supply it. Missing due evidence stays NOT TESTED/BLOCKED. |

P04 protocol detail is bounded by [S10–S12](SOURCES.md#readiness-primary-sources) and the native walkthrough:

| Protocol | Required completion evidence after preparation and native attachment | Guardrails |
| --- | --- | --- |
| NFS | Server/export identity; selected version; current host-to-export/client observations; effective server-side identity/permission mapping; required path evidence. Retain the relevant VDSM/KVM identity mapping once those accounts exist. | No mandatory manual mount or write test. A configured export policy alone does not prove effective prepared-client access. If the approved observation method cannot establish it, stop at the due completion gate. |
| iSCSI | Initiator identity, portal and target identity, intended LUN/WWID, required session/device visibility, effective access and qualified path evidence; distinct SHE Engine target where required. | Credentials/CHAP secrets stay outside records. Session/login changes belong only to a qualified administrator-run procedure. Never substitute a device display name for stable LUN identity. |
| FC | Host HBA WWPNs, storage-owner mapping, intended LUN/WWID, current device visibility and qualified paths/access. Initial SHE additionally needs qualified fresh-LUN evidence. | Unknown signatures require investigation, not erasure. Additional SHE uses the existing Engine domain; a used LUN there is not itself a failure. Do not reapply initial fresh-LUN criteria to the established domain. |

Domain/VM write success and migration are later PoC acceptance. None is inferred from these observations. No universal two-path minimum, generic multipath policy, array-specific repair or storage-clearing procedure is introduced.

## A baseline, current dependencies and state

Preserve the accepted initial A decision and its complete bound observations as an immutable baseline snapshot. It records what justified starting preparation, not a permanent current PASS. Record every native preparation/enrollment action and its intended versus observed changes. Current B depends on fresh applicable R dependencies plus P01–P04 at this stage; it must not simply reuse the original R24 badge.

R04's later interpretation is **Minimal installation provenance plus reviewed preparation/enrollment changes and continuing role separation**. It does not demand an untouched Minimal package set after legitimate preparation. R05/R13–R15 likewise compare current state with the qualified prepared profile. Initial baseline facts retain their original times; a new review of installation provenance is a separate current observation with its own time and supporting reference. A reimage/replacement invalidates the baseline binding and requires a new baseline.

SHE dependencies also follow lifecycle: R20's selected appliance qualification remains a historical creation prerequisite, while the created Engine's actual version is checked in P02; additional hosts do not install a second appliance. R21 becomes confirmation of the actual Engine identity/network after creation. R22 preserves initial new-domain/fresh-FC evidence as a receipt, then requires current intended-domain identity, ownership, capacity/isolation and host mappings. It must not fail an established Engine domain because deployment legitimately wrote data to it. These approved stage-aware interpretations do not rewrite the implemented A rules or their original results.

| Dependency event | Current review required |
| --- | --- |
| Topology, stable identity or qualified profile changes | Recompute stage applicability; invalidate affected A dependencies, P results and stage decisions. Preserve old bindings. Use whole-stage invalidation when dependency impact is uncertain. |
| Package/module/repository change or reboot | Reconcile R02/R04/R05/R13–R15 and P01–P03 as applicable; P02/P04 also when accounts/services/client state or paths can change. Observe the running kernel after the actual reboot. |
| Network/DNS/time/security/storage change | Recheck affected R09–R19/R21–R23, corresponding P02/P04 and time-dependent evidence. Shared Engine/resource changes invalidate both hosts' dependent results. |
| Enrollment or first-SHE deployment | Preserve receipts and record actual identities/package/configuration deltas. Make only obligations created by that event due: accounts/clients after enrollment, plus Engine-storage connection/access where first-SHE deployment or additional-SHE enrollment establishes it. Collect fresh applicable P01/P02/P04 evidence. VM-data attachment-created observations remain pending if attachment has not occurred. Do not repeat deployment or preparation automatically. |
| Native storage attachment or connection change | Record operation, host/resource/domain identity and actual outcome/time. Make that binding's managed connection/effective-access/path observations due; collect them independently on each intended host. Failed or partial attachment cannot be recorded as complete. Invalidate affected storage and cross-host results without forcing automatic reattachment. |
| Evidence edit, source/rule revision or correction | Invalidate the interpretation and dependent decisions. A changed fact triggers the dependency map; an unchanged recheck does not repeatedly invalidate unrelated corrected peers. |
| Reopen, cycle expiry or unknown observation time | Historical/stale evidence cannot establish current B. Start a new cycle and obtain current observations/reviews; never advance a timestamp by reinterpretation. |

**P03 chronology is explicit:** preserve the vendor-required pre-install/pre-enrollment receipt at its actual position. A prescribed later package step does not retroactively change its observation time or require a fictional precheck of the already changed baseline. The stage rule identifies which findings remain applicable and which changed facts require fresh P01/P02/P04 evidence or a qualified precheck rerun. Unexpected changes, unreviewed findings or unknown ordering block; they are not silently accepted as prescribed deltas. OL9 standalone's unresolved sequence cannot be resolved by this reconciliation rule.

The receipt must show an actual, reviewed run within its original cycle and before its prerequisite action: P03 completion precedes the first-SHE tool/appliance installation or ordinary/additional-host enrollment. The qualified standalone manifest must resolve its own order. Record the later action's start/end and actual delta. After that action, or on reopen/expiry, retain the receipt as historical and require a **new current reconciliation observation**: current target/profile/source identity, action continuity, fresh changed-state evidence and disposition of every finding. The fresh review has its own observation time and references the unchanged receipt. It cannot invent a missing earlier run, change its time or override a failure. An absent/ambiguous receipt blocks the affected transition or requires a separately qualified recovery route; do not rerun a pre-enrollment procedure against an enrolled host merely to refresh a timestamp.

Per-observation states remain PASS, FAIL, BLOCKED, NOT TESTED, STALE and rule-derived NOT APPLICABLE. **Not due yet** means a named future obligation, not a pass or exclusion. Every obligation has a reason, prerequisite event and due stage; advancing that event makes it required even when no observation exists. No operator-controlled deferral can outlive its due stage.

Derive the stage decision from current applicable R dependencies and due P subchecks only; neither R24 nor the B decision is its own input. P03 remains an independent check. Known failures produce **Not ready — failed checks**; other unresolved requirements produce **Readiness not established**. A successful result names the action and target and lists pending later obligations. A separate aggregate reports both-host storage completion only after all its bindings pass.

Retain `synthetic` and `administrator-supplied` origins. Synthetic sessions always show **Practice only — would be ready for [named stage]** or **Practice only — readiness not established**. Any mixed provenance across active records, baseline, action log or history prevents a real-ready result. Replacing examples with real values must not strip earlier synthetic provenance; start a separate confirmed real record instead. Administrator-supplied PASS remains labeled as supplied/manual evidence, not independently observed proof.

Cycles have an explicit name, start and administrator/SC-agreed expiry. Required current observations fall within that window and after applicable invalidating changes; receipt/history timestamps keep their original semantics. Future observation times, missing timezone, reversed intervals or unknown collection time cannot pass. Order is observation ≤ supplied ≤ interpreted; multi-observation events retain their individual times. Clock corrections require reassessment, not timestamp rewriting.

## Issue, correction and recheck record

An issue records **Issue ID**, first-detected time, stage/check/host/resource binding, expected versus observed condition, impact/blocked action, responsible owner, source/support reference and status. Each attempted correction appends its proposed action reference, administrator decision, actual action/time, result, changed dependencies and resulting fresh observation references. Preserve unsuccessful attempts.

Use **Open → Investigating → Correction recorded → Awaiting recheck → Resolved**. Only current passing required evidence resolves an issue; a comment, command exit status or manual “resolved” choice cannot. Reopened/stale evidence makes the current verification unresolved while preserving the prior resolution event. Partial installation, lost access, uncertain ownership and unsupported combinations stop at the relevant native-runbook boundary; no speculative repair or blanket rerun safety is inferred.

This record feeds the required troubleshooting handoff. Future scripts may reuse stable check/target/resource/stage IDs, but this specification creates no script and does not turn recorded output or failed attempts into executable commands.

## Schema 3 design and compatibility

Implemented schema 2 stores `plan`, `revision`, `cycle`, `observations`, `history`, `invalidated_at` and `needs_new_cycle`; A observation keys are `check|target|resource` with captured plan/source bindings. It has no B stage engine. The preserved A helper reads schema 1 as historical preview and rejects schema 3. The integrated B UI handles schema 3 separately and offers explicit historical schema 2 draft creation; schema 2 retains its original meaning.

| Schema 3 group | Design contract |
| --- | --- |
| Envelope | Exact schema number 3, record ID, created/imported times, `ruleset_id`, `ruleset_revision`, `source_snapshot_id`, current revision, cycle, invalidation/reopen boundary and selected stage/target. Derived decisions are recalculated, never trusted from a file. |
| Plan and lifecycle | Existing stable topology/target/resource IDs plus exact qualified software manifest, selected content route/security/appliance profile; observed Engine/cluster/domain/host identifiers are separate from planned identities. Every lifecycle transition references observed evidence and its source stage. |
| Baseline and current dependencies | Immutable A snapshot with its schema/source/rule identity and original observation history; separate stage-specific R dependency evaluations. Retain identity/configuration changes and expected native-action deltas. No mutation of an old snapshot into a new role. |
| B observations and obligations | Composite key `stage\|check\|target\|resource\|subcheck`, stable observation ID, typed values, original provenance/times, immutable profile/plan/source/ruleset binding and reviewer/rationale. Obligations carry computed applicability, due stage, dependency event and current unresolved/completion evidence. |
| Actions, issues and history | Bounded append-only action/correction events, issue transitions, superseded observations and stage receipts. References must resolve within the record or to an explicitly unavailable external evidence reference; unavailable required evidence blocks. No embedded credentials or answer files. |

Import is transactional: parse and validate a candidate completely before replacing active work. Keep the active session and drafts on any error. Require exact object shapes, known enum values and stage/check/role/resource combinations, unique object fields and IDs, valid foreign references, acyclic dependency references, and supported source/rule bindings. Reject conflicting active bindings and stored applicability that disagrees with computed rules.

Source snapshots bind exact URLs/sections, qualification findings and review dates to an immutable revision or content digest. The ruleset revision independently identifies stage/applicability/interpretation rules. A changed qualification or rule invalidates dependent decisions even when both reviews occurred on the same date. Schema 2's date-only source binding remains labeled legacy; migration cannot invent a more precise source/rule version. Requalification creates a new current evaluation linked to the preserved legacy evidence.

The approved bounds retain the current **4 MiB** UTF-8 file limit and **1,000** historical observations; allow at most **200** current A observations, **200** current P observations, **100** plan/source snapshots, **500** action events, **200** issues with **500** transitions total, and **200** obligations. Limit object nesting to **24**, IDs/timestamps to **100** characters, profile fields to **1,000**, and ordinary evidence/rationale/excerpts to **2,000** each. References to larger operational evidence remain local and are not automatically opened. Reject oversized collections/strings, nonfinite numbers, null bytes, booleans masquerading as integers, duplicate JSON fields, malformed dates and timestamp conversion overflows. Limits apply across the entire record, including its A snapshot; never evade limits through nesting or silently truncate history. At capacity, preserve the record and explicitly start a linked continuation whose referenced required evidence is recollected before readiness.

| Input | Designed behavior |
| --- | --- |
| Valid schema 3 | Preserve all provenance, bindings and issue history; reopen as historical/stale with a new-cycle requirement. Recompute applicability, pending obligations and current results; no saved PASS becomes live. |
| Valid schema 2 | Show **Historical Checkpoint A record**. An explicit **Create B draft from this plan** may copy the plan and preserve the entire A record as stale history, including origins; initialize all B evidence as missing. Reconfirm current A dependencies/new cycle before any B decision. An incomplete A record cannot become an accepted baseline by migration. Never manufacture B observations or silently migrate on open. |
| Valid schema 1 | Historical single-check preview only. Cannot become an A baseline or populated B record. |
| Unknown version/ruleset, malformed or unsafe file | Explain the rejection; preserve active work. No best-effort coercion, executable deserialization, external fetch, symlink following or raw HTML rendering. |

Import time and new interpretation time never replace actual observation/supply times. Preserve unknown legacy times explicitly; do not manufacture collection times, P evidence, reviewers, rationales or manual conclusions. A new review of a historical prerequisite receipt is separately timed and linked; it cannot repair a missing receipt or certify an unobserved past action.

## Save, export and acceptance

Save new local records without overwriting the accepted baseline. Saving an incomplete stage is allowed after draft edits are settled; it does not authorize continuation. Static HTML escapes all supplied text and works without widgets. Show topology/target/stage, origin, assessed-at/cycle/expiry, baseline-versus-current distinction, due-check results, pending obligations, exact resource bindings, source qualifications, issue/correction/recheck history and later PoC acceptance limits. Historical precheck receipts must be labeled separately from current prepared-state evidence. Never label an exported historical result “currently ready.”

Use approved local operational storage; the ignored session directory is a convenience, not a privacy boundary. No upload, publication, secret collection or automatic opening of operational references is part of this design.

These scenarios define the approved acceptance criteria. The implementation and its observed local validation are summarized in the README; this table does not itself claim that a scenario was executed:

| Scenario | Required observable result |
| --- | --- |
| Complete synthetic standalone preparation | Named Engine stage is Practice only; no invented pre-creation service or shared-storage requirement. Host enrollment and storage completion remain pending. |
| Complete synthetic first-SHE preparation | Named first-host stage is Practice only when preparation prerequisites pass; deployment-created Engine-resource connections/access remain pending. Host02/data-resource obligations remain visible; no full P04 or two-host completion claim. |
| Fresh ordinary host has valid preparation/precheck but no VDSM account | Can become ready for that host's enrollment when other due requirements pass; P02/P04 dependent observations stay Not due yet with mandatory completion stage. No extra-package/account workaround. |
| Enrolled host has qualified NFS/iSCSI attachment prerequisites but no managed mount/session yet | `storage-attach` may be ready with explicit pending connection/effective-access obligations; no manual mount/login is demanded and full P04 is not PASS. The same operation-created evidence remains pending before first-SHE deployment. |
| Native attachment has occurred but the host's session/effective access evidence is absent | Due P04 is NOT TESTED/BLOCKED, or FAIL for an observed failed connection. Up status or another host's successful attachment cannot complete this host's binding; host-storage-complete and both-host completion remain false. |
| Host01 resource passes; host02 same resource is missing or fails | Preserve independent rows and blockers. Host01 completion cannot populate host02 or establish both-host storage completion. |
| Additional SHE host discovers the existing Engine domain | Require the intended existing domain/identity and effective access; do not demand a fresh LUN or a second Engine appliance/deployment. Initial new-domain checks remain separately historical. |
| Wrong running kernel after reboot; installed kernel is correct | P01 FAIL; stale dependent results remain unresolved until actual booted state is corrected/reobserved. No package-presence shortcut. |
| Precheck exits successfully but includes WARN/FAIL | Known failure or unreviewed warning blocks. Source-backed warning disposition cannot override a mismatch; retain correction and subsequent evidence. |
| Prescribed preparation adds packages after the baseline/precheck | Retain original A/P03 receipts; reconcile expected delta with fresh prepared-state evidence. Do not require pristine Minimal or endlessly invalidate unchanged rechecks. Unexpected delta blocks. |
| Engine/cluster, FQDN, storage protocol or ownership changes | Invalidate affected stage/host/resource results and cross-host dependents; preserve old bindings. Unknown protocol cannot make every storage branch inapplicable. |
| Source conflict, same-day rule revision or missing exact appliance qualification | Block the affected stage with its source references; changed source/rule identity invalidates dependent decisions despite unchanged review date. Manual PASS and a synthetic example cannot qualify a real deployment. |
| Old PASS reopened; cycle expired; future or pre-change output submitted | Show stale/unresolved evidence and new collection requirements. Starting a new cycle or reinterpreting old output does not refresh it. |
| Schema 2 migration, schema 1 preview, malformed schema 3 or duplicate keys | No fabricated B evidence; preserve original provenance/history. Invalid candidates leave active work intact. HTML-like supplied text remains escaped. |
| Mixed origins, pending edits, correction/recheck and static export | Never real-ready; drafts block save/export until settled; corrected issue resolves only from fresh evidence. Export shows exact stage, pending work and history without widgets. |

## Remaining qualification requirements

The native walkthrough owns exact commands and example manifests. Current S04's OL9 Engine package/precheck order remains a stop before that disputed transition. AppStream is explicitly required by S01 despite S04's shorter yum example. OL8 UEK R8 and cross-major SHE remain excluded from an executable example until the conflicting evidence is resolved. Appliance package identity must establish the intended host/guest combination and actual selected resources; a filename alone does not establish guest minor release or installed Engine build.

[FIPS Mode Deployment](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-fips-mode-deploy.html) currently says OL9 Manager installation on FIPS-enabled OL9 awaits errata. [Bug 39766069](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/relnotes/relnotes-issues-manager.html) supplies a workaround without resolving that availability statement. The affected Engine branch stays blocked pending exact-build confirmation; no automatic policy change or workaround is included.

Stage partitioning, schema 3 and the numeric record bounds are approved design requirements. Exact platform/appliance builds, customer storage/protocol/path policy, observation methods where access is limited, and cycle expiry still require environment-specific qualification. Local implementation and synthetic validation are separately scoped from this design; neither establishes live readiness or deployment success.
