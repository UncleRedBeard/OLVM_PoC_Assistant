# OLVM PoC Assistant — project brief

16 November 2026 · Scope and success criteria under review

## Purpose and success

An administrator should be able to explain what an installation step changes, perform it using native procedures, compare the result with an expected observation, and know when to stop and how to investigate or recover. The manual path must stand on its own. Optional customer-controlled automation must map to the same understandable steps and evidence.

A first runbook is ready for pilot review when it has a bounded, source-checked platform/topology, complete native steps, verification and failure handling, and an explicit acceptance checklist. Pilot review is not live validation. Successful deployment, resilience, and recovery claims require retained observations from separately authorized tests.

## Audience and SC involvement

The intended administrator has extensive VMware experience and little or no OLVM knowledge. Linux familiarity varies from experienced but not seasoned to primarily Windows administration with little practical Linux experience. These are audience assumptions for this project, not claims about every administrator or industry.

SCs remain attached to the PoCs, ideally acting as coaches and support facilitators. The experience should build on existing virtualization knowledge while explaining the Linux and OLVM details required for the work.

## Interactive opening experience

The administrator starts with an OLVM summary, the planned PoC coverage, and the approved success criteria. The assistant must ask which deployment type they will use **before displaying the planned deployment architecture diagram**.

| Deployment choice | Planned arrangement | Project preference |
| --- | --- | --- |
| Three-node standalone Manager | One dedicated Engine node, KVM host01, and KVM host02. | Default/preferred PoC deployment. |
| Two-node self-hosted engine (SHE) | KVM host01 and KVM host02, with the Engine running as a VM on the KVM hosts. The Engine VM is shown separately from the two host nodes. | Supported alternative. |

This preference belongs to this project's PoC design; it is not a claim that Oracle universally recommends standalone deployment. The administrator chooses their path even though the three-node option is presented as preferred.

Once selected, show the architecture for that deployment type, including Engine placement, both KVM hosts, relevant networks, shared storage, the test VM, and its migration path. Identify it as the planned architecture. Exact storage/network details still depend on later environment decisions.

The experience must be interactive: the deployment choice determines the diagram and the applicable guidance. If the administrator changes the choice, the displayed architecture must reflect the new selection. These are recorded requirements; an interface has not been implemented, and its delivery format and subsequent interactions remain under discussion.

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

For each criterion, retain expected and actual observations with Pass/Fail/Blocked/Not tested status. Detailed prerequisites, steps, and acceptance measurements remain to be drafted. Native networking and host-maintenance references are listed in [Sources](SOURCES.md).

## Decisions, working baseline, and proposals

| Status | Direction |
| --- | --- |
| User decision | Pivot to a local OLVM PoC Assistant project focused on customer understanding of native installation, verification, and recovery. |
| User decision | Automation is optional and customer-controlled; a plugin or AI service is not required. |
| User decision | General-installation coverage includes both self-hosted engine (SHE) and standalone Manager, with distinct installation paths. |
| User decision | Three-node standalone is the preferred/default PoC deployment; two-node SHE is the alternative. Ask the administrator to choose before showing the matching architecture diagram. |
| User decision | The opening experience is interactive and presents an OLVM summary, PoC coverage, success criteria, and the selected planned architecture. |
| User decision | This kickoff inventories existing material and creates starter documentation only. |
| Working baseline retained from prior direction | General OLVM installation first; host boot from SAN as the first extension. |
| User decision | PoC acceptance includes storage, VM networking, template import, VM creation, live migration, and planned host maintenance as detailed above. |
| Scope boundary | Keep broader migration, routine administration, and disaster recovery in separate related runbooks. The bounded PoC demonstrations above and installation failure handling are included in the initial runbook. |
| Proposal for review | Use fresh installations on locally booted hosts for the first general-install examples. Platform/version, storage examples, OS-install depth, and detailed acceptance measurements remain to be settled for the two approved paths. |

## Initial boundaries

The current deliverable is an outline and source/gap map. It does not copy or adapt the legacy codebase, deliver an executor/service/plugin, install packages, run host or target tests, activate anything, or create/publish a Git repository. Historical execution approvals do not transfer to a new architecture or target.

The inherited installer is a reference implementation, not the general-install path: its compute and self-hosted-engine roles retain mandatory SAN-root checks. Historical plugin and protected-executor designs are background, not the required architecture for this project.

No current OS/kernel/build/support matrix is asserted here. The existing documents contain version-specific assumptions that need fresh primary-source review for the selected topology. Package and repository access still needs an approved source or mirror even when AI is absent.

## Proposed first runbook outline

Working title: **General OLVM installation — native procedures and verification**. The stages below are editorial scope, not commands to execute.

| Stage | Content to write | Evidence and stop/recovery boundary to specify |
| --- | --- | --- |
| 1. Scope and installation map | Explain Manager, KVM hosts, engine placement, host boot storage, engine storage, and VM-data storage. State chosen versions, topology, assumptions, exclusions, and owners. | Approved choices and primary references; stop if a supported combination or intended storage role is unresolved. Local host boot does not imply local-only engine/data storage. |
| 2. Readiness and recovery access | Sizing, installation media/profile, DNS/time, addressing, management connectivity, security policy, repository/mirror access, and console access. Separate observable facts from administrator decisions. | Planned-versus-observed checklist and approved evidence location; stop on discrepancies or missing recovery access. |
| 3. Prepare the operating systems | Explain native role-specific OS preparation, repository configuration, package policy, prechecks, and update/reboot sequence. Establish which OS-install steps are included versus prerequisites. | Before/after OS, kernel, repository, and precheck observations; define failed-update and failed-boot escalation without promising automatic rollback. |
| 4. Install the Manager | Provide distinct native SHE deployment and standalone Manager installation branches. Explain each branch's prerequisites and native prompts, distinguishing credentials from recordable choices. | Manager access/identity and role-specific setup evidence; stop after partial native setup and preserve logs/checkpoints before any supported recovery attempt. |
| 5. Verify the engine and enroll hosts | Cover verification for both Manager paths. For SHE, distinguish engine-VM checks from bootstrap-host checks; for standalone, verify the separate Manager. Explain trusted access, cluster selection, native host enrollment, and SHE participation where applicable. | Actual host/engine state, platform compatibility, network changes, and expected identity; stop on mismatches rather than silently moving or reinstalling hosts. |
| 6. Establish the PoC baseline | Configure data storage and VM networking on both hosts, import the Oracle Linux template, and create the test VM. Identify fencing and backup prerequisites for any later resilience test. | Expected versus observed connectivity/storage/workload results; failed checks remain unresolved, not accepted through a healthy host status. |
| 7. PoC acceptance and handoff | Demonstrate live migration and a planned host-maintenance cycle against the approved criteria above. Record remaining work and evidence references. Keep resilience/restore testing separately scoped. | Named checks and owners with Pass/Fail/Blocked/Not tested outcomes; no HA, failover, restore, or performance claim without the corresponding test evidence. |
| 8. Failure reference and continuation | Map common failures to native logs, known checkpoints, diagnosis, supported recovery sources, and conditions for resuming. | State what is safe to inspect and what requires a new change decision; do not clear records or rerun partial deployment merely to bypass a stop. |

For each actionable step, use: **purpose → prerequisites and decisions → native action → expected result → verification/evidence → stop condition → recovery or escalation → resume condition**. Record the target role, applicable versions, source section/check date, and whether the step changes the system. Keep secrets out of examples and evidence templates.

## Related runbooks

- **SAN boot extension:** add private boot-LUN identity, path/fabric evidence, boot recovery, and SAN acceptance to the general flow. Reference the existing SAN guide and workbook instead of duplicating them now.
- **Migration:** broader source/destination migration, data movement, conversion where applicable, cutover, downtime, validation, and rollback. The initial PoC includes the bounded live-migration demonstration above. No zero-downtime promise.
- **Administration:** broader day-two operations, patching, monitoring, and ownership. The initial PoC includes the bounded planned host-maintenance cycle above.
- **Disaster recovery:** protected backup scope, failure scenarios, documented restore procedures, and measured recovery objectives. An installation repair is not a DR rehearsal.

## Remaining scope choices

Coverage of **SHE plus standalone Manager is approved**. Both paths need their own prerequisites, installation steps, verification, and failure/recovery guidance; neither is optional coverage.

Before command-level drafting, settle the primary platform/version and storage example, OS installation depth, and detailed acceptance measurements for the approved criteria. Test-VM creation, networking, live migration, and planned host maintenance are required outcomes. Reuse existing evidence for observable facts; ask administrators only for missing intent, constraints, and decisions.

## Next reviewable step

Continue defining what the end user/administrator should see, understand, and control after the interactive overview and deployment selection. The opening requirements above are settled; delivery format and subsequent interactions remain open. Complete this discussion before drafting installation procedures; the outline above is a starting point for review, not a complete user-experience design.

After that review, resolve the remaining example choices and version/topology uncertainties against current Oracle documentation before adding executable commands. Keep all live checks and optional automation as subsequent, separately scoped work.

See [Sources and gaps](SOURCES.md) for the evidence supporting this outline.
