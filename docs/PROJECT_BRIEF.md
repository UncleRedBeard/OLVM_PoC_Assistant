# OLVM PoC Assistant — project brief

22 November 2026 · Template/test-VM, live migration and planned host maintenance locally validated

## Purpose and success

Guide an administrator to a functioning OLVM PoC and leave the customer with the knowledge, deployment aids, and troubleshooting record needed for subsequent deployments. The administrator should be able to explain what an installation step changes, perform it using native procedures, compare the result with an expected observation, and know when to stop and how to investigate or recover. The manual path must stand on its own.

The original end-to-end goal includes the demonstrated deployment outcomes and the three handoff deliverables below. Customer handoff and real deployment validation are now deferred, with scope and timing TBD; neither blocks the current notebook development phase. The previously requested scripts remain in the deferred backlog, with execution optional and customer-controlled. When developed, they must map to the same understandable native steps and evidence.

A first runbook is ready for pilot review when it has a bounded, source-checked platform/topology, complete native steps, verification and failure handling, and an explicit acceptance checklist. Pilot review is not live validation. Successful deployment, resilience, and recovery claims require retained observations from separately authorized tests.

## Current priorities and deferred work

On 20 November 2026, the development priority shifted to **live migration** and
**planned host maintenance**, retaining both standalone Manager and SHE coverage.

| Work | Current priority and boundary |
| --- | --- |
| Template/test-VM notebook implementation | Implemented prerequisite for an integrated migration exercise, with offline tests and bounded synthetic native VS Code validation complete on 21 November 2026. The walkthrough and evidence contract remain authoritative. Migration/maintenance design may use that contract without waiting for a real deployment. |
| Live migration | Implemented and locally validated: guide a running test VM from one host to the other, record actual placement, and verify guest storage/network behavior and any observed interruption. The [native walkthrough](NATIVE_LIVE_MIGRATION.md) and [evidence design](LIVE_MIGRATION_WORKFLOW_DESIGN.md) were approved on 20 November 2026; schema7 and template/VM integration are implemented and locally validated with synthetic evidence. The six-stage segment preserves historical creation/start evidence and distinguishes sampled interruptions from missing coverage. |
| Planned host maintenance | The approved [native walkthrough](NATIVE_HOST_MAINTENANCE.md) and [evidence design](HOST_MAINTENANCE_WORKFLOW_DESIGN.md) cover one selected-host evacuation/maintenance/return cycle, with host readiness, Manager access, test-VM availability and SHE Engine/HA verification. Schema8 and its seventh-tab integration are implemented and accepted for bounded local synthetic use. Retain the existing exclusions for patching, reboot, forced failure and HA/failover testing. |
| Customer handoff | Deferred; scope and timing TBD. Retain the prerequisite-check script, session-derived installation script and final deployment/troubleshooting package in the backlog. Continue recording issues and evidence during notebook work. |
| Real deployment validation | Deferred; environment, schedule and acceptance arrangements TBD. It is not a gate for local notebook development and remains unverified until separately performed. |

The integrated notebook sequence is template/VM verification, live migration, then
planned maintenance. This ordering is a development dependency, not evidence of
native execution. Keep source/build qualifications, local synthetic model/widget
tests, appropriate native VS Code checks and truthful validation labels. Completing
this phase does not establish a successful real deployment or full PoC acceptance.

## Audience and SC involvement

The intended administrator has extensive VMware experience and little or no OLVM knowledge. Linux familiarity can vary. The current focus does not include Windows-specific setup or Windows-administrator onboarding; this supersedes the earlier emphasis on that audience for delivery decisions. These are audience assumptions for this project, not claims about every administrator or industry.

SCs remain attached to the PoCs, ideally acting as coaches and support facilitators. The experience should build on existing virtualization knowledge while explaining the Linux and OLVM details required for the work.

## Presentation and customer access

The preferred presentation format is a Jupyter notebook that the customer opens and runs in VS Code using Microsoft's existing Jupyter extension. Customers launch the notebook themselves. This preference does not call for a custom VS Code extension or an SC-operated notebook service.

Include a short [getting-started guide](GETTING_STARTED_JUPYTER.md) covering installation of the required tools, selection of the Python kernel, and access to the notebook. Keep it limited to installation and access; the PoC tutorial belongs in the notebook. The guide and the [OLVM PoC notebook](../notebooks/olvm_poc_assistant.ipynb) are available; the complete workflow and final runtime requirements remain design and validation work.

The notebook presentation does not change the administrator-run deployment model. Native OLVM actions remain with the administrator, and the final prerequisite-check and installation scripts must work independently of the notebook interface.

## Interactive opening experience

The administrator starts with an OLVM summary, the planned PoC coverage, and the approved success criteria. The assistant must ask which deployment type they will use **before displaying the planned deployment architecture diagram**.

| Deployment choice | Planned arrangement | Project preference |
| --- | --- | --- |
| Three-node standalone Manager | One dedicated Engine node, KVM host01, and KVM host02. | Default/preferred PoC deployment. |
| Two-node self-hosted engine (SHE) | KVM host01 and KVM host02, with the Engine running as a VM on the KVM hosts. The Engine VM is shown separately from the two host nodes. | Supported alternative. |

This preference belongs to this project's PoC design; it is not a claim that Oracle universally recommends standalone deployment. The administrator chooses their path even though the three-node option is presented as preferred.

Once selected, show the architecture for that deployment type, including Engine placement, both KVM hosts, relevant networks, shared storage, the test VM, and its migration path. Identify it as the planned architecture. Exact storage/network details still depend on later environment decisions.

The experience must be interactive: the deployment choice determines the diagram and the applicable guidance. If the administrator changes the choice, the displayed architecture must reflect the new selection. The notebook implements this opening, Checkpoints A/B, Deploy and verify, Storage and networks, Template and test VM, Live migration, and Host maintenance using a local Python kernel and ipywidgets. Both topology paths were exercised with synthetic evidence in native VS Code: Checkpoints A/B on 18 November, Deploy and verify on 19 November, Storage and networks on 20 November, Template and test VM and Live migration on 21 November, and Host maintenance on 22 November 2026. See the [tested environment and limits](../README.md#notebook-checks-and-validation). Final customer handoff, scripts and real deployment validation remain deferred.

## Guided administrator workflow

After the overview and deployment selection, guide the administrator through environment details and readiness checks. The administrator runs the native commands or performs the indicated console actions and supplies the relevant results. The assistant explains the checks, interprets the supplied evidence, and guides the next step; this workflow does not use direct assistant connections to execute checks on the hosts.

Each step identifies the target node or interface, the purpose of the action, required access, whether it changes the system, the expected result, and the evidence to return. Explain unfamiliar Linux and OLVM details at the point of use. A missing or unclear result stays unverified; a discrepancy leads to guided investigation and correction, with the SC available as coach or support facilitator.

Carry confirmed inputs and decisions forward instead of asking for them again. Maintain a deployment record as work proceeds: selected topology and configuration, actions performed, relevant outputs, expected and observed results, issues encountered, corrective actions, and verification after correction. Distinguish administrator-supplied observations from anything independently verified. Keep credentials out of the conversation record and use approved customer storage for operational evidence. These records support the required completion deliverables.

The approved [readiness design](READINESS_DESIGN.md) and [checklist](READINESS_CHECKLIST.md) specify checks for both topologies, separate readiness before and after native software preparation, and define evidence, invalidation and save/reopen behavior. Their role-specific findings use Oracle sources inspected on 18 November 2026 and retain documentation conflicts. Exact environment selections and unresolved technical qualifications remain open. The notebook implements applicable R01–R23 checks and derived R24 for Checkpoint A, with separate host/resource observations, explicit manual review, verification cycles, invalidation, and versioned local records. Checkpoint B implements stage-specific P01–P04 observations, retained receipts and issue/recheck history. Deploy and verify adds immutable pre-action reviews, actual outcome records, independent E01–E05 evidence and the derived E06 review. No target action is executed. Offline tests cover the evidence models and widget transitions. The earlier accepted Checkpoint A native walkthrough exercised complete practice examples, failed/missing evidence, configuration invalidation, save/restart/reopen and static export. Checkpoint B validation is recorded separately in the README. Synthetic observations do not establish live readiness.

## Approved PoC success criteria

The target outcome is a working OLVM environment with one Engine and two KVM hosts, demonstrated through the following administrator tasks. SHE and standalone Manager remain distinct installation paths. These are required outcomes to verify during a future PoC, not results already achieved.

| Criterion | Observable completion evidence |
| --- | --- |
| Deploy the Engine and two KVM hosts | The Manager is accessible and both intended KVM hosts are enrolled and operational in the intended cluster. |
| Create/configure a storage domain | The intended data storage domain is active and usable by both hosts for the test VM. |
| Configure and verify VM networking | The intended logical VM network is assigned to both hosts, the test VM uses the intended vNIC profile, and guest connectivity is verified before and after migration. |
| Import an Oracle Linux template | The intended template is available for VM creation. |
| Create an Oracle Linux VM from the template | The VM boots and runs with the intended storage and network configuration. |
| Live-migrate the VM between hosts | The running VM moves from one KVM host to the other; its destination and guest connectivity are verified. Record observed interruption, if any, rather than assuming zero downtime. |
| Complete a planned host-maintenance cycle | Workloads are moved off the selected host, the host enters maintenance and returns to service, and host readiness, Manager access, and test-VM availability are verified. The SHE path must account for Engine placement and its topology-specific maintenance requirements. |

Networking and planned host maintenance were added to the required outcomes on 16 November 2026. This bounded maintenance exercise does not add patching, host reboot, forced failure, or HA/failover testing. Other suggested exercises remain proposals outside the approved success criteria.

For each criterion, retain expected and actual observations with Pass/Fail/Blocked/Not tested status. Readiness, preparation and the bounded deployment segment have documented steps and evidence rules. Detailed steps and acceptance measurements for the remaining administration outcomes still need drafting. Native networking and host-maintenance references are listed in [Sources](SOURCES.md).

## Required completion deliverables

Deferred backlog — scope and timing TBD. These previously requested customer handoff outputs remain recorded for later planning; they are not acceptance gates for the current migration/maintenance notebook phase:

| Deliverable | Required purpose and content |
| --- | --- |
| Prerequisite-check script | A script the customer can use to check prerequisites for their subsequent deployments. Explain the checks, applicable roles and platform assumptions, results, and any prerequisites that still require manual verification. |
| Deployment and troubleshooting documentation | Record the deployment choices and results, issues encountered, investigation performed, corrective actions, and verification of the outcome. Preserve unresolved issues and untested items explicitly; include source and evidence references where appropriate. |
| Installation script derived from the assistant session | Create a script from the session's relevant inputs, outputs, and installation decisions, with usage instructions, applicable topology and prerequisites, and an explicit validation status. Its exact coverage and degree of reuse across environments remain to be defined. |

Working design proposal: derive the installation script from the final reviewed installation procedure and configuration; retain failed attempts and their resolutions in the troubleshooting record rather than automatically replaying them. Separate configurable environment values from the procedure and obtain secrets through an appropriate customer-controlled mechanism. These details still need design and validation; a successful guided installation does not by itself prove that the generated script works.

Retain customer-specific deliverables in approved customer operational storage, outside the shareable source repository. Delivery must state what was inspected or tested and what remains unverified. These are required future PoC outputs, not artifacts already implemented or validated by this documentation update.

## Decisions, working baseline, and proposals

| Status | Direction |
| --- | --- |
| User decision | Pivot to a local OLVM PoC Assistant project focused on customer understanding of native installation, verification, and recovery. |
| User decision, delivery deferred | Script delivery remains a later handoff requirement; scope and timing are TBD. Script execution remains optional and customer-controlled. Native procedures and resulting scripts must not require a plugin or AI service. |
| User decision | General-installation coverage includes both self-hosted engine (SHE) and standalone Manager, with distinct installation paths. |
| User decision | The starting nodes already have Oracle Linux 9 or Oracle Linux 8 installed using the **Minimal Install** software selection. OS installation is a prerequisite to the guided deployment. Exact supported releases and kernels remain subject to role-specific verification. |
| User decision | Hostnames, IP addresses, DNS, and time synchronization are all preconfigured. Readiness checks verify their effective behavior and identify discrepancies for correction before proceeding. This prerequisite does not remove the OLVM VM-network configuration exercise from the success criteria. |
| User preference / expected baseline | Shared storage is provisioned and presented to the intended hosts before the administrator begins. Readiness checks verify visibility and access to the intended resources; creating/configuring the OLVM storage domain remains part of the PoC. Missing storage preparation is an outstanding prerequisite for the administrator and SC to coordinate. |
| User decision | Three-node standalone is the preferred/default PoC deployment; two-node SHE is the alternative. Ask the administrator to choose before showing the matching architecture diagram. |
| User decision | The opening experience is interactive and presents an OLVM summary, PoC coverage, success criteria, and the selected planned architecture. |
| User decision | Customers launch the notebook themselves. Include a short getting-started guide limited to installation and access. Windows-specific setup and Windows-administrator onboarding are outside the current focus. |
| User preference | Use a Jupyter notebook through Microsoft's existing VS Code Jupyter extension as the presentation experience. The notebook implements readiness, preparation, deployment verification, host-side storage/network verification, template/test-VM checks, live migration and planned host maintenance for bounded local synthetic use; scripts, final customer handoff and real deployment validation remain deferred. |
| User decision | Guide the administrator through readiness checks and native actions. The administrator runs the checks and supplies results for interpretation; direct assistant execution on the hosts is not the selected interaction model. |
| User decision, handoff deferred | Retain a reusable prerequisite-check script, documentation of issues and troubleshooting addressed, and a session-derived installation script for later handoff planning; scope and timing are TBD. Continue issue/evidence capture now. |
| User decision | This kickoff inventories existing material and creates starter documentation only. |
| Working baseline retained from prior direction | General OLVM installation first; host boot from SAN as the first extension. |
| User decision | PoC acceptance includes storage, VM networking, template import, VM creation, live migration, and planned host maintenance as detailed above. |
| Scope boundary | Keep broader migration, routine administration, and disaster recovery in separate related runbooks. The bounded PoC demonstrations above and installation failure handling are included in the initial runbook. |
| Proposal for review | Use locally booted hosts for the first general-install examples. Exact platform versions, storage examples, remaining role-specific software preparation, and detailed acceptance measurements remain to be settled for the two approved paths. |

## Initial boundaries

The initial work captured requirements in the outline and source/gap map. The subsequently approved notebook implements topology selection, Checkpoints A/B, Deploy and verify, Storage and networks, Template and test VM, Live migration, Host maintenance, local save/reopen, and static HTML export. Synthetic offline checks and the 18–22 November native VS Code walkthroughs cover this expansion; earlier local Jupyter and VS Code walkthroughs cover the original single-check prototype. It does not execute target commands. The required script deliverables remain future work. The notebook does not copy or adapt the legacy codebase, provide an executor/service/plugin, or make package or configuration changes on OLVM targets. Historical execution approvals do not transfer to a new architecture or target.

The inherited installer is a reference implementation, not the general-install path: its compute and self-hosted-engine roles retain mandatory SAN-root checks. Historical plugin and protected-executor designs are background, not the required architecture for this project.

The readiness design records role-specific OS/kernel/build findings from Oracle sources inspected on 18 November 2026, including unresolved conflicts; it is not a complete support certification. Exact example builds, appliance sizing and customer-specific combinations still need qualification. Package and repository access needs an approved source or qualified mirror even when AI is absent.

## Proposed first runbook outline

Working title: **General OLVM installation — native procedures and verification**. The stages below are editorial scope, not commands to execute.

| Stage | Content to write | Evidence and stop/recovery boundary to specify |
| --- | --- | --- |
| 1. Scope and installation map | Explain Manager, KVM hosts, engine placement, host boot storage, engine storage, and VM-data storage. State chosen versions, topology, assumptions, exclusions, and owners. | Approved choices and primary references; stop if a supported combination or intended storage role is unresolved. Local host boot does not imply local-only engine/data storage. |
| 2. Readiness and recovery access | Guide the administrator through native checks for sizing, the installed Minimal profile, preconfigured hostnames, IP addresses, DNS, and time synchronization. Check that the intended preprovisioned shared storage is visible and accessible to the required hosts. Include management connectivity, security policy, repository/mirror access, and console access. Interpret the results supplied by the administrator and separate observations from decisions. | Planned-versus-observed checklist and approved evidence location; stop on discrepancies or missing recovery access. Preconfigured values and reported storage presentation are not proof of effective behavior. |
| 3. Prepare the operating systems | Start from installed Oracle Linux 9 or 8 Minimal systems. Verify the installation baseline and applicable platform requirements, then explain native role-specific preparation, repository configuration, package policy, prechecks, and update/reboot sequence. | Before/after OS, kernel, repository, and precheck observations; define failed-update and failed-boot escalation without promising automatic rollback. |
| 4. Install the Manager | Provide distinct native SHE deployment and standalone Manager installation branches. Explain each branch's prerequisites and native prompts, distinguishing credentials from recordable choices. | Manager access/identity and role-specific setup evidence; stop after partial native setup and preserve logs/checkpoints before any supported recovery attempt. |
| 5. Verify the engine and enroll hosts | Cover verification for both Manager paths. For SHE, distinguish engine-VM checks from bootstrap-host checks; for standalone, verify the separate Manager. Explain trusted access, cluster selection, native host enrollment, and SHE participation where applicable. | Actual host/engine state, platform compatibility, network changes, and expected identity; stop on mismatches rather than silently moving or reinstalling hosts. |
| 6. Establish the PoC baseline | Configure data storage and VM networking on both hosts, import the Oracle Linux template, and create the test VM. Identify fencing and backup prerequisites for any later resilience test. | Expected versus observed connectivity/storage/workload results; failed checks remain unresolved, not accepted through a healthy host status. |
| 7. Migration and planned maintenance | Prioritize the guided live-migration and planned host-maintenance workflows against the approved criteria above. Retain issue history, verification results and remaining work. Customer handoff, scripts and real deployment validation are deferred/TBD. | Named checks and owners with Pass/Fail/Blocked/Not tested outcomes. Local synthetic validation does not establish real deployment, HA, failover, restore, performance or script repeatability. |
| 8. Failure reference and continuation | Map common failures to native logs, known checkpoints, diagnosis, supported recovery sources, and conditions for resuming. | State what is safe to inspect and what requires a new change decision; do not clear records or rerun partial deployment merely to bypass a stop. |

For each actionable step, use: **purpose → prerequisites and decisions → native action → expected result → verification/evidence → stop condition → recovery or escalation → resume condition**. Record the target role, applicable versions, source section/check date, and whether the step changes the system. Keep secrets out of examples and evidence templates.

## Related runbooks

- **SAN boot extension:** add private boot-LUN identity, path/fabric evidence, boot recovery, and SAN acceptance to the general flow. Reference the existing SAN guide and workbook instead of duplicating them now.
- **Migration:** broader source/destination migration, data movement, conversion where applicable, cutover, downtime, validation, and rollback. The initial PoC includes the bounded live-migration demonstration above. No zero-downtime promise.
- **Administration:** broader day-two operations, patching, monitoring, and ownership. The initial PoC includes the bounded planned host-maintenance cycle above.
- **Disaster recovery:** protected backup scope, failure scenarios, documented restore procedures, and measured recovery objectives. An installation repair is not a DR rehearsal.

## Remaining scope choices

Coverage of **SHE plus standalone Manager is approved**. Both paths need their own prerequisites, installation steps, verification, and failure/recovery guidance; neither is optional coverage.

Before selecting or using the documented commands, settle the exact platform versions and storage examples, remaining role-specific software preparation, and detailed acceptance measurements for the approved criteria. The installed Minimal systems already have hostnames, IP addresses, DNS, and time synchronization configured, and shared storage is expected to be provisioned and presented to the intended hosts; verify these in readiness checks. Storage-domain creation, test-VM creation, OLVM VM networking, live migration, and planned host maintenance remain required outcomes. Reuse existing evidence for observable facts; ask administrators only for missing intent, constraints, and decisions.

Define the installation script's task coverage, whether it is tailored to the completed deployment or reusable with new environment inputs, and how both scripts will be validated before handoff. The requirement to provide the scripts and troubleshooting documentation is settled.

## Next reviewable step

Checkpoint A and its synthetic native walkthrough are accepted. The [native preparation walkthrough](NATIVE_PREPARATION.md) and [Checkpoint B specification](CHECKPOINT_B_DESIGN.md), including the stage refinements, were approved on 18 November 2026. The approved Checkpoint B implementation adds local supplied-evidence controls and synthetic validation; live target validation and subsequent PoC administration work remain separate. The opening experience, administrator-run checks, handoff deliverables, customer launch responsibility, and VS Code/Jupyter presentation are settled; the script design choices above remain open.

Before using a documented command, resolve its affected-stage qualifications and exact environment/build selections against current Oracle evidence. Design approval does not qualify a deployment environment. Script implementation and validation, and all live checks, remain subsequent, separately scoped work.

The [native deployment walkthrough](NATIVE_DEPLOYMENT.md) covers the next bounded segment: standalone Engine setup or first-SHE deployment, trusted Manager verification, intended cluster selection, and enrollment/verification of both KVM hosts. It retains the separate Engine-storage duties for SHE and the pending VM-data obligations. The [deployment workflow design](DEPLOYMENT_WORKFLOW_DESIGN.md) specifies typed post-action evidence, preserved pre-action reviews, and schema 4 compatibility. The walkthrough, simple-PoC setup choices and record design were approved on 19 November 2026. Their notebook implementation includes schema 4 replay and independent deployment evidence. All 111 offline tests, the initial bounded native synthetic walkthrough, and focused native timing/invalidation/import rechecks passed; direct entries and fixture-assisted exercises are distinguished in the [validation record](../README.md#deploy-and-verify). The earlier static reports were manually confirmed readable. The corrected notebook experience was accepted on 19 November 2026 for bounded local synthetic use; no live deployment result or environment qualification is implied. The storage/network continuation was accepted on 20 November 2026 for bounded local synthetic use. Workload administration, scripts and live pilot tests remain separate work.

See [Sources and gaps](SOURCES.md) for the evidence supporting this outline.

The approved design comprises the [native VM-data and VM-network walkthrough](NATIVE_STORAGE_NETWORKING.md) and [storage/networking notebook specification](STORAGE_NETWORKING_WORKFLOW_DESIGN.md). It preserves one shared domain operation with independent host evidence, protects management connectivity and specifies a separate schema 5 continuation of the accepted deployment record. The walkthrough and evidence design were approved on 19 November 2026. The notebook now includes the Storage and networks controls, independent SN01–SN10/P04 interpretation, actual native outcome and issue history, and strict schema 5 continuation. Local synthetic model/widget tests and focused independent reviews are complete; both synthetic paths, direct-entry checks, the main opening/diagrams and explicit continuation passed native VS Code checks. Initial export readability was manually confirmed. Six review corrections now pass a fresh 175-test suite, targeted independent review and focused native revalidation. Retained-evidence/history readability, independent drafts, delayed-action timing, rejected imports, final artifact replay and notebook save are verified. The corrected storage/network experience was accepted on 20 November 2026 for bounded local synthetic use. No live result or full PoC acceptance is claimed.

The approved next-segment design comprises the [native Oracle Linux template/test-VM walkthrough](NATIVE_TEMPLATE_VM.md) and [notebook evidence specification](TEMPLATE_VM_WORKFLOW_DESIGN.md). It defines a qualified OVA-to-registered-template route, creation of one new test VM, boot/identity verification and small guest filesystem, DNS and connectivity checks for both topologies. An imported appliance or a portal Up status alone cannot satisfy those outcomes. Partial effects, actual object identities and fresh rechecks remain visible. The walkthrough, bounded simple path and schema 6 design were approved on 20 November 2026. Schema 6 preserves schema 5 history with explicit depth/size budgets and is now implemented in the five-stage notebook segment. Exact artifact selection and source/environment qualifications remain open. The corrected combined suite passed 265 offline tests in 527.737 seconds. Both integrated topology paths passed bounded synthetic native VS Code checks on 21 November 2026, including direct wrong-checksum entry/correction, fixture-assisted scenarios and actual restart/reopen with retained history and stale checks. Shawn confirmed three exact HTML reports readable. These local results establish the notebook dependency for the prioritized live-migration and planned-maintenance experience; they do not establish live OLVM readiness. Customer handoff/scripts and real deployment validation are deferred, with scope and timing TBD.

The live-migration segment approved on 20 November 2026 retains the original VM creation/start history,
checks the actual source and peer destination, and requires fresh destination guest
checks plus bounded interruption observations. One migration attempt is covered;
retry/reverse moves need a separate reviewed continuation. A changed boot cannot
pass continuity. The six-stage Live migration notebook segment and schema 7 are
implemented on the accepted schema 6 template/VM runtime. Its corrected combined
offline suite passed 325 tests in 1271.279 seconds. Independent review and bounded
synthetic native VS Code checks for both topologies are complete, including actual
kernel restart/reopen, fresh destination recovery and main-notebook integration.
See the [local validation details](../README.md#live-migration-continuation). Planned maintenance notebook implementation is accepted for bounded local synthetic use.

The planned-maintenance segment approved on 20 November 2026 distinguishes automatic evacuation,
separate manual test-VM evacuation and an already-clear host. It requires complete
inventory, a protected peer, observed maintenance and return, restored SHE duties
where applicable, and fresh host/guest evidence. The portal SHE local-mode behavior
requires installed-build qualification against the Oracle-linked upstream guidance.
An already-clear cycle does not claim another migration. These are approved design
choices. Task16 implements the seventh notebook tab against this contract and is accepted for bounded local synthetic use. See the [maintenance validation details](../README.md#planned-host-maintenance-continuation). No maintenance target action or live validation is implied.
