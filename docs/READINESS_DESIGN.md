# Readiness design for the OLVM PoC notebook

18 November 2026 · Checkpoint A implemented · Checkpoint B design approved

The [representative notebook](../notebooks/olvm_poc_representative.ipynb) implements Checkpoint A with schema2 records and has passed local synthetic validation. Checkpoint B implementation remains pending; neither checkpoint establishes a working deployment. The [Checkpoint B specification](CHECKPOINT_B_DESIGN.md) defines approved stage refinements to this baseline, including enrollment/attachment-created storage dependencies, without changing runtime behavior. Use the accompanying [checklist](READINESS_CHECKLIST.md) and dated [primary-source catalog](SOURCES.md#readiness-primary-sources).

Design approval was recorded on 18 November 2026. Exact environment selections and unresolved source/build qualifications remain open; approval does not establish product supportability or live readiness.

## Purpose and boundaries

The administrator should understand whether the selected environment is ready for the next native installation stage, what remains unresolved, and what evidence supports that conclusion. The customer launches the notebook in VS Code, performs the described observations, and supplies results. The SC coaches and helps resolve discrepancies; the notebook does not connect to targets or repair them.

Retain the approved opening: explain OLVM, PoC coverage and success, ask for the topology, then show its planned architecture. Preferred standalone has a dedicated Engine and two KVM hosts. Alternative SHE has two physical KVM hosts and a separately identified Engine VM. Prepared Oracle Linux Minimal systems, preconfigured identity/network/time, and preprovisioned shared storage are the starting expectation; readiness verifies those facts.

The bounded design covers on-premises infrastructure, with locally booted KVM hosts proposed for the first examples. Storage branches are NFS, iSCSI and Fibre Channel; none is silently selected for the customer. SAN boot, HCI/Gluster and other variations need separate qualification. Nested KVM hosts are excluded: the inspected Oracle KVM requirements explicitly describes nested deployments as unsupported. [S17] This does not change the approved inclusion of both standalone and SHE.

> **Approved stage refinement (18 November 2026):** the original B wording below assumes prepared clients before deployment/enrollment. S05 instead installs VDSM and required packages during enrollment; S11/S12 create some session/access evidence during native storage attachment. The [approved Checkpoint B design](CHECKPOINT_B_DESIGN.md) supersedes that earlier timing assumption with an explicit split between pre-action qualification and mandatory later per-host/resource storage verification after the necessary enrollment or attachment event. No required observation becomes PASS or NOT APPLICABLE merely because it is deferred. Runtime A remains unchanged. Refresh affected A facts after preparation while retaining original Minimal-install provenance; do not demand a prepared node become pristine again. For an additional SHE host, existing Engine storage must remain intact rather than satisfy first-deployment empty-storage rules.

## Two readiness checkpoints

| Checkpoint | What it establishes | What it does not require |
| --- | --- | --- |
| A: Ready for native preparation | Existing systems and infrastructure match a qualified plan; access, resource assignments, physical/network presentation prerequisites and package sources are evidenced. Storage observations needing client/account preparation are explicitly scheduled for P04 at B. | Installed OLVM packages/services or storage clients/sessions, an enrolled host, an Engine VM, an active data domain or an OLVM logical VM network. |
| B: Ready to deploy or enroll | After the separately guided software preparation, installed versions, running kernel, services/permissions, per-host storage visibility/access/path observations and vendor precheck results match the plan. | A functioning Engine before its creation, completed enrollment before enrollment, or successful VM operations. |

Checkpoint B is a design for a later stage, not permission or instructions to install packages now. Oracle's precheck can refresh DNF metadata and perform a dry-run update; it must not be described as a passive baseline inspection. Its warnings and failures require explanation and recheck. Source/order discrepancies remain visible in [source qualifications](SOURCES.md#readiness-source-qualifications).

Storage is explicitly phased: A checks resource ownership, prepared mappings/access policy and each host's available infrastructure observations. B checks the prepared client view of the assigned resource. If a fresh Minimal host lacks the needed client/session/account, record the missing observation and its P04 binding as **Not due yet**; do not mark that observation PASS from array intent. A can pass its narrower prerequisites while prominently retaining P04 as required before B readiness. An actual incorrect mapping or failed already-prepared path remains an A failure, and missing A evidence remains unresolved. Domain activation and VM I/O are later acceptance checks.

After deployment, separate acceptance exercises verify Manager access, both hosts, the data domain, logical VM networking, template import, VM creation, migration and planned maintenance. A readiness result cannot substitute for those observations or the [required handoff deliverables](PROJECT_BRIEF.md#required-completion-deliverables).

## Dated platform boundaries

These are findings from Oracle pages inspected on 18 November 2026, not a timeless compatibility table. Exact releases, package candidates, appliance content and known issues must be recorded for each environment. Source identifiers refer to [S01–S19](SOURCES.md#readiness-primary-sources).

| Role | Documented boundary relevant to this design | Qualification |
| --- | --- | --- |
| Standalone Engine on OL9 | OL9.7 or later 9.x, Minimal Install, UEK R8; standalone OL9 support starts with `ovirt-engine-4.5.5-1.71`. [S01, S03, S04] | Engine must be separate from the managed KVM hosts. Record the actual package build; OS identity alone is insufficient. |
| Standalone Engine on OL8 | OL8.8 or later 8.x, Minimal Install, UEK R6/R7 or RHCK. [S01, S04] | Do not apply the OL9 build threshold as an OL8 compatibility rule. Pin a qualified OL8 Engine build and repositories. |
| KVM host on OL9 | OL9.6 or later 9.x, Minimal Install, UEK R8; Engine at least `4.5.5-1.65` and cluster compatibility 4.7. [S02, S05] | Before deployment these are planned Engine/cluster values; after preparation/deployment they need observed confirmation at the appropriate stage. |
| KVM host on OL8 | OL8.8 or later 8.x, Minimal Install. UEK R6/R7 and RHCK appear in both requirements and preparation pages. [S02, S05] | Requirements also lists UEK R8, while preparation omits it. An OL8 UEK R8 profile remains unresolved, not automatically eligible or categorically unsupported. |
| SHE physical hosts | Apply the KVM role rules and use the same OL release across both SHE hosts. [S06, S07] | The overview permits host and Engine guest OS independence; prerequisites says they use the same release. Cross-major SHE remains unresolved here. |
| SHE Engine VM/appliance | Select the appliance family for the host OS and intended Engine guest OS from the deployment overview. [S06] | Pin an available build, inspect its guest/version requirements and qualify the resulting Engine/host combination. Do not treat the package filename as proof of its guest minor release or apply standalone node sizing blindly. |

**Proposed examples:** start with OL9 throughout, subject to the different Engine and host minimums above. For the retained OL8 alternative, use UEK R7 as an example pending an exact build review. For SHE, prefer the same OS major across hosts and Engine in the initial examples to avoid relying on the disputed cross-major guidance. These are design proposals, not selected customer configurations or proof that every same-major combination works.

The lifecycle page lists OLVM 4.5 on OL8 CVE/bug-fix availability through March 2027; this favors evaluating OL9 for new examples. It is not a blanket end-of-support determination. [S14] OL9 Engine FIPS has a documented setup issue with no fixed build identified in the inspected page; a FIPS-required profile stays blocked until qualified. Do not embed its workaround in readiness. [S15, S16]

### Resources and storage roles

| Resource | Documented floor or constraint | Readiness interpretation |
| --- | --- | --- |
| Standalone Engine | 64-bit, 2 CPU cores, 4 GB available RAM, 25 GB writable local disk and a 1 Gbps NIC minimum; recommended 4+ cores, 16+ GB RAM, 50+ GB disk and 2+ NICs. [S01] | Show minimum and recommended separately. The project must select capacity for its workload rather than equating the minimum with a useful PoC budget. |
| Each KVM host | 64-bit dual core, hardware virtualization enabled and NX; 2 GB RAM minimum; 60 GB local writable disk allocated as `/` 30 GB, `/boot` 1 GB and `/var` 29 GB; 1 Gbps NIC minimum. [S02] | Verify both hosts independently. Include host overhead, test VMs, migration/maintenance destination capacity and, for SHE, the Engine VM. Both hosts use the same CPU vendor type; the selected cluster CPU baseline must be usable by both. [S18, S19] |
| Host boot storage | Local boot is the proposed first example. | Identify the actual boot/root device and filesystem allocation. Local boot does not mean local-only VM storage. |
| SHE Engine storage | At least 74 GB prepared for the dedicated Engine storage domain; for iSCSI, a target separate from other domains. [S07] | Domain creation is later. Record its identity, assignment and presentation to both hosts separately from VM-data storage. |
| SHE extraction space | 5 GB available at the appliance extraction directory, normally `/var/tmp`; VDSM/KVM access required. [S07] | Check space at A; check effective account permissions after package preparation at B. Do not fail fresh Minimal systems because those accounts do not yet exist. |
| Shared VM data | Storage suitable for both hosts and the selected workloads. Local VM storage does not provide the required two-host live migration. [S10, S11] | Record capacity, protocol, identity and ownership; verify presentation on each host. Creating/activating the domain and proving VM I/O remain later. |

SHE VM CPU/RAM/disk allocation must be qualified against the selected appliance and deployment tool before it can pass; this draft invents no universal appliance sizing default. Capacity planning also records the template import footprint, VM disk needs and customer-agreed headroom. There is no proposed automatic overcommit allowance.

## Notebook flow

```mermaid
flowchart TD
    A[OLVM overview and success criteria] --> B[Administrator selects topology]
    B --> C[Show planned architecture]
    C --> D[Confirm inventory, profile and evidence location]
    D --> E[Collect checkpoint A observations per target]
    E --> F{All required evidence current and acceptable?}
    F -->|No| G[Explain gaps and correction owner]
    G --> E
    F -->|Yes| H[Ready for native preparation]
    H --> I[Later guided preparation and reboot]
    I --> J[Checkpoint B observations and vendor precheck]
    J --> K{All required evidence acceptable?}
    K -->|No| N[Explain B discrepancy and correction owner]
    N --> O[Recheck B and affected A dependencies]
    O --> J
    K -->|Yes| L[Ready for deployment or enrollment]
    E --> M[Local save or static report with gaps]
    J --> M
```

The later preparation/deployment transitions are tutorial handoffs, not executable notebook buttons in this design. A B discrepancy returns to B verification; changed dependencies also require the affected A checks. Repeating preparation or reboot requires an explicit decision in the later native runbook, not an automatic loop. Saving is always available and never implies readiness.

1. **Confirm the plan.** Carry forward the topology and known values. Ask only for missing configuration: role identities, exact platform profile, storage/network assignments, workload capacity and evidence location. The planned SHE VM is distinct from its physical hosts.
2. **Show each check in context.** Present purpose, target/interface, access needed, whether an observation changes anything, expected conditions, source, minimal result fields and the interpretation. Explain unfamiliar terms where used.
3. **Collect per target.** Repeat host checks for both hosts. Keep planned values beside observed values. Accept bounded pasted output or explicit manual observations; never execute pasted text. A plan, SC comment or storage assignment is not an observed host result.
4. **Explain discrepancies.** Show the specific mismatch, consequence for the next stage, responsible administrator/team and recheck boundary. The SC can help investigate or escalate; neither a coach note nor a checkbox overrides missing evidence.
5. **Review the stage.** Display required/applicable checks, passed checks, failures, blocked/not-tested/stale checks and justified exclusions. Describe exactly which next stage the result covers.
6. **Retain the record.** Save locally at any point; export a static review record showing remaining gaps. Reopen preserves history but requires current observations before another readiness decision.

## Evidence and result model

Schema2 implements the Checkpoint A plan, revision, verification cycle, observations, history and invalidation state. The requirements below describe evidence semantics, not a literal JSON schema. The approved schema3 B extension is specified in [Checkpoint B design](CHECKPOINT_B_DESIGN.md).

| Field group | Required meaning |
| --- | --- |
| Binding | Stable check ID and stage, stable target ID, physical/planned-VM role, topology, profile revision and configuration revision; storage checks also identify the resource. A display label or selected dropdown alone is not target identity. |
| Expected condition | Applicable stage and rule, source URL/section/review date, qualified version limits, customer-selected values and manual verification requirements. |
| Observation | Minimal observed values or selected output, origin (`synthetic` or `administrator-supplied`), collecting target/interface, method and evidence reference. Withheld evidence remains explicitly unresolved. |
| Time | Actual observation time and timezone, how that time was established, supplied time and interpretation time as separate fields. Reinterpretation cannot advance observation time. |
| Result | Status, plain-language reasoning, reviewer/SC notes, issue/correction reference, and what must be rechecked. Preserve superseded observations as history. |

Prefer a customer-assigned stable inventory ID with confirmed FQDN/role binding; a replaced or reimaged system receives a new identity or revision. Keep real identifiers in the customer's local record, not in reusable examples. Credentials, private keys, repository tokens, CHAP secrets and native answer files are never requested as evidence. Record whether access works without recording its secret.

### Per-check states and aggregate behavior

| State | Rule |
| --- | --- |
| PASS | Current, correctly bound evidence meets the applicable rule. A manually checked item is labeled manual. |
| FAIL | Current evidence shows a specific mismatch. |
| BLOCKED | A dependency, source conflict, inaccessible check, missing qualification or ambiguous result prevents evaluation. |
| NOT TESTED | No observation has been supplied for a required check. |
| STALE | Previously supplied evidence no longer establishes the current target/profile/configuration or observation window. |
| NOT APPLICABLE | A defined applicability rule excludes the check, with a recorded reason. It is not a general skip control. |

All required checks for a checkpoint must be PASS or validly NOT APPLICABLE. A is derived from applicable R01–R23 observations; R24 records that review and is not its own input. B is derived from P01–P04 plus current A evidence; P03 is the independent vendor-precheck result, not the aggregate. Any FAIL yields **Not ready — failed checks**; otherwise any unresolved state yields **Readiness not established**, listing every gap. Future-stage checks are shown as **Not due yet**, outside the current denominator, rather than falsely passing or becoming NOT APPLICABLE. Deferred storage observations are bound to P04, the target and resource; they cannot disappear from B's required set.

Synthetic evidence always yields **Practice only**, even when every example passes. Mixed synthetic and administrator-supplied records cannot establish real readiness. The report must retain origin labels at the session and individual observation levels.

**Proposed freshness rule:** start a named verification cycle, record its start and an administrator/SC-agreed expiry, and collect required observations within it. This is a project rule; Oracle supplies no universal evidence lifetime in the inspected sources. An unset/expired window, unknown collection time, or known intervening change cannot produce readiness. Exported reports say “assessed at” with the cycle and expiry, not “currently ready.”

### Change, reopen and invalidation

| Change | Required behavior |
| --- | --- |
| Topology or platform profile | Recompute applicability and invalidate all active readiness decisions. Preserve old records under their old bindings; never relabel them as the new topology. |
| Target replacement, identity change or reimage | Invalidate that target and dependent cross-host/network/storage checks. |
| OS/kernel, package/repository or security changes | Invalidate the affected eligibility, content-access and preparation checks plus the aggregate decision. |
| Address/DNS/time/network/storage changes | Invalidate affected checks and any dependent connectivity, presentation or time-sensitive observations. If dependencies cannot be determined, invalidate the whole checkpoint. |
| Evidence edit | Invalidate its interpretation and the aggregate; retain prior evidence as history. |
| Reopen, restart without a trusted active record, or expired cycle | Preserve the plan and historical evidence; mark previous observations STALE for readiness and require a new cycle/current observations. Reopening is not recollection. |

A future implementation must have an explicit dependency map and conservative fallback. Changing an unrelated descriptive note need not invalidate observed infrastructure; changing a value used by a rule does. Package comparisons must use appropriate RPM/version semantics, not string ordering.

## Save, reopen and export

Schema2 already implements multi-target Checkpoint A. Use a new schema version for staged Checkpoint B; do not append P checks to strict schema2 records. Legacy prototype files may be opened only as clearly labeled historical single-check records; they cannot populate a complete readiness result. Validate type/size/schema and target bindings before replacing active work. Reject malformed or unknown-schema files with a visible explanation and retain the current session.

Saving preserves observations and their times, origins, source revisions and issues; it does not make stored PASS values authoritative. Reopen recomputes applicability and marks historical observations stale. Static HTML escapes supplied text, includes no target execution, and carries scope, origin, assessment/expiry times, evidence gaps and limitations. A report must remain understandable without active widgets.

Customer records and populated exports belong in approved operational storage outside the shareable project. The prototype's ignored session folder is only a local convenience, not a privacy boundary. Sharing requires an actual payload and destination review; no automatic upload is part of this design.

## Relationship to the prototype and final handoff

| Implemented Checkpoint A behavior | Approved preparation/B design |
| --- | --- |
| Topology selection, matching diagram and role inventory | Preserve the opening and add explicit next-action stages. |
| Role-specific R01–R23 observations and derived R24 | Add stage-bound P01–P04 and derived B decisions. |
| Per-check/target evidence, actual times, revisions and history | Retain provenance and bind prepared state to each action/resource. |
| Invalidation after edits, changes, expiry and reopen | Specify preparation dependencies and stage-aware rechecks. |
| Schema2 JSON and static HTML with stale/provenance handling | Specify schema3 compatibility and stage-specific exports. |

The future prerequisite-check script should emit observations with the **same check IDs**, target binding, time and origin. The administrator runs it and imports or supplies its results. Manual checks remain manual; successful script exit cannot establish them. No automatic repair or script implementation is included here.

The deployment/troubleshooting record carries each failed check through investigation, correction and recheck. Later installation-script derivation uses the reviewed final procedure and configuration, with secrets supplied separately; it does not replay failed attempts or transform pasted evidence into commands.

## Synthetic review and future implementation acceptance

These are design scenarios, not tests executed against an expanded notebook.

| Scenario | Required observable behavior |
| --- | --- |
| Standalone, all A observations supplied and qualified | “Practice only — would be ready for native preparation.” Missing OLVM packages, Engine service and data domain are not premature failures. |
| SHE, host02 infrastructure evidence missing at A | Host02 is NOT TESTED; A cannot be ready. A shared assignment record cannot stand in for each host's required infrastructure observations. |
| Fresh Minimal host has infrastructure evidence but needs storage-client preparation | A can pass its defined infrastructure checks with pending P04 visibly **Not due yet**. The missing client-view observation never passes by intent; B requires it for that host/resource after preparation. |
| Host01 storage visible at B, host02 visibility still missing | P04 for host02 is NOT TESTED/BLOCKED as appropriate; B cannot be ready. |
| OL9.4 identity supplied for an OL9 role | Explain that broad OS identity matches but role eligibility fails; show the applicable Engine/host threshold. |
| Wrong reverse DNS | FAIL the affected identity check; show correction ownership and recheck the affected name/connectivity dependencies. |
| OL8 UEK R8, cross-major SHE, or unresolved OL9 Engine FIPS issue | BLOCKED for qualification with the conflicting/issue sources; do not invent an unsupported or supported verdict. |
| Topology changes after observations | Update the diagram/applicability, retain old history and invalidate active readiness; never move Engine evidence to a physical host. |
| A saved PASS is reopened or old output is reinterpreted | Preserve the original observation time; show STALE until new observations establish the current cycle. |
| Storage protocol unknown or an exclusion lacks a reason | BLOCKED; the administrator cannot mark all protocol branches NOT APPLICABLE. |
| B reviewed after preparation | Require actual prepared state and interpreted vendor precheck results. A package version planned at A is not evidence it was installed. |
| Malformed import or mixed synthetic/live evidence | Reject unsafe/invalid imports without replacing active work; never show a real-ready aggregate for mixed provenance. |

A later implementation is reviewable when these outcomes are observable in native VS Code and static export, both topologies are exercised, every checklist ID maps to an explanation and evidence field, stale/missing evidence cannot pass, and the native manual path remains usable. Live readiness and PoC success require separate administrator-supplied deployment observations. Exact example builds, storage selection, SHE appliance sizing, source discrepancies and the proposed freshness policy remain explicit review items.
