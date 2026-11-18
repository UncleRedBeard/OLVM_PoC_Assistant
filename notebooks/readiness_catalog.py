"""Checkpoint A guidance from the approved 18 November 2026 checklist. No target actions."""

CHECKS = {
    "R01": {
        "title": "Bind topology and inventory",
        "group": "Plan, identity and access",
        "action": "Notebook plan; confirm standalone or SHE before the diagram, then confirm each physical "
        "node and the planned SHE VM separately.",
        "expected": "Stable inventory IDs, roles, confirmed FQDN bindings, configuration revision and "
        "selected topology. Exactly the approved role arrangement. Project rule.",
        "correction": "BLOCKED for ambiguous identity or assignment. Resolve inventory; topology changes "
        "invalidate all active readiness, target changes invalidate dependent checks.",
        "fields": [
            (
                "inventory_confirmed",
                "Role, FQDN and stable inventory identities verified",
                "bool",
            )
        ],
    },
    "R02": {
        "title": "Qualify the platform profile",
        "group": "Plan, identity and access",
        "action": "Approved software inventory and current Oracle sources; record intended OS/kernel per "
        "role, Engine build, cluster compatibility and, for SHE, appliance identity.",
        "expected": "A dated profile satisfying the [role "
        "table](READINESS_DESIGN.md#dated-platform-boundaries); actual existing OS/kernel is "
        "checked in R05. Sources S01–S07 and S14–S16.",
        "correction": "BLOCKED for an unqualified combination, source conflict or missing candidate. SC "
        "resolves applicability before interpreting versions as eligible; profile changes "
        "invalidate readiness.",
        "fields": [
            ("qualification", "Exact profile/source qualification reference", "text"),
            ("qualified", "Exact builds and role combination reviewed", "bool"),
        ],
    },
    "R03": {
        "title": "Establish access and recovery",
        "group": "Plan, identity and access",
        "action": "Administrator workstation plus each node's existing management and out-of-band console; "
        "confirm login and authorized privilege elevation with a harmless observation.",
        "expected": "Target binding, successful access method/time, privilege availability and console "
        "reachability, without credentials. Project recovery prerequisite; a stated account "
        "name alone does not prove access.",
        "correction": "FAIL for observed access failure, BLOCKED if not available to test. Access owner "
        "corrects it; recheck each affected access path before preparation.",
        "fields": [
            ("login_ok", "Management login observed successful", "bool"),
            ("privilege_ok", "Required privilege elevation observed", "bool"),
            ("console_ok", "Recovery console access observed", "bool"),
        ],
    },
    "R04": {
        "title": "Verify Minimal baseline and role separation",
        "group": "Plan, identity and access",
        "action": "Each existing node; inspect installation provenance and current package/service "
        "inventory.",
        "expected": "Evidence of Minimal installation, subsequent changes and absence of conflicting "
        "roles/applications. Standalone Engine is separate from managed KVM hosts; inspect "
        "third-party watchdogs/unrelated workloads. S01, S02, S04, S05.",
        "correction": "BLOCKED if provenance is unknown; FAIL for identified incompatible content. SC "
        "qualifies an exception or arranges a clean baseline; do not automatically remove "
        "packages. Recheck baseline and eligibility.",
        "fields": [
            ("minimal", "Minimal installation provenance established", "bool"),
            ("provenance", "Installation and package-change evidence", "text"),
            ("roles_ok", "No incompatible roles, workloads or watchdogs", "bool"),
        ],
    },
    "R05": {
        "title": "Verify actual OS and running kernel",
        "group": "Operating system and capacity",
        "action": "Every existing Engine/KVM node; inspect OS release, architecture and running kernel, "
        "distinguishing installed kernels from the booted one.",
        "expected": "Observed versions and architecture meet the selected role profile. Broad OL8/9 "
        "identity alone is insufficient. S01, S02, S04, S05; the SHE guest is a planned "
        "appliance at A, not a running target.",
        "correction": "FAIL for a known mismatch; BLOCKED for incomplete/unrecognized values. OS owner "
        "corrects/qualifies the baseline; recheck R02 and all affected resource/preparation "
        "evidence after changes.",
        "fields": [
            ("distro", "Observed distribution ID", "text"),
            ("os_version", "Observed OS release (major.minor)", "text"),
            (
                "architecture",
                "Observed architecture (uname -m; x86_64 profile)",
                "text",
            ),
            ("kernel", "Observed running kernel family", "kernel"),
        ],
    },
    "R06": {
        "title": "Verify compute capability",
        "group": "Operating system and capacity",
        "action": "Each physical KVM host's hardware/firmware and OS views; inspect CPU architecture, "
        "model, virtualization exposure and NX.",
        "expected": "Enabled virtualization/NX and required CPU capacity; same CPU vendor type and proposed "
        "cluster CPU baseline usable on both hosts. Record platform type so nested or "
        "non-example hosts cannot pass unnoticed. S02, S17, S19.",
        "correction": "FAIL for missing capability; BLOCKED for an unresolved CPU/platform combination. "
        "Hardware/SC review, then recheck both host/cluster compatibility records.",
        "fields": [
            ("physical", "Physical, non-nested KVM host", "bool"),
            ("virtualization", "VT-x/AMD-V enabled", "bool"),
            ("nx", "NX enabled", "bool"),
            ("cpu_vendor", "Observed CPU vendor", "vendor"),
            (
                "cpu_baseline_ok",
                "Both hosts satisfy selected cluster CPU baseline",
                "bool",
            ),
        ],
    },
    "R07": {
        "title": "Size for the PoC and maintenance",
        "group": "Operating system and capacity",
        "action": "Each node's resource inventory and planned VM/appliance allocations; compare available "
        "resources to the documented floors and chosen workload budget.",
        "expected": "CPU/RAM/disk/NIC observations, template/VM capacity budget and headroom. Either host "
        "can accommodate the planned remaining workloads during maintenance, including the SHE "
        "Engine when applicable. S01, S02, S18; workload budget is a project decision.",
        "correction": "FAIL below a documented floor or chosen capacity requirement; BLOCKED for an "
        "unqualified SHE appliance allocation or missing budget. Revise sizing/workload plan "
        "and recheck both hosts.",
        "fields": [
            ("cores", "Available CPU cores", "number"),
            ("ram_gib", "Available RAM GiB", "number"),
            ("disk_gib", "Writable disk GiB", "number"),
            ("nic_gbps", "NIC speed Gbps", "number"),
            ("required_ram_gib", "Chosen workload RAM budget GiB", "number"),
            ("required_disk_gib", "Chosen workload disk budget GiB", "number"),
            ("capacity_ok", "Migration/maintenance workload headroom verified", "bool"),
        ],
    },
    "R08": {
        "title": "Separate boot storage from VM storage",
        "group": "Operating system and capacity",
        "action": "Each node's existing boot/root filesystem and device inventory; identify boot devices, "
        "filesystem allocation and free space without changing storage.",
        "expected": "Boot/root identity, local-vs-SAN classification and capacity/layout compared to the "
        "selected role requirements. Host boot is separate from R16–R19 and R22. S01, S02; "
        "local boot is the proposed example.",
        "correction": "FAIL for known insufficient space; BLOCKED for uncertain device ownership or a "
        "SAN-boot variation pending separate qualification. Storage/OS owner resolves it; "
        "recheck boot and dependent capacity checks.",
        "fields": [
            ("boot_device", "Observed boot/root device identity", "text"),
            ("local_boot", "Locally booted host in current example scope", "bool"),
            (
                "layout_ok",
                "Role-specific filesystem allocation/free space verified",
                "bool",
            ),
        ],
    },
    "R09": {
        "title": "Verify effective identity and DNS",
        "group": "Names, time and networks",
        "action": "Each existing node and relevant administrator/peer resolver view; compare hostname/FQDN, "
        "address, forward and reverse resolution.",
        "expected": "Intended and observed name/address pairs agree from required locations; names are "
        "unique and DNS dependencies are outside the environment being deployed. S08; SHE "
        "Engine name is separately checked in R21.",
        "correction": "FAIL on conflicting or incorrect answers; BLOCKED if a resolver/path cannot be "
        "checked. DNS/network owner corrects the records; recheck affected peers and "
        "name-based access.",
        "fields": [
            ("fqdn", "Observed fully qualified hostname", "text"),
            ("forward_ok", "Forward DNS agrees from required locations", "bool"),
            ("reverse_ok", "Reverse DNS agrees from required locations", "bool"),
            ("unique", "Identity unique and DNS outside new deployment", "bool"),
        ],
    },
    "R10": {
        "title": "Verify effective time synchronization",
        "group": "Names, time and networks",
        "action": "Each existing node's time service and source/tracking observations.",
        "expected": "Selected usable time source, synchronization/tracking result, observation "
        "time/timezone and offset against the customer's stated policy. Service-active status "
        "alone is insufficient. S13; no Oracle-specific offset limit is invented here.",
        "correction": "FAIL for an observed unsynchronized state or policy mismatch; BLOCKED if evidence or "
        "policy is insufficient. Time/network owner corrects it; recollect time-sensitive "
        "observations after correction.",
        "fields": [
            ("source", "Observed time source", "text"),
            ("synchronized", "Effective synchronization observed", "bool"),
            ("policy", "Customer clock-offset policy and measured offset", "text"),
            ("offset_ok", "Measured offset satisfies stated policy", "bool"),
        ],
    },
    "R11": {
        "title": "Verify physical network preparation",
        "group": "Names, time and networks",
        "action": "Each node plus switch/network-owner views; inspect intended management, storage, "
        "migration and VM uplinks, VLANs, routes and MTU.",
        "expected": "Interface/link observations and switch configuration match the plan; required VLANs "
        "are presented on both hosts, and intended paths/MTU are consistent. S08. Record "
        "port/bond choices; redundancy recommendations are not universal minimums.",
        "correction": "FAIL for observed mismatch; BLOCKED for unverified switch/path dependencies. Network "
        "owner corrects preparation; recheck both ends and dependent connectivity/storage "
        "checks. No OLVM logical VM network is required yet.",
        "fields": [
            (
                "network_plan",
                "Interfaces, VLANs, routes, MTU and switch evidence",
                "text",
            ),
            ("paths_ok", "Required links and switch paths match the plan", "bool"),
        ],
    },
    "R12": {
        "title": "Verify connectivity and firewall intent",
        "group": "Names, time and networks",
        "action": "Existing node/workstation paths and network/firewall policy; check current DNS, time, "
        "repository and prepared storage endpoints with appropriate existing tools. Review future "
        "component flows against Oracle's directional table.",
        "expected": "Per-source/destination evidence for currently available services and reviewed rules "
        "for future Engine/host/console/migration flows. S09. A ping alone does not prove "
        "required service access.",
        "correction": "FAIL for a current required path failure; BLOCKED for unclear policy. Correct the "
        "specific path and recheck it. A future service not yet listening is **Not due yet**, "
        "not an A failure; functional service tests follow installation.",
        "fields": [
            (
                "endpoints",
                "Per-source/destination observations for current endpoints",
                "text",
            ),
            ("access_ok", "Current required service access observed", "bool"),
            ("rules_ok", "Future directional firewall flows reviewed", "bool"),
        ],
    },
    "R13": {
        "title": "Reconcile security constraints",
        "group": "Names, time and networks",
        "action": "Each existing node and security policy; inspect FIPS state, firewall policy, SELinux "
        "state, and IPv6 availability on the Engine role.",
        "expected": "Policy and observed state recorded; Manager IPv6 remains enabled even for an IPv4-only "
        "network. Review automatic firewall changes during Engine setup/host enrollment. FIPS "
        "is a predeployment choice with applicable known issues qualified. S09, S15, S16.",
        "correction": "FAIL for a known requirement mismatch; BLOCKED for unqualified FIPS or "
        "security-policy conflict. Security owner/SC resolves it; recheck profile and "
        "affected access. Do not infer an exact SELinux acceptance rule from a sample "
        "precheck PASS. SHE guest settings are observed only after creation.",
        "fields": [
            ("fips", "Observed FIPS enabled", "bool_optional"),
            ("ipv6", "Manager IPv6 remains enabled", "bool_optional"),
            (
                "security",
                "Observed firewall/SELinux state and applicable policy",
                "text",
            ),
            (
                "policy_ok",
                "Security policy and automatic firewall changes reconciled",
                "bool",
            ),
        ],
    },
    "R14": {
        "title": "Establish repository and package provenance",
        "group": "Software sources and prepared shared storage",
        "action": "Each role's configured source inventory, installation history and approved content plan; "
        "inspect enabled/disabled repositories and content origins.",
        "expected": "Role/OS-specific source mapping, approvals and history. Engine source policy excludes "
        "the prohibited repository/content classes identified in S01. Required content follows "
        "S01, S04, S05, with discrepancies retained.",
        "correction": "FAIL for known prohibited content; BLOCKED for unknown origin or unresolved mapping. "
        "Repository/SC owner qualifies or corrects the baseline; disabling a repository alone "
        "does not prove installed content is acceptable. Recheck R04/R05 and content access.",
        "fields": [
            (
                "manifest",
                "Role-specific sources and installed-content provenance",
                "text",
            ),
            ("origins_ok", "All content origins known and allowed", "bool"),
        ],
    },
    "R15": {
        "title": "Demonstrate access to selected content",
        "group": "Software sources and prepared shared storage",
        "action": "Each relevant node and repository/mirror owner; inspect existing access observations and "
        "available package/appliance metadata through the customer's authorized tools.",
        "expected": "Actual successful access, content freshness, available candidate builds and a "
        "role-specific content manifest. Repository names alone do not prove reachability or "
        "dependency availability. S01, S04–S07.",
        "correction": "FAIL for observed inaccessible/missing required content; BLOCKED for unqualified "
        "offline/mirror substitution, stale metadata or unknown candidates. Content owner "
        "resolves it; repeat the affected access/content checks. A new cache refresh is a "
        "separately disclosed action, not hidden in A.",
        "fields": [
            (
                "content",
                "Successful access observations, candidate builds and metadata date",
                "text",
            ),
            ("access_ok", "Actual selected content access demonstrated", "bool"),
            ("complete", "Required content and dependencies available", "bool"),
        ],
    },
    "R16": {
        "title": "Identify and size VM-data storage",
        "group": "Software sources and prepared shared storage",
        "action": "Storage administration console and approved assignment; identify protocol, capacity, "
        "export/target/LUN identities, ownership and all intended host access mappings.",
        "expected": "A specific prepared shared resource and capacity budget for template/VMs; both hosts "
        "assigned. S10, S11. No active OLVM domain is required. Local-only VM storage cannot "
        "meet the live-migration success criterion.",
        "correction": "FAIL for a known unsuitable/undersized assignment; BLOCKED for unknown ownership or "
        "missing provisioning. Storage owner resolves it; recheck identity, capacity and each "
        "host's presentation.",
        "fields": [
            ("capacity_gib", "Assigned VM-data capacity GiB", "number"),
            ("required_gib", "Chosen template/VM storage budget GiB", "number"),
            (
                "assignment",
                "Resource identity, ownership and both host mappings",
                "text",
            ),
            ("shared", "Prepared shared resource assigned to both hosts", "bool"),
        ],
    },
    "R17": {
        "title": "Verify each host's storage infrastructure prerequisites",
        "group": "Software sources and prepared shared storage",
        "action": "Each KVM host's existing network/HBA view and storage-owner mappings; confirm host "
        "connection identity and prepared reachability/presentation prerequisites without new "
        "logins, rescans, mounts or writes.",
        "expected": "Separate host01/host02 observations: for Ethernet storage, intended "
        "interface/address/route and reachable prepared endpoint using available tools; for FC, "
        "HBA identity/link and corresponding zoning/mapping evidence. Compare any "
        "already-visible resource identity with R16. S10–S12. Client-dependent export/LUN "
        "visibility is required in P04.",
        "correction": "FAIL for an incorrect mapping or failed already-prepared infrastructure path; NOT "
        "TESTED/BLOCKED for missing A evidence. If client/session preparation is needed, bind "
        "the specific later observation to P04/host/resource as Not due yet, never PASS. "
        "Resolve actual infrastructure gaps and recheck affected hosts.",
        "fields": [
            ("host_identity", "Observed interface/address or HBA identity", "text"),
            (
                "mapping",
                "This host-to-resource mapping and infrastructure evidence",
                "text",
            ),
            (
                "infrastructure_ok",
                "Required existing endpoint/link/mapping evidence agrees",
                "bool",
            ),
        ],
    },
    "R18": {
        "title": "Review protocol permissions and exclusive assignment",
        "group": "Software sources and prepared shared storage",
        "action": "Storage service/array and existing host views; inspect the selected protocol's "
        "configured access/ownership policy.",
        "expected": "NFS export/permissions account for VDSM UID 36 and KVM GID 36; iSCSI/FC LUNs have "
        "known, appropriate assignment and are not concurrently used by another domain. Keep "
        "initiator identities, never CHAP secrets. S11, S12. Prepared-client access is checked "
        "in P04.",
        "correction": "FAIL for identified permission/ownership conflict; BLOCKED if intended ownership or "
        "policy is unclear. Storage owner investigates; no erase, format, import or "
        "signature-clearing action is implied. Recheck assignments and policy; "
        "client-dependent checks stay mandatory at B. Nonselected protocol subchecks require "
        "reasons.",
        "fields": [
            (
                "access_policy",
                "Protocol access/ownership policy and applicable UID/GID or initiators",
                "text",
            ),
            (
                "permissions_ok",
                "Prepared protocol permissions reviewed and correct",
                "bool",
            ),
            ("exclusive", "No conflicting domain/storage ownership", "bool"),
        ],
    },
    "R19": {
        "title": "Review storage path preparation",
        "group": "Software sources and prepared shared storage",
        "action": "Each host and storage/network owner; compare existing interface/HBA/link observations "
        "and prepared mappings to the path design, including planned multipathing.",
        "expected": "Physical/network prerequisites and per-host assignments match the design. S10, S12. "
        "Effective client paths after preparation are required in P04. The project does not "
        "invent a universal two-path minimum; record customer redundancy requirements "
        "separately.",
        "correction": "FAIL for missing required infrastructure paths; BLOCKED for an unresolved "
        "routing/array/multipath design. Correct infrastructure through its owner; recheck "
        "dependent network observations. Defer only preparation-dependent client observations "
        "to P04, without failure injection or a false PASS.",
        "fields": [
            ("paths", "Observed infrastructure paths and planned redundancy", "text"),
            (
                "paths_ok",
                "Required infrastructure paths satisfy selected design",
                "bool",
            ),
        ],
    },
    "R20": {
        "title": "Qualify the Engine appliance",
        "group": "Additional SHE checks",
        "action": "Available package metadata/documentation and planned guest configuration; identify host "
        "package variant, appliance build, intended guest OS and Engine version.",
        "expected": "Qualified appliance-to-host/guest mapping, verified artifact origin and capacity plan. "
        "S06; independent guest/host OS wording conflicts with S07. Package names alone are not "
        "guest-minor or Engine-build proof.",
        "correction": "BLOCKED for unknown content/resources or a disputed combination. SC/content owner "
        "qualifies exact versions; recheck R02, R07, R15 and affected SHE requirements.",
        "fields": [
            (
                "appliance",
                "Observed appliance metadata and verified artifact origin",
                "text",
            ),
            (
                "resources",
                "Qualified guest CPU/RAM/disk requirements and allocation",
                "text",
            ),
            ("qualified", "Exact host/appliance/guest combination qualified", "bool"),
        ],
    },
    "R21": {
        "title": "Reserve the Engine identity and network",
        "group": "Additional SHE checks",
        "action": "DNS/IP management and planned deployment inputs; verify the distinct Engine FQDN, "
        "forward/reverse records and address assignment.",
        "expected": "Engine identity differs from hosts/existing systems. Planned static address is on the "
        "host subnet; if DHCP is chosen, an existing MAC reservation is evidenced. Record the "
        "required same-subnet reachable test address. S07, S12.",
        "correction": "FAIL for conflicting/mismatched assignments; BLOCKED for missing reservation or path "
        "evidence. DNS/network owner corrects it; recheck R09/R11/R12 dependencies. "
        "Engine-service access is not tested before VM creation.",
        "fields": [
            ("fqdn", "Reserved Engine FQDN", "text"),
            ("dns_ok", "Distinct Engine forward/reverse DNS verified", "bool"),
            (
                "address_ok",
                "Static same-subnet IP or evidenced DHCP MAC reservation",
                "bool",
            ),
        ],
    },
    "R22": {
        "title": "Prepare dedicated Engine storage",
        "group": "Additional SHE checks",
        "action": "Storage console and each physical host; repeat A-stage assignment, infrastructure, "
        "access-policy and path-preparation observations for the separate Engine resource.",
        "expected": "At least 74 GB prepared, correct ownership/access policy for both hosts, distinct from "
        "VM-data allocation; iSCSI uses a separate target from all other domains. S07. SHE FC "
        "requires a fresh LUN with no existing data, not merely no current domain owner. S12. "
        "Apply R17–R19 staging rules; bind later client visibility/access to P04 for each host.",
        "correction": "FAIL for known capacity/isolation/infrastructure mismatch or existing data on the "
        "intended fresh SHE FC LUN; BLOCKED for incomplete required A evidence or uncertain "
        "ownership. Storage owner resolves it; recheck both hosts. No clearing is implied. "
        "Client-dependent observations remain mandatory at B; the Engine domain need not "
        "exist yet.",
        "fields": [
            ("capacity_gib", "Assigned dedicated Engine capacity GiB", "number"),
            (
                "assignment",
                "This host Engine-storage assignment and infrastructure evidence",
                "text",
            ),
            (
                "isolated",
                "Engine resource and ownership separate from VM-data storage",
                "bool",
            ),
            (
                "fresh_lun",
                "FC LUN contains no existing data (otherwise not applicable)",
                "bool_optional",
            ),
            (
                "infrastructure_ok",
                "Required A infrastructure/access policy/path evidence established",
                "bool",
            ),
        ],
    },
    "R23": {
        "title": "Prepare appliance extraction space",
        "group": "Additional SHE checks",
        "action": "Planned deployment host's existing extraction filesystem, normally `/var/tmp`; inspect "
        "space and intended directory.",
        "expected": "At least 5 GB available and a recorded path. S07. VDSM/KVM account permissions are "
        "scheduled for P02 once the accounts exist.",
        "correction": "FAIL for insufficient space; BLOCKED for an unresolved path. OS owner resolves "
        "capacity/path; recheck space and later permissions. Do not require an uncreated "
        "service account on fresh Minimal Install.",
        "fields": [
            ("path", "Observed extraction directory", "text"),
            ("free_gib", "Available extraction space GiB", "number"),
        ],
    },
}

SOURCES = {
    "S01": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/arch/architecture-manager-reqs.html",
    "S02": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/arch/architecture-kvm-reqs.html",
    "S03": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/relnotes/relnotes-whatsnew.html",
    "S04": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-manager-install-prepare.html",
    "S05": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-manager-install-kvm.html",
    "S06": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-hosted-engine-deploy.html",
    "S07": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-deploy-prereqs.html",
    "S08": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/arch/architecture-ap-networks.html",
    "S09": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/arch/architecture-firewall-reqs.html",
    "S10": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/arch/architecture-storage-reqs.html",
    "S11": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-storage-tasks.html",
    "S12": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-he-deploy-tasks.html",
    "S13": "https://docs.oracle.com/en/operating-systems/oracle-linux/9/network/network-AboutthechronySuite.html",
    "S14": "https://docs.oracle.com/en/operating-systems/oracle-linux/product-lifecycle/oracle_linux_virtualization_manager.html",
    "S15": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/getstart/getstarted-fips-mode-deploy.html",
    "S16": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/relnotes/relnotes-issues-manager.html",
    "S17": "https://docs.oracle.com/en/operating-systems/oracle-linux/9/kvm-user/kvm-SystemRequirementsandRecommendations.html",
    "S18": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/admin/admin-host-tasks.html",
    "S19": "https://docs.oracle.com/en/virtualization/oracle-linux-virtualization-manager/arch/architecture-ap-clusters.html",
}
