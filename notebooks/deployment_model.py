"""Append-only supplied deployment events; deterministic replay, never target execution."""

from copy import deepcopy
from hashlib import sha256
import json
import re
from ipaddress import ip_address
from urllib.parse import urlsplit
from datetime import datetime

from deployment_catalog import (
    ACTIONS,
    CHOICES,
    FIELDS,
    ENUMS,
    ORIGINS,
    OUTCOMES,
    RULESET,
    SOURCE,
    PENDING,
    bindings,
    engine_target,
    action_targets,
)
from preparation_model import (
    PreparationSession,
    identifier,
    require,
    bounded_text,
    validate_fields,
    matching_export,
    vm_data_nfs,
)
from preparation_records import validate_payload as validate_b, limits, MAX_BYTES
from readiness_model import stamp, utcnow, canonical_fqdn


def canonical_portal(value):
    """Accept only portal origins and paths that are safe to retain as evidence."""
    if not isinstance(value, str) or not value or not value.isascii():
        return False
    if any(c.isspace() or ord(c) < 32 or c in "@?#%\\ " for c in value):
        return False
    try:
        url = urlsplit(value)
        return bool(
            url.scheme == "https"
            and url.hostname
            and re.fullmatch(r"[a-zA-Z0-9.-]+(?::[0-9]+)?", url.netloc)
            and len(url.hostname) <= 253
            and all(
                re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
                for part in url.hostname.split(".")
            )
            and (url.port is None or url.port > 0)
            and url.path
            in (
                "/ovirt-engine",
                "/ovirt-engine/",
                "/ovirt-engine/webadmin",
                "/ovirt-engine/webadmin/",
            )
        )
    except ValueError:
        return False


def display_values(values, replacement=""):
    if (
        "auth_mode" in values
        and "trust_verified" in values
        and values.get("portal")
        and not canonical_portal(values["portal"])
    ):
        return dict(values, portal=replacement)
    return values


def planned_ip(value):
    try:
        return "%" not in value and bool(ip_address(value))
    except ValueError:
        return False


def checked_fields(fields, values):
    validate_fields(fields, values)
    for name, value in values.items():
        if name.endswith("_id") or name in (
            "p04_prepare",
            "p04_access",
            "host01_id",
            "host02_id",
        ):
            require(
                bounded_text(value, 100),
                "Object/reference IDs are limited to 100 characters.",
            )
        if name == "participant_ids":
            require(
                all(bounded_text(v, 100, False) for v in value),
                "Participant IDs are limited to 100 characters.",
            )
        if name in ENUMS:
            require(value in ENUMS[name], f"Unknown {name} selection.")


def validate_preparation_chronology(record, enclosing_at):
    """Add schema4 time bounds to an already structurally valid schema3 record."""
    from preparation_catalog import all_specs

    def bounded(row, names, ceiling=enclosing_at):
        for name in names:
            value = row[name]
            require(
                not value or stamp(value) <= ceiling,
                f"Embedded preparation {name} postdates its containing event.",
            )

    bounded(record, ("created_at", "imported_at", "invalidated_at"))
    bounded(record["cycle"], ("start",))
    bounded(record["baseline"], ("accepted_at",))
    for a in (record["baseline"]["record"], record["current_a"]):
        bounded(a, ("invalidated_at",))
        bounded(a["cycle"], ("start",))
        for row in [*a["observations"].values(), *a["history"]]:
            bounded(row, ("observed_at", "supplied_at", "interpreted_at"))
    snapshots = {row["id"]: row for row in record["snapshots"]}
    for row in snapshots.values():
        bounded(row, ("created_at",))
    for row in [*record["observations"].values(), *record["history"]]:
        bounded(row, ("observed_at", "supplied_at", "interpreted_at"))
        bounded(row["binding"], ("cycle_start",))
        snapshot = snapshots[row["binding"]["snapshot_id"]]
        bounded(snapshot, ("created_at",), stamp(row["supplied_at"]))
        fields = all_specs(snapshot["plan"])[row["key"]]
        bounded(
            row["values"],
            tuple(
                f.name for f in fields if f.kind == "time" and f.name in row["values"]
            ),
        )
    for row in record["actions"]:
        bounded(row, ("start", "end", "supplied_at"))
        bounded(snapshots[row["snapshot_id"]], ("created_at",), stamp(row["start"]))
    for issue in record["issues"]:
        bounded(issue, ("created_at",))
        for row in issue["transitions"]:
            bounded(row, ("at",))
            bounded(snapshots[row["snapshot_id"]], ("created_at",), stamp(row["at"]))
            if row["attempt"]:
                bounded(row["attempt"], ("start", "end"))


def preparation_digest(record):
    return sha256(
        json.dumps(
            record,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def preparation_updates(before, after):
    """Store changed B fields and new rows once, retaining every earlier snapshot."""
    changes = []

    def compare(left, right, path):
        if left == right:
            return
        if (
            isinstance(left, dict)
            and isinstance(right, dict)
            and left.keys() <= right.keys()
            and (not path or path[-1] in ("current_a", "observations"))
        ):
            for key in sorted(right):
                value = right[key]
                if key in left:
                    compare(left[key], value, [*path, key])
                else:
                    changes.append(dict(path=[*path, key], value=value))
        elif (
            isinstance(left, list)
            and isinstance(right, list)
            and right[: len(left)] == left
        ):
            tail = right[len(left) :]
            if path[-1] == "history":
                scope = before if len(path) == 1 else before[path[0]]
                prior = {
                    preparation_digest(v): k for k, v in scope["observations"].items()
                }
                tail = [
                    (
                        {"prior_observation": prior[preparation_digest(row)]}
                        if preparation_digest(row) in prior
                        else row
                    )
                    for row in tail
                ]
            changes.append(dict(path=path, append=tail))
        else:
            changes.append(dict(path=path, value=right))

    compare(before, after, [])
    return changes


def preparation_update_path(item):
    require(
        isinstance(item, dict) and set(item) in ({"path", "append"}, {"path", "value"}),
        "Invalid preparation update.",
    )
    path = item["path"]
    require(
        isinstance(path, list)
        and 1 <= len(path) <= 3
        and all(isinstance(key, str) and key for key in path),
        "Invalid preparation field path.",
    )
    if "append" in item:
        require(isinstance(item["append"], list), "Invalid appended preparation rows.")
    return path


def count_preparation_updates(updates, totals):
    """Charge the collection wrappers lifted out of the serialized B continuation.

    The ordinary recursive counter still visits each supplied row’s nested fields.
    References moving an unchanged current observation into history store no new row.
    """
    categories = {
        "observations": "observations",
        "history": "observations",
        "snapshots": "snapshots",
        "issues": "issues",
        "actions": "actions",
        "transitions": "transitions",
    }
    require(
        isinstance(updates, list) and len(updates) <= 1000,
        "Invalid preparation updates.",
    )
    for item in updates:
        path = preparation_update_path(item)
        if len(path) > 1 and path[-2] == "observations":
            totals["observations"] += 1
        elif path[-1] in categories:
            rows = item.get("append", item.get("value"))
            require(isinstance(rows, (list, dict)), "Invalid preparation collection.")
            count = len(rows)
            if path[-1] == "history":
                count -= sum(
                    isinstance(row, dict) and set(row) == {"prior_observation"}
                    for row in rows
                )
            totals[categories[path[-1]]] += count


def updated_preparation(previous, payload):
    require(
        set(payload) == {"previous", "result", "updates"}
        and preparation_digest(previous) == payload["previous"]
        and isinstance(payload["updates"], list)
        and len(payload["updates"]) <= 1000,
        "Invalid preparation continuation or previous digest.",
    )
    current = deepcopy(previous)
    for item in payload["updates"]:
        path = preparation_update_path(item)
        parent = current
        for key in path[:-1]:
            require(isinstance(parent.get(key), dict), "Unknown preparation binding.")
            parent = parent[key]
        key = path[-1]
        if "append" in item:
            require(
                isinstance(parent.get(key), list) and isinstance(item["append"], list),
                "Invalid appended preparation rows.",
            )
            tail = item["append"]
            if key == "history":
                scope = previous if len(path) == 1 else previous[path[0]]
                tail = [
                    (
                        scope["observations"][row["prior_observation"]]
                        if isinstance(row, dict) and set(row) == {"prior_observation"}
                        else row
                    )
                    for row in tail
                ]
            parent[key].extend(deepcopy(tail))
        else:
            parent[key] = deepcopy(item["value"])
    require(
        preparation_digest(current) == payload["result"]
        and preparation_updates(previous, current) == payload["updates"],
        "Preparation continuation does not reconstruct its bound result.",
    )
    return current


def preparation_change_times(previous, current, entered_at):
    """Effective changes; repeated values and stage selection are not invalidations."""
    times = []

    def add(value):
        times.append(stamp(value) if value else entered_at)

    def key(row):
        return row.get("key") or "|".join(
            row[k] for k in ("check", "target", "resource")
        )

    def layer(
        old,
        new,
        configuration_changes=0,
        lifecycle_changes=0,
        physical_times=(),
        fact_invalidates=False,
    ):
        start = len(times)
        physical_times = list(physical_times)
        # Include intermediate facts from a delayed reconciliation, even when the
        # final value toggled back. Old rows are immutable comparison evidence.
        prior_rows = dict(old["observations"])
        old_rows = [*old["history"], *old["observations"].values()]
        rows = sorted(
            [*new["history"], *new["observations"].values()],
            key=lambda row: stamp(row["supplied_at"]),
        )
        fact_revisions = 0
        for row in rows:
            if row in old_rows:
                continue
            name = key(row)
            prior = prior_rows.get(name)
            changed_facts = prior and any(
                row[k] != prior[k] for k in ("values", "origin")
            )
            if (
                changed_facts
                or (prior and row["outcome"] != prior["outcome"])
                or (not prior and row["outcome"] != "PASS")
            ):
                add(row["observed_at"])
            fact_revisions += bool(changed_facts)
            if changed_facts and fact_invalidates:
                physical_times.append(stamp(row["observed_at"]))
            prior_rows[name] = row
        if old["observations"].keys() - new["observations"].keys():
            times.append(entered_at)
        if old["invalidated_at"] != new["invalidated_at"]:
            add(new["invalidated_at"])
        cycle_changed = old["cycle"] != new["cycle"]
        if cycle_changed:
            add(new["cycle"]["start"])
            if "snapshots" in new:
                physical_times.append(stamp(new["cycle"]["start"]))
        reopen_changed = old["needs_new_cycle"] != new["needs_new_cycle"]
        if reopen_changed:
            add(new["invalidated_at"])
            if new.get("imported_at"):
                physical_times.append(stamp(new["imported_at"]))
        delta = new["revision"] - old["revision"]
        explained = (
            fact_revisions
            + configuration_changes
            + lifecycle_changes
            + int(cycle_changed)
            + int(reopen_changed and new["needs_new_cycle"])
        )
        residual = delta - explained
        shared_boundary = (
            residual == 1
            and explained
            and (
                not new["invalidated_at"]
                or old["invalidated_at"] == new["invalidated_at"]
                or any(stamp(new["invalidated_at"]) <= when for when in physical_times)
            )
        )
        if delta < 0 or residual > 1 or shared_boundary:
            # The maximum boundary cannot date an earlier unexplained change.
            # None means unknown timing, not a fabricated physical timestamp.
            times.append(None)
        elif delta and len(times) == start:
            # A single explicit invalidation counts even at an unchanged timestamp.
            add(new["invalidated_at"])

    identity = (
        "plan",
        "profiles",
        "ruleset_id",
        "ruleset_revision",
        "source_snapshot_id",
    )
    old_snapshots = {row["id"] for row in previous["snapshots"]}
    prior_snapshot = previous["snapshots"][-1]
    configuration_changes = 0
    physical_times = []
    for row in current["snapshots"]:
        if row["id"] not in old_snapshots:
            add(row["created_at"])
            changed = any(row[k] != prior_snapshot[k] for k in identity)
            configuration_changes += changed
            if changed:
                physical_times.append(stamp(row["created_at"]))
            prior_snapshot = row
    if any(previous[k] != current[k] for k in identity) and not configuration_changes:
        add(current["snapshots"][-1]["created_at"])

    old_actions = {row["id"] for row in previous["actions"]}
    new_actions = [row for row in current["actions"] if row["id"] not in old_actions]
    old_transitions = {
        row["id"] for issue in previous["issues"] for row in issue["transitions"]
    }
    new_transitions = [
        row
        for issue in current["issues"]
        for row in issue["transitions"]
        if row["id"] not in old_transitions
    ]
    layer(
        previous,
        current,
        configuration_changes,
        len(new_actions) + sum(bool(row["attempt"]) for row in new_transitions),
        physical_times
        + [stamp(row["end"]) for row in new_actions]
        + [stamp(row["attempt"]["end"]) for row in new_transitions if row["attempt"]],
    )
    old_a, new_a = previous["current_a"], current["current_a"]
    plan_changed = old_a["plan"] != new_a["plan"]
    if plan_changed:
        add(new_a["invalidated_at"])
    layer(
        old_a,
        new_a,
        int(plan_changed),
        physical_times=(
            [stamp(new_a["invalidated_at"])]
            if plan_changed and new_a["invalidated_at"]
            else ()
        ),
        fact_invalidates=True,
    )
    for row in new_actions:
        add(row["end"])
    for row in new_transitions:
        add(row["attempt"]["end"] if row["attempt"] else row["at"])
    return tuple(times)


class DeploymentSession:
    """Journal is authoritative; derived caches are rebuilt and never imported."""

    @classmethod
    def from_b(cls, b, now=None):
        now = now or utcnow()
        raw = b.to_dict()
        s = cls()
        s.b = validate_b(raw)
        validate_preparation_chronology(raw, now)
        s._data = {
            "schema": 4,
            "record_id": identifier(),
            "created_at": now.isoformat(),
            "preparation": raw,
            "deployment": {
                "ruleset": RULESET,
                "source": deepcopy(SOURCE),
                "events": [],
            },
        }
        s.preparation_versions = [raw]
        s.receipts, s.actions, s.history, s.issues = [], [], [], []
        s.event_changes = {}
        s.observations = {}
        s.choices = {f.name: "" for f in CHOICES}
        s.cycle = deepcopy(b.cycle)
        s.boundaries = {k: "" for k in bindings(b.plan)}
        s.generations = {k: 0 for k in bindings(b.plan)}
        s.needs_new_cycle = False
        s.pending = False
        return s

    @property
    def plan(self):
        return self.b.plan

    def to_dict(self):
        return deepcopy(self._data)

    def _event(self, kind, payload, origin, now=None):
        now = now or utcnow()
        if self.plan["topology"] == "standalone" and kind in ("review", "action"):
            payload = dict(payload, standalone_review_version=2)
        if self.plan["topology"] == "she" and kind in ("review", "action"):
            payload = dict(payload, she_review_version=1)
        event = {
            "id": identifier(),
            "kind": kind,
            "at": now.isoformat(),
            "origin": origin,
            "payload": deepcopy(payload),
        }
        candidate = deepcopy(self)
        candidate._apply(event)
        candidate._data["deployment"]["events"].append(event)
        candidate.check_bounds()
        self.__dict__ = candidate.__dict__
        return event["id"]

    def check_bounds(self):
        limits(self._data)
        require(
            len(
                json.dumps(
                    self._data, indent=2, ensure_ascii=False, allow_nan=False
                ).encode("utf-8")
            )
            <= MAX_BYTES,
            "Serialized record exceeds 4 MiB; active record preserved.",
        )
        require(
            len(self.actions) + len(self.receipts) + len(self.b.actions) <= 500,
            "Combined action/receipt event limit reached.",
        )
        require(
            len(self.observations) <= 100
            and len(self.history) + len(self.b.history) <= 1000,
            "Combined observation limit reached.",
        )
        require(
            len(self._data["deployment"]["events"]) <= 2500,
            "Journal limit reached; preserve a continuation.",
        )
        records = self.preparation_versions
        require(
            len(self.b._data["current_a"]["observations"]) <= 200
            and len(self.b.observations) <= 200,
            "Current A/P observation limit reached.",
        )
        snapshots = {x["id"] for b in records for x in b["snapshots"]}
        require(
            len(snapshots) + len(self.receipts) <= 100,
            "Combined snapshot limit reached.",
        )
        historic = (
            sum(
                len(b["history"])
                + len(b["observations"])
                + len(b["current_a"]["observations"])
                for b in records[:-1]
            )
            + len(self.b.history)
            + len(self.history)
        )
        require(historic <= 1000, "Historical observation limit reached.")
        require(
            len(self.b.issues) + len(self.issues) <= 200,
            "Combined issue limit reached.",
        )
        transitions = sum(len(i["transitions"]) for i in self.b.issues) + sum(
            len(i["corrections"]) + len(i["resolutions"]) for i in self.issues
        )
        require(
            transitions <= 500 and len(self.b.obligations()) <= 200,
            "Combined transition/obligation limit reached.",
        )
        historical_issues = {i["id"] for b in records for i in b["issues"]}
        historical_transitions = {
            t["id"] for b in records for i in b["issues"] for t in i["transitions"]
        }
        require(
            len(historical_issues) + len(self.issues) <= 200,
            "Historical combined issue limit reached.",
        )
        require(
            len(historical_transitions)
            + sum(len(i["corrections"]) + len(i["resolutions"]) for i in self.issues)
            <= 500,
            "Historical combined transition limit reached.",
        )

    def _invalidate(self, keys, at):
        for key in keys:
            self.generations[key] = self.generations.get(key, 0) + 1
            old = self.boundaries.get(key, "")
            self.boundaries[key] = (
                max(stamp(old), at).isoformat() if old else at.isoformat()
            )

    def _last_action(self, action, target):
        rows = [
            a for a in self.actions if a["action"] == action and a["target"] == target
        ]
        return rows[-1] if rows else None

    def _completed(self, action, target):
        a = self._last_action(action, target)
        return (
            a
            if a
            and a["qualified"]
            and a["outcome"] == "completed"
            and a["plan"] == self.plan
            else None
        )

    def she_choice_gaps(self, action, target):
        gaps = []
        choices = self.choices
        if action not in ("first-she", "host-enroll"):
            return gaps
        addresses = [
            choices[key + "_address"] for key in ("engine", "host01", "host02")
        ]
        parsed = [ip_address(address) for address in addresses if planned_ip(address)]
        if (
            len(set(parsed)) != 3
            or len({ip.version for ip in parsed}) != 1
            or any(
                ip.is_unspecified
                or ip.is_loopback
                or ip.is_link_local
                or ip.is_multicast
                or str(ip) == "255.255.255.255"
                for ip in parsed
            )
        ):
            gaps.append(
                "Record three distinct management IP addresses in the same qualified address family for the Engine VM, host01 and host02."
            )
        if (
            not choices[target + "_agent"].strip()
            or choices[target + "_agent"].strip().lower() == "unknown"
        ):
            gaps.append(f"Record the qualified VDSM build for {target}.")
        resources = {r["id"]: r for r in self.plan["resources"]}
        engine, data = (resources[k] for k in ("engine-storage", "vm-data"))
        if engine["protocol"] == data["protocol"] == "NFS" and matching_export(
            engine["identity"], data["identity"]
        ):
            gaps.append(
                "The Engine and VM-data allocations resolve to the same NFS export. Use separate dedicated storage."
            )

        if choices["auth_mode"] != "Keycloak":
            gaps.append("Qualify and record Keycloak for the new hosted Engine.")
        if (
            choices["placement_mode"] not in ("existing", "new")
            or any(
                choices[k].strip().lower() in ("", "unknown")
                for k in ("dc_name", "cluster_name", "cpu", "network")
            )
            or choices["compatibility"] != self.plan["profile"]["cluster"]
        ):
            gaps.append(
                "Record the intended SHE placement, data center, cluster, CPU, compatible level and management network before bootstrap."
            )
        profile = self.b.profiles["host01"]
        if (
            profile["appliance"] != self.plan["profile"]["appliance_build"]
            or profile["guest_build"] != self.plan["profile"]["engine_build"]
            or profile["guest_os"].split(".")[0] != self.plan["profile"]["guest_os"]
        ):
            gaps.append(
                "Reconcile the qualified bootstrap appliance, guest release and included Engine build with Checkpoint A."
            )
        return gaps

    def gate(self, action, target, now=None, *, legacy=False):
        now = now or utcnow()
        require(
            action in ACTIONS and target in action_targets(self.plan, action),
            "Action/target does not fit the selected topology.",
        )
        gaps = []
        if self.plan["topology"] == "standalone" and not legacy:
            c = self.choices
            if action == "standalone-setup":
                if not planned_ip(c["engine_address"]) or c[
                    "engine_id"
                ].strip().lower() in ("", "unknown"):
                    gaps.append(
                        "Record the reserved Manager IP address and its independent asset identity in Intended choices."
                    )
                if c["auth_mode"] != "Keycloak":
                    gaps.append(
                        "For this new Manager, qualify and record Keycloak authentication before setup."
                    )
                if (
                    c["placement_mode"] not in ("existing", "new")
                    or any(
                        not c[k].strip() or c[k].strip().lower() == "unknown"
                        for k in ("dc_name", "cluster_name", "cpu", "network")
                    )
                    or not c["compatibility"]
                    or c["compatibility"] != self.plan["profile"]["cluster"]
                ):
                    gaps.append(
                        "Record existing or new placement, data center and cluster names, CPU baseline, planned compatibility and management network."
                    )
            if action == "host-enroll":
                if not planned_ip(c[target + "_address"]) or c[
                    target + "_agent"
                ].strip().lower() in ("", "unknown"):
                    gaps.append(
                        f"Record the reserved IP address and qualified VDSM build for {target} before enrollment."
                    )
                majors = {t["id"]: t["os_major"] for t in self.plan["targets"]}
                if majors["engine"] == "8" and majors[target] == "9":
                    gaps.append(
                        f"Hold {target} enrollment. S04 requires refreshed repository definitions on the OL8 Manager for an OL9 host. Qualify that additional procedure with the SC."
                    )
        if self.plan["topology"] == "she" and not legacy:
            gaps.extend(self.she_choice_gaps(action, target))
        if self.pending or self.b.pending:
            gaps.append("Settle linked and deployment drafts first.")
        if self.needs_new_cycle:
            gaps.append("Reopened record needs a new cycle.")
        if not stamp(self.cycle["start"]) <= now < stamp(self.cycle["expiry"]):
            gaps.append("Deployment review cycle is not current.")
        if self._completed(action, target):
            gaps.append(
                "Already completed; verify the result instead of repeating the action."
            )
        if action in ("host-enroll", "placement-configure"):
            needed = [f"E01|{engine_target(self.plan)}"]
            if action == "host-enroll":
                needed += ["E02|placement"]
                if self.plan["topology"] == "she":
                    needed += ["E03|host01", "E04|host01"]
            gaps += [
                f"{k}: {self.result(k, now)[1]}"
                for k in needed
                if self.result(k, now)[0] != "PASS"
            ]
        if action == "placement-configure":
            if self.choices["placement_mode"] != "new" or any(
                not self.choices[k]
                for k in ("dc_name", "cluster_name", "cpu", "compatibility", "network")
            ):
                gaps.append("Review the intended new placement and qualified choices.")
            gaps += self.b.qualifications() + self.b.dependency_gaps(now)
        else:
            b = deepcopy(self.b)
            b.select_stage(
                ACTIONS[action][1],
                target,
                role=(
                    "additional SHE"
                    if self.plan["topology"] == "she" and action == "host-enroll"
                    else "ordinary KVM"
                ),
            )
            gaps += b.summary(now, legacy=legacy)["blockers"]
        gaps += [
            f"Open deployment issue: {i['id']}"
            for i in self.issues
            if self.issue_state(i, now) != "Resolved"
            and not (
                i["corrections"]
                and i["corrections"][-1]["outcome"] == "completed"
                and all(self.expected_action(k) == (action, target) for k in i["keys"])
                and self._last_action(action, target)
                and not self._completed(action, target)
            )
        ]
        return gaps

    def capture_review(self, action, target, reviewer, rationale, origin, now=None):
        return self._event(
            "review",
            dict(action=action, target=target, reviewer=reviewer, rationale=rationale),
            origin,
            now,
        )

    def record_action(
        self,
        action,
        target,
        receipt_id,
        outcome,
        start,
        end,
        identity,
        details,
        origin,
        now=None,
    ):
        return self._event(
            "action",
            dict(
                action=action,
                target=target,
                receipt_id=receipt_id,
                outcome=outcome,
                start=start,
                end=end,
                identity=identity,
                details=details,
            ),
            origin,
            now,
        )

    def configure_choices(self, values, origin, now=None):
        return self._event("choices", dict(values=values), origin, now)

    def sync_b(self, b, origin, now=None):
        now = now or utcnow()
        raw = b.to_dict()
        payload = dict(record=raw)
        already_compact = any(
            e["kind"] == "preparation" and "updates" in e["payload"]
            for e in self._data["deployment"]["events"]
        )
        expired = self.b.cycle["expiry"] and now >= stamp(self.b.cycle["expiry"])
        if vm_data_nfs(self.plan) and (
            already_compact
            or (
                (self.plan["topology"] == "she" or expired)
                and (
                    b.stage == "storage-attach"
                    or any(key.startswith("storage-attach|") for key in b.observations)
                )
            )
        ):
            previous = self.b.to_dict()
            payload = dict(
                previous=preparation_digest(previous),
                result=preparation_digest(raw),
                updates=preparation_updates(previous, raw),
            )
        return self._event("preparation", payload, origin, now)

    def begin_cycle(self, name, start, expiry, origin, now=None):
        return self._event(
            "cycle",
            dict(name=name, start=start.isoformat(), expiry=expiry.isoformat()),
            origin,
            now,
        )

    def reopen(self, now=None, origin="administrator-supplied"):
        return self._event("reopen", {}, origin, now)

    def invalidate(self, origin, now=None):
        return self._event("invalidate", {}, origin, now)

    def submit(
        self,
        key,
        values,
        observed_at,
        action_id,
        origin,
        outcome,
        reviewer,
        rationale,
        method,
        now=None,
        issue_id="",
    ):
        return self._event(
            "observation",
            dict(
                key=key,
                **({"portal_policy": 1} if key.startswith("E01|") else {}),
                values=values,
                observed_at=observed_at,
                action_id=action_id,
                outcome=outcome,
                reviewer=reviewer,
                rationale=rationale,
                method=method,
                issue_id=issue_id,
            ),
            origin,
            now,
        )

    def record_issue(
        self, keys, expected, observed, owner, impact, reference, origin, now=None
    ):
        return self._event(
            "issue",
            dict(
                keys=keys,
                expected=expected,
                observed=observed,
                owner=owner,
                impact=impact,
                reference=reference,
            ),
            origin,
            now,
        )

    def correct(self, issue_id, target, start, end, outcome, details, origin, now=None):
        return self._event(
            "correction",
            dict(
                issue_id=issue_id,
                target=target,
                start=start,
                end=end,
                outcome=outcome,
                details=details,
            ),
            origin,
            now,
        )

    def resolve(self, issue_id, origin, now=None):
        issue = next((i for i in self.issues if i["id"] == issue_id), None)
        require(issue is not None, "Unknown issue.")
        if self.issue_state(issue, now) == "Resolved":
            return issue["resolutions"][-1]["id"]
        return self._event("resolution", dict(issue_id=issue_id), origin, now)

    def _apply(self, event):
        require(
            isinstance(event, dict)
            and set(event) == {"id", "kind", "at", "origin", "payload"},
            "Invalid journal event.",
        )
        require(
            bounded_text(event["id"], 100, False) and event["origin"] in ORIGINS,
            "Invalid event identity/origin.",
        )
        events = self._data["deployment"]["events"]
        require(
            not any(e["id"] == event["id"] for e in events), "Duplicate journal ID."
        )

        def embedded_ids(value):
            if isinstance(value, dict):
                return (
                    {value["id"]} if isinstance(value.get("id"), str) else set()
                ) | set().union(*(embedded_ids(v) for v in value.values()))
            if isinstance(value, list):
                return set().union(*(embedded_ids(v) for v in value))
            return set()

        require(
            event["id"] not in embedded_ids(self.b.to_dict())
            and event["id"] != self._data["record_id"],
            "Journal identity collides with embedded evidence.",
        )
        require(bounded_text(event["at"], 100, False), "Invalid event timestamp.")
        at = stamp(event["at"])
        require(
            at >= stamp(events[-1]["at"] if events else self._data["created_at"]),
            "Journal times must be ordered.",
        )
        p, kind = event["payload"], event["kind"]
        require(isinstance(p, dict), "Invalid event payload.")
        legacy = (
            self.plan["topology"] == "standalone"
            and "standalone_review_version" not in p
        )
        if legacy and kind in ("review", "action"):
            software = self.b.observations.get("engine-deploy|P01|engine||software", {})
            require(
                "engine_install_state" not in software.get("values", {})
                and not any(
                    "standalone_review_version" in e["payload"] for e in events
                ),
                "Current standalone evidence requires its recorded review policy.",
            )
        if kind in ("review", "action") and self.plan["topology"] == "she":
            legacy = "she_review_version" not in p
            if legacy:
                software = self.b.observations.get(
                    "she-first-deploy|P01|host01||software", {}
                )
                require(
                    "kernel_prepared_at" not in software.get("values", {})
                    and not any("she_review_version" in e["payload"] for e in events),
                    "Current SHE evidence requires its recorded review policy.",
                )
            else:
                p = dict(p)
                version = p.pop("she_review_version")
                require(
                    type(version) is int and version == 1, "Unknown SHE review policy."
                )
        if "standalone_review_version" in p:
            p = dict(p)
            version = p.pop("standalone_review_version")
            require(
                kind in ("review", "action")
                and self.plan["topology"] == "standalone"
                and type(version) is int
                and version == 2,
                "Unknown review policy.",
            )
        for name in ("start", "end", "observed_at", "expiry"):
            if name in p:
                require(
                    bounded_text(p[name], 100, False),
                    "Timestamp exceeds 100 characters.",
                )
        common = dict(id=event["id"], at=event["at"], origin=event["origin"])
        change_times = (at,)
        if kind == "review":
            change_times = ()
            require(
                set(p) == {"action", "target", "reviewer", "rationale"},
                "Invalid review fields.",
            )
            require(
                all(bounded_text(p[k], 2000, False) for k in ("reviewer", "rationale")),
                "Name reviewer and rationale.",
            )
            gaps = self.gate(p["action"], p["target"], at, legacy=legacy)
            require(not gaps, "Readiness review blocked: " + "; ".join(gaps))
            snapshot = deepcopy(self)
            # Receipt retains context, not a recursive copy of every earlier receipt snapshot.
            snapshot.receipts = []
            self.receipts.append(
                dict(
                    common,
                    **p,
                    snapshot=snapshot,
                    expiry=min(
                        stamp(self.b.cycle["expiry"]), stamp(self.cycle["expiry"])
                    ).isoformat(),
                )
            )
        elif kind == "action":
            self._apply_action(p, common, at, legacy=legacy)
            change_times = (stamp(p["end"]),)
        elif kind == "choices":
            require(set(p) == {"values"}, "Invalid choice fields.")
            checked_fields(CHOICES, p["values"])
            if p["values"] != self.choices:
                self._invalidate(bindings(self.plan), at)
            else:
                change_times = ()
            self.choices = deepcopy(p["values"])
        elif kind == "preparation":
            if set(p) == {"record"}:
                raw = p["record"]
            else:
                require(
                    vm_data_nfs(self.plan),
                    "Preparation continuation requires a VM-data NFS source.",
                )
                raw = updated_preparation(self.b._data, p)
            b = validate_b(raw)
            validate_preparation_chronology(raw, at)
            other_ids = {e["id"] for e in events if e["kind"] != "action"}
            require(
                not embedded_ids(raw) & other_ids,
                "Preparation identity collides with deployment evidence.",
            )
            require(
                b._data["record_id"] == self.b._data["record_id"],
                "Cross-record preparation reference.",
            )
            for old in self.b.actions:
                require(
                    old in b.actions,
                    "Preparation cannot drop or alter native action history.",
                )
            for old in self.b.issues:
                current = next((i for i in b.issues if i["id"] == old["id"]), None)
                require(
                    current is not None
                    and all(
                        current[k] == v for k, v in old.items() if k != "transitions"
                    )
                    and current["transitions"][: len(old["transitions"])]
                    == old["transitions"],
                    "Preparation cannot discard or rewrite an issue history.",
                )
            if self.b._data["baseline"]["accepted_at"]:
                require(
                    b._data["baseline"] == self.b._data["baseline"],
                    "Accepted baseline receipts are immutable.",
                )
            change_times = preparation_change_times(self.b.to_dict(), raw, at)
            if change_times:
                self._invalidate(set(bindings(self.plan)) | set(bindings(b.plan)), at)
            self.preparation_versions.append(raw)
            self.b = b
        elif kind == "cycle":
            require(
                set(p) == {"name", "start", "expiry"}
                and bounded_text(p["name"], 100, False),
                "Invalid cycle fields.",
            )
            start, expiry = stamp(p["start"]), stamp(p["expiry"])
            change_times = (start,)
            require(
                start <= at < expiry and start >= stamp(self.cycle["start"]),
                "Invalid cycle window.",
            )
            require(
                all(not v or start >= stamp(v) for v in self.boundaries.values()),
                "Cycle cannot lower an invalidation boundary.",
            )
            self.cycle = dict(
                id=common["id"], name=p["name"], start=p["start"], expiry=p["expiry"]
            )
            self.needs_new_cycle = False
            self._invalidate(bindings(self.plan), start)
        elif kind in ("reopen", "invalidate"):
            require(not p, "Unexpected invalidation payload.")
            self._invalidate(bindings(self.plan), at)
            if kind == "reopen":
                self.needs_new_cycle = True
        elif kind == "observation":
            tagged_portal = "portal_policy" in p
            if tagged_portal:
                p = dict(p)
                policy = p.pop("portal_policy")
                require(
                    p.get("key", "").startswith("E01|")
                    and type(policy) is int
                    and policy == 1,
                    "Unknown portal evidence policy.",
                )
            require(
                set(p)
                == {
                    "key",
                    "values",
                    "observed_at",
                    "action_id",
                    "outcome",
                    "reviewer",
                    "rationale",
                    "method",
                    "issue_id",
                },
                "Invalid observation fields.",
            )
            require(p["key"] in bindings(self.plan), "Invalid evidence subject.")
            checked_fields(FIELDS[p["key"].split("|")[0]], p["values"])
            if p["key"].startswith("E01|"):
                # Interpret each event at its append position. Earlier historical
                # evidence remains readable when the same record is continued.
                prepared = self.b.observations.get(
                    "engine-deploy|P01|engine||software", {}
                )
                modern = (
                    tagged_portal
                    or "engine_install_state" in prepared.get("values", {})
                    or any(
                        "standalone_review_version" in e["payload"]
                        or "portal_policy" in e["payload"]
                        for e in events
                    )
                )
                if modern:
                    portal = p["values"]["portal"]
                    require(
                        portal == "" or canonical_portal(portal),
                        "Supply only the canonical HTTPS Manager portal address and path. Remove sign-in details, query and fragment.",
                    )
            require(p["outcome"] in OUTCOMES, "Unknown evidence outcome.")
            require(
                all(
                    bounded_text(p[k], 2000, False)
                    for k in ("reviewer", "rationale", "method")
                ),
                "Attribute evidence and explain its collection.",
            )
            require(stamp(p["observed_at"]) <= at, "Future observation.")
            change_times = (stamp(p["observed_at"]),)
            require(
                bounded_text(p["action_id"], 100) and bounded_text(p["issue_id"], 100),
                "Invalid reference.",
            )
            action = next((a for a in self.actions if a["id"] == p["action_id"]), None)
            require(
                action is not None
                and (action["action"], action["target"])
                == self.expected_action(p["key"]),
                "Observation references another action or host.",
            )
            require(
                not p["issue_id"]
                or any(
                    i["id"] == p["issue_id"] and p["key"] in i["keys"]
                    for i in self.issues
                ),
                "Unknown issue/binding.",
            )
            old = self.observations.get(p["key"])
            if old:
                self.history.append(old)
            self.observations[p["key"]] = dict(
                common,
                **deepcopy(p),
                plan=deepcopy(self.plan),
                profiles=deepcopy(self.b.profiles),
                choices=deepcopy(self.choices),
                cycle=deepcopy(self.cycle),
                generation=self.generations[p["key"]],
            )
        elif kind == "issue":
            require(
                set(p)
                == {"keys", "expected", "observed", "owner", "impact", "reference"},
                "Invalid issue fields.",
            )
            require(
                isinstance(p["keys"], list)
                and p["keys"]
                and len(set(p["keys"])) == len(p["keys"])
                and all(k in bindings(self.plan) for k in p["keys"]),
                "Invalid issue bindings.",
            )
            require(
                all(
                    bounded_text(p[k], 2000, False)
                    for k in ("expected", "observed", "owner", "impact", "reference")
                ),
                "Complete the issue facts and attribution.",
            )
            self.issues.append(
                dict(common, **deepcopy(p), corrections=[], resolutions=[])
            )
        elif kind in ("correction", "resolution"):
            fields = (
                {"issue_id", "target", "start", "end", "outcome", "details"}
                if kind == "correction"
                else {"issue_id"}
            )
            require(set(p) == fields, "Invalid issue transition fields.")
            issue = next((i for i in self.issues if i["id"] == p["issue_id"]), None)
            require(issue is not None, "Unknown issue reference.")
            if kind == "correction":
                require(
                    p["target"] in {k.split("|")[1] for k in issue["keys"]},
                    "Correction target is not affected by this issue.",
                )
                require(
                    p["outcome"] in ("completed", "failed", "partial", "uncertain")
                    and bounded_text(p["details"], 2000, False),
                    "Record actual correction outcome/details.",
                )
                require(
                    stamp(issue["at"]) <= stamp(p["start"]) <= stamp(p["end"]) <= at,
                    "Invalid correction chronology.",
                )
                issue["corrections"].append(dict(common, **p))
                self._invalidate(issue["keys"], stamp(p["end"]))
                self.b.invalidate(stamp(p["end"]))
                change_times = (stamp(p["end"]),)
            else:
                require(
                    self._rechecks_pass(issue, at),
                    "Resolution requires a completed correction and fresh passing bound rechecks.",
                )
                require(
                    self.issue_state(issue, at) != "Resolved",
                    "Duplicate resolution transition.",
                )
                issue["resolutions"].append(
                    dict(
                        common,
                        correction_id=issue["corrections"][-1]["id"],
                        evidence=[self.observations[k]["id"] for k in issue["keys"]],
                    )
                )
        else:
            raise ValueError("Unknown deployment journal event.")
        self.event_changes[event["id"]] = change_times

    def _apply_action(self, p, common, at, *, legacy=False):
        require(
            set(p)
            == {
                "action",
                "target",
                "receipt_id",
                "outcome",
                "start",
                "end",
                "identity",
                "details",
            },
            "Invalid action fields.",
        )
        receipt = next((r for r in self.receipts if r["id"] == p["receipt_id"]), None)
        action_plan = receipt["snapshot"].plan if receipt else self.plan
        require(
            p["action"] in ACTIONS
            and p["target"] in action_targets(action_plan, p["action"]),
            "Action/target does not fit topology.",
        )
        require(
            p["outcome"] in ("completed", "failed", "partial", "uncertain"),
            "Unknown action outcome.",
        )
        require(
            bounded_text(p["identity"], 1000, False)
            and bounded_text(p["details"], 2000, False),
            "Record actual identity and outcome details.",
        )
        require(bounded_text(p["receipt_id"], 100), "Invalid receipt ID.")
        start, end = stamp(p["start"]), stamp(p["end"])
        require(start <= end <= at, "Action times reversed or future.")
        receipt = next((r for r in self.receipts if r["id"] == p["receipt_id"]), None)
        require(
            not p["receipt_id"] or receipt is not None, "Unknown receipt reference."
        )
        qualified = False
        if receipt:
            require(
                (receipt["action"], receipt["target"]) == (p["action"], p["target"]),
                "Receipt belongs to another action/host.",
            )
            snapshot = receipt["snapshot"]
            used = any(a["receipt_id"] == receipt["id"] for a in self.actions)
            journal = self._data["deployment"]["events"]
            position = next(
                i for i, e in enumerate(journal) if e["id"] == receipt["id"]
            )
            changed_before_start = any(
                effective is None or effective <= start
                for e in journal[position + 1 :]
                for effective in self.event_changes[e["id"]]
            )
            qualified = bool(
                not used
                and not changed_before_start
                and stamp(receipt["at"]) <= start < stamp(receipt["expiry"])
                and not snapshot.gate(p["action"], p["target"], start, legacy=legacy)
            )
        action = dict(common, **p, qualified=qualified, plan=deepcopy(action_plan))
        self.actions.append(action)
        if (
            qualified
            and p["outcome"] == "completed"
            and p["action"] != "placement-configure"
        ):
            b = receipt["snapshot"].b
            stage = ACTIONS[p["action"]][1]
            b.select_stage(
                stage,
                p["target"],
                role=(
                    "additional SHE"
                    if b.plan["topology"] == "she" and stage == "host-enroll"
                    else "ordinary KVM"
                ),
            )
            refs = [b.observations[k]["id"] for k in b.required()]
            known = {o["id"] for o in [*self.b.observations.values(), *self.b.history]}
            self.b.history.extend(
                deepcopy(b.observation(r)) for r in refs if r not in known
            )
            self.b.actions.append(
                dict(
                    id=common["id"],
                    stage=stage,
                    target=p["target"],
                    resource="",
                    role=b._data["role"],
                    start=p["start"],
                    end=p["end"],
                    supplied_at=common["at"],
                    outcome="completed",
                    identity=p["identity"],
                    details=p["details"],
                    origin=common["origin"],
                    receipt=refs,
                    snapshot_id=b._data["snapshots"][-1]["id"],
                )
            )
            self.b.invalidate(end)
        elif (
            p["action"] == "placement-configure"
            or p["outcome"] != "completed"
            or not qualified
        ):
            # Placement writes are not B lifecycle actions, but invalidate its reviews.
            self.b.invalidate(end)
        keys = (
            bindings(self.plan)
            if p["action"] in ("standalone-setup", "first-she", "placement-configure")
            else [
                k
                for k in bindings(self.plan)
                if k.endswith("|" + p["target"]) or k.startswith("E05|")
            ]
        )
        self._invalidate(keys, end)

    def expected_action(self, key):
        check, target = key.split("|")
        if check == "E02" and self.choices["placement_mode"] == "new":
            return "placement-configure", "placement"
        if check in ("E03", "E04", "E05") and (
            target == "host02" or self.plan["topology"] == "standalone"
        ):
            return "host-enroll", target
        return (
            ("standalone-setup", "engine")
            if self.plan["topology"] == "standalone"
            else ("first-she", "host01")
        )

    def result(self, key, now=None):
        now = now or utcnow()
        require(key in bindings(self.plan), "Unknown deployment evidence binding.")
        row = self.observations.get(key)
        if not row:
            return "NOT TESTED", "Supply the required post-action observation."
        if self.pending or self.b.pending:
            return "STALE", "Settle linked drafts and recollect affected evidence."
        if row["generation"] != self.generations[key]:
            return "STALE", "A subsequent change invalidated this observation."
        if (
            self.needs_new_cycle
            or row["cycle"] != self.cycle
            or not stamp(self.cycle["start"]) <= now < stamp(self.cycle["expiry"])
        ):
            return "STALE", "A current cycle and fresh observations are required."
        observed = stamp(row["observed_at"])
        if (
            observed < stamp(self.cycle["start"])
            or observed > now
            or (self.boundaries.get(key) and observed < stamp(self.boundaries[key]))
        ):
            return "STALE", "Observation predates the current change/cycle boundary."
        if (
            row["plan"] != self.plan
            or row["profiles"] != self.b.profiles
            or row["choices"] != self.choices
        ):
            return "STALE", "Planned identity or qualification changed."
        action = self._completed(*self.expected_action(key))
        if not action or action["id"] != row["action_id"]:
            return "BLOCKED", "No qualified completed action for this binding."
        if observed < stamp(action["end"]):
            return "STALE", "Postcondition predates its action."
        if row["outcome"] != "PASS":
            return row["outcome"], "Recorded evidence is not passing."
        check, target = key.split("|")
        v = row["values"]
        if any(
            v[f.name] is None
            or v[f.name] == ""
            or v[f.name] == []
            or v[f.name] == "unknown"
            for f in FIELDS[check]
        ):
            return "BLOCKED", "Required facts remain unknown."
        current_she = self.plan["topology"] == "she" and any(
            "she_review_version" in event["payload"]
            for event in self._data["deployment"]["events"]
        )
        if current_she:
            gaps = self.she_choice_gaps(
                "first-she", target if check == "E03" else "host01"
            )
            if gaps:
                return "BLOCKED", gaps[0]
        expected = {}
        if check == "E01":
            planned = next(t for t in self.plan["targets"] if t["id"] == target)
            profile = self.b.profiles["engine" if target == "engine" else "host01"]
            expected = dict(
                address=self.choices["engine_address"],
                engine_id=self.choices["engine_id"],
                build=self.plan["profile"]["engine_build"],
                os_version=(
                    profile["os_version"] if target == "engine" else profile["guest_os"]
                ),
                service="active",
                auth_mode=self.choices["auth_mode"],
                ca_identity=self.choices["ca_identity"],
                trust_verified=True,
            )
            try:
                url = urlsplit(v["portal"])
                hostname = url.hostname
            except ValueError:
                return "FAIL", "Invalid historical portal endpoint."
            if (
                canonical_fqdn(v["fqdn"]) != canonical_fqdn(planned["fqdn"])
                or url.scheme != "https"
                or hostname != canonical_fqdn(planned["fqdn"])
                or url.username
                or url.password
            ):
                return "FAIL", "Engine FQDN or authenticated HTTPS endpoint differs."
        elif check == "E02":
            expected = {
                k: self.choices[k]
                for k in (
                    "dc_id",
                    "dc_name",
                    "cluster_id",
                    "cluster_name",
                    "cpu",
                    "compatibility",
                    "network",
                )
            }
            if v["dc_state"] != "Up" and not (
                self.plan["topology"] == "standalone"
                and v["dc_state"] == "Uninitialized"
                and v["storage_pending"] is True
            ):
                return (
                    "FAIL",
                    "Data-center state is not an allowed bounded deployment condition.",
                )
            if self.result(f"E01|{engine_target(self.plan)}", now)[0] != "PASS":
                return "BLOCKED", "Engine verification is not current."
        elif check == "E03":
            planned = next(t for t in self.plan["targets"] if t["id"] == target)
            profile = self.b.profiles[target]
            expected = dict(
                manager_host_id=self.choices[target + "_id"],
                address=self.choices[target + "_address"],
                os_version=profile["os_version"],
                kernel=profile["kernel"],
                agent_build=self.choices[target + "_agent"],
                cluster_id=self.choices["cluster_id"],
                status="Up",
                management_verified=True,
            )
            if canonical_fqdn(v["fqdn"]) != canonical_fqdn(planned["fqdn"]):
                return "FAIL", "Observed host FQDN differs from this planned host."
            peer = self.observations.get(
                "E03|" + ("host02" if target == "host01" else "host01")
            )
            if peer and any(
                v[k] == peer["values"][k]
                for k in ("manager_host_id", "fqdn", "address")
            ):
                return (
                    "FAIL",
                    "Duplicate host identity; supply independent host observations.",
                )
            if self.result("E02|placement", now)[0] != "PASS":
                return "BLOCKED", "Placement verification is not current."
        elif check == "E04":
            resource = next(
                r for r in self.plan["resources"] if r["id"] == "engine-storage"
            )
            expected = dict(
                vm_id=self.choices["engine_id"],
                domain_id=self.choices["domain_id"],
                identity=resource["identity"],
                detected=True,
            )
            if (
                current_she
                and resource["protocol"] == "NFS"
                and ":/" in resource["identity"]
            ):
                if not matching_export(v["identity"], resource["identity"]):
                    return (
                        "FAIL",
                        "Engine NFS export differs from the dedicated allocation.",
                    )
                expected.pop("identity")
            for sub in ("prepare", "access"):
                obs = next(
                    (
                        o
                        for o in self.b.observations.values()
                        if o["id"] == v["p04_" + sub]
                    ),
                    None,
                )
                if (
                    not obs
                    or obs["key"].split("|")[1:]
                    != ["P04", target, "engine-storage", sub]
                    or self.b.result(obs["key"], now)[0] != "PASS"
                ):
                    return (
                        "BLOCKED",
                        "Supply this host's current passing Engine-storage P04 references.",
                    )
                if (
                    sub == "access"
                    and "client_fqdn" in obs
                    and obs["values"]["domain"] != v["domain_id"]
                ):
                    return (
                        "FAIL",
                        "The managed Engine domain ID observed on this host differs from E04.",
                    )
            if self.result("E03|" + target, now)[0] != "PASS":
                return "BLOCKED", "This host identity/status is not verified."
        elif check == "E05":
            expected = dict(
                engine_id=self.choices["engine_id"],
                domain_id=self.choices["domain_id"],
                health="healthy",
                role=True,
                fresh=True,
                local_maintenance=False,
                global_maintenance=False,
            )
            if set(v["participant_ids"]) != {
                self.choices["host01_id"],
                self.choices["host02_id"],
            } or v["owner"] not in ("host01", "host02"):
                return (
                    "FAIL",
                    "Participants/owner do not identify the intended pair and one owner.",
                )
            for h in ("host01", "host02"):
                if self.result("E04|" + h, now)[0] != "PASS":
                    return (
                        "BLOCKED",
                        "Both hosts require current Engine-storage verification.",
                    )
            peer = self.observations.get(
                "E05|" + ("host02" if target == "host01" else "host01")
            )
            if not peer:
                return "BLOCKED", "The other participant's independent view is missing."
            if any(
                v[k] != peer["values"][k] for k in ("owner", "engine_id", "domain_id")
            ):
                return (
                    "FAIL",
                    "Participant views disagree about Engine ownership or storage.",
                )
        if current_she and check in ("E01", "E03"):
            if not planned_ip(v["address"]) or ip_address(v["address"]) != ip_address(
                expected["address"]
            ):
                return (
                    "FAIL",
                    "Observed management IP differs from the intended address.",
                )
            expected.pop("address")
        if any(value == "" for value in expected.values()):
            return "BLOCKED", "Complete the intended identity/qualification choices."
        mismatch = [k for k, value in expected.items() if v[k] != value]
        return (
            ("FAIL", "Observed values differ: " + ", ".join(mismatch))
            if mismatch
            else (
                "PASS",
                "Independent supplied postconditions match the intended binding.",
            )
        )

    def _rechecks_pass(self, issue, now):
        if (
            not issue["corrections"]
            or issue["corrections"][-1]["outcome"] != "completed"
        ):
            return False
        end = stamp(issue["corrections"][-1]["end"])
        return all(
            k in self.observations
            and self.observations[k]["issue_id"] == issue["id"]
            and stamp(self.observations[k]["observed_at"]) >= end
            and self.result(k, now)[0] == "PASS"
            for k in issue["keys"]
        )

    def issue_state(self, issue, now=None):
        resolution = issue["resolutions"][-1] if issue["resolutions"] else None
        if (
            resolution
            and self._rechecks_pass(issue, now or utcnow())
            and resolution["correction_id"] == issue["corrections"][-1]["id"]
            and resolution["evidence"]
            == [self.observations[k]["id"] for k in issue["keys"]]
        ):
            return "Resolved"
        return "Awaiting recheck" if issue["corrections"] else "Open"

    def summary(self, now=None):
        now = now or utcnow()
        results = [(key, *self.result(key, now)) for key in bindings(self.plan)]
        blockers = [
            f"{k}: {state} — {reason}"
            for k, state, reason in results
            if state != "PASS"
        ]
        for a in self.actions:
            if a["qualified"] and a["outcome"] == "completed":
                continue
            recovered = self._completed(a["action"], a["target"])
            reconciled = (
                recovered
                and stamp(recovered["at"]) >= stamp(a["at"])
                and any(
                    self.issue_state(i, now) == "Resolved"
                    and stamp(i["at"]) >= stamp(a["at"])
                    and any(
                        self.expected_action(k) == (a["action"], a["target"])
                        for k in i["keys"]
                    )
                    for i in self.issues
                )
            )
            if not reconciled:
                blockers.append(
                    f"Action {a['action']}/{a['target']}: {a['outcome']} — investigate and reconcile"
                )
        blockers += self.b.qualifications() + self.b.dependency_gaps(now)
        blockers += [
            "Unresolved preparation issue: " + i["id"]
            for i in self.b.issues
            if self.b.issue_state(i, now) != "Resolved"
        ]
        blockers += [
            "Known storage failure: " + k
            for k in self.b.observations
            if "|P04|" in k
            and (
                self.b.result(k, now)[0] == "FAIL"
                or self.b.observations[k]["outcome"] in ("FAIL", "BLOCKED")
            )
        ]
        blockers += [
            "Unresolved deployment issue: " + i["id"]
            for i in self.issues
            if self.issue_state(i, now) != "Resolved"
        ]
        origins = self.origins()
        mixed = len(origins) > 1
        if mixed:
            blockers.append("Mixed provenance cannot establish deployment completion.")
        verified = not blockers
        state = (
            "Deployment segment verified — administrator-supplied evidence"
            if verified
            else "Deployment verification incomplete"
        )
        if origins == {"synthetic"}:
            state = "Practice only — " + (
                "deployment checks satisfied"
                if verified
                else "deployment verification incomplete"
            )
        return dict(
            verified=verified,
            state=state,
            results=results,
            blockers=blockers,
            pending=list(PENDING),
            origins=sorted(origins),
        )

    def origins(self):
        found = set()

        def walk(value):
            if isinstance(value, dict):
                if value.get("kind") in ("reopen", "cycle", "invalidate"):
                    return
                if "origin" in value and value["origin"] in ORIGINS:
                    found.add(value["origin"])
                for item in value.values():
                    walk(item)
            elif isinstance(value, list):
                for item in value:
                    walk(item)

        walk(self._data)
        return found
