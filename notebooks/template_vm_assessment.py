"""Derived typed observations: supplied comparisons never become live proof."""

from copy import deepcopy
import ipaddress
from pathlib import PurePosixPath
from readiness_model import stamp, utcnow
from template_vm_catalog import CHECKS, REQUIRES, REQUIRED_ACTION, EFFECTS, PENDING


def block_device_path(path):
    """Reject paths that cannot identify a guest filesystem block device."""
    device = PurePosixPath(path)
    return not (
        not device.is_relative_to("/dev")
        or len(device.parts) < 3
        or ".." in device.parts
        or str(device)
        in {
            "/dev/null",
            "/dev/zero",
            "/dev/full",
            "/dev/random",
            "/dev/urandom",
            "/dev/tty",
            "/dev/console",
            "/dev/ptmx",
            "/dev/stdin",
            "/dev/stdout",
            "/dev/stderr",
            "/dev/mapper/control",
        }
        or device.is_relative_to("/dev/pts")
        or device.is_relative_to("/dev/fd")
    )


def match(comparison, expected=None):
    return comparison["result"] == "match" and (
        expected is None or comparison["expected"] == expected
    )


def one(items, key):
    return len(items) == 1 and len({x[key] for x in items}) == 1


class Assessment:
    def result(self, check, obligation=None, now=None):
        now = now or utcnow()
        row = self.current(check, obligation)
        if row is None:
            return "MISSING", "Collect this required observation."
        return self.assess(row, now, set())

    def assess(self, row, now, trail=None):
        key = (
            row["id"],
            len(self.events),
            len(self.changes),
            now.isoformat(),
            self.pending,
        )
        cache = getattr(self, "_assessment_cache", {})
        if key not in cache:
            cache[key] = self._assess(row, now, trail)
            self._assessment_cache = cache
        return cache[key]

    def _assess(self, row, now, trail=None):
        trail = set() if trail is None else set(trail)
        if row["id"] in trail:
            return "UNQUALIFIED", "Cyclic dependency."
        trail.add(row["id"])
        check = row["check"]
        if row["outcome"] == "failed":
            return "FAIL", "Administrator retained a failed observation."
        if row["values"] is None:
            return (
                "MISSING",
                "Observation unavailable; see retained reason and evidence.",
            )
        if (
            not self.cycle
            or self.needs_cycle
            or row["cycle_ref"] != self.cycle_ref
            or not stamp(self.cycle["start"])
            <= stamp(row["observed_at"])
            <= now
            < stamp(self.horizon())
        ):
            return "STALE", "New current cycle and fresh observation required."
        for change in self.changes:
            if change["sequence"] > row["sequence"] and check in change["checks"]:
                return (
                    "STALE",
                    "Relevant evidence or binding changed; original facts retained.",
                )
            if change["sequence"] <= row["sequence"] and check in change["checks"]:
                cutoff = change.get("collect_after", change["effective_at"])
                if cutoff is None or stamp(row["observed_at"]) < stamp(cutoff):
                    return (
                        "UNQUALIFIED",
                        "Collection predates a required fact or its effective time is unknown.",
                    )
        if check != "TV01" and self.upstream_gaps(now):
            return (
                "UNQUALIFIED",
                "Both upstream host obligations and Context must be current.",
            )
        if check not in ("TV01", "TV02"):
            if row["binding_ref"] is None or self.binding is None:
                return "UNQUALIFIED", "Exact resource binding is required."
            retained = self.resolve_ref(row["binding_ref"], ("bind",))["binding"]
            keys = ["template_id", "template_version"]
            if check != "TV03":
                keys += ["vm_id"]
            if check == "TV04":
                keys += ["disks", "nics"]
            if check in ("TV05", "TV06", "TV07", "TV08", "TV09", "TV10"):
                keys += ["boot_id", "host_id"]
            if check in ("TV06", "TV07"):
                keys += ["disks"]
            if check in ("TV08", "TV09", "TV10"):
                keys += ["nics"]
            if any(retained[k] != self.binding[k] or retained[k] is None for k in keys):
                return (
                    "UNQUALIFIED",
                    "Retained binding does not identify this exact current resource.",
                )
        expected_upstream = {(r["owner"], r["id"]) for r in self.upstream_refs()}
        actual_upstream = {(r["owner"], r["id"]) for r in row["upstream_refs"]}
        if check != "TV01" and not expected_upstream.issubset(actual_upstream):
            return (
                "UNQUALIFIED",
                "Exact current E/SN/P04 upstream references are required.",
            )
        deps = [
            self.resolve_ref(r, ("observe", "action", "action-progress"))
            for r in row["prerequisite_refs"]
        ]
        for prerequisite in REQUIRES[check]:
            candidates = [
                d for d in deps if d["kind"] == "observe" and d["check"] == prerequisite
            ]
            if not candidates or not any(
                self.assess(d, now, trail)[0] == "PASS" for d in candidates
            ):
                return (
                    "UNQUALIFIED",
                    "Missing or unqualified prerequisite " + prerequisite + ".",
                )
        if check in REQUIRED_ACTION:
            possible = self.observation_operations(row)
            good = False
            for action in possible:
                if action["action"] not in REQUIRED_ACTION[check]:
                    continue
                ref = self.ref(action["id"])
                if any(
                    self.events[failure]["sequence"] < row["sequence"]
                    for failure in self.probe_failures.get(action["id"], ())
                ):
                    # New facts about the same execution cannot erase its known
                    # failed check. Recovery is a separately reviewed execution.
                    continue
                state = self.operation_state(ref, row["sequence"])
                if self.ref(state["latest"]["id"]) not in row[
                    "prerequisite_refs"
                ] or not self.eligible(ref, row["sequence"]):
                    continue
                current = self.operation_state(ref)
                if (
                    current["conflicts"]
                    or current["material_sequence"] > row["sequence"]
                ):
                    continue
                effects = [
                    e
                    for e in state["report"]["effects"]
                    if e["kind"] == EFFECTS[action["action"]]
                ]
                if any(
                    stamp(row["observed_at"]) < stamp(e["observed_at"]) for e in effects
                ):
                    continue
                if self.action_matches_observation(action, state["report"], row):
                    good = True
            if not good:
                return (
                    "UNQUALIFIED",
                    "Required operation lacks eligible start/final report or exact matching scope at this observation sequence.",
                )
        if check == "TV10":
            endpoint = next(
                (
                    e
                    for e in self.plan["guest"]["endpoints"]
                    if e["id"] == row["values"]["endpoint_id"]
                ),
                None,
            )
            if endpoint:
                try:
                    ipaddress.ip_address(endpoint["destination"])
                except ValueError:
                    names = [
                        q
                        for q in self.plan["guest"]["dns_questions"]
                        if q["name"].rstrip(".").lower()
                        == endpoint["destination"].rstrip(".").lower()
                        and (
                            not self.current_rules
                            or q["type"]
                            == ("A" if endpoint["family"] == "ipv4" else "AAAA")
                        )
                    ]
                    dns = [
                        d
                        for d in deps
                        if d["kind"] == "observe"
                        and d["check"] == "TV09"
                        and d["values"]
                        and any(q["id"] == d["values"]["question_id"] for q in names)
                    ]
                    if not dns or not any(
                        self.assess(d, now, trail)[0] == "PASS"
                        and (
                            not self.current_rules
                            or any(
                                ipaddress.ip_address(answer)
                                in ipaddress.ip_network(
                                    row["values"]["route"]["destination"], strict=False
                                )
                                for answer in d["values"]["answers"]
                            )
                        )
                        for d in dns
                    ):
                        return (
                            "UNQUALIFIED",
                            "Named endpoint requires its current configured-path DNS observation.",
                        )
        passed, reason = self.compare(row)
        return ("PASS" if passed else "FAIL", reason)

    def observation_operations(self, row):
        """Resolve one operation, never choose an execution by reference order.

        An explicit action subject selects that cited original operation. Other
        subjects must have one distinct required operation; action plus its own
        progress reports are one dependency, not multiple executions.
        """
        required = REQUIRED_ACTION.get(row["check"], ())
        operations = {}
        for reference in row["prerequisite_refs"]:
            event = self.resolve_ref(
                reference, ("observe", "action", "action-progress")
            )
            if event["kind"] == "action-progress":
                action = self.resolve_ref(event["action_ref"], ("action",))
            elif event["kind"] == "action":
                action = event
            else:
                continue
            if action["action"] in required:
                operations[action["id"]] = action
        subject = self.events.get(row["subject"]["id"])
        if subject is not None and subject["kind"] == "action":
            return [operations[subject["id"]]] if subject["id"] in operations else []
        return list(operations.values())

    def failed_probe_operation(self, row):
        """Derive actual failed probe checks under their original frozen context.

        This projection is rebuilt from the journal. It never changes the action's
        reported outcome or start eligibility, and does not use changed current
        intent to reinterpret an originally passing observation as a failure.
        """
        check = row["check"]
        if (
            check not in ("TV07", "TV10")
            or row["values"] is None
            or row["outcome"] == "unavailable"
        ):
            return None
        if row["binding_ref"] is None:
            return None
        frozen = deepcopy(self)
        frozen.plan = deepcopy(self.resolve_ref(row["plan_ref"], ("plan",))["plan"])
        frozen.binding = deepcopy(
            self.resolve_ref(row["binding_ref"], ("bind",))["binding"]
        )
        if not frozen.binding["vm_id"] or not frozen.binding["boot_id"]:
            return None
        if check == "TV10" and not frozen.binding["nics"]:
            return None
        required = "TV06" if check == "TV07" else "TV08"
        dependencies = [
            self.resolve_ref(ref, ("observe", "action", "action-progress"))
            for ref in row["prerequisite_refs"]
        ]
        prerequisites = [
            event
            for event in dependencies
            if event["kind"] == "observe" and event["check"] == required
        ]
        if not prerequisites:
            return None
        for event in prerequisites:
            frozen.observations[(event["check"], self.obligation(event))] = deepcopy(
                event
            )
        for action in self.observation_operations(row):
            state = self.operation_state(self.ref(action["id"]), row["sequence"])
            if frozen.action_matches_observation(action, state["report"], row):
                if row["outcome"] == "failed" or not frozen.compare(row)[0]:
                    return action["id"]
        return None

    def action_matches_observation(self, a, report, row):
        v = row["values"]
        scope = a["scope"]
        ret = report["returned"]
        c = row["check"]
        if c == "TV03":
            return (
                ret["template_id"] == v["template_id"]
                and ret["template_version"] == v["version"]
                and set(ret["disk_ids"]) == {d["disk_id"] for d in v["disks"]}
                and (
                    a["action"] != "inspect-existing"
                    or scope["object_kind"] == "template"
                    and scope["object_id"] == v["template_id"]
                )
            )
        if c == "TV04":
            return (
                row["values"]["creation_action_ref"] == self.ref(a["id"])
                and ret["vm_id"] == v["vm_id"]
                and scope["template_id"] == v["template_id"]
                and scope["template_version"] == v["template_version"]
                and set(ret["disk_ids"]) == {d["disk_id"] for d in v["disks"]}
                and set(ret["nic_ids"]) == {n["nic_id"] for n in v["nics"]}
            )
        if c == "TV05":
            bindings = [
                e
                for e in self.events.values()
                if e["kind"] == "bind"
                and self.ref(a["id"]) in e["action_refs"]
                and e["binding"]["boot_id"] is not None
                and e["sequence"] < row["sequence"]
            ]
            return bool(
                bindings
                and bindings[0]["binding"]["boot_id"] == v["boot_id"]
                and bindings[0]["binding"]["vm_id"] == v["vm_id"]
                and scope["vm_id"] == v["vm_id"]
                and self.binding
                and v["boot_id"] == self.binding["boot_id"]
            )
        if c == "TV07":
            return (
                self.binding
                and scope["vm_id"] == self.binding["vm_id"]
                and scope["boot_id"] == self.binding["boot_id"]
                and scope["disk_id"] == v["disk_id"]
                and scope["filesystem_uuid"] == v["filesystem_uuid"]
                and scope["test_directory"] == self.plan["guest"]["test_directory"]
                and scope["probe_bytes"] == v["byte_count"]
                and v["file_path"] in ret["file_paths"]
                and v["started_at"] == a["started_at"]
                and v["ended_at"] == report["ended_at"]
            )
        if c == "TV10":
            original = self.resolve_ref(a["plan_ref"], ("plan",))["plan"]
            expected = next(
                (
                    e
                    for e in original["guest"]["endpoints"]
                    if e["id"] == scope["endpoint_id"]
                ),
                None,
            )
            current = next(
                (
                    e
                    for e in self.plan["guest"]["endpoints"]
                    if e["id"] == v["endpoint_id"]
                ),
                None,
            )
            return (
                expected == current
                and self.binding
                and scope["vm_id"] == self.binding["vm_id"]
                and scope["boot_id"] == self.binding["boot_id"]
                and scope["nic_id"] == self.binding["nics"][0]["nic_id"]
                and scope["endpoint_id"] == v["endpoint_id"]
                and v["started_at"] == a["started_at"]
                and v["ended_at"] == report["ended_at"]
            )
        return False

    def compare(self, row, *, standalone_rules=False):
        """Migration and maintenance projections retain their original comparisons."""
        p = self.plan
        b = self.binding
        v = row["values"]
        c = row["check"]
        g = p["guest"]
        ctx = p["context"]
        a = p["artifact"]
        route = self.current("TV02")
        labels = route["values"] if route and route["values"] else {}
        checks = []
        if c == "TV01":
            checks = [
                v[k] == a[k]
                for k in (
                    "filename",
                    "build",
                    "architecture",
                    "format",
                    "staging_host_id",
                    "staging_path",
                )
            ] + [
                v["actual_bytes"] > 0,
                a["expected_bytes"] is None or v["actual_bytes"] == a["expected_bytes"],
                v["expected_digest"] == v["observed_digest"] == a["expected_sha256"],
                v["readable"],
                match(v["evidence_manifest"]),
            ]
        elif c == "TV02":
            cap = v["capacity"]
            checks = [
                v["route"] == a["route"],
                v["contained_vms"] == 1,
                {h["host_id"] for h in v["host_builds"]} == set(ctx["host_ids"]),
                match(v["guest_compatibility"]),
                match(v["access"]),
                match(cap["cpu_policy"]),
                cap["staging_available_bytes"] >= cap["staging_required_bytes"],
                cap["domain_available_bytes"] >= cap["domain_required_bytes"],
                all(
                    cap["host_available_memory_bytes"][h]
                    >= cap["host_required_memory_bytes"][h]
                    for h in ctx["host_ids"]
                ),
                cap["she_reserve_qualified"]
                is (True if ctx["she_engine_vm_id"] else None),
            ]
        elif c == "TV03":
            checks = [
                b is not None
                and v["template_id"] == b["template_id"]
                and v["version"] == b["template_version"],
                v["status"] == labels.get("availability_label"),
                v["artifact_digest"] == a["expected_sha256"],
                one(v["disks"], "disk_id"),
                all(
                    d["domain_id"] == ctx["data_domain_id"]
                    and d["interface"] == p["sizing"]["disk_interface"]
                    for d in v["disks"]
                ),
                v["pending_jobs"] == 0,
                v["errors"] == 0,
            ]
        elif c == "TV04":
            checks = [
                b is not None
                and v["vm_id"] == b["vm_id"]
                and v["template_id"] == b["template_id"]
                and v["template_version"] == b["template_version"],
                v["vm_id"] not in (v["template_id"], ctx["she_engine_vm_id"]),
                v["creation_status"] == labels.get("stopped_label"),
                v["current_status"]
                in (labels.get("stopped_label"), labels.get("running_label")),
                v["sizing"] == p["sizing"],
                one(v["disks"], "disk_id"),
                one(v["nics"], "nic_id"),
                v["disks"] == b["disks"] if b else False,
                v["nics"] == b["nics"] if b else False,
                match(v["ancestry_method"]),
                all(d["domain_id"] == ctx["data_domain_id"] for d in v["disks"]),
                all(
                    n["network_id"] == ctx["network_id"]
                    and n["profile_id"] == ctx["vnic_profile_id"]
                    for n in v["nics"]
                ),
            ]
        elif c == "TV05":
            checks = [
                b is not None
                and all(v[k] == b[k] for k in ("vm_id", "boot_id", "host_id")),
                v["portal_state"] == labels.get("running_label"),
                v["console_usable"],
                v["login_usable"],
                v["hostname"] == g["hostname"],
                v["os_release"] == a["guest_release"],
                v["architecture"] == a["architecture"],
                v["initialization_status"] == g["expected_initialization_status"],
                g["agent_policy"] == "optional"
                and v["agent_status"] is None
                or v["agent_status"] == g["expected_agent_status"],
            ]
        elif c == "TV06":
            disk = b["disks"][0] if b and b["disks"] else {}
            checks = [
                v["disk_id"] == disk.get("disk_id"),
                v["domain_id"] == disk.get("domain_id"),
                v["serial"] == disk.get("serial"),
                match(v["mapping_method"]),
                v["mapping_method"]["expected"] not in ("UUID only", "size only"),
                v["filesystem_type"] not in ("tmpfs", "ramfs"),
                "rw" in v["mount_options"],
                v["available_bytes"] >= g["probe_bytes"],
                PurePosixPath(v["mount"]) == PurePosixPath(g["test_directory"])
                or PurePosixPath(v["mount"])
                in PurePosixPath(g["test_directory"]).parents,
            ]
        elif c == "TV07":
            mapping = self.current("TV06")
            m = mapping["values"] if mapping else {}
            file = PurePosixPath(v["file_path"])
            directory = PurePosixPath(v["directory"])
            root = PurePosixPath(g["test_directory"])
            checks = [
                v["disk_id"] == m.get("disk_id"),
                v["filesystem_uuid"] == m.get("filesystem_uuid"),
                file.parent == directory,
                root in directory.parents,
                v["byte_count"] == g["probe_bytes"],
                v["write_ok"],
                v["read_ok"],
                v["expected_digest"] == v["observed_digest"],
                stamp(v["started_at"])
                <= stamp(v["ended_at"])
                <= stamp(row["observed_at"]),
            ]
        elif c == "TV08":
            nic = b["nics"][0] if b and b["nics"] else {}
            addresses = [ipaddress.ip_interface(x) for x in v["addresses"]]
            routable = [
                x
                for x in addresses
                if not (x.ip.is_link_local or x.ip.is_loopback or x.ip.is_unspecified)
            ]
            policy = g["addressing"]
            if policy["mode"] == "static":
                address_ok = {str(x) for x in routable} == {
                    str(ipaddress.ip_interface(x)) for x in policy["cidrs"]
                }
            else:
                constraints = policy["dhcp_constraints"]
                ranges = [
                    ipaddress.ip_network(x, strict=False)
                    for x in constraints["allowed_cidrs"]
                ]
                address_ok = bool(routable) and all(
                    any(x.ip.version == r.version and x.ip in r for r in ranges)
                    and (
                        constraints["reserved_ip"] is None
                        or str(x.ip) == constraints["reserved_ip"]
                    )
                    for x in routable
                )
            checks = [
                all(
                    v[k] == nic.get(k)
                    for k in ("nic_id", "mac", "profile_id", "network_id")
                ),
                bool(routable),
                address_ok,
                v["mtu"] == g["mtu"],
                set(v["dns_servers"]) == set(g["dns_servers"]),
                bool(v["routes"]),
                all(r["interface"] == v["interface"] for r in v["routes"]),
                match(v["route_comparison"], g["route_policy"]),
            ]
        elif c == "TV09":
            q = next(
                (q for q in g["dns_questions"] if q["id"] == v["question_id"]), None
            )
            checks = [
                q is not None,
                v["resolver"] in g["dns_servers"],
                v["response_status"] == "NOERROR",
                v["configured_path_used"],
                q is not None and set(v["answers"]) == set(q["expected_answers"]),
            ]
        elif c == "TV10":
            ep = next((e for e in g["endpoints"] if e["id"] == v["endpoint_id"]), None)
            net = self.current("TV08")
            n = net["values"] if net else {}
            locals = {str(ipaddress.ip_interface(x).ip) for x in n.get("addresses", [])}
            try:
                destinations = [ipaddress.ip_address(v["destination"])]
                numeric = True
            except ValueError:
                numeric = False
                destinations = [
                    ipaddress.ip_address(answer)
                    for question in g["dns_questions"]
                    if question["name"].rstrip(".").lower()
                    == v["destination"].rstrip(".").lower()
                    and ep
                    and (
                        not standalone_rules
                        or question["type"]
                        == ("A" if ep["family"] == "ipv4" else "AAAA")
                    )
                    for answer in question["expected_answers"]
                ]
            remote = bool(destinations) and all(
                ep is not None
                and (
                    (numeric and not standalone_rules)
                    or dest.version == (4 if ep["family"] == "ipv4" else 6)
                )
                and not (dest.is_loopback or dest.is_link_local or dest.is_unspecified)
                and str(dest) not in locals
                for dest in destinations
            )
            checks = [
                ep is not None,
                ep is not None
                and ipaddress.ip_address(v["source_address"]).version
                == (4 if ep["family"] == "ipv4" else 6),
                ep is not None and v["route"]["family"] == ep["family"],
                ep is not None
                and all(v[k] == ep[k] for k in ("destination", "method", "port")),
                remote,
                not standalone_rules
                or any(
                    dest
                    in ipaddress.ip_network(v["route"]["destination"], strict=False)
                    for dest in destinations
                ),
                v["source_address"] in locals,
                not ipaddress.ip_address(v["source_address"]).is_link_local,
                v["interface"] == n.get("interface"),
                v["route"] in n.get("routes", []),
                v["route"]["interface"] == v["interface"],
                ep is not None and match(v["comparison"], ep["expected"]),
                stamp(v["started_at"])
                <= stamp(v["ended_at"])
                <= stamp(row["observed_at"]),
                (
                    1 <= v["attempts"] <= 3 and v["successes"] == v["attempts"]
                    if v["method"] == "icmp"
                    else not standalone_rules or 0 < v["successes"] <= v["attempts"]
                ),
            ]
        return all(checks), (
            "Typed facts and supplied reviewed comparisons agree."
            if all(checks)
            else "Observed identity, status, mapping or supplied comparison differs from qualified intent."
        )

    def summary(self, now=None):
        now = now or utcnow()
        rows = []
        for check in CHECKS:
            obligations = [None]
            if self.plan and check in ("TV09", "TV10"):
                obligations = [
                    o["id"]
                    for o in self.plan["guest"][
                        "dns_questions" if check == "TV09" else "endpoints"
                    ]
                ]
            for obligation in obligations:
                rows.append(
                    (
                        check + ("/" + obligation if obligation else ""),
                        *self.result(check, obligation, now),
                    )
                )
        gaps = [
            k + ": " + status + " — " + reason
            for k, status, reason in rows
            if status != "PASS"
        ]
        gaps += self.upstream_gaps(now) + self.history_blockers(now)
        origins = self.origins()
        provenance = (
            "Administrator-supplied"
            if origins == {"administrator-supplied"}
            else (
                "Mixed — Practice only"
                if len(origins) > 1
                else "Synthetic — Practice only"
            )
        )
        satisfied = not gaps
        return dict(
            results=rows,
            blockers=gaps,
            pending=list(PENDING),
            satisfied=satisfied,
            complete=satisfied and origins == {"administrator-supplied"},
            provenance=provenance,
            state=(
                "Template and test-guest evidence complete — supplied evidence"
                if satisfied
                else "Template and test VM incomplete"
            )
            + (" — Practice only" if origins != {"administrator-supplied"} else ""),
        )
