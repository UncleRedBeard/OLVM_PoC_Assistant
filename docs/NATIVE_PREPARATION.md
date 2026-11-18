# Native preparation before OLVM deployment

Source review and design approval: **18 November 2026**. Status: **approved preparation design; not executed against OLVM systems**. Approval retains all source and environment qualifications below. The notebook implements Checkpoint A only. These commands describe later administrator actions; opening this document does not execute or authorize them. Engine setup, SHE deployment, host enrollment and storage-domain creation are subsequent handoffs, not procedures implemented here.

Use this with the [readiness checklist](READINESS_CHECKLIST.md), [source catalog](SOURCES.md#readiness-primary-sources), and [Checkpoint B design](CHECKPOINT_B_DESIGN.md). Keep the manual procedure usable independently of the notebook. The administrator performs approved changes; the SC helps interpret evidence and resolve qualifications.

## 1. Select the role and qualify the example

The preferred PoC has a dedicated standalone Engine and two KVM hosts. The alternative has two SHE hosts and a separate Engine VM. Physical hosts use local boot; shared VM-data storage is a different resource. Choose NFS, iSCSI or FC explicitly for each shared resource. No protocol is selected by this draft.

| Path | Documented candidate boundary | Proposed teaching example and remaining qualification |
| --- | --- | --- |
| Standalone Engine, OL9 | On-premises OL9.7 or later 9.x, Minimal Install, UEK R8; standalone support starts at `ovirt-engine-4.5.5-1.71`. [S01][s01], [S03][s03] | OL9.7/UEK R8 on a dedicated node; select a currently available full Engine build at or above that floor. The package/precheck order is unresolved: stop at E9 below. |
| Standalone Engine, OL8 | On-premises OL8.8 or later 8.x, Minimal Install; UEK R6/R7 or RHCK. [S01][s01] | OL8.10/UEK R7 is a retained example, not a tested combination. Qualify its current Engine 4.5 build and content route; do not apply the OL9 build floor as an OL8 rule. |
| Ordinary KVM host, OL9 | OL9.6 or later 9.x, Minimal Install, UEK R8; Engine at least `4.5.5-1.65`, cluster compatibility 4.7, no Gluster/HCI cluster. [S05][s05] | OL9.7/UEK R8 on both physical hosts. Observe the deployed Engine and chosen cluster before each enrollment. |
| Ordinary KVM host, OL8 | OL8.8 or later 8.x; S05 lists UEK R6/R7 or RHCK. | OL8.10/UEK R7 on both hosts. OL8 UEK R8 is excluded from this example: S02 conflicts with S05 and [S22, Oracle's kernel release matrix][uek-matrix]. Resolve that variation separately. |
| First SHE host | Applicable KVM baseline plus qualified appliance and dedicated Engine storage. [S06][s06], [S07][s07], [S12][s12] | Same-major OL9 hosts/OL9 Engine guest, or retained OL8 hosts/OL8 guest. Exact host releases, appliance build, guest release and CPU/RAM/disk requirements remain to qualify. |
| Additional SHE host | Prepare as a KVM host, then use the additional-SHE enrollment path. Existing Engine storage is detected. [S20, Additional SHE hosts][she-add] | Match the qualified physical-host release and intended cluster. Do not run initial SHE deployment again or demand an empty existing Engine domain. |

Hardware minima are capacity boundaries, not a promise that the planned workload fits:

| Role/resource | Documented minimum | Example selection and qualification |
| --- | --- | --- |
| Small standalone Engine | 2 CPU cores, 4 GB available RAM, 25 GB local writable disk, one 1-Gbps NIC. [S01][s01] | Propose Oracle's recommended 4 cores, 16 GB RAM, 50 GB disk and two NICs; qualify local capacity and intended services. Never combine the standalone Engine and managed KVM roles on one node. |
| Each KVM host | 64-bit dual-core CPU with enabled VT-x/AMD-V and NX; 2 GB RAM; one 1-Gbps NIC; 60 GB local writable disk, allocated as `/` 30 GB, `/boot` 1 GB, `/var` 29 GB. [S02][s02] | Guest workloads, migration and maintenance determine additional CPU/RAM/network capacity. No fixed host sizing example is accepted without the planned VM requirements and surviving-host capacity calculation. |
| SHE-specific capacity | Two or more hosts, at least 5 GB appliance-extraction space, and a dedicated Engine storage resource of at least 74 GB. [S06][s06], [S07][s07] | Qualify the selected appliance's guest CPU/RAM/disk and reserve that capacity on every intended Engine-capable host. The generic KVM minimum does not establish sufficient SHE-host capacity. |

S06 Table 5-1 identifies appliance families: `4.5-20240306.x.x.x` contains the OL8 Engine family; `4.5-20260211.x.x.x` contains the OL9 family. The `.el8`/`.el9` suffix identifies the **host package platform**, not the guest OS. The `x` components are vendor notation, not installable versions. S06 permits independent host/guest releases, while S07 requires the same release. Same-major examples avoid choosing the disputed cross-major branch; they do not prove exact compatibility or appliance sizing.

Before continuing, record the selected OS/kernel, full package name/epoch/version/release/architecture, source and observation date, actual appliance content/resources where applicable, role, and approved content route. A documented minimum is not proof that a repository offers the chosen build. Unknown exact builds, a disputed combination, or absent resource evidence stops the affected branch before installation. Consult the content owner/Oracle support and return to R02/R05/R14/R15/R20 as applicable.

**Security stop:** [S15][s15] says OL9 Manager installation on a FIPS-enabled OL9 system is unavailable pending errata. [S16][s16] describes Bug 39766069 and a workaround, but does not identify a generally qualified fixed build. An affected FIPS-required profile remains blocked; neither patching vendor SQL nor disabling FIPS is adopted here. FIPS preparation belongs before deployment. Retain the customer's security policy, SELinux and firewall requirements. IPv6 must remain enabled on the Manager even when the planned network uses IPv4. [S09][s09]

## 2. Keep a preparation record

Before each change, identify the node, approved access method, action, expected effect, recovery contact and evidence location. Use the existing stable IDs: `engine`, `host01`, `host02`, planned `engine-vm`; storage is `vm-data` and, for SHE, `engine-storage`. Names below are generic roles, not permission to operate a similarly named system.

Retain the Checkpoint A baseline unchanged. Record preparation as new actions and observations against a qualified change plan. After installation, an expected package change must not be misrepresented as evidence that the node is still pristine Minimal Install. Unexpected changes reopen the affected A checks. Record actual observation time/timezone separately from when output was supplied or interpreted.

| Review | Meaning of the next handoff |
| --- | --- |
| `engine-deploy` | Standalone Engine packages and precheck qualified; ready for the later Engine configuration procedure. |
| `she-first-deploy` | Named first host and preparable Engine-storage prerequisites qualified; ready for later native SHE deployment. Operation-created storage access, host02 and VM-data evidence remain explicit obligations. |
| `host-enroll` | Named ordinary/additional-SHE host prepared for enrollment into an observed Engine/cluster. Enrollment-created dependencies remain pending. |
| `storage-attach` | After enrollment/client preparation, named VM-data resource and preparable host prerequisites are ready for the later native attachment workflow. Session/mount/effective-access results created by that action remain pending. SHE Engine storage attaches through its deployment/enrollment path, not a duplicate new-domain step. |
| `host-storage-complete` | After enrollment and the applicable native domain attachment/deployment, the named host's required client/account/storage evidence is complete for every assigned resource. Both hosts must reach this stage before shared-storage PoC acceptance; it cannot gate the attachment that creates its evidence. |

Each result is limited to its named stage. P01 is installed software/boot evidence, P02 stage dependencies, P03 interpreted vendor precheck, and P04 protocol/resource evidence. A successful command is one observation, not the aggregate result. See the [B design](CHECKPOINT_B_DESIGN.md) for exact applicability and retained obligations.

## 3. Prepare the selected software sources

**Target/access:** the selected node, using administrator-approved root/sudo access; content owners administer ULN/Oracle Linux Manager/mirrors. Carry forward R14/R15 rather than asking again for known choices. Inspect configured sources and approved package origins before changing them. Manager requirements prohibit specified developer/unsupported repositories **and installed content from them**; disabling a source does not erase its history. [S01][s01]

| Route | Preparation and evidence |
| --- | --- |
| Oracle public yum | Confirm connectivity and the role's manifest; install the matching release RPM, then inspect what it actually enabled/disabled. |
| ULN / Oracle Linux Manager | Content administrator subscribes the exact node to the selected OS/role channels. Record effective subscriptions and available content; do not paste credentials. Use that route's procedure rather than enabling public yum alongside it. |
| Approved mirror/proxy | Qualify corresponding packages, signatures, dependencies, module metadata and freshness. SHE prerequisites explicitly name access to `yum.oracle.com`; a mirror-only substitution needs qualification, not an assumed exception. |

For public yum, these are **candidate manifests to reconcile with the selected role**, not a command to disable everything else:

| Platform | Named repository content |
| --- | --- |
| OL9 standalone Engine | `ol9_baseos_latest`, `ol9_appstream`, `ol9_kvm_utils`, `ol9_addons`, `ovirt-4.5`, `ovirt-4.5-extra`, `ol9_UEKR8`. S01 and S04's ULN branch require AppStream despite its omission from S04's yum example. |
| OL9 KVM / SHE host | BaseOS, AppStream, KVM Utilities, OLVM 4.5/Extras and UEK R8; reconcile Addons and exact public IDs against the selected release RPM and S05/S12. Their lists mix public/ULN-style IDs. |
| OL8 retained examples | BaseOS, AppStream, KVM AppStream, OLVM 4.5/Extras, Gluster AppStream and the qualified kernel source; reconcile Addons by role. S04/S05/S12 and the effective release-RPM definitions govern the manifest. An enabled Gluster repository is not a decision to deploy Gluster storage. |

After reviewing the transaction and manifest, the documented release-package actions are:

```bash
# OL9 node only
sudo dnf install oracle-ovirt-release-45-el9
# OL8 node only; do not run both branches
sudo dnf install oracle-ovirt-release-45-el8
```

If the appropriate public BaseOS repository needs enabling, the role guides specify `sudo dnf config-manager --enable ol9_baseos_latest` or its OL8 equivalent before release installation. Enable another missing repository only by its verified exact ID. If a named repository is not yet defined, stop for the content owner; do not invent a URL or cross-major substitute. [S04][s04], [S05][s05], [S12][s12]

**Effects:** release installation changes packages and repository configuration. S04 says it enables the necessary module streams; do not add inherited module-reset/stream-switch commands without current qualification. The documented `sudo dnf clean all` removes cached metadata; `dnf repolist` inspects effective sources and can contact them. These are preparation actions, not passive A evidence.

**Expected/evidence:** effective source IDs match the qualified manifest, package transactions use the intended route, and required builds/dependencies are available. Record selected results, transaction outcome and differences, without authenticated URLs. **Stop/resume:** unknown/prohibited content, missing dependencies or conflicting source IDs returns to the content owner. Resume at manifest comparison after the discrepancy is resolved; never blindly repeat the transaction or disable all unrecognized repositories.

## 4. Kernel preparation, updates and reboot

**Target/access:** one named node at a time, through an approved administrative session with known console recovery. The role sequence in section 6 determines when this step is due. OL9 standalone Engine must first resolve E9; this common section does not bypass it.

For a qualified UEK profile, S04/S05/S12 specify:

```bash
sudo dnf install kernel-uek-modules-extra
```

S04's standalone preparation also updates packages before reboot. Where that step applies, use the reviewed transaction form `sudo dnf update`; this draft deliberately omits the source's `-y` so the administrator can inspect and decline unexpected changes. A broader update is not silently added to a KVM/SHE branch whose selected procedure does not require it. Resolve an outdated candidate or precheck update finding against that branch's qualified preparation plan.

**Effects/expected:** package/kernel/initramfs state can change; services may restart. Review the proposed package origins and resulting kernel before accepting. A completed transaction does not prove that the new kernel is running. Record transaction outcome and selected boot kernel; partial failure stops progression and goes to the OS/content owner.

At the documented reboot point, save progress, confirm console access and reboot through the site's approved host-control procedure. Expect session interruption. No automatic retry, boot-order change, kernel-family switch or rollback is supplied here.

After the host returns, independently confirm its inventory identity and new boot event, then inspect:

```bash
cat /etc/oracle-release
uname -r
sudo grubby --default-kernel
```

These observations identify release, running kernel and configured default. Compare `uname -r` with the kernel version in the configured default image path and the approved profile. [Oracle kernel guide][kernel-guide] Record P01 plus current DNS/time/network/storage dependencies affected by the reboot. If the host does not return, identity differs, or the wrong kernel runs, stop and use console/OS support; resume only after fresh identity/boot observations. A reboot request or elapsed time is not completion evidence.

## 5. Interpret the vendor precheck

**Target/access:** the prepared physical node, with root/sudo, source access and the precheck supplied by the qualified OLVM content. First resolve the role's order in section 6. Do not install miscellaneous packages merely to make an unavailable precheck appear.

```bash
sudo olvm-pre-check.py
```

S04/S05/S12 place this check before the relevant configuration/enrollment handoff. Their examples include DNF metadata refresh and a dry-run update: execution can use the network and change local caches even though it does not perform that example update transaction.

**Expected/evidence:** retain target, tool/package version, actual collection time, individual findings, every WARN/FAIL and its explanation. A zero exit status or final success line cannot establish P03 by itself. Check that the role is correct; a sample warning about an Engine already installed is not permission to make that node a KVM host.

**Stop/resume:** failed requirements, unexplained warnings or ambiguous output remain FAIL/BLOCKED. The responsible OS/content/security owner corrects the specific issue through a reviewed action; then recollect affected evidence and rerun the precheck. Never automatically apply suggested repository disabling, firewall/SELinux changes or package repairs. Preserve the original failure and correction history rather than overwriting it with the latest result.

## 6. Follow the applicable role path

### E9 — Standalone Engine on OL9

Complete profile/source review, then **stop before Engine-package installation**. S04's OL9 section installs `ovirt-engine` before update/reboot/precheck, but its later “Check Host Configuration” and “Install the Engine” sections require precheck first. No resolved ordering is asserted here.

Record the conflict, exact selected build and affected steps. Obtain a corrected current Oracle procedure or build-specific support clarification explaining precheck availability and ordering. Only then add the approved sequence to the local action record. The documented package action is `sudo dnf install ovirt-engine`; it is shown here as the **blocked transition**, not an instruction to run it now. After qualification, collect P01–P03 in the resolved order and review `engine-deploy`. Native Engine configuration remains the next separate procedure. [S04][s04]

### E8 — Retained standalone Engine on OL8

For the qualified OL8 profile, follow sources, applicable UEK preparation/update, reboot and precheck. S04's OL8 sequence then installs the Engine package using `sudo dnf install ovirt-engine`. Review its dependency transaction; record the actual installed build and source, not merely the command exit. A different candidate requires profile review before acceptance.

Observe installed software using the local package database, for example `rpm -q ovirt-engine oracle-ovirt-release-45-el8`; preserve the full package identity in P01. Recheck any precheck dependencies changed by installation without pretending the pre-install observation is newer. **Stop** for unknown package origin, partial installation, security conflict or inconsistent profile. The next approved step is `engine-deploy` review, not an automatic invocation of Engine setup. This standalone node does not need KVM-host storage-client evidence merely because shared storage exists elsewhere.

### H — Ordinary KVM host, either qualified OS

Repeat separately for host01 and host02. Apply S05 source preparation, applicable UEK modules/reboot, then precheck. S05 explicitly postpones extra packages until the host is added to the Manager; enrollment installs VDSM and other required packages. Do not preinstall VDSM, create its accounts, or run a generic storage-client package bundle to force a pre-enrollment P04 pass.

Before `host-enroll`, observe the deployed Engine build, selected cluster compatibility/CPU baseline and relevant network-provider restrictions. For an OL9 host, confirm the 4.5.5-1.65 floor and compatibility 4.7; these must now be observations, not planned values. Resolve mixed-OS/OVN or unknown provider combinations before enrollment. Capture currently available storage evidence and identify every enrollment-dependent observation as pending.

**Handoff/effects:** enrollment is a later administrator action that installs the host agent and can change managed networking/firewall state. Afterward, observe its actual result and newly available client/account evidence, then review `storage-attach` for VM-data preparation. Observations created by native domain attachment remain pending until that action occurs; complete `host-storage-complete` afterward. Host Up alone does not satisfy storage or PoC acceptance. Do not make ad hoc NetworkManager/network-script changes after enrollment; use the Manager's supported network workflow. [S05][s05]

### S1 — First SHE host

Name the bootstrap host explicitly. Confirm the planned Engine VM is a separate identity; it has no live services to test yet. Apply S12's host source preparation, applicable UEK modules/reboot and precheck. S12 requires firewalld enabled and running: observe that state; any change to enable/start it requires security-owner review of the effects, followed by a fresh check.

After the precheck and appliance qualification succeed, S12 documents:

```bash
sudo dnf install ovirt-hosted-engine-setup ovirt-engine-appliance
```

Inspect the transaction's exact appliance family/build before accepting; an unversioned command must not select a different guest family unnoticed. Record installed package identities, qualified guest content and resource allocation. If exact content/resources remain unknown, stop **before this installation** and obtain the content evidence; a package filename alone is insufficient.

P02 now verifies that the prepared VDSM/KVM identities exist and have the required access to the selected extraction directory. S07 requires at least 5 GB and read/write/execute access; inspect current capacity and effective permissions, including ancestor access and any applicable ACL/security policy. Do not create accounts or recursively change permissions to manufacture a pass. Missing accounts or unclear preparation ownership stops this transition for investigation.

Before `she-first-deploy`, complete this host's **preparable** P04 obligations: dedicated Engine-resource identity/capacity/ownership, array or export policy, host connection identity, required network reachability and already observable device/path evidence. S12 obtains NFS connection options or discovers iSCSI targets/LUNs inside deployment; retain its operation-created access/session results as pending, not predeployment failures or a full P04 pass. The later procedure must verify returned storage identity and eligibility before selection and retain actual access evidence afterward. Preserve host02 and VM-data obligations. Do not require an active domain or running Engine VM before deployment creates them. This handoff includes native inputs and secret-entry responsibility; the wizard procedure remains separate. [S07][s07], [S12][s12]

### S2 — Additional SHE host

Use path H for the additional physical host, observing the already-deployed Engine and cluster. The later enrollment procedure selects Hosted Engine **Deploy**; an ordinary compute-only enrollment does not make the host eligible to run the Engine VM. The existing shared Engine domain is discovered during that procedure. [S20, Additional SHE hosts][she-add]

Retain client/account observations that depend on enrollment and connection results created by the native workflow for `host-storage-complete`. Verify access to the **existing intended** Engine domain and, after applicable attachment, VM-data resource. Existing Engine data is expected here; first-deployment fresh-LUN rules do not authorize clearing it. A mismatch in ownership/identity stops enrollment or subsequent storage use for investigation. Finish both hosts' obligations before claiming shared-storage readiness; HA/failover remains separate acceptance work.

## 7. Prepare and observe each storage branch

For every applicable `P04|host|resource` pair, retain protocol, approved identity, host connection identity, intended path design, preparation actions and fresh observed results. `engine-storage` is distinct from `vm-data`; boot devices are neither. Infrastructure intent, another host's result and successful domain creation cannot replace the missing host's evidence.

Separate **preparation evidence** from **operation-created evidence**. S11's NFS attachment selects a host/export; its iSCSI New Domain workflow performs discovery and login before LUN selection. S12 similarly obtains storage connections within SHE deployment. Before those actions, verify the prerequisites that can exist and record the exact remaining access/session/path observations and their native collection point. A stage-specific preparation handoff can be ready while those obligations remain pending; it is not full P04 or storage readiness. Complete them independently on both hosts after attachment/deployment. Do not invent a manual mount/login requirement to move them earlier. [S11][s11], [S12][s12]

Client installation, discovery, login, rescans, mounts, mapping changes and service/configuration changes are **actions**, not hidden inventory. The generic OS references below explain tools; they do not override S05's pre-enrollment package boundary or certify an array's OLVM configuration. Use already available observations first. If a needed tool/account is absent, retain the exact dependency; qualify its preparation stage rather than silently installing it.

### NFS

**Target/access and inputs:** each prepared/enrolled KVM host and the NFS owner; exact server/export, protocol/version, host access policy and intended VDSM UID 36/KVM GID 36 mapping. S11's “Preparing NFS Storage” places export-directory ownership and access configuration on the server. Do not turn its wildcard/recursive examples into required customer settings. [S11][s11]

Where `nfs-utils` is already available at the qualified stage, Oracle documents `showmount -e SERVER` as an export query; replace `SERVER` with the approved server identity. It contacts the server but does not mount the export. Some servers reject export-list queries, so rejection alone does not establish that the selected NFS protocol is unusable. Obtain another qualified protocol-specific observation or leave the check unresolved. [OL8 NFS client][nfs8], [S23, OL9 NFS client][nfs9]

**Expected/evidence:** before attachment, record each host's available reachability observations and the server owner's effective export/client restrictions and identity/permission mapping. Compare actual accounts after they exist. Retain effective host access produced by native attachment as pending until observed; an export listing or server policy alone is not read/write-access proof. No manual mount/write test, `/etc/fstab` edit or NFS server on the KVM host is required here. VM I/O remains later acceptance.

**Stop/resume:** wrong export, denied intended client, incorrect ownership or a missing dependency due at the current stage stops that handoff. The storage/OS owner corrects it; repeat affected observations. Evidence not yet created by the native attachment remains a mandatory later obligation and cannot pass `host-storage-complete` until observed.

### iSCSI

**Target/access and inputs:** each applicable KVM host and the array owner; initiator identity, exact target IQN, portal group/addresses, LUN identity, access policy and expected paths. Authentication is supplied through the customer's approved native channel; neither CHAP secrets nor full authentication configuration belongs in the notebook.

The Oracle Linux initiator guides identify `iscsi-initiator-utils`. SendTargets discovery can start `iscsid` and records discovered information; login establishes a storage session. Those changes require an approved OLVM/array-specific preparation sequence, not a passive-query label. At a stage where that session is established, the documented observation is:

```bash
sudo iscsiadm -m session -P 3
```

Retain only the relevant nonsecret target, portal, initiator/interface, session state and attached LUN observations. Correlate them with the approved LUN/WWID and path evidence on each host. Before native attachment/deployment establishes a session, the session observation is pending; afterward, its absence blocks storage completion. Do not select the first discovered target or reuse generic OS examples that create filesystems on LUNs. [OL8 iSCSI initiator][iscsi8], [S24, OL9 iSCSI initiator][iscsi9]

S11 prohibits concurrent assignment of a LUN/volume group to multiple domains. Manager-side iSCSI bonds depend on configured logical networks and belong to the later managed-network stage. For SHE, S07 requires an Engine target separate from other domains. S12 describes one selected target with portals in its portal group, then discusses multiple targets in an adjacent note. Bound the initial example to one dedicated target/portal group; qualify broader configurations explicitly. [S11][s11], [S07][s07], [S12][s12]

**Stop/resume:** identity, ownership, authentication, portal or path mismatch goes to the storage/network owner. No logout, database deletion or blanket reconnect is implied. After an approved correction, recollect session/LUN/path observations and affected A evidence. Existing Engine ownership on additional SHE hosts must match the deployment, not be empty.

### Fibre Channel and multipath evidence

**Target/access and inputs:** each host's HBA/device view plus array/fabric owner; WWPN mappings, approved LUN/WWID, capacity, ownership, zoning and expected path topology. S12 requires configured/connected HBAs and no existing data on a first-SHE FC LUN. Its illustrative used 30-GiB row is not an eligible example; S07 requires at least 74 GB for the dedicated Engine resource. Unknown signatures or ownership stop selection, without authorizing erasure. [S12][s12], [S07][s07]

For an already qualified multipath configuration, Oracle documents:

```bash
sudo multipath -ll
```

This observes the current device/path topology; compare WWID, size, individual path states and path count with the selected design. A service-active result, alias such as `mpatha`, or one visible path is not proof of the required path arrangement. No universal path-count minimum is invented. [S25, Oracle multipathing guide][multipath]

That guide identifies `device-mapper-multipath`/`multipathd`; enabling configuration, editing it or restarting the daemon changes host behavior. Qualify those steps against the actual array/controller, HBA/firmware and OLVM ownership before use. Zoning/masking, ALUA/path policy, device-specific settings and discovery/rescan choices remain owner-specific work. Do not transplant a generic configuration or reset an existing one.

**Expected/stop/resume:** both hosts independently identify their assigned resources and expected usable paths. Missing/mismatched paths or unexplained data stays FAIL/BLOCKED; the fabric/array/OS owner investigates, then supplies fresh host and array observations. Domain activation, path-failure injection and guest I/O are later tests, not part of this preparation draft.

## 8. Review, preserve failures and hand off

| Observation or interruption | Safe stopping point and next evidence |
| --- | --- |
| Source/build/precheck order unresolved | Stop before the affected install transition. Obtain exact version/source clarification; revise the local profile and recheck dependencies. |
| Package transaction interrupted or failed | Preserve its outcome/log reference; inspect actual installed state with the OS/content owner. Do not assume rollback or repeat is safe. Resume from the first unverified action. |
| Host absent after reboot or access changes | Use approved console/network support. Re-establish identity and observed boot/kernel before continuing; a timeout is not permission to reset or reinstall. |
| Precheck WARN/FAIL | Record finding, cause, owner and correction; rerun after resolution and retain both results. |
| Storage only works from one host | Keep the other host/resource unresolved. Investigate its own mapping, session, permissions and paths; never copy the first host's PASS. |
| Native setup/enrollment was started outside this draft and failed | Stop this preparation sequence. Preserve protected native records and observed state; use the applicable Oracle recovery procedure/support. Do not clear checkpoints, delete an Engine/domain, format a LUN or blindly redeploy. |

For each issue record the original observation/time, affected target/resource/profile, expected outcome, owner, approved correction, actual effect and fresh verification. Raw logs, native answer files, credentials and customer inventories remain in approved operational storage; share only bounded evidence references/results. This record supports the required deployment/troubleshooting handoff and later reviewed script derivation; it is not a script or a replay queue.

Review only the named next stage in the [B design](CHECKPOINT_B_DESIGN.md). Unresolved source qualifications cannot be overridden by manual PASS. Retain pending enrollment- and attachment-created checks until every host/resource reaches `host-storage-complete`. Neither preparation readiness nor a running Manager/host proves the storage, network, test-VM, migration and maintenance outcomes required by the [project brief](PROJECT_BRIEF.md#approved-poc-success-criteria).

## Sources and remaining limits

S01–S25 refer to the [dated catalog](SOURCES.md#readiness-primary-sources); the OL8 client pages and kernel-observation tutorial below are supplemental primary references. Links identify the relevant live pages and sections discussed above. Generic OS references qualify tool behavior only; they do not establish OLVM deployment ordering. No package metadata or appliance payload was downloaded/inspected for an exact available build, and no host procedure was executed. Exact builds/appliance resources, E9 ordering, disputed variations and array-specific preparation remain explicit qualifications.

[s01]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/arch/architecture-manager-reqs.html
[s02]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/arch/architecture-kvm-reqs.html
[s03]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/relnotes/relnotes-whatsnew.html
[s04]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-manager-install-prepare.html
[s05]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-manager-install-kvm.html
[s06]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-hosted-engine-deploy.html
[s07]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-deploy-prereqs.html
[s09]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/arch/architecture-firewall-reqs.html
[s11]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-storage-tasks.html
[s12]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-deploy-tasks.html
[s15]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-fips-mode-deploy.html
[s16]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/relnotes/relnotes-issues-manager.html
[she-add]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-add-node.html
[uek-matrix]: https://blogs.oracle.com/scoter/oracle-linux-and-unbreakable-enterprise-kernel-uek-releases
[kernel-guide]: https://docs.oracle.com/en/learn/oracle-linux-kernels/
[nfs8]: https://docs.oracle.com/en/operating-systems/oracle-linux/8/nfs/mounting_task.html
[nfs9]: https://docs.oracle.com/en/operating-systems/oracle-linux/9/nfs/mounting_task.html
[iscsi8]: https://docs.oracle.com/en/operating-systems/oracle-linux/8/stordev/stordev-WorkingWithLinuxIOStorage.html
[iscsi9]: https://docs.oracle.com/en/operating-systems/oracle-linux/9/stordev/stordev-WorkingWithLinuxIOStorage.html
[multipath]: https://docs.oracle.com/en/operating-systems/oracle-linux/9/stordev/stordev-UsingMultipathingforEfficientStorage.html
