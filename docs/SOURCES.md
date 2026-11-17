# Sources, reusable material, and gaps

Initial read-only inventory dated 10 November 2026; additional sources carry their own review dates below. Relative links assume the three OLVM project folders remain siblings. These references do not bundle the source projects or grant permission to publish them.

## Evidence basis

The review inspected the source documentation and selected code paths; it did not execute the installers, rerun tests, inspect a live target, or revalidate external product requirements. The source checkouts had no reported tracked/untracked changes in Git short status during inspection. Locally observed HEADs were:

- `OLVM_BOOT_FROM_SAN`: `28860e6061ab846c3bd1654be6a4197ade949444`.
- `OLVM-AI-INSTALLER`: `1913606e3c8c8622d1bb0c41e575bad99bbfdb41`.

These are local source checkpoints, not a fresh remote-synchronization check. The [baseline provenance record](../../OLVM-AI-INSTALLER/docs/BASELINE_PROVENANCE.md) records the original import and hashes; those import hashes were not recomputed here.

Distinguish **inspected documentation/code**, **historical reported test results**, **proposed reuse**, and **live validated outcomes**. This kickoff supplies the first and third; no new live outcome is established. Customer correspondence and local task history are deliberately excluded from this shareable source map.

## Reuse and gap map

| Material inspected | Proposed reuse | Limits and work needed |
| --- | --- | --- |
| [SAN toolkit overview](../../OLVM_BOOT_FROM_SAN/README.md) and [installer guide](../../OLVM_BOOT_FROM_SAN/installer/README.md) | Role separation, prerequisite checklist, installation stages, native setup handoffs, reboot checks, host enrollment, and administrator handoff. | Describes an engineering wrapper with SAN assumptions. Extract explained native steps; verify current Oracle requirements and identify wrapper-only policies instead of presenting them as vendor requirements. |
| [Workbook guide](../../OLVM_BOOT_FROM_SAN/docs/WORKBOOK_GUIDE.md) | Planned-versus-observed values, baseline/change/run/evidence IDs, expected/actual outcomes, pending work, and recovery records. | SAN-centric fields need a general-install mapping. JSON-to-XLSX transfer is manual; neither workbook entries nor formula totals prove acceptance. Keep populated records outside this project. |
| [SAN installer code](../../OLVM_BOOT_FROM_SAN/installer/olvm_install.py), especially `collect_inputs`, `choose_san_baseline`, `storage_snapshot`, and `os_checks` | Understand checks and recovery boundaries behind the prose. | `storage_snapshot` requires SAN baseline validation for host/SHE roles; this is a concrete reason not to use the inherited script unchanged for local-boot installation. Inspection is not live validation. |
| [Import provenance](../../OLVM-AI-INSTALLER/docs/BASELINE_PROVENANCE.md), [imported guide](../../OLVM-AI-INSTALLER/installer/README.md), and [imported installer](../../OLVM-AI-INSTALLER/installer/olvm_install.py) | Trace inherited behavior and avoid treating a snapshot as a new release. | Provenance explicitly leaves general-install adaptation and live OLVM/SAN validation pending. External procedure checks were retained from 27 October 2026, not repeated by the import. |
| [Discovery](../../OLVM-AI-INSTALLER/src/olvm_installer/services/discovery.py): `inspect_local`, `augment_eligibility` | Candidate checklist for identity, OS/kernel, boot/root topology, resources, DNS/time, installation evidence, initramfs, and repositories. | Local observation code is not a complete customer collection workflow. An observed resource is not proof of its approved assignment. Missing evidence must remain unknown. |
| [Exports](../../OLVM-AI-INSTALLER/src/olvm_installer/services/exports.py): `export_observation` | Minimize shared evidence through selected typed fields and explicit unknown/withheld states. | Projection is not an authorization boundary or a guarantee that all permitted fields are appropriate to share. A site's trusted export policy and actual payload review remain necessary. |
| [Decisions](../../OLVM-AI-INSTALLER/src/olvm_installer/services/decisions.py): `record_decision`, `invalidate_decisions`, `question_frontier` | Record decisions separately from reports/proposals, reuse valid answers, and reconsider affected choices when evidence changes. | Seven coded questions do not cover the full runbook. SHE/NFS recommendations are implementation choices, not approved defaults for this new project. |
| [Eligibility](../../OLVM-AI-INSTALLER/src/olvm_installer/services/eligibility.py), [boot](../../OLVM-AI-INSTALLER/src/olvm_installer/services/boot.py), and [repositories](../../OLVM-AI-INSTALLER/src/olvm_installer/services/repositories.py) | Candidate evidence checks, explicit rejection conditions, local-boot distinctions, and repository-profile comparisons. | The capability table is dated 5 November 2026. SHE appliance and remote engine/cluster evidence remain unqualified; local-boot acceptance is narrow. Repository checks assume already provisioned routes. These are not a current support matrix or installation procedure. |
| [Plans](../../OLVM-AI-INSTALLER/src/olvm_installer/services/plans.py) and [state](../../OLVM-AI-INSTALLER/src/olvm_installer/services/state.py) | Phase ordering, target identity, preserved checkpoints, and separation of proposed actions from observed outcomes. | Phase plans are not executable or qualified procedures. File integrity and locks do not establish execution authority. Manual recovery still needs observed-state reconciliation before continuation. |
| [Operator guide](../../OLVM-AI-INSTALLER/docs/operator-guide.md) | Distinguish approval consistency, effective authority, synthetic diagnostics, and live behavior. | Production authorization remains blocked; the inherited standalone script is outside these guards. Recorded qualification results do not establish live OLVM installation, resilience, or recovery. No authority is transferred to this project. |
| [Historical plugin design](../../OLVM-AI-INSTALLER/docs/superpowers/specs/2026-11-05-olvm-installer-plugin-design.md) | Discovery before questions, separate boot/engine/data storage identities, native secret handling, stop conditions, and acceptance evidence. | Historical approved product direction, superseded here by the documentation-first pivot. Assess individual requirements rather than importing its architecture or full scope. |
| [Historical executor design](../../OLVM-AI-INSTALLER/docs/superpowers/specs/2026-11-09-protected-podman-executor-design.md) | Background for a future, separately scoped automation review. | Protected service/container design is not required for customer-led native installation. Do not resume qualification or implementation as part of this kickoff. |

The [SAN best-practices document](../../OLVM_BOOT_FROM_SAN/docs/OLVM_SAN_Boot_Deployment_Best_Practices.docx) and [blank workbook](../../OLVM_BOOT_FROM_SAN/docs/OLVM_SAN_Deployment_Record.xlsx) were located through the toolkit references. Their binary contents and layout were not re-reviewed in this kickoff. Consult them directly when drafting the SAN extension; reference rather than duplicate them.

## Prioritized documentation gaps

1. **Bound the examples for both approved paths.** SHE plus standalone Manager coverage and the PoC success criteria are settled in the brief, including VM networking and planned host maintenance. Starting nodes have Oracle Linux 9 or 8 Minimal Install with hostnames, IP addresses, DNS, and time synchronization preconfigured. Shared storage is expected to be provisioned and presented beforehand; OLVM storage-domain creation remains in the PoC. Define exact role-specific platform versions, host boot and shared-storage examples, remaining software preparation, and detailed acceptance measurements for each path. Validate the preconfigured prerequisites during readiness checks.
2. **Refresh primary evidence.** Reconcile role-specific OS/kernel/Manager/cluster/appliance requirements, repositories, security constraints, and sizing for that exact example. Preserve source section, access date, and unresolved conflicts. Do not inherit wrapper thresholds as product requirements.
3. **Write a complete native path.** Guide the administrator to perform preparation and each native prompt/action, then supply results for interpretation. Explain target role, required access, purpose, expected observations, and verification. The resulting procedure must stand alone without requiring the wrapper, AI, or a plugin. Include approved-mirror preparation or explicitly bound that variation.
4. **Write failure and recovery branches.** Cover precheck failure, update/reboot failure, partial engine setup, lost management access, enrollment mismatch, and storage identity uncertainty. Bind recovery advice to current native procedures and observed state; do not assume rerunning is safe.
5. **Define acceptance and evidence.** Map the guided session's decisions, actions, supplied outputs, issues, corrections, and verification results to the deployment/troubleshooting documentation and script deliverables required in the brief. Separate installation checks from workload, HA/failover, and restore testing. Use the existing workbook concepts and retain unresolved outcomes. Keep customer operational records outside the shareable repository. Plan any disruptive pilot separately.
6. **Specify the required script deliverables.** Plan a reusable prerequisite-check script and an installation script derived from the assistant session's inputs and outputs. Delivery is required; execution remains optional and customer-controlled. Once the native path is reviewable, define script coverage, environment inputs, secret handling, manual steps, and validation before implementing. A completed native installation is not proof that a generated script works. Decide source reuse then; no service/module is approved for import now.

## Additional source material

### Secondary-site recovery rehearsal from copied block storage

Added 17 November 2026 as background for the separate DR runbook. A locally retained field report and screenshot sequence describe a two-instance experiment involving copied storage-domain LUNs, domain import/activation, destination network mapping, and VM import/start. The source author reports success; inspecting its screenshots is not independent execution or a complete recovery acceptance test. Customer identification, raw narrative, screenshots, inventory details, and local artifact locations remain outside this shareable source map.

Proposed reuse is to separate storage-copy availability, domain recognition, activation, VM registration, and guest validation into explicit evidence checkpoints for an isolated rehearsal. Copy consistency, source/destination isolation, storage ownership, dependency completeness, cleanup, replication resumption, exact supported versions, and measured recovery outcomes require separate qualification. The source has unresolved replication-direction and copy-method wording; it must not be adopted as a validated procedure. This background does not expand the current installation PoC or establish production failover/failback readiness.

### Jupyter access through VS Code

Reviewed 17 November 2026 for the customer-launched notebook preference and the [installation/access guide](GETTING_STARTED_JUPYTER.md):

- [Jupyter notebooks in VS Code](https://code.visualstudio.com/docs/datascience/jupyter-notebooks): the existing Microsoft Jupyter extension, opening notebooks, workspace trust, selecting a kernel, and running a cell.
- [Manage Jupyter kernels](https://code.visualstudio.com/docs/datascience/jupyter-kernel-management): local Python kernels require `ipykernel`; the full `jupyter` package is not required for that local VS Code workflow.
- [Python environments in VS Code](https://code.visualstudio.com/docs/python/environments): creating a project environment and selecting its interpreter.

These sources support the short setup guide. The representative notebook now uses `ipykernel` and `ipywidgets` for local controls; see the [widget installation reference](https://ipywidgets.readthedocs.io/en/stable/user_install.html). The prototype covers topology selection, supplied OS identity, save/reopen, and HTML export. A native VS Code walkthrough on 17 November 2026 exercised both diagrams, synthetic evidence handling, restart recovery, and HTML export, including visual review of the static record in VS Code's integrated browser; see the [tested environment and limits](../README.md#prototype-checks). These local checks do not establish live OLVM readiness. Windows-specific onboarding is outside the current focus.

### Networking and planned host maintenance

Reviewed 16 November 2026 to support the added PoC success criteria:

- [Oracle OLVM networks](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-admin-networks.html): creating logical VM networks, assigning networks to hosts, and connecting VM interfaces. Use to develop the two-host network and guest-connectivity checks.
- [Oracle OLVM hosts](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-host-tasks.html): entering maintenance, migration prerequisites and capacity, and returning a host to service. Use for the planned maintenance exercise; resolve SHE-specific Engine handling separately before executable instructions.

These are procedure references, not evidence of a completed deployment or maintenance test.

### Oracle Luna — Deploy Oracle Virtualization - from Setup to Administration

- **Source:** [Deploy Oracle Virtualization - from Setup to Administration](https://luna.oracle.com/lab/334310b2-6273-4576-bd84-1f7ae1307f3a/steps).
- **Added and inspected:** 12 November 2026. Content was accessible in an authenticated browser tab on recheck, superseding the initial sign-in-only observation. The page describes a direct-link-only lab.
- **Observed installation coverage:** an OLVM 4.5/Oracle Linux 8 example using a dedicated Manager and two KVM hosts. The lab provisions infrastructure in OCI using Ansible, then explains native engine setup, portal access, host enrollment, networking, shared storage, templates, and test workloads. It discusses SHE conceptually; its demonstrated Manager installation uses dedicated infrastructure, not the SHE deployment path.
- **Related material:** VM and storage migration, engine backup, monitoring, snapshots, and user/role administration. Keep those topics mapped to the separate related runbooks; the backup exercise is not a demonstrated DR restore.
- **Proposed use:** assess the lab's explanations of actions and purpose, validation checklists, and portal walkthroughs during the scope/end-goal discussion about what administrators should see, understand, and control. It offers a standalone-installation and learning-flow reference; SHE procedures still need separate sources.
- **Evidence limit:** content inspection only, not a command-by-command technical audit or live validation. No lab was launched or executed. Recheck version-specific instructions, lab shortcuts, topology assumptions, and operational claims against current product documentation before adapting them.

## Primary-source refresh queue

The following links are carried from the inspected materials as research starting points. They were **not opened or revalidated in this kickoff**; they do not substantiate a current support claim here.

- [Oracle OLVM release notes](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/relnotes/relnotes-whatsnew.html): release/build changes and compatibility.
- [Manager requirements](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/arch/architecture-manager-reqs.html) and [KVM host requirements](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/arch/architecture-kvm-reqs.html): role-specific baselines.
- [Manager preparation](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-manager-install-prepare.html) and [KVM preparation/enrollment](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-manager-install-kvm.html): native preparation and repository requirements.
- [Self-hosted engine overview](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-hosted-engine-deploy.html), [prerequisites](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-deploy-prereqs.html), [deployment steps](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-deploy-tasks.html), and [additional hosts](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-add-node.html): resolve appliance/host combinations and topology-specific steps.

Locate and validate the applicable native troubleshooting/recovery references during drafting; none is newly qualified by this inventory. The [project brief](PROJECT_BRIEF.md) turns these gaps into the proposed first-runbook outline.
