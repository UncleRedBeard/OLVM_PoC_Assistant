# Native deployment walkthrough

19 November 2026 · Approved procedure design · Sources inspected 18 November 2026 · Not executed on OLVM targets

Continue from [native preparation](NATIVE_PREPARATION.md) and the applicable [Checkpoint B stage](CHECKPOINT_B_DESIGN.md#stage-contracts-and-applicability). This walkthrough ends with the intended Manager verified and two KVM hosts enrolled and checked. It does not finish the PoC: VM-data storage, VM networking, template import, the test VM, live migration, planned maintenance and customer scripts remain required later work.

The administrator performs the native actions; the SC coaches and helps investigate discrepancies. Commands below are instructions to review for a qualified environment, never notebook execution. Retain operational records in approved customer storage. Do not copy passwords, private keys, answer files or raw logs into this project. Public source identifiers resolve through the [source catalog](SOURCES.md#deployment-primary-sources); the evidence rules and stopping boundaries below are this project's approved procedure design.

## 1. Carry the selected plan forward

Keep the chosen topology and existing identities. Standalone uses the dedicated Engine, host01 and host02. SHE uses host01 and host02 plus a separate Engine VM identity. A **data center** groups resources; a **cluster** groups compatible hosts; the **Engine** manages them. The Engine VM is not an extra physical node.

Before any change, confirm the exact OS/kernel, installed Engine or tool/appliance build, qualified content sources, security policy, intended data center/cluster, CPU baseline, addresses and recovery access. The A baseline and original prechecks remain historical receipts. Review fresh current dependencies and unresolved issues in B; a green synthetic example grants no deployment readiness.

| Next native action | B gate immediately before it | Evidence owed afterward |
| --- | --- | --- |
| Configure standalone Manager | `engine-deploy`, target `engine` | Actual setup outcome; Engine identity/service/access; refreshed affected dependencies. P04 does not apply to the dedicated Engine. |
| Deploy first SHE host and Engine VM | `she-first-deploy`, target `host01` | Engine/VM/cluster/host identities; Engine-domain attachment outcome; host01's due Engine-storage observations. Do not enroll host01 again. |
| Add each standalone KVM host | `host-enroll`, named host, ordinary KVM | Enrollment outcome, installed agents, host identity/status and changed dependencies, independently for host01 and host02. |
| Add second SHE host | `host-enroll`, target `host02`, additional SHE | Existing Engine-domain detection, HA-role evidence and host02's Engine-storage access. Do not create another Engine/domain. |
| Later create/attach VM-data | `storage-attach`, then `host-storage-complete` | Separate domain and effective access/path evidence for each host; outside this walkthrough. |

B's final host-storage stage covers every assigned resource. While VM-data is still pending, the **whole stage cannot pass**, even when SHE Engine-storage rows pass. Retain the due Engine-storage results and show VM-data obligations explicitly. Neither deployment verification nor a host's Up status substitutes for P04.

### Qualification stops

The [retained source qualifications](SOURCES.md#readiness-source-qualifications) still apply. OL9 standalone package/precheck ordering and OL9 Engine FIPS availability remain unresolved after this review. A workaround description does not qualify an affected build. OL8 UEK R8 and cross-major SHE remain excluded from these examples. Appliance resources, array/path policy and mirror-only content need their own evidence. Both physical SHE hosts must satisfy the qualified same-release requirement, not merely have matching major-version labels. [S04][s04] [S07][s07] [S15][s15] [S16][s16]

This walkthrough uses the CLI for initial SHE deployment, avoiding a second UI procedure. Oracle limits Cockpit deployment to OL8 and requires CLI behind a proxy. No choice of IPv4, security policy or storage protocol is made silently. [S12][s12]

**Stop** at an unresolved affected branch. The SC obtains a corrected primary procedure or build-specific authoritative clarification, records its scope, and rechecks dependencies before continuation. Approval of this walkthrough does not resolve an environment's eligibility.

Mixed-major standalone Manager/host arrangements are a separately qualified variation here. S04 requires Manager repository-definition refresh before adding a later-major host; qualify that native preparation before enrollment. OVN has its own same-OS restriction, not a blanket rule for every standalone configuration. [S04][s04]

## 2. Prepare the change record

**Purpose:** know what was intended, what ran, and what must be checked next. **Prerequisites:** a current, non-synthetic stage review for the exact target and an approved operational evidence location. **Action:** before starting, record the planned native step, target identity, qualified profile/source revision, non-secret choices, operator, recovery contact and actual start time. Capture the B review/observation references without rewriting their dates.

**Expected result and evidence:** one attributable action attempt, later completed with actual end time, outcome and minimal evidence references. Record failed, partial and uncertain outcomes honestly. **Stop:** changed identity, expired review, unsupported selection or missing recovery access. **Recovery/resume:** reconcile the change with the SC and collect current evidence. Do not relabel an old receipt as a new precheck.

The current notebook has generic action recording, not all verification fields specified here. Keep additional results in the deployment record until the [workflow design](DEPLOYMENT_WORKFLOW_DESIGN.md) is implemented. Do not edit exported JSON to add fields or manufacture a completed action to unlock navigation.

## 3. Standalone Manager setup

**Purpose:** configure the management plane on the prepared dedicated Engine. **Prerequisites:** qualified `engine-deploy` review, console access, the correct Engine host, resolved source stops and a reviewed prompt decision sheet. On that Engine, confirm `hostname -f`, then invoke:

```bash
sudo engine-setup
```

**Native choices:** use the planned FQDN; configure Engine; enable Keycloak for a new deployment. The approved bounded PoC design keeps databases/DWH local and excludes Cinderlib and OVN technology-preview features. Review console proxies, certificates, firewall changes and web configuration against site policy. Enter secrets only in the native prompt. Review the final setup summary before committing configuration; retain its reported log/answer-file locations privately. [S04][s04]

These are approved simple-PoC choices, not universal defaults. A customer requiring external databases, providers or a different identity design needs a qualified variation. A prompt that differs from the reviewed build is a discrepancy to investigate, not a reason to accept every default.

**Expected result:** setup reports completion. **Evidence:** exact action times/outcome, observed Engine identity, selected features, redacted summary and secure log reference. **Stop:** partial setup, unexpected packages/prompts, identity mismatch or unexplained warning. **Recovery/resume:** use the failure table below; inspect actual state before selecting a supported recovery procedure. Then perform section 5. A completion message alone does not pass Engine verification.

## 4. First SHE host and Engine VM

**Purpose:** create the management VM and its dedicated shared Engine domain through the native deployment procedure. **Prerequisites:** qualified `she-first-deploy` review on host01, current infrastructure evidence for both hosts, inspected appliance contents/resources, recovery console, and exclusive qualified Engine storage. Preserve separate Engine VM, host01 and host02 identities.

On host01, use the reviewed CLI branch. For a qualified IPv4 plan:

```bash
sudo hosted-engine --deploy --4
```

Oracle documents IPv6 as the default without `--4`. An IPv6 plan needs its reviewed network path; do not run both variants. Work through the native prompts using the decision sheet below. [S12][s12]

| Decision group | Carry into the native prompt |
| --- | --- |
| Placement | Intended data center/cluster; management NIC/bridge and reachable gateway. |
| Engine appliance | Qualified image; separate Engine FQDN; CPUs, RAM and disk sized from inspected contents. |
| Guest network | MAC, reserved DHCP or static addressing, DNS and hostname resolution; static guest address in host subnet. |
| Identity and access | Keycloak; native-only Engine/root credentials; reviewed root-SSH/public-key policy. |
| Notifications | Site-approved delivery settings; no real addresses in reusable examples. |
| Engine storage | NFS export/version/options, or qualified iSCSI portal/target/LUN, or FC LUN identity. Verify detected resources before selection. |

The prompts create and configure a VM and Engine domain; they are not read-only checks. After completion, enable the Engine VM's qualified repositories under the preparation policy and collect current guest evidence. [S12][s12]

**Storage boundary:** Engine storage is dedicated, not the later test-VM domain. S07 requires at least 74 GB prepared capacity and separates the SHE iSCSI target from other domains; this is not a universal Engine virtual-disk size. The first-deployment FC LUN must be unused despite S12's contradictory illustrative used-LUN output. Unknown ownership/signatures stop selection. Do not erase, clear or reuse storage to satisfy the tutorial. [S07][s07] [S12][s12]

**Expected result:** the intended Engine VM, first host, cluster and Engine domain exist. **Evidence:** action outcome and actual object identities; preserve the original empty/fresh-storage receipt and collect new domain/access evidence separately. **Stop:** partial deployment, lost access, wrong resource, or a VM running locally without confirmed final shared-storage placement. **Recovery/resume:** preserve state and follow section 8. Only after the Engine and host01 checks below are satisfactory should host02 enrollment begin. Never run first-host deployment again on host02.

## 5. Verify the Manager and select the intended cluster

### Engine identity, service and trusted access

**Purpose:** verify the management plane actually reached is the planned one. **Prerequisites:** a recorded setup/deployment attempt, approved administrator access and known certificate provenance. **Action:** on the dedicated Engine or inside the SHE Engine VM, observe the service without restarting it:

```bash
systemctl status ovirt-engine.service
```

This status observation is drawn from the upstream troubleshooting reference; it does not replace Oracle's platform qualification. [S29][s29]

From the administrator's browser, open `https://<engine-fqdn>/ovirt-engine` and select **Administration Portal**. With Keycloak, use `admin@ovirt`; the legacy AAA path uses `admin@internal` and the internal profile. Trust the Engine CA through the approved certificate process. [S04][s04]

**Expected result and evidence:** planned FQDN/address and authenticated Manager instance agree, service state is healthy, and login reaches the expected administrative scope. Record actual build, authentication mode, certificate/CA identity and how trust was established, observation time and relevant events. A login page or accepted password alone is insufficient. The certificate trust decision must use an independently trusted site/console source; do not bless a CA merely because an untrusted endpoint offered it.

**Stop:** bad certificate/name, wrong instance, failed authentication or unhealthy service. **Recovery/resume:** inspect the corresponding logs and identity/network facts with the SC; do not disable certificate checking, add aliases, reset passwords or restart services as an automatic response. Resume after the cause is understood and fresh trusted access is demonstrated.

### Data center and cluster

**Purpose:** put both hosts in the intended compatible group. **Prerequisites:** verified Engine and the plan's CPU, management-network and compatibility choices. **Action:** inspect **Compute → Data Centers** and **Compute → Clusters**, including their identities and settings. A matching existing Default object is acceptable; its name alone is not proof of the intended configuration.

If the plan requires a new data center, use **Compute → Data Centers → New**, supply the planned name, storage type, compatibility and quota mode, then **OK**. If it requires a new cluster, use **Compute → Clusters → New**, select that data center, the planned name, management network, CPU architecture/type and compatibility. Review switch/firewall type, enabled virtualization service and optional policy tabs against the plan before **OK**. Record resulting object IDs. Do not move deployed SHE objects into a new cluster merely to match a cosmetic name. [S26][s26] [S27][s27]

Creating placement objects is a change, unlike inspecting them. Record a distinct **placement-configure** attempt with the current Engine verification, qualified choices, actual start/end times, outcome and created IDs. Invalidate affected placement and host-enrollment reviews and collect fresh postchecks before adding hosts. This conditional step is D03P in the approved workflow design; the existing B action menu does not implement it. Preserve it in the operational record rather than choosing an unrelated B action. A failed/partial creation stops enrollment until investigated and reconciled.

**Expected result and evidence:** one intended cluster can accommodate both hosts' actual CPU/platform profiles. OL9 KVM requires cluster compatibility 4.7 and Engine `4.5.5-1.65` or later in S05; planned version strings are not observations. Use the separately qualified role/build manifest. [S05][s05]

**Stop:** unknown compatibility, wrong CPU family, conflicting network or unexpected existing membership. **Recovery/resume:** resolve the plan before enrollment; compatibility upgrades and host moves need a separate native change decision. A standalone data center may remain Uninitialized until its storage domain exists. Record that deferred obligation instead of failing Engine setup or claiming the data center ready. [S26][s26]

## 6. Enroll and verify each host

### Standalone host01, then host02

**Purpose:** let the verified Manager manage each prepared compute host. **Prerequisites:** its current `host-enroll` review, verified Engine/cluster and recovery access. **Action:** in **Compute → Hosts → New**, select the intended cluster; enter host name, FQDN and SSH port. Choose the reviewed authentication method; Oracle recommends the displayed SSH public key, installed in root's authorized keys. Enter any password only in the native interface. Review optional power management, then confirm. Enrollment installs VDSM and needed packages; observe Installing progressing to Up. Repeat independently for host02. After enrollment, manage host networking through Manager rather than ad hoc host-side changes. [S05][s05]

**Expected result and evidence:** each intended host appears once under the verified cluster and is operational. Record Manager host ID, FQDN/address, actual OS/running kernel and installed agent/build evidence, cluster ID, current status, management connectivity and relevant events. Reconcile changed A/P01/P02 dependencies and original P03 receipts. VDSM is the host agent used for Manager/host communication.

**Stop:** wrong/duplicate identity, failed installation, nonoperational state or a lost management path. **Recovery/resume:** inspect logs and actual configuration, then use a qualified correction/recheck. Do not re-add, remove or reinstall a host merely to clear an error. Accounts/clients become due after enrollment; VM-data connection/access remains pending until its native attachment.

### SHE host01, then additional host02

**Purpose:** verify the bootstrap host and add the intended second SHE participant. **Prerequisites:** first deployment completed, Engine verified, host01 identity/status checked, and host01 Engine-domain identity/access reconciled through B. Do not enroll the bootstrap host again.

For host02, first complete its `host-enroll` review with role **additional SHE** and the existing Engine domain. In **Compute → Hosts → New**, select the intended data center/cluster, enter host identity and SSH authentication, then choose **Hosted Engine → Deploy** and **OK**. The existing shared Engine domain is detected during this additional-host path. It is not a new empty-storage request. [S20][s20]

**Expected result and evidence:** host02 is operational, has the intended SHE role, and detects the same Engine domain as host01. Collect the common host evidence above and each host's due Engine-storage observations, separately. **Stop:** host02 was added as ordinary KVM, sees another domain, lacks effective access or has unresolved HA status. **Recovery/resume:** investigate role/domain/state with the SC; do not redeploy the Engine or clear storage. Resume only with fresh matching evidence.

## 7. Observe SHE participation without testing failover

**Purpose:** distinguish a healthy Engine VM from merely configured HA participation. **Prerequisites:** both hosts added, approved host access and stable observation conditions. **Action:** on each SHE host, collect:

```bash
sudo hosted-engine --vm-status
```

Record reporting host, host IDs, update freshness, Engine VM owner/state/health, local/global maintenance and participation status. A host not currently running the Engine VM need not report its local VM as Up. Correlate both hosts and the actual owner; do not demand two running Engines. Status can lag a recent change. If needed, inspect `ovirt-ha-agent` status and its journal read-only under the troubleshooting reference. [S29][s29]

**Expected result and evidence:** a coherent, current view of one healthy Engine VM and the two intended participants, agreeing with Manager inventory and Engine-domain identity/access. Record any inaccessible observation as unknown, not inferred from a crown icon, host Up or a peer's report. No fixed HA-score threshold is adopted from sample output.

**Stop:** stale or conflicting ownership, absent participant, unexpected maintenance or unhealthy Engine. **Recovery/resume:** retain both views and logs; agree a state-specific investigation with the SC. A maintenance toggle, service restart, VM restart, lockspace repair or storage reconnection is a separate corrective change. Fresh healthy status can complete this observation step; it cannot prove failover, resilience or recovery.

## 8. Failure, recovery and continuation

Use the existing [issue/correction/recheck contract](CHECKPOINT_B_DESIGN.md#issue-correction-and-recheck-record). Preserve the original observation and attempt. The following table directs investigation; it is not an automatic repair script.

| Trigger | Stop and inspect | Recovery decision and evidence required to resume |
| --- | --- | --- |
| Standalone setup failed or terminal was interrupted | Record last known stage, times and current service/process state; retain the setup-reported log privately. An uncertain outcome is not success. | SC reviews the exact build and failure before a supported resume/retry. No blind `engine-setup` rerun. Reconcile any changes and perform Engine verification after the corrected attempt. |
| First SHE deployment partial or final storage placement uncertain | Preserve native log locations, local/shared VM/domain identities and both host/storage views. | Use current Oracle cleanup/troubleshooting references only to assess options. Cleanup affects configuration/storage and is outside this procedure; no erasure or automatic redeployment. Resume after a separately approved recovery decision and fresh preparation/identity evidence. [S30][s30] |
| Browser cannot reach the Manager or certificate differs | Check the planned endpoint, DNS/time and approved access path; inspect Engine service/events without changing trust. | Correct the identified cause under site policy. Recheck trusted login and affected current dependencies; a bypassed TLS warning is not a pass. |
| Host Installing stalls, fails or goes nonoperational | Inspect that host's Manager events, Engine log and available VDSM log; preserve actual host/cluster/SSH identity. | Use a cause-specific supported correction. Record the attempt and fresh host evidence; do not substitute a different host or a peer's success. |
| SHE role, domain, paths or owner disagree | Retain separate host views, Engine-domain identity and HA evidence; stop later enrollment or workload steps. | Resolve assignment, effective access and lifecycle state before retry. No new Engine domain, manual mount/login, metadata cleanup or signature clearing as a shortcut. |
| Source/build or prompt contradicts the plan | Mark the affected action blocked; retain source sections and exact observed version. | Obtain authoritative clarification and update the local qualification. Recollect invalidated evidence; no manual PASS over a source conflict. |

Oracle locates Manager events in `/var/log/ovirt-engine/engine.log`, host-agent events in `/var/log/vdsm/vdsm.log`, and portal alerts/events in the bell notification drawer. The upstream SHE reference additionally identifies `/var/log/ovirt-hosted-engine-ha/agent.log`. Inspect only the target/time range needed and retain sensitive data in approved operational storage. [S28][s28] [S29][s29]

For support escalation, Oracle documents the log collector and its potentially broad archive, including database logs. Collection/package installation and disclosure are separate decisions, not an automatic notebook action. Review the intended scope and support destination first. [S31][s31]

## 9. Hand off to the remaining PoC work

Complete this deployment segment only when current attributable evidence shows the intended Manager, cluster and both operational hosts; SHE also requires coherent Engine VM/participant observations and independently verified Engine-storage access. Any unknown, failed, stale or unresolved item keeps this segment incomplete. A synthetic rehearsal can only be marked practice.

Carry forward the actual data-center state and every outstanding B storage obligation. Next come VM-data domain creation/access, VM networking, template/VM creation, live migration and planned host maintenance, followed by all three required [handoff deliverables](PROJECT_BRIEF.md#required-completion-deliverables). Do not describe this segment as a successful overall PoC, HA test or generated-script validation.

[s04]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-manager-install-prepare.html
[s05]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-manager-install-kvm.html
[s07]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-deploy-prereqs.html
[s12]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-deploy-tasks.html
[s15]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-fips-mode-deploy.html
[s16]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/relnotes/relnotes-issues-manager.html
[s20]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-add-node.html
[s26]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-data-center-tasks.html
[s27]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-cluster-tasks.html
[s28]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/arch/architecture-ap-event-logs.html
[s29]: https://www.ovirt.org/documentation/installing_ovirt_as_a_self-hosted_engine_using_the_command_line/
[s30]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-deploy-cleanup.html
[s31]: https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/relnotes/relnotes-obtainingTheLogFiles.html
