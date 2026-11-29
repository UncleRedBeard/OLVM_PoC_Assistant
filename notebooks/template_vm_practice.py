"""Explicit synthetic examples; never source qualification or live proof."""

from copy import deepcopy
from datetime import timedelta
from readiness_model import utcnow
from storage_network_practice import complete_storage_practice
from template_vm_model import TemplateVMSession
from template_vm_catalog import MARKER_SHA256, REQUIRES, REQUIRED_ACTION


def comparison(expected, observed=None):
    return dict(
        expected=expected,
        observed=observed or expected,
        result="match",
        reviewer="Synthetic reviewer",
        rationale="Practice only — supplied comparison",
        evidence_refs=["Synthetic source evidence"],
    )


def practice_plan(s):
    c = s.expected_context()
    return dict(
        context=c,
        artifact=dict(
            publisher_url="https://example.test/oracle-ova",
            readme_url="https://example.test/qualified-readme",
            filename="synthetic-OL8.ova",
            build="synthetic-build",
            architecture="x86_64",
            format="ova",
            guest_release="Oracle Linux 8.10",
            expected_sha256="a" * 64,
            expected_bytes=1024,
            staging_host_id=c["host_ids"][0],
            staging_path=(
                "/var/tmp/synthetic-OL8.ova"
                if s.she_walkthrough
                else "/var/tmp/synthetic.ova"
            ),
            route="direct-template-import",
            qualification_ref="Synthetic direct-template route and README conflict reviewed",
        ),
        sizing=dict(
            vcpu=4,
            memory_bytes=8 * 1024**3,
            firmware="bios",
            boot_order=["disk"],
            clone_mode="thin",
            disk_interface="virtio-scsi",
            disk_profile_id="synthetic-disk-profile",
        ),
        guest=dict(
            **(
                dict(
                    network_isolation=None,
                    marker=dict(
                        kind="worked-marker",
                        expected_sha256=MARKER_SHA256,
                        qualification_ref=None,
                    ),
                )
                if s.she_walkthrough
                else {}
            ),
            hostname="testvm.example.test",
            initialization="cloud-init",
            auth_method="key",
            addressing=dict(
                mode="static", cidrs=["192.0.2.101/24"], dhcp_constraints=None
            ),
            dns_servers=["192.0.2.53"],
            dns_questions=[
                dict(
                    id="dns01",
                    name="service.example.test",
                    type="A",
                    expected_answers=["192.0.2.80"],
                )
            ],
            endpoints=[
                dict(
                    id="endpoint01",
                    name="Private test service",
                    destination="service.example.test",
                    family="ipv4",
                    method="icmp",
                    port=None,
                    expected="Three ICMP replies on intended NIC",
                    required=True,
                )
            ],
            test_directory="/var/tmp",
            probe_bytes=23,
            expected_initialization_status="done",
            agent_policy="optional",
            expected_agent_status=None,
            mtu=1500,
            route_policy="Private subnet through intended NIC and gateway",
        ),
        import_request_id="synthetic-import-request",
        vm_request_id="synthetic-create-request",
        template_name="Synthetic Oracle Linux",
        template_version_policy="Exact selected version 1",
        vm_name="Synthetic new test VM",
        expected_disks=1,
        expected_nics=1,
        qualification_refs=[
            "Synthetic artifact, build, firmware, route and resource qualification"
        ],
        reviewer="Synthetic reviewer",
        rationale="Practice only",
    )


def start_practice(topology="standalone", now=None, *, manager_owner="host01"):
    storage, at = complete_storage_practice(
        topology, now or utcnow(), manager_owner=manager_owner
    )
    s = TemplateVMSession.from_storage(storage, at)
    s.configure(practice_plan(s), "synthetic", at)
    s.begin_cycle(
        "Synthetic template and guest cycle",
        at,
        at + timedelta(minutes=10),
        "synthetic",
        at,
    )
    return s, at


def disk(s, template=False):
    return dict(
        disk_id="synthetic-template-disk" if template else "synthetic-vm-disk",
        domain_id=s.plan["context"]["data_domain_id"],
        interface=s.plan["sizing"]["disk_interface"],
        serial="synthetic-disk-serial",
        virtual_bytes=40 * 1024**3,
    )


def nic(s):
    return dict(
        nic_id="synthetic-nic",
        mac="02:00:00:00:00:01",
        profile_id=s.plan["context"]["vnic_profile_id"],
        network_id=s.plan["context"]["network_id"],
    )


def binding(s, stage):
    return dict(
        template_id="synthetic-template",
        template_version="1",
        vm_id="synthetic-test-vm" if stage >= 2 else None,
        boot_id="synthetic-boot-1" if stage >= 3 else None,
        host_id=s.plan["context"]["host_ids"][0] if stage >= 3 else None,
        disks=[disk(s)] if stage >= 2 else [],
        nics=[nic(s)] if stage >= 2 else [],
    )


def route():
    return dict(
        destination="0.0.0.0/0",
        gateway="192.0.2.1",
        interface="ens3",
        table="main",
        family="ipv4",
    )


def values(s, check, at, obligation=None):
    p = s.plan
    c = p["context"]
    a = p["artifact"]
    g = p["guest"]
    b = s.binding or {}
    if check == "TV01":
        return dict(
            **{
                k: a[k]
                for k in (
                    "filename",
                    "build",
                    "architecture",
                    "format",
                    "staging_host_id",
                    "staging_path",
                )
            },
            actual_bytes=1024,
            expected_digest=a["expected_sha256"],
            observed_digest=a["expected_sha256"],
            readable=True,
            evidence_manifest=comparison("Trusted synthetic publisher manifest"),
        )
    if check == "TV02":
        she = {}
        required = {h: 16 * 1024**3 for h in c["host_ids"]}
        if s.she_walkthrough:
            owner = s.base.observations["SN04"]["values"]["host01_owner"]
            gib = s.base.base.b.observations["she-first-deploy|P01|host01||software"][
                "values"
            ]["guest_ram"]
            she = dict(manager_owner=owner, manager_memory_bytes=gib * 1024**3)
            for role, host_id in zip(("host01", "host02"), c["host_ids"], strict=True):
                required[host_id] = (
                    p["sizing"]["memory_bytes"]
                    + (she["manager_memory_bytes"] if role != owner else 0)
                    + 1024**3
                )
        return dict(
            **she,
            engine_build="Synthetic qualified Engine build",
            host_builds=[
                dict(host_id=h, build="Synthetic qualified host build")
                for h in c["host_ids"]
            ],
            guest_compatibility=comparison(
                "Oracle Linux guest, firmware, clone mode and direct-template route qualified"
            ),
            route=a["route"],
            contained_vms=1,
            availability_label="OK",
            stopped_label="Down",
            running_label="Up",
            capacity=dict(
                staging_available_bytes=1024**4,
                staging_required_bytes=1024,
                domain_available_bytes=1024**4,
                domain_required_bytes=40 * 1024**3,
                host_available_memory_bytes={h: 64 * 1024**3 for h in c["host_ids"]},
                host_required_memory_bytes=required,
                cpu_policy=comparison("CPU and reservations qualified"),
                she_reserve_qualified=True if c["she_engine_vm_id"] else None,
            ),
            access=comparison("Current management and importer access qualified"),
            qualification_refs=[
                "Synthetic exact artifact/readme/import route and build decision"
            ],
        )
    if check == "TV03":
        return dict(
            **(
                dict(network_id=c["network_id"], profile_id=c["vnic_profile_id"])
                if s.she_walkthrough
                else {}
            ),
            template_id=b["template_id"],
            version=b["template_version"],
            status="OK",
            artifact_digest=a["expected_sha256"],
            disks=[disk(s, True)],
            pending_jobs=0,
            errors=0,
        )
    if check == "TV04":
        return dict(
            vm_id=b["vm_id"],
            template_id=b["template_id"],
            template_version=b["template_version"],
            creation_action_ref=s.ref(
                next(
                    a["id"]
                    for a in s.actions.values()
                    if a["action"] == "create-test-vm"
                )
            ),
            creation_status="Down",
            current_status="Down",
            sizing=deepcopy(p["sizing"]),
            disks=deepcopy(b["disks"]),
            nics=deepcopy(b["nics"]),
            ancestry_method=comparison(
                "Exact requested template version and new VM ancestry"
            ),
        )
    if check == "TV05":
        return dict(
            vm_id=b["vm_id"],
            host_id=b["host_id"],
            boot_id=b["boot_id"],
            portal_state="Up",
            console_usable=True,
            login_usable=True,
            hostname=g["hostname"],
            os_release=a["guest_release"],
            architecture=a["architecture"],
            kernel="Synthetic qualified UEK",
            initialization_status=g["expected_initialization_status"],
            agent_status=g["expected_agent_status"],
        )
    if check == "TV06":
        return dict(
            **(
                dict(device_is_block=True, device_maj_min="8:2", mount_maj_min="8:2")
                if s.she_walkthrough
                else {}
            ),
            disk_id=b["disks"][0]["disk_id"],
            domain_id=c["data_domain_id"],
            device="/dev/sda2",
            serial=b["disks"][0]["serial"],
            mapping_method=comparison(
                "Portal serial through guest device to filesystem"
            ),
            filesystem_uuid="synthetic-filesystem",
            mount="/",
            filesystem_type="xfs",
            mount_options=["rw"],
            available_bytes=1024**3,
        )
    if check == "TV07":
        action = next(
            a
            for a in reversed(list(s.actions.values()))
            if a["action"] == "guest-file-probe"
        )
        report = s.operation_state(s.ref(action["id"]))["report"]
        file = report["returned"]["file_paths"][0]
        return dict(
            disk_id=b["disks"][0]["disk_id"],
            filesystem_uuid="synthetic-filesystem",
            directory=file.rsplit("/", 1)[0],
            file_path=file,
            byte_count=g["probe_bytes"],
            expected_digest=(
                g["marker"]["expected_sha256"] if s.she_walkthrough else "b" * 64
            ),
            observed_digest=(
                g["marker"]["expected_sha256"] if s.she_walkthrough else "b" * 64
            ),
            write_ok=True,
            read_ok=True,
            started_at=action["started_at"],
            ended_at=report["ended_at"],
        )
    if check == "TV08":
        return dict(
            **nic(s),
            interface="ens3",
            addresses=["192.0.2.101/24"],
            mtu=g["mtu"],
            routes=[route()],
            dns_servers=g["dns_servers"],
            route_comparison=comparison(g["route_policy"]),
        )
    if check == "TV09":
        q = next(
            (q for q in g["dns_questions"] if q["id"] == obligation),
            g["dns_questions"][0],
        )
        return dict(
            question_id=q["id"],
            resolver=g["dns_servers"][0],
            response_status="NOERROR",
            answers=q["expected_answers"],
            configured_path_used=True,
        )
    if check == "TV10":
        ep = next(
            (e for e in g["endpoints"] if e["id"] == obligation), g["endpoints"][0]
        )
        action = next(
            a
            for a in reversed(list(s.actions.values()))
            if a["action"] == "guest-connectivity-probe"
            and a["scope"]["endpoint_id"] == ep["id"]
        )
        report = s.operation_state(s.ref(action["id"]))["report"]
        reports = {}
        if s.she_walkthrough:
            # Fictional values for an explicitly synthetic record.
            owner = s.base.observations["SN04"]["values"]["host01_owner"]
            for role in ("host01", "host02"):
                reports[role] = dict(
                    client_fqdn=s.base.plan["hosts"][role]["fqdn"],
                    portal_state="Up",
                    owner=owner,
                    manager_vm_id=c["she_engine_vm_id"],
                    engine_domain_id=c["she_domain_id"],
                    healthy_current=True,
                    local_maintenance=False,
                    global_maintenance=False,
                    collected_at=at.isoformat(),
                )
        return dict(
            **reports,
            endpoint_id=ep["id"],
            destination=ep["destination"],
            source_address="192.0.2.101",
            interface="ens3",
            route=route(),
            method=ep["method"],
            port=ep["port"],
            attempts=3,
            successes=3,
            response=ep["expected"],
            comparison=comparison(ep["expected"]),
            started_at=action["started_at"],
            ended_at=report["ended_at"],
        )
    raise ValueError("Unknown practice check.")


def guest_check_values(source, check, obligation=None):
    """Project a guest reading onto the fields used in migration and maintenance practice."""
    from template_vm_catalog import VALUES

    reading = source.current(check, obligation)["values"]
    return {field: deepcopy(reading[field]) for field in VALUES[check]}


def observe(s, check, at, supplied=None, obligation=None):
    refs = [s.ref(s.current(c)["id"]) for c in REQUIRES[check] if s.current(c)]
    if check == "TV10":
        refs += [
            s.ref(r["id"]) for r in s.observations.values() if r["check"] == "TV09"
        ]
    v = values(s, check, at, obligation) if supplied is None else supplied
    for action in reversed(list(s.actions.values())):
        if action["action"] in REQUIRED_ACTION.get(check, ()) and (
            check != "TV10" or action["scope"]["endpoint_id"] == v["endpoint_id"]
        ):
            refs.append(s.ref(action["id"]))
            latest = s.operation_state(s.ref(action["id"]))["latest"]
            if latest["id"] != action["id"]:
                refs.append(s.ref(latest["id"]))
            break
    return s.observe(
        check,
        v,
        at.isoformat(),
        "synthetic",
        at,
        prerequisite_refs=refs,
        reviewer="Synthetic reviewer",
        rationale="Practice only",
        evidence_refs=["Synthetic observation"],
    )


def perform(
    s,
    action,
    at,
    endpoint_id=None,
    request_id=None,
    recovery_of=None,
    outcome="succeeded",
    file_path="/var/tmp/olvm-poc.synthetic/probe.txt",
):
    from template_vm_catalog import EFFECTS

    scope = s.scope_for(action, endpoint_id)
    request = request_id or (
        s.plan["import_request_id"]
        if action == "import-template"
        else (
            s.plan["vm_request_id"]
            if action == "create-test-vm"
            else "synthetic-" + action + ("-" + endpoint_id if endpoint_id else "")
        )
    )
    receipt = s.review(action, scope, request, "synthetic", at, recovery_of)
    returned = dict(
        template_id="synthetic-template",
        template_version="1",
        vm_id="synthetic-test-vm" if action != "import-template" else None,
        disk_ids=[
            (
                "synthetic-template-disk"
                if action == "import-template"
                else "synthetic-vm-disk"
            )
        ],
        nic_ids=[] if action == "import-template" else ["synthetic-nic"],
        task_ids=["task-" + request],
        file_paths=[file_path] if action == "guest-file-probe" else [],
    )
    objects = (
        [endpoint_id]
        if endpoint_id
        else (
            ["synthetic-template"]
            if action == "import-template"
            else ["synthetic-test-vm"]
        )
    )
    payload = dict(
        action=action,
        receipt_ref=receipt,
        plan_ref=s.plan_ref,
        binding_ref=s.binding_ref,
        scope=scope,
        request_id=request,
        started_at=at.isoformat(),
        ended_at=at.isoformat(),
        outcome=outcome,
        effects=[
            dict(
                kind=EFFECTS[action],
                observed_at=at.isoformat(),
                object_ids=objects,
                evidence_refs=["Synthetic effect"],
            )
        ],
        returned=returned,
        details="Synthetic native outcome; no action performed",
        evidence_refs=["Synthetic task evidence"],
    )
    return s.record_action(payload, "synthetic", at)


def complete_practice(topology="standalone", now=None, *, manager_owner="host01"):
    s, at = start_practice(topology, now, manager_owner=manager_owner)
    for c in ("TV01", "TV02"):
        observe(s, c, at)
    perform(s, "import-template", at)
    s.bind(binding(s, 1), "synthetic", at)
    observe(s, "TV03", at)
    perform(s, "create-test-vm", at)
    s.bind(binding(s, 2), "synthetic", at)
    observe(s, "TV04", at)
    start = perform(s, "start-test-vm", at)
    s.bind(binding(s, 3), "synthetic", at, action_refs=[start])
    for c in ("TV05", "TV06"):
        observe(s, c, at)
    perform(s, "guest-file-probe", at)
    observe(s, "TV07", at)
    observe(s, "TV08", at)
    for q in s.plan["guest"]["dns_questions"]:
        observe(s, "TV09", at, obligation=q["id"])
    for e in s.plan["guest"]["endpoints"]:
        perform(s, "guest-connectivity-probe", at, e["id"])
        observe(s, "TV10", at, obligation=e["id"])
    return s, at
