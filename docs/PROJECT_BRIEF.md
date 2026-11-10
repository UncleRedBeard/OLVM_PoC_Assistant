# OLVM PoC Assistant — project brief

10 November 2026 · Initial documentation draft

## Purpose and success

An administrator should be able to explain what an installation step changes, perform it using native procedures, compare the result with an expected observation, and know when to stop and how to investigate or recover. The manual path must stand on its own. Optional customer-controlled automation must map to the same understandable steps and evidence.

A first runbook is ready for pilot review when it has a bounded, source-checked platform/topology, complete native steps, verification and failure handling, and an explicit acceptance checklist. Pilot review is not live validation. Successful deployment, resilience, and recovery claims require retained observations from separately authorized tests.

## Decisions, working baseline, and proposals

| Status | Direction |
| --- | --- |
| User decision | Pivot to a local OLVM PoC Assistant project focused on customer understanding of native installation, verification, and recovery. |
| User decision | Automation is optional and customer-controlled; a plugin or AI service is not required. |
| User decision | This kickoff inventories existing material and creates starter documentation only. |
| Working baseline retained from prior direction | General OLVM installation first; host boot from SAN as the first extension. |
| Scope boundary | Keep migration, routine administration, and disaster recovery in separate related runbooks. Installation failure handling remains part of the installation runbook. |
| Proposal for review | Use a fresh installation on locally booted hosts as the first general-install example, with self-hosted engine as the main narrative and an explicitly separated standalone alternative. The source toolkit defaults to SHE; that does not settle this project's first-release coverage. |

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
| 4. Install the Manager | Explain the chosen native SHE deployment flow; if included, give standalone Manager its own branch. Identify each native prompt and distinguish credentials from recordable choices. | Manager access/identity and role-specific setup evidence; stop after partial native setup and preserve logs/checkpoints before any supported recovery attempt. |
| 5. Verify the engine and enroll hosts | Explain engine-VM checks separately from bootstrap-host checks, trusted access, intended cluster selection, native host enrollment, and SHE participation where applicable. | Actual host/engine state, platform compatibility, network changes, and expected identity; stop on mismatches rather than silently moving or reinstalling hosts. |
| 6. Establish the PoC baseline | Specify required data storage and networks, a bounded test workload if selected, and the remaining administrator tasks. Identify fencing and backup prerequisites for any later resilience test. | Expected versus observed connectivity/storage/workload results; failed checks remain unresolved, not accepted through a healthy host status. |
| 7. Installation acceptance and handoff | Separate installation completion, workload readiness, and optional resilience/restore acceptance. Record remaining work and evidence references. | Named checks and owners with Pass/Fail/Blocked/Not tested outcomes; no HA, failover, restore, or performance claim without the corresponding test evidence. |
| 8. Failure reference and continuation | Map common failures to native logs, known checkpoints, diagnosis, supported recovery sources, and conditions for resuming. | State what is safe to inspect and what requires a new change decision; do not clear records or rerun partial deployment merely to bypass a stop. |

For each actionable step, use: **purpose → prerequisites and decisions → native action → expected result → verification/evidence → stop condition → recovery or escalation → resume condition**. Record the target role, applicable versions, source section/check date, and whether the step changes the system. Keep secrets out of examples and evidence templates.

## Related runbooks

- **SAN boot extension:** add private boot-LUN identity, path/fabric evidence, boot recovery, and SAN acceptance to the general flow. Reference the existing SAN guide and workbook instead of duplicating them now.
- **Migration:** address source/destination prerequisites, data movement, conversion where applicable, cutover, downtime, validation, and rollback separately. No zero-downtime promise.
- **Administration:** day-two operations, maintenance, patching, monitoring, and ownership.
- **Disaster recovery:** protected backup scope, failure scenarios, documented restore procedures, and measured recovery objectives. An installation repair is not a DR rehearsal.

## Remaining scope choices

The main review choice is whether the first runbook covers **SHE only or SHE plus standalone Manager**. The proposed main narrative is SHE, with standalone coverage explicitly bounded rather than interleaved.

Before command-level drafting, also settle the primary platform/version and storage example, OS installation depth, and whether acceptance ends at enrolled hosts or includes a test VM. Reuse existing evidence for observable facts; ask administrators only for missing intent, constraints, and decisions. These choices are recorded for the next review.

## Next reviewable step

Review the proposed first-runbook coverage, then prepare a source-checked native procedure draft for that bounded example. Resolve version/topology uncertainties against current Oracle documentation before adding executable commands. Keep all live checks and optional automation as subsequent, separately scoped work.

See [Sources and gaps](SOURCES.md) for the evidence supporting this outline.
