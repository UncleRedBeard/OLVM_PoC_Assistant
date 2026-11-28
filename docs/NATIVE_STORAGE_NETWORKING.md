# Native VM-data storage and VM networking

19 November 2026 · Approved procedure design · Primary sources checked on this date · Not executed on targets

Continue from the [deployment walkthrough](NATIVE_DEPLOYMENT.md) with the intended Engine, data center, cluster and both enrolled KVM hosts identified. This segment prepares shared VM-data storage and host-side VM networking. It does not import a template, create a VM, prove guest connectivity, migrate a workload or perform the later maintenance demonstration. The administrator carries out native changes; the SC coaches and qualifies discrepancies. The [companion design](STORAGE_NETWORKING_WORKFLOW_DESIGN.md) specifies approved notebook support; that support was implemented and accepted on 20 November 2026 for bounded local synthetic use.

For a VMware administrator, a storage domain is the managed storage location for VM images, while a logical VM network describes the connectivity hosts must provide to VM interfaces. Similar roles do not imply identical configuration procedures. Keep actual operational records in approved customer storage; use object identifiers and evidence references without secrets in the session record.

## Resume a two-node SHE notebook

1. In **Storage and networks**, enter the JSON saved after both hosts reached **Up**. Click **Open / preview record**, then **Continue historical deployment**. Compare the restored host IDs, Manager VM UUID and dedicated Engine domain with the portal. For an expired record, start current cycles in A, B and Deploy and verify. Recollect due A rows, transfer A into B, and verify B’s existing Engine preparation/access for each host plus its VM-data preparation. In **Deploy and verify**, reconcile B and recollect the deployment rows using the original action IDs and each host’s latest Engine P04 references. In **Storage and networks**, reconcile the deployment and start a fresh cycle.
2. Use a separately allocated, unused VM-data export. Ask the storage owner to identify its canonical export and underlying filesystem or allocation, including any alias or nested export. Confirm this differs from the allocation already serving HostedEngine. Record each named client’s route, export authorization, identity mapping and usable capacity in B. After the one Manager domain creation, look up the managed mount from each client. Record both of its P04 IDs in its own SN02 or SN03.
3. After recording the logical network, cluster association and vNIC profile, complete normal SN04 and SN09/SN10. Match each recovery console, switch port, management route and both storage paths. On each KVM host run the HA commands in SN04. Record both viewpoints with separate timestamps. In the portal verify the same running Manager VM, its owner and the eligible peer’s available resources.
4. Work on one host at a time. For the sample, host01 initially owns the Manager. When its maintenance request completes, verify that both hosts report one healthy Manager on host02 before applying the network mapping. After activating host01, wait for **Up**, recheck its mapping and both storage paths, and collect both HA views again. Repeat with host02 only after host01 has returned and can safely host the Manager. Retain a failed readback, correct the discrepancy with the SC and use fresh evidence to resolve the issue.
5. Save the JSON and export HTML once both hosts, both managed connections, both mappings and Manager availability pass. Reopen requires fresh evidence. Guest-network validation begins when the later walkthrough creates an Oracle Linux VM.

The NFS and host-network controls follow the installed Manager build. Oracle documents the expected SHE relocation during host maintenance. The administrator verifies the actual placement and each host’s observation time. [Oracle storage](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-storage-tasks.html) · [Oracle networks](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-admin-networks.html) · [SHE deployment and availability](https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-hosted-engine-deploy.html)

## 1. Establish the intended change

**Purpose:** carry forward the deployment rather than rebuilding it. **Target:** Administration Portal, both hosts and the storage/network owners. **Access:** trusted Manager session, appropriate administrative permissions and independently usable host console access.

Before changing anything, review these project prerequisites with the administrator and SC:

| Decision or observation | Required evidence and stop condition |
| --- | --- |
| Existing deployment | Engine, data-center, cluster and host IDs match the accepted plan; current deployment checks and applicable A/B dependencies pass. Resolve old qualifications before selecting commands. |
| VM-data assignment | Name, protocol, intended new resource, exact export or target/LUN set, owning team, allocation, capacity policy and authorized use are known. Unknown or already-used storage stops creation. |
| Existing domain | If it already belongs to this environment, inspect its ID and state instead of repeating New Domain. Importing a foreign/detached domain is a separate qualified recovery path, not this new-domain example. |
| Network plan | Intended logical-network name, data center/cluster, VM role, vNIC profile, VLAN or untagged choice, MTU, each host's NIC/bond mapping, physical-switch configuration and addressing policy are recorded. No protocol, bond mode, VLAN, MTU or IP is silently chosen. |
| Management preservation | Record current management interface/bond, VLAN, IP stack/address, routes, DNS, Engine path and storage dependencies. This path must remain available during and after the change. A default-route or management-address change is outside this bounded example. |
| Recovery access | Verify the operator can reach the named host console independently of the network being changed. Record who can restore switch/array settings and the qualified recovery procedure. Merely possessing an address is not access evidence. |

The preferred three-node standalone path uses a dedicated Engine and two storage-consuming hosts. The two-node SHE path retains a separate Engine VM and its existing Engine-storage domain. Oracle requires dedicated SHE storage and forbids sharing its iSCSI target with other storage domains: selecting another LUN on that same target is not sufficient separation. [S07](SOURCES.md#readiness-primary-sources)

All hosts in a data center must access its storage domains. This walkthrough deliberately requires separate host01 and host02 evidence, even though one host is selected to carry out a Manager operation. [S35](SOURCES.md#storage-and-networking-primary-sources)

## 2. Review storage preparation

**Purpose:** establish readiness before consuming storage. **Target:** both hosts and the assigned VM-data resource. **Action:** perform the existing [B storage-attach preparation review](CHECKPOINT_B_DESIGN.md#stage-contracts-and-applicability), using current supplied observations for each intended host. Do not require an OLVM-created connection before the operation that creates it.

Project acceptance requires the following protocol-specific identities; they are evidence requirements, not new shell commands:

| Protocol | Record before the native operation | Record after it, independently per host |
| --- | --- | --- |
| NFS | Server/export identity, both client identities, qualified export authorization and identity mapping, network path, NFS policy and available client prerequisites | Managed connection to that export/domain, effective authorization, current path and relevant errors; no inference from a peer's mount |
| iSCSI | Portals, target IQN, exact LUN identities, each initiator, array authorization, qualified path policy, exclusive allocation and SHE-target separation | Intended managed sessions/devices, stable LUN identities, effective access and observed paths against that policy |
| FC | Host HBA identities, zoning/masking assignment, exact LUN identities, existing-use evidence and qualified path policy | Managed domain/device association, effective access and independent path observations |

Use the protocol sections of S11 for the qualified preparation procedure. Its NFS identity mapping must actually provide the installed VDSM/KVM access; a wildcard export is not required site policy. LUNs and volume groups must not be assigned to multiple domains. For ZFS-backed iSCSI, review the documented Discard after Delete setting. [S11](SOURCES.md#readiness-primary-sources)

**Stop:** assignment disagreement, unknown ownership, missing host access, failed paths, unresolved permissions or an unqualified storage-network layout. Oracle retains a same-subnet storage warning; routed Ethernet storage needs explicit qualification, and this wording is not an FC addressing rule. Do not shrink a domain or override a direct-LUN overlap warning to proceed. [S33](SOURCES.md#storage-and-networking-primary-sources)

**Recovery/resume:** ask the storage/network owner to correct the identified discrepancy using the qualified procedure. Record the actual correction and freshly repeat the affected host/resource observations. Do not wipe signatures, format LUNs, manually mount/write to managed storage, or force discovery/login as a notebook prerequisite workaround.

## 3. Add the intended new VM-data domain

**Purpose:** make the assigned storage a managed data domain. **Target:** Manager, intended data center and resource; selected execution host is an attribute of this one operation. **Prerequisite:** passing preparation receipt, exact resource ownership and source-qualified choices.

In **Storage → Domains → New Domain**, supply the intended name/data center, **Data** function, protocol and **Host to Use**. For NFS, provide the qualified `server:/export` path. For iSCSI, discover/sign into only the intended target and add the assigned unused LUNs. For FC, select only the assigned discovered LUNs. Review the selection before confirming; monitor **Tasks** afterward. Credentials remain in native controls. [S11](SOURCES.md#readiness-primary-sources)

Record one actual operation with start/end, operator, execution host, resource, outcome, returned domain ID and observed effects. The native workflow may create, attach and activate as part of this operation; do not fabricate three separate operator actions or repeat it for host02. Failed, partial and uncertain outcomes remain valid records but do not pass the handoff.

**Expected result:** the domain is bound to the intended data center and reaches the required active state. Oracle's FC lab waits for **Cross Data Center Status: Active** after New Domain; it is corroboration for that example, not a guarantee for all builds/protocols. [S36](SOURCES.md#storage-and-networking-primary-sources)

**Activation boundary:** the inspected S11 procedures do not provide a universal extra Activate-click sequence. If the domain remains inactive, detached or failed, record its real state and stop. The SC must qualify the state-specific activation/attachment/recovery procedure before another mutation. Any later explicit activation is a new action with its own prerequisite review and outcome; refreshing the display is observation-only. Do not click New Domain again as recovery.

## 4. Verify domain and both hosts

**Purpose:** distinguish successful submission from usable shared storage. **Target:** Manager plus host01 and host02. **Action:** refresh domain/data-center details and collect each host's due P04 preparation/access observations using the qualified managed-state interfaces. No write probe is prescribed here; unsupported or unavailable effective-access evidence remains unresolved.

Require these project postconditions:

- The observed domain ID, function, protocol, data-center association and backing resource match the intended assignment. Retain both cross-data-center and selected-data-center status where displayed; an aggregate Active label alone is insufficient.
- The selected operation's actual outcome is reconciled. Resource selection warnings and pending/failed tasks are investigated.
- Both hosts independently map to that domain/resource and satisfy current P04 effective connection, authorization and path checks. Keep methods, collection times and host identities distinct.
- For SHE, earlier Engine-storage obligations and participation remain current. A passing VM-data check cannot substitute for an Engine-storage check.
- Refresh data-center/placement state and explain any remaining unavailable condition. The earlier standalone pending-storage allowance must not hide a post-attachment failure.

A data center needs attached and activated storage to initialize; local storage does not support this two-host migration-oriented PoC. [S10](SOURCES.md#readiness-primary-sources) A configured cluster, host and storage domain are prerequisites to moving beyond a new data center's Uninitialized state. [S26](SOURCES.md#deployment-primary-sources)

**Stop/recovery:** if one host fails, retain the other's observations without marking both passed. Investigate the failing binding, not a second domain creation. Resume with fresh affected evidence and current deployment dependencies; this still does not establish VM I/O or migration.

## 5. Define the VM network and profile

**Purpose:** establish the intended shared network identity before editing hosts. **Target:** Manager. **Prerequisites:** reviewed physical-network plan, exact data center/cluster and recovery access. Reuse a matching existing logical network/profile; record inspection rather than inventing a creation action.

For a new logical network, use **Network → Networks → New**, select the intended data center/name and retain **VM Network** for guest traffic. Review the chosen network parameters before saving. For host assignment, use **Compute → Hosts → named host → Network Interfaces → Setup Host Networks** and map the intended logical network to the planned interface. [S32](SOURCES.md#storage-and-networking-primary-sources)

Define the network once at data-center scope, assign it to the intended cluster, then implement its host mappings. Required-network and default-route roles have consequences; neither is silently selected. VLANs require matching physical-switch configuration. Storage-only networks and guest VM networks must not be conflated. [S08](SOURCES.md#readiness-primary-sources)

For builds qualified against the Oracle-linked upstream guide, the New Logical Network **Cluster** tab selects the intended cluster with **Attach**, separately from **Required**. Alternatively inspect **Compute → Clusters → intended cluster → Logical Networks → Manage Networks**. Inspect/create the profile under **Network → Networks → intended network → vNIC Profiles → New/Edit**, choosing the planned network and policy. Check existing automatically created profiles before creating another. These upstream controls need installed-build qualification; stop if they differ. [S37](SOURCES.md#storage-and-networking-primary-sources)

Use the persistence procedure qualified for the installed build in the source qualification below. Record the network and profile IDs and their association; a similarly named profile is insufficient. Do not enable mirroring, passthrough or external-provider networking as an incidental shortcut.

## 6. Change and verify one host at a time

This is an approved project sequencing rule to keep effects attributable. Do not change host02 until host01's outcome and management state are understood. The full planned maintenance demonstration remains later; any maintenance required by the network procedure is a prerequisite to qualify, not proof that demonstration passed.

Oracle's detailed host-network procedure places **Verify connectivity between Host and Engine** behind a maintenance-mode prerequisite and offers **Sync network** for mismatches. Do not disable verification merely to bypass that prerequisite. If entering maintenance would move the SHE Engine or workloads, stop until the SC has qualified capacity, Engine placement, management/storage dependencies and the required maintenance/return procedure for this topology. [S32](SOURCES.md#storage-and-networking-primary-sources)

An expected maintenance state, or a host awaiting its specifically identified newly Required network, is a qualified transient condition for this action only. Preserve independent management, storage, console and required peer/Engine availability; unrelated non-operational causes stop the procedure. Qualify staged Required-network assignment if needed to preserve that availability. Require observed operational return before changing the second host or completing the segment.

**Action:** after that prerequisite is satisfied, preserve the existing management mapping and apply only the reviewed VM-network mapping. Record actual times, proposed/observed NIC or bond membership, VLAN, MTU, selected verification/persistence options and returned result. Record any actual synchronization or persistence operation as a mutation, not a passing observation. If the qualified build exposes **Save network configuration**, record its selection and resulting saved state. If persistence is part of Apply, record that observed combined effect rather than inventing a separate click. An absent or unclear saved-state method blocks this check; a reboot test is not implied.

**Verify before continuing:** compare actual host state against the intended plan, including network/profile/cluster identities, interface mapping, VLAN/MTU, persistence and synchronization, host operational state and the management path. Retain the original observations after a correction. A successful UI message does not replace observed effective state: Oracle lists false-positive synchronization, route-display mismatches and interface-removal failures despite canceled operations. No automatic rollback is promised. [S34](SOURCES.md#storage-and-networking-primary-sources)

Repeat the procedure and verification for host02. Before the segment handoff, recheck both hosts, domain access and applicable SHE dependencies; do not renew a peer's collection time when checking the other host.

**Stop/recovery:** lost management/console access, partial change, unsupported bond/VLAN combination, unsynchronized definition or changed storage path blocks progress. Preserve the failure and relevant event/log references. Use verified console access and the qualified recovery procedure with the SC; do not blindly retry, move management, remove/readd the host or rewrite its network files. Resume only after observed restoration, recorded correction and fresh dependent checks.

## 7. Handoff and qualification limits

The bounded result is **VM-data and host VM-network checks satisfied**, based on administrator-supplied observations. It requires both hosts and current dependencies, not just a domain/network icon. Leave template import, VM creation, guest IP/DNS/connectivity, migration, maintenance demonstration and scripts pending.

Current qualifications to settle before use:

1. Exact builds, array/client/path policy and existing OS/security/source conflicts remain governed by the earlier readiness/preparation documents.
2. S11's new-domain procedures support the main new-resource route. Foreign/detached-domain import, failed-domain recovery and a separate activation action need their own state-specific procedure; no destructive repair is supplied.
3. The Oracle network overview and detailed host-edit section differ in detail. Use the detailed maintenance requirement for verification. Qualify the actual build's cluster assignment, profile creation/reuse and persistent-configuration controls before changing hosts; unresolved controls block that step.
4. VLAN-over-bond configurations are referred by Oracle to a MOS procedure; that procedure has not been inspected in this task. Existing qualified simple mappings can be documented, but new bonded-VLAN configuration remains blocked until the relevant procedure is verified.
5. Host-network checks cannot establish guest connectivity. Current network/storage health also cannot establish future live-migration, failover or recovery performance.

See the dated [source refresh and explicit limits](SOURCES.md#storage-and-networking-primary-sources). No target actions were executed while preparing this document.
