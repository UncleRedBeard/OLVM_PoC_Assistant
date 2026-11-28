"""Checkpoint B state and supplied-evidence evaluation; no target execution."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta
from decimal import Decimal
import re
from uuid import uuid4

from readiness_model import (
    canonical_fqdn,
    Session,
    stamp,
    utcnow,
    validate_plan,
    synthetic_session,
)
from preparation_catalog import (
    APPLIANCE,
    RULESET,
    REVISION,
    SOURCE,
    STAGES,
    ORIGINS,
    OUTCOMES,
    all_specs,
    specs,
    rpm_compare,
    SOURCE_MANIFEST,
)

PROFILE_KEYS = {
    "os_version",
    "architecture",
    "kernel",
    "packages",
    "repositories",
    "modules",
    "guest_os",
    "guest_build",
    "appliance",
    "guest_cpu",
    "guest_ram",
    "guest_disk",
    "qualification",
    "content_route",
    "security",
    "selinux",
    "firewall",
    "services",
    "paths",
    "source_snapshot_id",
}
PACKAGE_KEYS = {"name", "epoch", "version", "release", "architecture", "source"}
ACTION_TYPES = {"engine-deploy", "she-first-deploy", "host-enroll", "storage-attach"}
ISSUE_STATES = (
    "Open",
    "Investigating",
    "Correction recorded",
    "Awaiting recheck",
    "Resolved",
)


def identifier() -> str:
    return uuid4().hex


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def standalone_nfs(plan):
    return plan["topology"] == "standalone" and vm_data_nfs(plan)


def vm_data_nfs(plan):
    return any(
        r["id"] == "vm-data" and r["protocol"] == "NFS" for r in plan["resources"]
    )


def storage_client(plan, key):
    stage, check, host, resource, _ = key.split("|")
    if (stage, check, resource) == (
        "storage-attach",
        "P04",
        "vm-data",
    ) and vm_data_nfs(plan):
        return next(t["fqdn"] for t in plan["targets"] if t["id"] == host)
    if (
        plan["topology"] == "she"
        and check == "P04"
        and resource == "engine-storage"
        and any(
            r["id"] == resource and r["protocol"] == "NFS" for r in plan["resources"]
        )
    ):
        return next(t["fqdn"] for t in plan["targets"] if t["id"] == host)
    return None


def canonical_export(value):
    require(
        isinstance(value, str) and ":/" in value,
        "NFS evidence requires server:/export.",
    )
    server, path = value.split(":/", 1)
    require(
        bool(server) and not any(c.isspace() for c in server),
        "Invalid NFS server identity.",
    )
    return canonical_fqdn(server) + ":/" + path


def matching_export(value, expected):
    try:
        return canonical_export(value) == canonical_export(expected)
    except ValueError:
        return False


def capacity_gap(capacity, budget):
    if not budget:
        return "Qualify the current R16 VM-data budget."
    required_gib = budget["required_gib"]
    if capacity is None or capacity < Decimal(required_gib):
        return f"Usable NFS capacity must meet the R16 VM-data budget of {required_gib} GiB."
    return ""


def bounded_text(value: object, limit: int = 2000, empty: bool = True) -> bool:
    return (
        isinstance(value, str)
        and len(value) <= limit
        and "\0" not in value
        and (empty or bool(value.strip()))
    )


def validate_packages(packages: object) -> None:
    require(
        isinstance(packages, list) and len(packages) <= 100,
        "Use at most 100 package rows.",
    )
    names = []
    for package in packages:
        require(
            isinstance(package, dict) and set(package) == PACKAGE_KEYS,
            "Invalid package row.",
        )
        require(
            type(package["epoch"]) is int and 0 <= package["epoch"] <= 2147483647,
            "Invalid package epoch.",
        )
        require(
            all(
                bounded_text(v, 1000, False) for k, v in package.items() if k != "epoch"
            ),
            "Complete package identity and origin are required.",
        )
        rpm_compare(package_evr(package), package_evr(package))
        names.append((package["name"], package["architecture"]))
    require(len(set(names)) == len(names), "Duplicate package identity.")


def package_evr(package: dict) -> str:
    return f"{package['epoch']}:{package['version']}-{package['release']}"


def validate_fields(fields: tuple, values: object) -> None:
    # Earlier standalone and SHE P01 observations used a single transaction time.
    names = {f.name for f in fields}
    if isinstance(values, dict):
        names -= {"kernel_prepared_at", "engine_install_state"} - values.keys()
    require(
        isinstance(values, dict) and set(values) == names,
        "Observation fields must match the selected check exactly.",
    )
    for f in fields:
        if f.name not in names:
            continue
        value = values[f.name]
        if f.kind == "install_state":
            require(
                value in ("", "not started", "installed", "failed or uncertain"),
                "Unknown Engine package transaction state.",
            )
        elif f.kind == "bool":
            require(
                value is None or type(value) is bool,
                f"{f.label}: choose yes, no or unknown.",
            )
        elif f.kind == "int":
            require(
                value is None or (type(value) is int and 0 <= value <= 2147483647),
                f"{f.label}: use a nonnegative integer.",
            )
        elif f.kind in ("text", "time"):
            require(
                bounded_text(value, 100 if f.kind == "time" else 2000),
                f"Invalid {f.label}.",
            )
            if value and f.kind == "time":
                stamp(value)
        elif f.kind == "packages":
            validate_packages(value)
        elif f.kind == "lines":
            require(
                isinstance(value, list)
                and len(value) <= 100
                and all(bounded_text(v, 1000, False) for v in value),
                f"Invalid {f.label}.",
            )
            require(len(set(value)) == len(value), f"Duplicate {f.label}.")
        elif f.kind in ("services", "findings"):
            keys = (
                {"name", "expected", "observed"}
                if f.kind == "services"
                else {"category", "severity", "observed", "disposition"}
            )
            require(
                isinstance(value, list) and len(value) <= 100, f"Invalid {f.label}."
            )
            for row in value:
                require(
                    isinstance(row, dict)
                    and set(row) == keys
                    and all(bounded_text(v) for v in row.values()),
                    f"Invalid {f.label} row.",
                )
                if f.kind == "findings":
                    require(
                        row["severity"] in ("PASS", "WARN", "FAIL"),
                        "Unknown precheck finding severity.",
                    )


ATTEMPT_KEYS = {
    "proposed_reference",
    "decision",
    "actual_action",
    "start",
    "end",
    "result",
    "changed_dependencies",
}


def validate_attempt(attempt: dict, now: datetime):
    require(
        isinstance(attempt, dict) and set(attempt) == ATTEMPT_KEYS,
        "Record all correction-attempt fields.",
    )
    require(
        all(
            bounded_text(v, 100 if k in ("start", "end") else 2000, False)
            for k, v in attempt.items()
        ),
        "Invalid correction-attempt text.",
    )
    require(
        attempt["decision"] in ("approved", "declined", "deferred"),
        "Record administrator decision.",
    )
    require(
        stamp(attempt["start"]) <= stamp(attempt["end"]) <= now,
        "Correction times must be ordered and not future.",
    )
    require(
        attempt["result"] in ("successful", "failed", "partial", "not performed"),
        "Record actual correction result.",
    )
    require(
        attempt["decision"] == "approved" or attempt["result"] == "not performed",
        "A declined/deferred correction cannot have been performed.",
    )


def empty_profile(target: dict) -> dict:
    return dict(
        os_version="",
        architecture="x86_64",
        kernel="",
        packages=[],
        repositories=[],
        modules=[],
        guest_os="",
        guest_build="",
        appliance="",
        guest_cpu=0,
        guest_ram=0,
        guest_disk=0,
        qualification="",
        content_route="",
        security="unknown",
        selinux="",
        firewall="",
        services=[],
        paths="",
        source_snapshot_id=SOURCE,
    )


def validate_profiles(plan: dict, profiles: object) -> None:
    require(
        isinstance(profiles, dict)
        and set(profiles)
        == {t["id"] for t in plan["targets"] if t["id"] != "engine-vm"},
        "Profiles must match physical role targets.",
    )
    for profile in profiles.values():
        require(
            isinstance(profile, dict) and set(profile) == PROFILE_KEYS,
            "Invalid exact software manifest.",
        )
        for k, v in profile.items():
            if k in ("guest_cpu", "guest_ram", "guest_disk"):
                require(
                    type(v) is int and 0 <= v <= 2147483647, "Invalid guest allocation."
                )
            elif k == "packages":
                validate_packages(v)
            elif k in ("repositories", "modules"):
                require(
                    isinstance(v, list)
                    and len(v) <= 100
                    and all(bounded_text(x, 1000, False) for x in v)
                    and len(set(v)) == len(v),
                    "Invalid manifest content IDs.",
                )
            elif k == "services":
                require(
                    isinstance(v, list) and len(v) <= 100, "Invalid manifest services."
                )
                for row in v:
                    require(
                        isinstance(row, dict)
                        and set(row) == {"name", "expected"}
                        and all(bounded_text(x, 1000, False) for x in row.values()),
                        "Invalid manifest service row.",
                    )
            else:
                require(bounded_text(v, 1000), f"Invalid profile {k}.")


def restore_a(raw: dict) -> Session:
    """Validate without replacing raw historical times with reopen metadata."""
    checked = Session.from_dict(raw)
    for key in ("revision", "invalidated_at", "needs_new_cycle"):
        setattr(checked, key, deepcopy(raw[key]))
    return checked


class PreparationSession:
    """Public mutations preserve receipts; persistence is validated separately."""

    @classmethod
    def from_a(
        cls, session: Session, historical: bool = False, now: datetime | None = None
    ):
        now = now or utcnow()
        raw = session.to_dict()
        restore_a(raw)
        require(
            bool(session.plan["topology"]),
            "Choose a topology before creating a preparation record.",
        )
        summary = session.summary(now)
        accepted = (
            not historical
            and summary["total"] > 0
            and not summary["gaps"]
            and not summary["issues"]
        )
        s = cls()
        s._data = dict(
            schema=3,
            record_id=identifier(),
            created_at=now.isoformat(),
            imported_at="",
            ruleset_id=RULESET,
            ruleset_revision=REVISION,
            source_snapshot_id=SOURCE,
            revision=1,
            cycle=deepcopy(session.cycle),
            invalidated_at="",
            needs_new_cycle=historical,
            stage=(
                "engine-deploy"
                if session.plan["topology"] == "standalone"
                else "she-first-deploy"
            ),
            target="engine" if session.plan["topology"] == "standalone" else "host01",
            resource="",
            role="ordinary KVM",
            plan=deepcopy(session.plan),
            baseline={
                "accepted_at": now.isoformat() if accepted else "",
                "record": raw,
            },
            current_a=deepcopy(raw),
            profiles={
                t["id"]: empty_profile(t)
                for t in session.plan["targets"]
                if t["id"] != "engine-vm"
            },
            snapshots=[],
            observations={},
            history=[],
            actions=[],
            issues=[],
            obligations=[],
        )
        if historical:
            s._data["invalidated_at"] = now.isoformat()
        s.pending = False
        s._snapshot(now)
        return s

    def __getattr__(self, name):
        if name in (
            "plan",
            "profiles",
            "observations",
            "history",
            "actions",
            "issues",
            "cycle",
            "stage",
            "target",
            "resource",
            "revision",
        ):
            return self._data[name]
        raise AttributeError(name)

    @property
    def baseline(self):
        return deepcopy(self._data["baseline"])

    def _snapshot(self, now: datetime):
        require(
            len(self._data["snapshots"]) < 100,
            "Snapshot limit reached; preserve this record and start a linked continuation.",
        )
        snap = {
            k: deepcopy(self._data[k])
            for k in (
                "plan",
                "profiles",
                "ruleset_id",
                "ruleset_revision",
                "source_snapshot_id",
            )
        }
        snap.update(
            id=identifier(),
            created_at=now.isoformat(),
            source_catalog=deepcopy(SOURCE_MANIFEST),
        )
        self._data["snapshots"].append(snap)

    def _binding(self):
        return {
            "snapshot_id": self._data["snapshots"][-1]["id"],
            "revision": self.revision,
            "cycle_id": self.cycle["id"],
            "cycle_start": self.cycle["start"],
            "cycle_expiry": self.cycle["expiry"],
            "ruleset_id": self._data["ruleset_id"],
            "ruleset_revision": self._data["ruleset_revision"],
            "source_snapshot_id": self._data["source_snapshot_id"],
        }

    def configure(self, plan: dict, profiles: dict, now: datetime | None = None):
        now = now or utcnow()
        validate_plan(plan)
        validate_profiles(plan, profiles)
        if plan != self.plan or profiles != self.profiles:
            require(len(self._data["snapshots"]) < 100, "Snapshot limit reached.")
            self._data["plan"], self._data["profiles"] = deepcopy(plan), deepcopy(
                profiles
            )
            self.invalidate(now)
            self._snapshot(now)
            if not specs(plan, self.stage, self.target, self.resource):
                self._data.update(
                    stage=(
                        "engine-deploy"
                        if plan["topology"] == "standalone"
                        else "she-first-deploy"
                    ),
                    target="engine" if plan["topology"] == "standalone" else "host01",
                    resource="",
                )

    def invalidate(self, now: datetime | None = None):
        self._data["revision"] += 1
        boundary = now or utcnow()
        if self._data["invalidated_at"]:
            boundary = max(boundary, stamp(self._data["invalidated_at"]))
        self._data["invalidated_at"] = boundary.isoformat()

    def set_source(self, revision: str, snapshot: str, now: datetime | None = None):
        require(
            bounded_text(revision, 100, False) and bounded_text(snapshot, 100, False),
            "Name source/rule revisions.",
        )
        if (revision, snapshot) != (
            self._data["ruleset_revision"],
            self._data["source_snapshot_id"],
        ):
            require(len(self._data["snapshots"]) < 100, "Snapshot limit reached.")
            self._data.update(ruleset_revision=revision, source_snapshot_id=snapshot)
            self.invalidate(now)
            self._snapshot(now or utcnow())

    def begin_cycle(self, name: str, start: datetime, expiry: datetime):
        require(bounded_text(name, 100, False), "Name the verification cycle.")
        start, expiry = stamp(start.isoformat()), stamp(expiry.isoformat())
        require(expiry > start, "Expiry must follow cycle start.")
        if self._data["needs_new_cycle"]:
            require(
                start >= stamp(self._data["invalidated_at"]),
                "New cycle must start after reopen.",
            )
        new_cycle = {
            "id": name,
            "start": start.isoformat(),
            "expiry": expiry.isoformat(),
        }
        if new_cycle != self.cycle:
            self.invalidate(start)
        self._data["cycle"] = new_cycle
        self._data["needs_new_cycle"] = False

    def update_a(self, current: Session, now: datetime | None = None):
        require(
            current.plan == self.plan,
            "Current A review must match the preparation plan; apply profile changes first.",
        )
        raw = current.to_dict()
        restore_a(raw)
        baseline_raw = (
            self._data["baseline"]["record"]
            if self._data["baseline"]["accepted_at"]
            else raw
        )
        require(
            len(self.history) + len(baseline_raw["history"]) + len(raw["history"])
            <= 1000,
            "Aggregate history limit reached; current A was not replaced.",
        )
        require(
            len(baseline_raw["observations"]) + len(raw["observations"]) <= 200,
            "Aggregate current A limit reached.",
        )
        # Historical incomplete migration never becomes an accepted baseline by copying a plan.
        if not self._data["baseline"]["accepted_at"]:
            summary = current.summary(now)
            require(
                summary["total"] > 0 and not summary["gaps"] and not summary["issues"],
                "Complete current A before accepting the initial baseline.",
            )
            self._data["baseline"] = {
                "accepted_at": (now or utcnow()).isoformat(),
                "record": deepcopy(raw),
            }

        self._data["current_a"] = deepcopy(raw)

    def select_stage(
        self, stage: str, target: str, resource: str = "", role: str = "ordinary KVM"
    ):
        require(
            bool(specs(self.plan, stage, target, resource)),
            "Stage/target/resource does not fit this topology.",
        )
        require(role in ("ordinary KVM", "additional SHE"), "Unknown host role.")
        if stage == "host-enroll":
            require(
                (role == "additional SHE") == (self.plan["topology"] == "she"),
                "Select additional SHE for this two-host SHE plan.",
            )
        self._data.update(stage=stage, target=target, resource=resource, role=role)

    def required(self):
        return specs(self.plan, self.stage, self.target, self.resource)

    def observation(self, oid: str):
        return next(
            (o for o in [*self.observations.values(), *self.history] if o["id"] == oid),
            None,
        )

    def submit(
        self,
        key: str,
        values: dict,
        observed_at: str,
        origin: str,
        outcome: str,
        reviewer: str,
        rationale: str,
        now: datetime | None = None,
        method: str = "Administrator native observation",
        observed_from: str = "selected target",
        issue_id: str = "",
    ):
        now = now or utcnow()
        require(
            key in self.required(),
            "Select the observation's stage/target/resource first.",
        )
        fields = self.required()[key]
        validate_fields(fields, values)
        if self.stage == "she-first-deploy" and "|P01|" in key:
            require(
                "kernel_prepared_at" in values,
                "Record the separate kernel transaction for the current bootstrap observation.",
            )
        if any(f.kind == "install_state" for f in fields):
            require(
                "engine_install_state" in values and "kernel_prepared_at" in values,
                "Record the current Engine installation state and applicable preparation time. Historical fields cannot establish a new observation.",
            )
        require(origin in ORIGINS and outcome in OUTCOMES, "Unknown origin or outcome.")
        require(
            all(bounded_text(x) for x in (reviewer, rationale, method, observed_from)),
            "Invalid observation text.",
        )
        stamp(observed_at)
        require(
            not issue_id or any(i["id"] == issue_id for i in self.issues),
            "Unknown issue reference.",
        )
        previous = self.observations.get(key)
        require(
            not previous
            or len(self.history)
            + len(self._data["baseline"]["record"]["history"])
            + len(self._data["current_a"]["history"])
            < 1000,
            "History limit reached; no evidence was discarded.",
        )
        require(
            previous is not None or len(self.observations) < 200,
            "Current P observation limit reached.",
        )
        if previous and (previous["values"] != values or previous["origin"] != origin):
            # Supplied evidence invalidates interpretations, not the actual collection time.
            # Physical/configuration boundaries remain unchanged and still apply.
            self._data["revision"] += 1
        if previous:
            self.history.append(deepcopy(previous))
        self.observations[key] = dict(
            id=identifier(),
            key=key,
            values=deepcopy(values),
            observed_at=observed_at,
            supplied_at=now.isoformat(),
            interpreted_at=now.isoformat(),
            origin=origin,
            outcome=outcome,
            reviewer=reviewer,
            rationale=rationale,
            method=method,
            observed_from=observed_from,
            time_basis="actual observation",
            issue_id=issue_id,
            binding=self._binding(),
        )

        client = storage_client(self.plan, key)
        if client is not None:
            self.observations[key]["client_fqdn"] = client
            self.observations[key]["r16_budget"] = (
                self.nfs_budget(now) if key.split("|")[3] == "vm-data" else None
            )

    def _fresh(self, observation: dict, now: datetime):
        if self.pending:
            return "STALE", "Unrecorded edits must be recorded or explicitly discarded."
        if self._data["needs_new_cycle"]:
            return (
                "STALE",
                "Reopened evidence requires a new cycle and fresh observations.",
            )
        if observation["binding"] != self._binding():
            return "STALE", "Profile, source, rule, evidence or cycle binding changed."
        try:
            start, expiry = stamp(self.cycle["start"]), stamp(self.cycle["expiry"])
            observed, supplied, interpreted = (
                stamp(observation[k])
                for k in ("observed_at", "supplied_at", "interpreted_at")
            )
        except ValueError:
            return (
                "BLOCKED",
                "A named cycle and actual timezone-aware times are required.",
            )
        if (
            not self.cycle["id"]
            or not (observed <= supplied <= interpreted <= now)
            or start > now
        ):
            return (
                "BLOCKED",
                "Future or inconsistent observation/supply/interpretation times.",
            )
        if not start <= observed < expiry or now >= expiry:
            return "STALE", "Observation is outside the active verification window."
        if self._data["invalidated_at"] and observed < stamp(
            self._data["invalidated_at"]
        ):
            return "STALE", "Observation predates an invalidating change."
        if not all(
            observation[k].strip()
            for k in ("reviewer", "rationale", "method", "observed_from")
        ):
            return (
                "BLOCKED",
                "Supply reviewer, rationale, observation source and method.",
            )
        return "PASS", "Current supplied observation."

    def _action(self, stage: str, target: str = "", resource: str = ""):
        matching = [
            a
            for a in self.actions
            if a["stage"] == stage
            and (not target or a["target"] == target)
            and (not resource or a["resource"] == resource)
        ]
        if not matching:
            return None
        last = matching[-1]
        return (
            last
            if last["outcome"] == "completed"
            and last["snapshot_id"] == self._data["snapshots"][-1]["id"]
            else None
        )

    def attached(self, host: str, resource: str):
        if resource == "engine-storage":
            return (
                self._action("she-first-deploy", "host01")
                if host == "host01"
                else self._action("host-enroll", host)
            )
        return self._action("storage-attach", resource=resource)

    def lifecycle_gaps(self) -> list[str]:
        stage, target = self.stage, self.target
        gaps = []
        engine = (
            self._action("engine-deploy")
            if self.plan["topology"] == "standalone"
            else self._action("she-first-deploy")
        )
        enrolled = self._action("host-enroll", target) or (
            self._action("she-first-deploy", "host01") if target == "host01" else None
        )
        if (
            stage in ("host-enroll", "storage-attach", "host-storage-complete")
            and not engine
        ):
            gaps.append(
                "Record the actual completed Engine deployment before this stage."
            )
        if stage in ("storage-attach", "host-storage-complete") and not enrolled:
            gaps.append("Record actual enrollment/deployment for this host first.")
        if stage == "host-storage-complete":
            for r in self.plan["resources"]:
                if not self.attached(target, r["id"]):
                    gaps.append(
                        f"{target}/{r['id']}: native attachment/deployment outcome is still pending."
                    )
        if stage in ("engine-deploy", "she-first-deploy") and engine:
            gaps.append(
                "Engine already deployed; continue with enrollment/attachment verification, not another deployment."
            )
        if stage == "host-enroll" and enrolled:
            gaps.append("Host already enrolled; review its later storage obligations.")
        if stage == "storage-attach" and self.attached(target, self.resource):
            gaps.append(
                "Resource already attached; verify each host instead of attaching it again."
            )
        return gaps

    def qualifications(self) -> list[str]:
        gaps = []
        if (
            self._data["ruleset_id"],
            self._data["ruleset_revision"],
            self._data["source_snapshot_id"],
        ) != (RULESET, REVISION, SOURCE):
            gaps.append(
                "Source/rule revision is not supported by this implementation; requalification required."
            )
        targets = {t["id"]: t for t in self.plan["targets"]}
        target = targets.get(self.target, {})
        p = self.profiles.get(self.target, {})
        if self.stage == "engine-deploy" and target.get("os_major") == "9":
            gaps.append(
                "S04: OL9 Engine package/precheck order remains unresolved; stop before the disputed install."
            )
        if self.plan["profile"]["security"] == "FIPS" and (
            targets.get("engine", {}).get("os_major") == "9"
            or self.plan["profile"]["guest_os"] == "9"
        ):
            gaps.append(
                "S15/S16: OL9 Engine on FIPS awaits authoritative exact-build qualification."
            )
        if target.get("os_major") == "8" and target.get("kernel") == "UEK R8":
            gaps.append("S02/S05: OL8 UEK R8 is not a qualified preparation route.")
        if self.plan["topology"] == "she" and any(
            t["os_major"] != self.plan["profile"]["guest_os"]
            for t in self.plan["targets"]
            if t["id"] != "engine-vm"
        ):
            gaps.append(
                "S06/S07: cross-major SHE requires resolution; no example bypass."
            )
        for name in (
            "os_version",
            "architecture",
            "kernel",
            "qualification",
            "content_route",
            "selinux",
            "firewall",
            "paths",
        ):
            if not p.get(name):
                gaps.append(f"Qualify exact {self.target} manifest: {name}.")
        if p.get("source_snapshot_id") != SOURCE:
            gaps.append("Manifest source snapshot requires requalification.")
        if not p.get("packages") or not p.get("repositories"):
            gaps.append(
                "Qualify exact packages, origins and effective repositories/channels."
            )
        return gaps

    def dependency_gaps(self, now: datetime) -> list[str]:
        baseline = self._data["baseline"]
        if not baseline["accepted_at"]:
            return [
                "No accepted initial A baseline; historical import cannot create one."
            ]
        original = restore_a(baseline["record"])
        at = stamp(baseline["accepted_at"])
        initial = original.summary(at)
        if initial["gaps"] or initial["issues"] or not initial["total"]:
            return ["Initial A receipt does not establish its recorded acceptance."]
        if original.plan != self.plan:
            return [
                "Identity/profile changed from the accepted baseline; a new baseline/requalification is required."
            ]
        current = restore_a(self._data["current_a"])
        if current.plan != self.plan:
            return ["Current A dependency review belongs to another plan."]
        gaps = []
        latest_action = max((stamp(a["end"]) for a in self.actions), default=None)
        engine_created = bool(self._action("she-first-deploy"))
        for key in current.bindings():
            check, target, resource = key.split("|")
            if (
                target not in ("plan", self.target, "engine-vm")
                and self.stage != "she-first-deploy"
            ):
                continue
            # Original installation/appliance/fresh-storage facts are immutable receipts.
            # P02/P04 supply current role continuity, Engine/domain identity and access.
            receipt = (
                check == "R04"
                and bool(self.actions)
                or engine_created
                and check in ("R20", "R22")
            )
            candidate = original if receipt else current
            state, reason = candidate.result(key, at if receipt else now)
            if state != "PASS":
                gaps.append(f"{key}: {state} — {reason}")
            elif (
                latest_action
                and not receipt
                and stamp(candidate.observations[key]["observed_at"]) < latest_action
            ):
                gaps.append(
                    f"{key}: collect current dependency evidence after the native change."
                )
        return gaps

    def _software_facts(self, o, *, before_install=False, legacy=False):
        stage, _, target, _, _ = o["key"].split("|")
        v = o["values"]
        p = self.profiles[target]
        node = next(t for t in self.plan["targets"] if t["id"] == target)
        she_bootstrap = stage == "she-first-deploy" and "engine_install_state" in v
        bootstrap_packages = (
            {"ovirt-engine-appliance", "ovirt-hosted-engine-setup"}
            if she_bootstrap
            else {"ovirt-engine"}
        )
        later_fields = {"packages", "installed_at"}
        if she_bootstrap:
            later_fields.update(f.name for f in APPLIANCE)
        for f in all_specs(self.plan)[o["key"]]:
            if before_install and f.name in later_fields:
                continue
            if f.required and v.get(f.name) in (None, "", []):
                return "BLOCKED", f"Missing {f.label}."
        for field, expected in (
            ("os_version", p["os_version"]),
            ("architecture", p["architecture"]),
            ("running_kernel", p["kernel"]),
            ("installed_kernel", p["kernel"]),
        ):
            if v[field] != expected:
                return (
                    "FAIL",
                    f"{field} differs from the qualified manifest; installed state cannot substitute for running state.",
                )
        if v["architecture"] != "x86_64" or not re.fullmatch(
            r"[89]\.\d+", v["os_version"]
        ):
            return "FAIL", "Qualified Oracle Linux x86_64 release required."
        major, minor = map(int, v["os_version"].split("."))
        if str(major) != node["os_major"] or minor < (
            7 if target == "engine" and major == 9 else 6 if major == 9 else 8
        ):
            return (
                "FAIL",
                "Observed role-specific Oracle Linux release is below the required boundary.",
            )
        if v["reboot_required"] and not v["reboot_completed"]:
            return "FAIL", "Required reboot has not been observed."
        if stamp(v["boot_at"]) > stamp(o["observed_at"]) or (
            v["installed_at"] and stamp(v["installed_at"]) > stamp(o["observed_at"])
        ):
            return "BLOCKED", "Installation/boot cannot follow their observation."
        if (stage == "engine-deploy" and major == 8 and not legacy) or she_bootstrap:
            if not she_bootstrap and not any(
                pkg["name"] == "ovirt-engine" for pkg in p["packages"]
            ):
                return (
                    "BLOCKED",
                    "Qualify the exact ovirt-engine package and origin in the Manager manifest.",
                )
            if v.get("engine_install_state") != (
                "not started" if before_install else "installed"
            ):
                return (
                    "BLOCKED",
                    "Record whether the Engine installation is confirmed not started, installed, or uncertain.",
                )
            if before_install and (
                v["installed_at"]
                or any(pkg["name"] in bootstrap_packages for pkg in v["packages"])
                or (she_bootstrap and (v["tool_version"] or v["appliance"]))
            ):
                return (
                    "FAIL",
                    "Evidence of an Engine installation conflicts with the declared unstarted state.",
                )
            if (not she_bootstrap or node["kernel"].startswith("UEK")) and (
                not v["reboot_required"] or not v["reboot_completed"]
            ):
                return "BLOCKED", "Verify the prescribed Manager reboot."
            kernel_time = v.get("kernel_prepared_at")
            if not kernel_time and node["kernel"].startswith("UEK"):
                return (
                    "BLOCKED",
                    "Record the UEK preparation transaction that preceded the reboot.",
                )
            if kernel_time and stamp(kernel_time) > stamp(v["boot_at"]):
                return "FAIL", "Boot event predates required kernel preparation."
        else:
            kernel_at = stamp(v.get("kernel_prepared_at") or v["installed_at"])
            if kernel_at > stamp(v["installed_at"]):
                return (
                    "FAIL",
                    "Kernel preparation postdates the final package installation.",
                )
            if v["reboot_required"] and stamp(v["boot_at"]) < kernel_at:
                return "FAIL", "Boot event predates required kernel preparation."
        actual = {(x["name"], x["architecture"]): x for x in v["packages"]}
        for expected in p["packages"]:
            got = actual.get((expected["name"], expected["architecture"]))
            # Engine dependencies may arrive only in the later DNF transaction.
            # The partial record independently verifies the running/default kernel.
            if before_install and not got:
                continue
            if (
                not got
                or rpm_compare(package_evr(got), package_evr(expected)) != 0
                or got["source"] != expected["source"]
            ):
                return (
                    "FAIL",
                    "Installed package identity/origin differs from the exact qualified manifest.",
                )
        if set(v["repositories"]) != set(p["repositories"]) or set(v["modules"]) != set(
            p["modules"]
        ):
            return (
                "FAIL",
                "Effective repository/module state differs from the qualified manifest.",
            )
        if stage == "she-first-deploy" and not before_install:
            for field in (
                "appliance",
                "guest_os",
                "guest_build",
                "guest_cpu",
                "guest_ram",
                "guest_disk",
            ):
                if not p[field] or v[field] != p[field]:
                    return (
                        "BLOCKED",
                        "Exact appliance content and resource qualification must match observed installation.",
                    )
        return (
            "PASS",
            "Installed software and boot observations match the selected profile.",
        )

    def _engine_boot_witness(self, software, receipt, now):
        current = software["values"]
        start = stamp(receipt["values"]["run_start"])
        end = stamp(receipt["values"]["run_end"])
        cutoff = stamp(current["installed_at"]) if current["installed_at"] else now
        if end > cutoff:
            return False

        # Determine the physical boot first. A failed or superseded observation can
        # establish a reboot even though it cannot qualify that boot for installation.
        boots = {}
        for row in (*self.history, software):
            v = row["values"]
            if (
                row["key"] == software["key"]
                and row["binding"]["snapshot_id"] == receipt["binding"]["snapshot_id"]
                and row["origin"] == receipt["origin"]
                and v.get("boot_at")
                and stamp(row["supplied_at"]) <= now
            ):
                boot = stamp(v["boot_at"])
                if start < boot <= cutoff:
                    return False
                if boot <= start:
                    boots.setdefault(boot, []).append(row)
        if not boots:
            return False
        active = boots[max(boots)]
        ids = {row["values"]["boot_id"] for row in active}
        if len(ids) != 1 or not all(ids):
            return False
        if any(
            row["values"]["running_kernel"]
            != self.profiles[software["key"].split("|")[2]]["kernel"]
            for row in active
        ):
            return False

        for row in active:
            v = row["values"]
            if not (
                row["key"] == software["key"]
                and row["binding"]["snapshot_id"] == receipt["binding"]["snapshot_id"]
                and row["origin"] == receipt["origin"]
                and row["outcome"] == "PASS"
                and all(
                    row[k].strip()
                    for k in ("reviewer", "rationale", "method", "observed_from")
                )
                and v.get("kernel_prepared_at") == current.get("kernel_prepared_at")
                and v.get("engine_install_state") in ("not started", "installed")
                and (
                    v["engine_install_state"] == "not started"
                    or v["installed_at"] == current["installed_at"]
                )
                and (
                    v["engine_install_state"] != "not started"
                    or not current["installed_at"]
                    or stamp(row["observed_at"]) <= stamp(current["installed_at"])
                )
                and v["boot_at"]
                and stamp(v["boot_at"]) <= stamp(receipt["values"]["run_start"])
                and stamp(row["binding"]["cycle_start"])
                <= stamp(row["observed_at"])
                < stamp(row["binding"]["cycle_expiry"])
                and stamp(row["observed_at"])
                <= stamp(row["supplied_at"])
                <= stamp(row["interpreted_at"])
                <= now
            ):
                continue
            if (
                self._software_facts(
                    row, before_install=v["engine_install_state"] == "not started"
                )[0]
                == "PASS"
            ):
                return True
        return False

    def engine_install_outstanding(self, now):
        key = f"{self.stage}|P01|{self.target}||software"
        software = self.observations.get(key)
        if (
            len(self.origins()) != 1
            or not software
            or self._fresh(software, now)[0] != "PASS"
            or software["outcome"] != "PASS"
        ):
            return False
        if self._software_facts(software, before_install=True)[0] != "PASS":
            return False
        if any(
            row["key"] == key
            and (
                row["values"].get("engine_install_state")
                in ("installed", "failed or uncertain")
                or row["values"]["installed_at"]
                or any(
                    pkg["name"]
                    in (
                        {"ovirt-hosted-engine-setup", "ovirt-engine-appliance"}
                        if self.stage == "she-first-deploy"
                        else {"ovirt-engine"}
                    )
                    for pkg in row["values"]["packages"]
                )
            )
            for row in self.history
        ):
            return False
        return all(self.issue_state(i, now) == "Resolved" for i in self.issues)

    def engine_install_ready(self, now):
        precheck = f"{self.stage}|P03|{self.target}||precheck"
        return (
            self.engine_install_outstanding(now)
            and self.result(precheck, now)[0] == "PASS"
        )

    def nfs_budget(self, now):
        key = "R16|plan|vm-data"
        current = restore_a(self._data["current_a"])
        if current.result(key, now)[0] != "PASS":
            return None
        row = current.observations[key]
        return dict(
            required_gib=row["values"]["required_gib"],
            observed_at=row["observed_at"],
            cycle_id=row["cycle_id"],
        )

    def result(
        self,
        key: str,
        now: datetime | None = None,
        *,
        legacy=False,
        historical_receipt=False,
    ) -> tuple[str, str]:
        now = now or utcnow()
        fields = all_specs(self.plan).get(key)
        if not fields:
            return "NOT APPLICABLE", "Not part of this topology/stage binding."
        o = self.observations.get(key)
        if not o:
            return (
                "NOT TESTED",
                "No supplied observation for this exact stage/host/resource.",
            )
        status = self._fresh(o, now)
        if status[0] != "PASS":
            return status
        v = o["values"]
        stage, check, target, resource, subcheck = key.split("|")
        for f in fields:
            if f.required and (v[f.name] is None or v[f.name] == "" or v[f.name] == []):
                return "BLOCKED", f"Missing {f.label}."
            if (
                f.kind == "bool"
                and f.required
                and f.name not in ("reboot_required", "reboot_completed")
                and v[f.name] is not True
            ):
                return "FAIL", f"Observed mismatch: {f.label}."
        p = self.profiles[target]
        node = next(t for t in self.plan["targets"] if t["id"] == target)
        if check == "P01":
            state = self._software_facts(o, legacy=legacy)
            if state[0] != "PASS":
                return state
        elif check == "P02":
            if (
                v["security"] != self.plan["profile"]["security"]
                or v["security"] != p["security"]
            ):
                return "FAIL", "Observed security differs from the selected policy."
            if v["selinux"] != p["selinux"] or v["firewall"] != p["firewall"]:
                return (
                    "FAIL",
                    "Observed SELinux/firewall state differs from qualified policy.",
                )
            actual = {x["name"]: x for x in v["services"]}
            if any(
                not x["name"] or x["observed"] != x["expected"] for x in v["services"]
            ):
                return "FAIL", "A required service is not in its expected state."
            if any(
                x["name"] not in actual
                or actual[x["name"]]["observed"] != x["expected"]
                for x in p["services"]
            ):
                return (
                    "FAIL",
                    "A manifest service observation is missing or mismatched.",
                )
            if "uid" in v and (v["uid"], v["gid"]) != (36, 36):
                return "FAIL", "Prepared VDSM/KVM identity mapping must be 36:36."
            if stage == "she-first-deploy" and (
                v["firewall"] != "enabled"
                or not any(
                    actual.get(unit, {}).get("observed") == "active"
                    for unit in ("firewalld", "firewalld.service")
                )
            ):
                return (
                    "FAIL",
                    "S12 requires firewalld enabled and running for first SHE; a custom manifest cannot waive it.",
                )
            if stage == "she-first-deploy" and v["extraction_gib"] < 5:
                return "FAIL", "At least 5 GiB extraction space is required."
            if "engine_fqdn" in v:
                expected = next(
                    t["fqdn"]
                    for t in self.plan["targets"]
                    if t["id"] in ("engine", "engine-vm")
                )
                if v["engine_fqdn"].lower().rstrip(".") != expected.lower().rstrip("."):
                    return "FAIL", "Observed Engine identity differs from the plan."
                if "engine_domain" in v and v["engine_domain"] != next(
                    r["identity"]
                    for r in self.plan["resources"]
                    if r["id"] == "engine-storage"
                ):
                    return (
                        "FAIL",
                        "Additional SHE/current host must observe the intended existing Engine domain.",
                    )
                if (
                    v["engine_build"] != self.plan["profile"]["engine_build"]
                    or v["compatibility"] != self.plan["profile"]["cluster"]
                ):
                    return (
                        "FAIL",
                        "Observed Engine build/cluster compatibility differs from the qualified plan.",
                    )
                if node["os_major"] == "9" and (
                    rpm_compare(v["engine_build"], "4.5.5-1.65") < 0
                    or v["compatibility"] != "4.7"
                ):
                    return (
                        "FAIL",
                        "OL9 enrollment requires qualifying Engine build and compatibility 4.7.",
                    )
        elif check == "P03":
            if (
                not stamp(v["run_start"])
                <= stamp(v["run_end"])
                <= stamp(o["observed_at"])
            ):
                return "BLOCKED", "Precheck run chronology is inconsistent."
            if v["exit_status"] != 0:
                return "FAIL", "Vendor precheck did not complete successfully."
            for finding in v["findings"]:
                if not finding["category"] or not finding["observed"]:
                    return (
                        "BLOCKED",
                        "Each precheck finding needs category and observed value.",
                    )
                if finding["severity"] == "FAIL":
                    return "FAIL", "A vendor precheck requirement failed."
                if finding["severity"] == "WARN" and not finding["disposition"].strip():
                    return (
                        "BLOCKED",
                        "Every warning requires source-backed disposition and correction evidence.",
                    )
            receipt = self.observation(v["receipt_id"]) if v["receipt_id"] else o
            if receipt is None or receipt["key"].split("|")[1:3] != ["P03", target]:
                return (
                    "BLOCKED",
                    "Original precheck receipt is missing or bound to another host.",
                )
            if not (
                stamp(receipt["binding"]["cycle_start"])
                <= stamp(receipt["values"]["run_start"])
                <= stamp(receipt["values"]["run_end"])
                < stamp(receipt["binding"]["cycle_expiry"])
            ):
                return (
                    "BLOCKED",
                    "Original precheck run must be inside its original verification cycle.",
                )
            if (
                receipt["binding"]["snapshot_id"] != o["binding"]["snapshot_id"]
                or receipt["values"]["receipt_id"]
            ):
                return (
                    "BLOCKED",
                    "Requalification requires an original same-profile precheck receipt.",
                )
            if not all(
                receipt[k].strip()
                for k in ("reviewer", "rationale", "method", "observed_from")
            ) or not (
                stamp(receipt["binding"]["cycle_start"])
                <= stamp(receipt["observed_at"])
                < stamp(receipt["binding"]["cycle_expiry"])
            ):
                return (
                    "BLOCKED",
                    "Original receipt lacks reviewed evidence within its verification cycle.",
                )
            if receipt["outcome"] != "PASS" or any(
                f["severity"] == "FAIL"
                or (f["severity"] == "WARN" and not f["disposition"].strip())
                for f in receipt["values"]["findings"]
            ):
                return (
                    "BLOCKED",
                    "A later review cannot waive a failed/unreviewed original precheck.",
                )
            if v["receipt_id"] and any(
                v[k] != receipt["values"][k]
                for k in (
                    "run_start",
                    "run_end",
                    "tool",
                    "invocation",
                    "findings",
                    "exit_status",
                )
            ):
                return (
                    "BLOCKED",
                    "Reconciliation cannot rewrite the historical precheck receipt.",
                )
            first = next(
                (
                    a
                    for a in self.actions
                    if a["target"] == target
                    and a["stage"]
                    in ("engine-deploy", "she-first-deploy", "host-enroll")
                ),
                None,
            )
            if first and stamp(receipt["values"]["run_end"]) > stamp(first["start"]):
                return "BLOCKED", "Precheck receipt must precede its native handoff."
            software = self.observations.get(f"{stage}|P01|{target}||software")
            if (
                stage == "engine-deploy" and node["os_major"] == "8" and not legacy
            ) or (
                stage == "she-first-deploy"
                and (not software or "engine_install_state" in software["values"])
            ):
                if (
                    not software
                    or software["origin"] != receipt["origin"]
                    or o["origin"] != receipt["origin"]
                    or not self._engine_boot_witness(software, receipt, now)
                ):
                    return (
                        "BLOCKED",
                        "Record a reviewed, qualified boot before the original precheck.",
                    )
                installed = software["values"]["installed_at"]
                if installed and stamp(v["run_end"]) > stamp(installed):
                    return (
                        "BLOCKED",
                        "Original precheck must precede Engine installation.",
                    )
            else:
                if (
                    software
                    and stage in ("engine-deploy", "she-first-deploy")
                    and not software["values"]["installed_at"]
                ):
                    return (
                        "BLOCKED",
                        "Record the actual package installation time to reconcile the precheck.",
                    )
                if software and software["values"].get("kernel_prepared_at"):
                    # A subsequent reboot may replace today's boot time. Keep the
                    # original P01 observation that actually witnessed the prepared boot.
                    install = software["values"]
                    if not any(
                        (
                            row["key"] == software["key"]
                            or (
                                self.plan["topology"] == "she"
                                and target == "host01"
                                and stage in ("storage-attach", "host-storage-complete")
                                and row["key"]
                                == "she-first-deploy|P01|host01||software"
                            )
                        )
                        and row["binding"]["snapshot_id"] == o["binding"]["snapshot_id"]
                        and row["values"].get("kernel_prepared_at")
                        == install["kernel_prepared_at"]
                        and row["values"]["installed_at"] == install["installed_at"]
                        and row["outcome"] == "PASS"
                        and row["values"]["reboot_completed"] is True
                        and row["values"]["boot_at"]
                        and stamp(install["kernel_prepared_at"])
                        <= stamp(row["values"]["boot_at"])
                        <= min(stamp(row["observed_at"]), stamp(v["run_start"]))
                        for row in (software, *self.history)
                    ):
                        return (
                            "BLOCKED",
                            "Verify the prepared boot before the original Engine precheck.",
                        )
                if (
                    stage in ("engine-deploy", "she-first-deploy")
                    and software
                    and stamp(v["run_end"]) > stamp(software["values"]["installed_at"])
                ):
                    return (
                        "BLOCKED",
                        "Original precheck must precede the prescribed package-install step.",
                    )
        elif check == "P04":
            assigned = next(r for r in self.plan["resources"] if r["id"] == resource)
            same_identity = v["identity"] == assigned["identity"]
            if "client_fqdn" in o:
                if canonical_fqdn(v["host_identity"]) != canonical_fqdn(
                    o["client_fqdn"]
                ):
                    return "FAIL", "hostname -f must identify this selected NFS client."
                if stage == "storage-attach" and subcheck == "prepare":
                    budgets = [o["r16_budget"]]
                    if not historical_receipt:
                        budgets.append(self.nfs_budget(now))
                    for budget in budgets:
                        gap = capacity_gap(v["capacity"], budget)
                        if gap:
                            return ("FAIL" if budget else "BLOCKED"), gap
                if ":/" in assigned["identity"]:
                    same_identity = matching_export(
                        v["identity"], assigned["identity"]
                    ) and matching_export(v["server_export"], assigned["identity"])
            if not same_identity or v["protocol"] != assigned["protocol"]:
                return (
                    "FAIL",
                    "Observed storage identity/protocol differs from this resource binding.",
                )
            if subcheck == "prepare":
                if resource == "engine-storage" and v["capacity"] < 74:
                    return "FAIL", "Dedicated Engine storage needs at least 74 GiB."
                if (
                    resource == "engine-storage"
                    and assigned["protocol"] == "FC"
                    and not self._action("she-first-deploy")
                    and v.get("fresh") is not True
                ):
                    return (
                        "FAIL",
                        "Initial SHE FC resource must be fresh; unknown data is not permission to erase it.",
                    )
            elif not self.attached(target, resource):
                return (
                    "BLOCKED",
                    "Record the native attachment/deployment before claiming managed access.",
                )
        if o["outcome"] != "PASS":
            return o["outcome"], o["rationale"]
        return (
            "PASS",
            "Current supplied values and explicit review match this stage; not independently observed.",
        )

    def origins(self):
        found = set()

        def visit(value):
            if isinstance(value, dict):
                if value.get("origin") in ORIGINS:
                    found.add(value["origin"])
                for x in value.values():
                    visit(x)
            elif isinstance(value, list):
                for x in value:
                    visit(x)

        visit(self._data)
        return found

    def obligations(self, now: datetime | None = None):
        now = now or utcnow()
        rows = []
        for host in ("host01", "host02"):
            for r in self.plan["resources"]:
                for sub in ("prepare", "access"):
                    key = f"host-storage-complete|P04|{host}|{r['id']}|{sub}"
                    attempted = any(
                        a["snapshot_id"] == self._data["snapshots"][-1]["id"]
                        and (
                            a["stage"] == "storage-attach"
                            and a["resource"] == r["id"]
                            or r["id"] == "engine-storage"
                            and a["target"] == host
                            and a["stage"] in ("she-first-deploy", "host-enroll")
                        )
                        for a in self.actions
                    )
                    due = bool(self.attached(host, r["id"])) or attempted
                    state, reason = (
                        self.result(key, now)
                        if due
                        else (
                            "Not due yet",
                            "Mandatory after the resource's native attachment/deployment; preparation prerequisites remain required earlier.",
                        )
                    )
                    rows.append(
                        dict(
                            id=f"P04|{host}|{r['id']}|{sub}",
                            host=host,
                            resource=r["id"],
                            subcheck=sub,
                            due_event="native-attachment",
                            due=due,
                            state=state,
                            reason=reason,
                        )
                    )
        return rows

    def summary(self, now: datetime | None = None, *, legacy=False):
        now = now or utcnow()
        results = [
            (key, *self.result(key, now, legacy=legacy)) for key in self.required()
        ]
        blockers = (
            self.qualifications() + self.lifecycle_gaps() + self.dependency_gaps(now)
        )
        blockers += [
            f"Issue {i['id']}: {self.issue_state(i, now)} — {i['observed']}"
            for i in self.issues
            if self.issue_state(i, now) != "Resolved"
        ]
        blockers += [f"{k}: {s} — {r}" for k, s, r in results if s != "PASS"]
        if self.pending:
            blockers.append("Unrecorded edits prevent readiness and saving/exporting.")
        ready = bool(results) and not blockers
        origins = self.origins()
        label = STAGES[self.stage]
        if len(origins) > 1:
            ready = False
            blockers.append(
                "Mixed provenance across the entire record cannot establish real readiness."
            )
            state = "Mixed provenance — readiness not established"
        elif origins == {"synthetic"}:
            state = (
                f"Practice only — would be ready: {label}"
                if ready
                else "Practice only — readiness not established"
            )
        elif ready:
            state = f"Ready: {label} — administrator-supplied evidence"
        else:
            state = (
                "Not ready — failed checks"
                if any(x[1] == "FAIL" for x in results)
                else "Readiness not established"
            )
        obligations = self.obligations(now)
        return dict(
            state=state,
            ready=ready,
            blockers=blockers,
            results=results,
            passed=sum(x[1] == "PASS" for x in results),
            total=len(results),
            storage_complete=bool(obligations)
            and all(x["state"] == "PASS" for x in obligations),
            assessed_at=now.isoformat(),
            obligations=obligations,
        )

    def record_action(
        self,
        outcome: str,
        start: str,
        end: str,
        identity: str,
        details: str,
        origin: str,
        now: datetime | None = None,
    ):
        now = now or utcnow()
        require(
            self.stage in ACTION_TYPES,
            "This stage records observations rather than performing another native action.",
        )
        require(
            outcome in ("completed", "failed", "partial") and origin in ORIGINS,
            "Unknown action outcome/origin.",
        )
        require(
            stamp(start) <= stamp(end) <= now,
            "Action times must be ordered and not future.",
        )
        require(
            bounded_text(identity, 1000, False) and bounded_text(details, 2000, False),
            "Record actual identity and action effects.",
        )
        require(len(self.actions) < 500, "Action history limit reached.")
        review = self.summary(now)
        if outcome == "completed":
            require(
                review["ready"],
                "A completed handoff needs its current passing stage receipt; otherwise record a failed/partial action and investigate.",
            )
            require(
                all(
                    stamp(self.observations[k]["interpreted_at"]) <= stamp(start)
                    for k in self.required()
                ),
                "Stage prerequisite observations must precede the action.",
            )
        receipt = [
            self.observations[k]["id"]
            for k in self.required()
            if k in self.observations
        ]
        self.actions.append(
            dict(
                id=identifier(),
                stage=self.stage,
                target=self.target,
                resource=self.resource,
                role=self._data["role"],
                start=start,
                end=end,
                supplied_at=now.isoformat(),
                outcome=outcome,
                identity=identity,
                details=details,
                origin=origin,
                receipt=receipt,
                snapshot_id=self._data["snapshots"][-1]["id"],
            )
        )
        self.invalidate(now)

    def record_issue(
        self,
        key: str,
        expected: str,
        observed: str,
        owner: str,
        reference: str,
        origin: str,
        now: datetime | None = None,
        impact: str = "Blocks the named stage until rechecked",
    ):
        now = now or utcnow()
        require(
            sum(len(i["transitions"]) for i in self.issues) < 500,
            "Issue-transition limit reached.",
        )
        require(
            bounded_text(impact, 2000, False), "Describe impact and blocked action."
        )
        require(
            key in all_specs(self.plan) and origin in ORIGINS,
            "Issue must name a valid observation binding and origin.",
        )
        require(
            all(
                bounded_text(v, 2000, False)
                for v in (expected, observed, owner, reference)
            ),
            "Complete expected/observed/owner/reference fields.",
        )
        require(len(self.issues) < 200, "Issue limit reached.")
        issue = dict(
            id=identifier(),
            key=key,
            expected=expected,
            observed=observed,
            owner=owner,
            reference=reference,
            impact=impact,
            origin=origin,
            created_at=now.isoformat(),
            transitions=[],
        )
        self.issues.append(issue)
        self._transition(issue, "Open", "Issue recorded", "", origin, now)
        return issue["id"]

    def _transition(
        self,
        issue: dict,
        state: str,
        details: str,
        evidence: str,
        origin: str,
        now: datetime,
        attempt=None,
    ):
        require(
            sum(len(i["transitions"]) for i in self.issues) < 500,
            "Issue-transition limit reached.",
        )
        require(
            state in ISSUE_STATES
            and bounded_text(details, 2000, False)
            and origin in ORIGINS,
            "Invalid issue transition.",
        )
        issue["transitions"].append(
            dict(
                id=identifier(),
                state=state,
                details=details,
                evidence=evidence,
                origin=origin,
                at=now.isoformat(),
                snapshot_id=self._data["snapshots"][-1]["id"],
                attempt=deepcopy(attempt),
            )
        )

    def correct_issue(
        self,
        issue_id: str,
        details: str,
        origin: str,
        now: datetime | None = None,
        *,
        attempt: dict,
    ):
        issue = next((i for i in self.issues if i["id"] == issue_id), None)
        require(issue is not None, "Unknown issue.")
        now = now or utcnow()
        require(
            sum(len(i["transitions"]) for i in self.issues) <= 497,
            "Issue-transition limit reached.",
        )
        require(
            bounded_text(details, 2000, False) and origin in ORIGINS,
            "Describe correction and provenance.",
        )
        validate_attempt(attempt, now)
        for state in ("Investigating", "Correction recorded", "Awaiting recheck"):
            self._transition(
                issue,
                state,
                details,
                "",
                origin,
                now,
                attempt if state == "Correction recorded" else None,
            )
        self.invalidate(now)

    def resolve_issue(self, issue_id: str, now: datetime | None = None):
        now = now or utcnow()
        issue = next((i for i in self.issues if i["id"] == issue_id), None)
        require(issue is not None, "Unknown issue.")
        corrections = [
            t for t in issue["transitions"] if t["state"] == "Correction recorded"
        ]
        require(bool(corrections), "Record the actual correction before verification.")
        require(
            corrections[-1]["attempt"]["result"] == "successful",
            "An unsuccessful correction requires another actual correction and fresh recheck.",
        )
        o = self.observations.get(issue["key"])
        require(
            o is not None
            and self.result(issue["key"], now)[0] == "PASS"
            and stamp(o["observed_at"]) >= stamp(corrections[-1]["at"]),
            "Resolve only from fresh passing evidence for this same binding after correction.",
        )
        # Rechecking an already resolved issue must retain its original resolution
        # receipt. Freshness above still applies; repeated clicks add no transition.
        if issue["transitions"][-1]["state"] == "Resolved":
            return
        self._transition(
            issue, "Resolved", "Fresh recheck verified", o["id"], o["origin"], now
        )

    def issue_state(self, issue: dict, now: datetime | None = None):
        state = issue["transitions"][-1]["state"]
        if state == "Resolved" and self.result(issue["key"], now)[0] != "PASS":
            return "Awaiting recheck (previous resolution retained)"
        return state

    def to_dict(self):
        data = deepcopy(self._data)
        # Persist stable rule-derived obligation definitions, not time-sensitive conclusions.
        data["obligations"] = [
            {
                k: row[k]
                for k in ("id", "host", "resource", "subcheck", "due_event", "due")
            }
            for row in self.obligations()
        ]
        return data


def synthetic_preparation(
    topology: str, now: datetime | None = None, protocol: str = "NFS"
) -> PreparationSession:
    """An explicit synthetic OL8 example; no unresolved OL9-order bypass."""
    now = now or utcnow()
    a = synthetic_session(topology, now)
    for t in a.plan["targets"]:
        t.update(os_major="8", kernel="UEK R7")
    a.plan["profile"].update(guest_os="8")
    if topology == "she":
        a.plan["profile"]["appliance_build"] = "synthetic-OL8-appliance"
    require(protocol in ("NFS", "iSCSI", "FC"), "Unknown practice protocol.")
    for r in a.plan["resources"]:
        r["protocol"] = protocol
        if protocol == "iSCSI":
            r["target"] = "iqn.2026-11.test.example:" + r["id"]
    for o in a.observations.values():
        o["binding"]["plan"] = deepcopy(a.plan)
        if "fresh_lun" in o["values"]:
            o["values"]["fresh_lun"] = "yes"
        if "os_version" in o["values"]:
            o["values"].update(os_version="8.10", kernel="UEK R7")
    s = PreparationSession.from_a(a, now=now)
    for target, p in s.profiles.items():
        p.update(
            os_version="8.10",
            kernel="5.15.0-synthetic.el8uek.x86_64",
            packages=[
                dict(
                    name=(
                        "ovirt-engine"
                        if target == "engine"
                        else "oracle-ovirt-release-45-el8"
                    ),
                    epoch=0,
                    version="4.5.5",
                    release="1.71",
                    architecture="x86_64",
                    source="synthetic-qualified-content",
                )
            ],
            repositories=["synthetic-qualified-content"],
            qualification="Synthetic practice qualification only",
            content_route="synthetic public yum",
            security="standard",
            selinux="enforcing",
            firewall="enabled",
            paths="Synthetic path evidence",
            services=[dict(name="firewalld", expected="active")],
            guest_os="8.10",
            guest_build="4.5.5-1.71",
            appliance="synthetic-OL8-appliance",
            guest_cpu=4,
            guest_ram=16,
            guest_disk=50,
        )
    s._snapshot(now)
    fill_synthetic_stage(s, now)
    return s


def fill_synthetic_stage(s: PreparationSession, now: datetime):
    """Populate practice fields only; exported provenance remains synthetic throughout."""
    require(
        s.origins() <= {"synthetic"},
        "Synthetic examples cannot modify a real/mixed record.",
    )
    # A synthetic fixture explicitly observes current dependencies at the supplied clock.
    for o in s._data["current_a"]["observations"].values():
        o.update(
            observed_at=now.isoformat(),
            supplied_at=now.isoformat(),
            interpreted_at=now.isoformat(),
        )
    for key, fields in s.required().items():
        stage, check, target, rid, sub = key.split("|")
        p = s.profiles[target]
        values = {}
        for f in fields:
            values[f.name] = {
                "bool": True,
                "int": 100,
                "time": (now - timedelta(minutes=1)).isoformat(),
                "lines": ["synthetic-qualified-content"],
                "packages": deepcopy(p["packages"]),
                "services": [
                    dict(name=x["name"], expected=x["expected"], observed=x["expected"])
                    for x in p["services"]
                ],
                "findings": [
                    dict(
                        category="configuration",
                        severity="PASS",
                        observed="Synthetic checks passed",
                        disposition="Synthetic original receipt",
                    )
                ],
            }.get(f.kind, "Synthetic " + f.label)
        if check == "P01":
            values.update(
                os_version=p["os_version"],
                architecture=p["architecture"],
                running_kernel=p["kernel"],
                installed_kernel=p["kernel"],
                modules=p["modules"],
                installed_at=(now - timedelta(seconds=30)).isoformat(),
                boot_at=(now - timedelta(seconds=10)).isoformat(),
            )
            if "engine_install_state" in values:
                values["engine_install_state"] = "installed"
            if "kernel_prepared_at" in values:
                values.update(
                    kernel_prepared_at=(now - timedelta(minutes=3)).isoformat(),
                    boot_at=(now - timedelta(minutes=2)).isoformat(),
                )
            if s.plan["topology"] == "she" and stage in (
                "storage-attach",
                "host-storage-complete",
            ):
                prior_stage = (
                    "she-first-deploy" if target == "host01" else "host-enroll"
                )
                enrolled = s.observations.get(f"{prior_stage}|P01|{target}||software")
                if enrolled:
                    for name in (
                        "kernel_prepared_at",
                        "boot_at",
                        "installed_at",
                        "boot_id",
                    ):
                        if name in values and name in enrolled["values"]:
                            values[name] = enrolled["values"][name]
            previous = s.observations.get(key)
            if previous:
                for field in ("installed_at", "boot_at", "kernel_prepared_at"):
                    if field in previous["values"]:
                        values[field] = previous["values"][field]
            if stage == "she-first-deploy":
                values.update(
                    {
                        k: p[k]
                        for k in (
                            "guest_os",
                            "guest_build",
                            "appliance",
                            "guest_cpu",
                            "guest_ram",
                            "guest_disk",
                        )
                    }
                )
        if check == "P02":
            values.update(security="standard", selinux="enforcing", firewall="enabled")
            if "engine_domain" in values:
                values["engine_domain"] = next(
                    r["identity"]
                    for r in s.plan["resources"]
                    if r["id"] == "engine-storage"
                )
            values.update(
                {
                    k: v
                    for k, v in {
                        "uid": 36,
                        "gid": 36,
                        "engine_fqdn": next(
                            t["fqdn"]
                            for t in s.plan["targets"]
                            if t["id"] in ("engine", "engine-vm")
                        ),
                        "engine_build": "4.5.5-1.71",
                        "compatibility": "4.7",
                    }.items()
                    if k in values
                }
            )
        if check == "P03":
            earlier = next(
                (
                    o
                    for o in [*s.history, *s.observations.values()]
                    if o["key"].split("|")[1:3] == ["P03", target]
                    and not o["values"]["receipt_id"]
                ),
                None,
            )
            values.update(exit_status=0, receipt_id="")
            if earlier:
                values.update(
                    {
                        k: deepcopy(earlier["values"][k])
                        for k in (
                            "run_start",
                            "run_end",
                            "tool",
                            "invocation",
                            "findings",
                            "exit_status",
                        )
                    }
                )
                values["receipt_id"] = earlier["id"]
        if check == "P04":
            r = next(r for r in s.plan["resources"] if r["id"] == rid)
            values.update(identity=r["identity"], protocol=r["protocol"])
            if storage_client(s.plan, key) is not None or (
                rid == "vm-data" and vm_data_nfs(s.plan)
            ):
                values["host_identity"] = next(
                    t["fqdn"] for t in s.plan["targets"] if t["id"] == target
                )
                if ":/" in r["identity"]:
                    values["server_export"] = r["identity"]
                if rid == "engine-storage" and sub == "access":
                    values["domain"] = "sample-engine-domain"
        # Repeated fixture recollection uses unchanged facts where possible.
        previous = s.observations.get(key)
        if previous and previous["values"] != values:
            s.history.append(s.observations.pop(key))
        s.submit(
            key,
            values,
            now.isoformat(),
            "synthetic",
            "PASS",
            "Synthetic reviewer",
            "Synthetic supplied evidence; no target inspected",
            now=now,
        )
