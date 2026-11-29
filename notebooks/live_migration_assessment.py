"""Current destination evidence and historical continuity are separate claims."""

from copy import deepcopy
from ipaddress import ip_address, ip_interface
from pathlib import PurePosixPath
from readiness_model import canonical_fqdn, stamp, utcnow
from live_migration_catalog import (
    CHECKS,
    PENDING,
    coverage_result,
    sampled_response_received,
)
from live_migration_adapters import guest_compare


def matches(*values):
    return all(v is not None and v["result"] == "match" for v in values)


class Assessment:
    def result(self, check, endpoint=None, now=None, phase=None):
        row = self.current(check, endpoint, phase)
        return (
            self.assess(row, now or utcnow())
            if row
            else ("UNKNOWN", "Collect this required observation.")
        )

    def assess(self, row, now, trail=None):
        key = (
            row["id"],
            now.isoformat(),
            len(self.events),
            self.generation,
            self.needs_cycle,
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
        c = row["check"]
        v = row["values"]
        if row["outcome"] == "failed":
            return "FAIL", "Retained failed observation."
        if v is None:
            return "UNKNOWN", "Observation unavailable; retained reason remains."
        if c == "LM11":
            return self.coverage_assessment(row, now)
        cycle = self.resolve_ref(row["cycle_ref"], ("cycle",))
        if (
            self.needs_cycle
            or row["cycle_ref"] != self.cycle_ref
            or not stamp(cycle["started_at"])
            <= stamp(row["observed_at"])
            <= now
            < stamp(self.horizon())
            or cycle["placement_generation"] != self.generation
        ):
            return "STALE", "Fresh current cycle/generation and collection required."
        if row["plan_ref"] != self.plan_ref:
            return "STALE", "Plan changed."
        if c in ("LM07", "LM08", "LM09", "LM10") and v["phase"] != cycle["phase"]:
            return "UNQUALIFIED", "Wrong observation phase."
        b = deepcopy(self.seed.binding)
        b["host_id"] = (
            self.plan["source_host_id"]
            if cycle["phase"] == "baseline"
            else self.plan["destination_host_id"]
        )
        if row["binding"] != b:
            return "FAIL", "VM/boot/host/disk/NIC binding differs."
        for change in self.changes:
            targets = change["targets"]
            if (
                self.ref(self.owner) in targets
                or self.ref(row["id"]) in targets
                or row["plan_ref"] in targets
                or any(ref in targets for ref in row["dependency_refs"])
                or any(
                    self.resolve_ref(ref, external=True).get("check") == c
                    for ref in targets
                    if ref != self.ref(self.owner)
                )
            ):
                if change["effective_at"] is None or stamp(row["observed_at"]) <= stamp(
                    change["effective_at"]
                ):
                    return (
                        "STALE",
                        "Fresh evidence strictly after known relevant effective change required.",
                    )
        if self.upstream_gaps(now):
            return (
                "UNQUALIFIED",
                "Whole current upstream and historical ancestry must qualify.",
            )
        required = {
            "LM01": [],
            "LM02": ["LM01"],
            "LM03": ["LM01", "LM02"],
            "LM04": ["LM01", "LM02", "LM03"],
            "LM05": ["LM04"],
            "LM06": ["LM01", "LM02", "LM03"],
            "LM07": ["LM01"] if cycle["phase"] == "baseline" else ["LM06"],
            "LM08": ["LM07"],
            "LM09": ["LM01"] if cycle["phase"] == "baseline" else ["LM06"],
            "LM10": ["LM09"],
        }[c]
        for check in required:
            deps = [
                self.resolve_ref(ref)
                for ref in row["dependency_refs"]
                if ref["owner"] == self.owner
                and self.resolve_ref(ref).get("check") == check
            ]
            if not deps or not any(
                self.assess(d, now, trail)[0] == "PASS" for d in deps
            ):
                return "UNQUALIFIED", "Missing qualified dependency " + check + "."
        if c == "LM01":
            if v["upstream_ref"] != self.upstream_ref:
                return "STALE", "Upstream snapshot changed."
        if c == "LM04":
            refs = v["guest_refs"]
            seed_refs = [ref for ref in refs if ref["owner"] == self.seed.owner]
            if seed_refs:
                if any(
                    event["kind"] in ("upstream-refresh", "reopen")
                    and event["seq"] < row["seq"]
                    for event in self.events.values()
                ):
                    # Immutable schema6 cannot observe a later schema7 refresh.
                    # Earlier receipts keep their original historical baseline.
                    return (
                        "STALE",
                        "After refresh/reopen, collect fresh source LM07–LM10 evidence.",
                    )
                rows = [self.seed.resolve_ref(ref, ("observe",)) for ref in seed_refs]
                required = (
                    [("TV05", None), ("TV06", None), ("TV07", None), ("TV08", None)]
                    + [
                        ("TV09", q["id"])
                        for q in self.seed.plan["guest"]["dns_questions"]
                    ]
                    + [("TV10", e["id"]) for e in self.seed.plan["guest"]["endpoints"]]
                )
                if not all(
                    any(
                        r["check"] == check
                        and (
                            ob is None
                            or (r["values"] or {}).get(
                                "question_id", (r["values"] or {}).get("endpoint_id")
                            )
                            == ob
                        )
                        and self.seed.assess(r, now)[0] == "PASS"
                        for r in rows
                    )
                    for check, ob in required
                ):
                    return (
                        "UNQUALIFIED",
                        "Current qualified complete source guest set required.",
                    )
            else:
                rows = [self.resolve_ref(ref, ("observe",)) for ref in refs]
                required = [("LM07", None), ("LM08", None), ("LM09", None)] + [
                    ("LM10", e["id"]) for e in self.seed.plan["guest"]["endpoints"]
                ]
                if not all(
                    any(
                        r["check"] == check
                        and (r["values"] or {}).get("phase") == "baseline"
                        and (ob is None or r["values"].get("endpoint_id") == ob)
                        and self.assess(r, now, trail)[0] == "PASS"
                        for r in rows
                    )
                    for check, ob in required
                ):
                    return "UNQUALIFIED", "Fresh complete source adapter set required."
        if c in ("LM05", "LM06", "LM08", "LM10"):
            ref = v[
                (
                    "monitor_ref"
                    if c == "LM05"
                    else "migration_ref" if c == "LM06" else "probe_ref"
                )
            ]
            state = self.operation_state(ref, row["seq"])
            latest = state["latest"]
            action = state["action"]
            expected = {
                "LM05": "monitor",
                "LM06": "migrate",
                "LM08": "file-probe",
                "LM10": "endpoint-probe",
            }[c]
            if c in ("LM08", "LM10") and self.probe_failed(action):
                return (
                    "FAIL",
                    "Known failed probe needs a fresh scoped recovery execution.",
                )
            if (
                action["action"] != expected
                or ref not in row["dependency_refs"]
                or self.ref(latest["id"]) not in row["dependency_refs"]
                or not self.eligible(ref, row["seq"], ongoing=c == "LM05")
            ):
                return (
                    "UNQUALIFIED",
                    "Exact qualified original action and latest report at observation sequence required.",
                )
            current = self.operation_state(ref)
            if current["conflicts"]:
                return "UNQUALIFIED", "Conflicting operation reports retained."
            if c != "LM05" and current["material_seq"] > row["seq"]:
                return (
                    "UNQUALIFIED",
                    "New observation needed after material operation report.",
                )
            if c == "LM05":
                if not self.active_monitor(ref, now):
                    return "STALE", "Monitor stopped or expired."
                sample = v["first_sample"]
                observed = (
                    stamp(sample["observed_at"]) if sample["observed_at"] else None
                )
                protocol = self.plan["observation_protocol"]
                from datetime import timedelta

                scheduled = stamp(action["started_at"]) + timedelta(
                    milliseconds=(sample["index"] - 1) * protocol["interval_ms"]
                )
                if (
                    (
                        self.she_walkthrough
                        and self.current_rules(row["seq"])
                        and not sampled_response_received(
                            sample,
                            protocol,
                            stamp(row["observed_at"]),
                            different_clock=False,
                        )
                    )
                    or sample["result"] != "success"
                    or sample["latency_ms"] is None
                    or observed is None
                    or not stamp(action["started_at"])
                    <= observed
                    <= stamp(row["observed_at"])
                    or stamp(sample["scheduled_at"]) != scheduled
                    or abs(observed - scheduled)
                    > timedelta(milliseconds=protocol["uncertainty_ms"])
                ):
                    return (
                        "FAIL",
                        "First positive sample must match qualified schedule.",
                    )
                if self.she_walkthrough and self.current_rules(row["seq"]):
                    observer = v["observer"]
                    network = self.current("LM09", phase="baseline")
                    if not network or not network["values"]:
                        network_values = self.seed.current("TV08")["values"]
                    else:
                        network_values = network["values"]["network_values"]
                    known_guest = {
                        ip_interface(addr).ip for addr in network_values["addresses"]
                    }
                    client = ip_address(observer["source_address"])
                    target = ip_address(observer["guest_address"])
                    protected_names = {
                        canonical_fqdn(t["fqdn"])
                        for t in self.upstream.base.plan["targets"]
                    }
                    protected_names.add(
                        canonical_fqdn(self.seed.plan["guest"]["hostname"])
                    )
                    from she_template_vm import protected_addresses

                    if (
                        canonical_fqdn(observer["client_fqdn"]) in protected_names
                        or target not in known_guest
                        or client in known_guest | protected_addresses(self.upstream)
                        or client.version != target.version
                        or client.is_loopback
                        or client.is_multicast
                        or client.is_unspecified
                        or not stamp(cycle["started_at"])
                        <= stamp(observer["started_at"])
                        <= stamp(observer["first_reply_at"])
                        <= stamp(row["observed_at"])
                    ):
                        return (
                            "FAIL",
                            "Verify the independent observer, actual guest address, and first reply in the baseline window.",
                        )
            else:
                report = state["report"]
                end = stamp(report["ended_at"])
                if stamp(row["observed_at"]) <= end or any(
                    stamp(e["observed_at"]) >= stamp(row["observed_at"])
                    for e in report["effects"]
                ):
                    return (
                        "UNQUALIFIED",
                        "Collect independent postchecks strictly after completion/effects.",
                    )
                if c in ("LM08", "LM10"):
                    pv = v["storage_probe_values" if c == "LM08" else "endpoint_values"]
                    scope = action["scope"]
                    if self.probe_failed(action):
                        return (
                            "FAIL",
                            "Known failed probe needs a fresh scoped recovery execution.",
                        )
                    if (
                        pv["started_at"] != action["started_at"]
                        or pv["ended_at"] != report["ended_at"]
                        or scope["host_id"] != row["binding"]["host_id"]
                        or scope["vm_id"] != row["binding"]["vm_id"]
                        or scope["boot_id"] != row["binding"]["boot_id"]
                    ):
                        return "FAIL", "Probe execution times/identity differ."
                    if c == "LM08" and (
                        scope["disk_id"] != pv["disk_id"]
                        or scope["filesystem_id"] != pv["filesystem_uuid"]
                        or scope["artifact_id"] != PurePosixPath(pv["file_path"]).name
                    ):
                        return (
                            "FAIL",
                            "Probe file/disk/filesystem differs from exact scope.",
                        )
                    if c == "LM10" and scope["endpoint_id"] != v["endpoint_id"]:
                        return "FAIL", "Wrong endpoint execution."
        if (
            self.she_walkthrough
            and self.current_rules(row["seq"])
            and c in ("LM01", "LM02", "LM03")
        ):
            from live_migration_operations import conflicting_host_reading

            for other in self.observations.values():
                if (
                    other["id"] != row["id"]
                    and other["check"] == c
                    and conflicting_host_reading(other, row, now)
                ):
                    return (
                        "UNQUALIFIED",
                        "A newer or simultaneous conflicting host reading is retained. Recheck the affected host or direction.",
                    )
        ok, reason = self.compare(row)
        return ("PASS" if ok else "FAIL"), reason

    def compare(self, row):
        v = row["values"]
        c = row["check"]
        phase = (v or {}).get("phase", "baseline")
        if not v:
            return False, "Unavailable values."
        if c == "LM01":
            ok = (
                v["seed_certificate"] == self.certificate
                and matches(v["identity"], v["engine_health"])
                and (
                    matches(v["she_duties"])
                    if self.plan["context"]["she_engine_vm_id"]
                    else v["she_duties"] is None
                )
            )
            if self.she_walkthrough and self.current_rules(row["seq"]):
                owner = self.seed.current("TV02")["values"]["manager_owner"]
                ctx = self.plan["context"]
                for role in ("host01", "host02"):
                    view = v[role]
                    ok &= (
                        canonical_fqdn(view["client_fqdn"])
                        == canonical_fqdn(self.upstream.plan["hosts"][role]["fqdn"])
                        and view["owner"] == owner
                        and view["portal_state"] == "Up"
                        and view["manager_vm_id"]
                        == ctx["she_engine_vm_id"]
                        != self.plan["vm_id"]
                        and view["engine_domain_id"]
                        == ctx["she_domain_id"]
                        != ctx["data_domain_id"]
                        and view["healthy_current"]
                        and not view["local_maintenance"]
                        and not view["global_maintenance"]
                        and self.in_collection_window(view, row, "collected_at")
                    )
                if not ok:
                    return (
                        False,
                        "Verify each HA client independently, both hosts Up, the original healthy Manager and its owner and Engine domain.",
                    )
        elif c == "LM02":
            ok = v["source_state"] == v["destination_state"] == "Up" and matches(
                v["cluster_cpu"], v["capacity"], v["policies_devices"]
            )
            if self.current_rules(row["seq"]):
                facts = v["host_facts"]
                ok &= {h["host_id"] for h in facts} == set(
                    self.plan["context"]["host_ids"]
                )
                ok &= all(
                    h["state"] == "Up"
                    and matches(h["eligibility"])
                    and self.in_collection_window(h, row)
                    for h in facts
                )
                if self.she_walkthrough and ok and not self.she_capacity(v, row):
                    return (
                        False,
                        "Current host headroom must cover incoming allocations and preserve the Manager and site reserves.",
                    )
        elif c == "LM03":
            expected = self.host_refs()
            ok = matches(v["migration_path"]) and {
                h["host_id"] for h in v["host_checks"]
            } == set(expected)
            for h in v["host_checks"]:
                if h["host_id"] not in expected:
                    ok = False
                    continue
                for k in ("storage_refs", "network_refs"):
                    ok &= h[k] == expected[h["host_id"]][k]
            if self.current_rules(row["seq"]):
                directions = v["direction_checks"]
                a, b = self.plan["context"]["host_ids"]
                ok &= {(d["from_host"], d["to_host"]) for d in directions} == {
                    (a, b),
                    (b, a),
                }
                ok &= all(
                    d["local_ip"] != d["peer_ip"]
                    and matches(d["path"])
                    and self.in_collection_window(d, row)
                    for d in directions
                )
                if len(directions) == 2:
                    first, second = directions
                    local, peer = ip_address(first["local_ip"]), ip_address(
                        first["peer_ip"]
                    )
                    ok &= (
                        local.version == peer.version
                        and local != peer
                        and local == ip_address(second["peer_ip"])
                        and peer == ip_address(second["local_ip"])
                    )
                    for address in (local, peer):
                        address = getattr(address, "ipv4_mapped", None) or address
                        ok &= not (
                            address.is_loopback
                            or address.is_unspecified
                            or address.is_multicast
                            or str(address) == "255.255.255.255"
                        )
        elif c == "LM04":
            ok = matches(v["identity"]) and v["boot_id"] == self.seed.binding["boot_id"]
        elif c == "LM05":
            ok = True
        elif c == "LM06":
            ok = (
                v["state"] == "Up"
                and v["actual_host_id"]
                == self.plan["destination_host_id"]
                == self.placement
                and v["boot_id"] == self.seed.binding["boot_id"]
                and matches(v["identity"], v["mappings"])
            )
        elif c in ("LM07", "LM08", "LM10"):
            if c == "LM10" and v["endpoint_id"] != v["endpoint_values"]["endpoint_id"]:
                return (
                    False,
                    "Outer endpoint obligation differs from supplied endpoint result.",
                )
            tv, key = {
                "LM07": ("TV06", "storage_values"),
                "LM08": ("TV07", "storage_probe_values"),
                "LM10": ("TV10", "endpoint_values"),
            }[c]
            return guest_compare(
                self, tv, v[key], row["binding"], phase, row["observed_at"], row["seq"]
            )
        elif c == "LM09":
            ok = guest_compare(
                self,
                "TV08",
                v["network_values"],
                row["binding"],
                phase,
                row["observed_at"],
                row["seq"],
            )[0]
            ok &= {q["question_id"] for q in v["dns_values"]} == {
                q["id"] for q in self.seed.plan["guest"]["dns_questions"]
            } and len(v["dns_values"]) == len(self.seed.plan["guest"]["dns_questions"])
            ok &= all(
                guest_compare(
                    self,
                    "TV09",
                    q,
                    row["binding"],
                    phase,
                    row["observed_at"],
                    row["seq"],
                )[0]
                for q in v["dns_values"]
            )
        else:
            ok = False
        return bool(ok), (
            "Exact supplied comparisons match."
            if ok
            else "Observed identity, eligibility or mapping does not match."
        )

    def she_capacity(self, values, row):
        baseline = self.seed.current("TV02")["values"]
        manager = baseline["manager_memory_bytes"]
        guest = self.seed.plan["sizing"]["memory_bytes"]
        if (
            values["manager_memory_bytes"] < manager
            or values["guest_memory_bytes"] != guest
        ):
            return False
        hosts = self.plan["context"]["host_ids"]
        owner = hosts[("host01", "host02").index(baseline["manager_owner"])]
        for reading in values["host_facts"]:
            host = reading["host_id"]
            manager_reserve = values["manager_memory_bytes"] if host != owner else 0
            min_site = (
                baseline["capacity"]["host_required_memory_bytes"][host]
                - guest
                - (manager if host != owner else 0)
            )
            incoming_guest = guest if host != row["binding"]["host_id"] else 0
            if (
                reading["reserve_bytes"] < min_site
                or reading["available_memory_bytes"]
                < incoming_guest + manager_reserve + reading["reserve_bytes"]
            ):
                return False
        return True

    def in_collection_window(self, reading, row, field="observed_at"):
        start = self.resolve_ref(row["cycle_ref"])["started_at"]
        return stamp(start) <= stamp(reading[field]) <= stamp(row["observed_at"])

    def host_refs(self):
        result = {}
        owner = self.upstream._data["record_id"]
        for i, label in enumerate(("host01", "host02")):
            host = self.plan["context"]["host_ids"][i]
            storage = ["SN01", "SN02" if i == 0 else "SN03", f"P04|{label}|access"]
            network = [
                "SN05",
                "SN06",
                "SN07" if i == 0 else "SN08",
                "SN09" if i == 0 else "SN10",
            ]
            result[host] = {
                k: [
                    dict(owner=owner, id=self.upstream.observations[key]["id"])
                    for key in keys
                    if key in self.upstream.observations
                ]
                for k, keys in (("storage_refs", storage), ("network_refs", network))
            }
        return result

    def coverage_assessment(self, row, now):
        v = row["values"]
        ref = v["monitor_ref"]
        state = self.operation_state(ref, row["seq"])
        action = state["action"]
        migrate = self.migration()
        if (
            not migrate
            or action["action"] != "monitor"
            or not self.eligible(ref, row["seq"])
            or self.operation_state(ref)["conflicts"]
            or not self.eligible(self.ref(migrate["id"]))
        ):
            return (
                "UNQUALIFIED",
                "Qualified original monitor and completed migration required.",
            )
        first = next(
            (
                r
                for r in self.observations.values()
                if r["check"] == "LM05"
                and r["values"]
                and r["values"]["monitor_ref"] == ref
                and r["seq"] < migrate["seq"]
            ),
            None,
        )
        destination = [
            r
            for r in self.observations.values()
            if r["check"] == "LM06"
            and r["seq"] < row["seq"]
            and r["values"]
            and r["values"]["migration_ref"] == self.ref(migrate["id"])
        ]
        if self.current_rules(migrate["seq"]):
            receipt = self.resolve_ref(migrate["receipt_ref"], ("review",))
            first = next(
                (
                    self.resolve_ref(ref)
                    for ref in receipt["prerequisite_refs"]
                    if self.resolve_ref(ref).get("check") == "LM05"
                ),
                None,
            )
        if (
            not first
            or not destination
            or row["cycle_ref"] != first["cycle_ref"]
            or row["binding"] != first["binding"]
            or row["plan_ref"] != first["plan_ref"]
        ):
            return (
                "UNQUALIFIED",
                "Original baseline identity/cycle and postmove observation required.",
            )
        if (
            ref not in row["dependency_refs"]
            or self.ref(state["latest"]["id"]) not in row["dependency_refs"]
            or self.ref(first["id"]) not in row["dependency_refs"]
            or not any(self.ref(r["id"]) in row["dependency_refs"] for r in destination)
        ):
            return (
                "UNQUALIFIED",
                "Exact original and latest report/LM05/LM06 references required.",
            )
        if self.continuity_broken:
            return (
                "FAIL",
                "Observed guest loss or boot change cannot be repaired by later reachability.",
            )
        if (
            v["ended_at"] != state["report"]["ended_at"]
            or stamp(v["ended_at"]) > stamp(row["observed_at"])
            or not matches(v["coverage"])
        ):
            return "FAIL", "Coverage needs qualified actual end and clock alignment."
        protocol = self.resolve_ref(row["plan_ref"])["observation_protocol"]
        moved = self.operation_state(self.ref(migrate["id"]))["report"]
        metrics = coverage_result(
            protocol,
            stamp(action["started_at"]),
            stamp(v["ended_at"]),
            v["samples"],
            stamp(migrate["started_at"]),
            stamp(moved["ended_at"]),
            check_responses=self.she_walkthrough and self.current_rules(row["seq"]),
        )
        if self.she_walkthrough and self.current_rules(migrate["seq"]):
            observer = v["observer"]
            original = first["values"]["observer"]
            if (
                any(
                    observer[k] != original[k]
                    for k in (
                        "client_fqdn",
                        "source_address",
                        "guest_address",
                        "run_id",
                    )
                )
                or not observer["complete_log"]
                or not 2 <= observer["received"] <= observer["sent"]
                or not stamp(original["first_reply_at"])
                < stamp(observer["last_reply_at"])
                <= stamp(observer["ended_at"])
                <= stamp(row["observed_at"])
                or (
                    stamp(observer["last_reply_at"]) - stamp(moved["ended_at"])
                ).total_seconds()
                * 1000
                <= protocol["uncertainty_ms"]
            ):
                return (
                    "FAIL",
                    "Match the independent observer log, counts and a positive guest reply after migration completion.",
                )
        established = {}
        for prior in self.observations.values():
            pv = prior.get("values")
            if prior["check"] != "LM11" or not pv or pv["monitor_ref"] != ref:
                continue
            if (
                self.she_walkthrough
                and self.current_rules(prior["seq"])
                and "observer" in v
                and pv.get("observer") != v["observer"]
            ):
                return "UNQUALIFIED", "Conflicting retained observer log summaries."
            previous_metrics = coverage_result(
                protocol,
                stamp(action["started_at"]),
                stamp(pv["ended_at"]),
                pv["samples"],
                stamp(migrate["started_at"]),
                stamp(moved["ended_at"]),
                check_responses=self.she_walkthrough
                and self.current_rules(prior["seq"]),
            )
            if not previous_metrics["covered"] or prior["outcome"] == "failed":
                return (
                    "FAIL",
                    "Retained missing/failed coverage cannot be erased by a later series or reopen.",
                )
            for sample_fact in pv["samples"]:
                key = sample_fact["index"]
                if key in established and established[key] != sample_fact:
                    return (
                        "UNQUALIFIED",
                        "Conflicting retained sample facts; no last-series-wins.",
                    )
                established[key] = sample_fact
        sample = first["values"]["first_sample"]
        index = sample["index"] - 1
        if (
            not metrics["covered"]
            or index >= len(v["samples"])
            or sample != v["samples"][index]
        ):
            return (
                "FAIL",
                "Missing slots, ordering, uncertainty or changed first sample blocks continuity.",
            )
        return "PASS", (
            "Bounded coverage with sampled interruptions."
            if metrics["failures"]
            else "Bounded coverage; no zero-downtime or application claim."
        )

    def summary(self, now=None):
        now = now or utcnow()
        checks = ["LM01", "LM02", "LM03"]
        if self.migration():
            checks += ["LM06", "LM07", "LM08", "LM09"]
        else:
            checks += ["LM04", "LM05", "LM06", "LM07", "LM08", "LM09"]
        rows = [(c, *self.result(c, now=now)) for c in checks]
        rows += [
            ("LM10/" + e["id"], *self.result("LM10", e["id"], now))
            for e in self.seed.plan["guest"]["endpoints"]
        ]
        rows += [("LM11", *self.result("LM11", now=now))]
        gaps = [
            key + ": " + state + " — " + why
            for key, state, why in rows
            if state != "PASS"
        ]
        gaps += self.upstream_gaps(now) + self.history_blockers(now)
        if self.continuity_broken:
            gaps.append("Guest loss/boot change invalidates continuity.")
        if self.pending:
            gaps.append("Record or discard pending edits.")
        origins = self.origins()
        practice = (
            bool(origins - {"administrator", "administrator-supplied"}) or not origins
        )
        provenance = (
            "Mixed — Practice only"
            if practice and len(origins) > 1
            else "Synthetic — Practice only" if practice else "Administrator-supplied"
        )
        satisfied = not gaps
        state = "Live migration incomplete"
        coverage = self.current("LM11")
        if satisfied:
            state = (
                "Live migration evidence complete with observed interruptions"
                if any(x["result"] == "failure" for x in coverage["values"]["samples"])
                else "Live migration evidence complete — bounded supplied evidence"
            )
        if practice:
            state += " — Practice only"
        return dict(
            results=rows,
            blockers=gaps,
            pending=list(PENDING),
            satisfied=satisfied,
            complete=satisfied and not practice,
            provenance=provenance,
            state=state,
            limits="One retained migration attempt per lineage. Unreported external actions cannot be detected. Sampling cannot prove zero downtime; no application, HA or live-deployment acceptance.",
        )
