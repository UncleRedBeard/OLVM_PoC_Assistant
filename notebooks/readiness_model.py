"""Local Checkpoint A evidence model. Evaluates supplied data, never target systems."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from html import escape
import json
import ipaddress
from pathlib import Path
import re

from poc_workbook import STYLE, architecture, write_new
from readiness_catalog import CHECKS, SOURCES

MAX_BYTES = 4 * 1024 * 1024
MAX_HISTORY = 1000
KERNELS = ("unknown", "UEK R6", "UEK R7", "UEK R8", "RHCK")
ORIGINS = ("synthetic", "administrator-supplied")


def canonical_fqdn(value: str) -> str:
    """DNS names are case-insensitive and permit one terminal root dot."""
    return value.removesuffix(".").lower()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def stamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError):
        raise ValueError(
            "Use an ISO date/time with timezone, for example 2026-11-18T12:00:00-06:00."
        ) from None


def text(value: object, limit: int = 2000) -> bool:
    return isinstance(value, str) and len(value) <= limit and "\x00" not in value


def shape(value: object, keys: set[str]) -> bool:
    return isinstance(value, dict) and set(value) == keys


def empty_plan(topology: str = "") -> dict:
    ids = (
        ["engine", "host01", "host02"]
        if topology == "standalone"
        else (["host01", "host02", "engine-vm"] if topology == "she" else [])
    )
    return {
        "topology": topology,
        "targets": [
            {
                "id": i,
                "inventory_id": "",
                "fqdn": "",
                "os_major": "unknown",
                "kernel": "unknown",
            }
            for i in ids
        ],
        "profile": {
            "engine_build": "",
            "cluster": "",
            "guest_os": "unknown",
            "appliance_build": "",
            "qualification": "",
            "security": "unknown",
        },
        "resources": [
            {"id": i, "identity": "", "protocol": "unknown", "target": ""}
            for i in (
                ["vm-data", "engine-storage"]
                if topology == "she"
                else ["vm-data"] if topology else []
            )
        ],
    }


def validate_plan(plan: object) -> None:
    if not shape(plan, {"topology", "targets", "profile", "resources"}) or plan[
        "topology"
    ] not in ("", "standalone", "she"):
        raise ValueError("Unknown or malformed deployment plan.")
    template = empty_plan(plan["topology"])
    if not isinstance(plan["targets"], list) or [
        x.get("id") if isinstance(x, dict) else None for x in plan["targets"]
    ] != [x["id"] for x in template["targets"]]:
        raise ValueError(
            "Targets must uniquely match the selected topology and role order."
        )
    for target in plan["targets"]:
        if not shape(
            target, {"id", "inventory_id", "fqdn", "os_major", "kernel"}
        ) or not all(text(v, 253) for v in target.values()):
            raise ValueError("Invalid target identity fields.")
        if (
            target["os_major"] not in ("unknown", "8", "9")
            or target["kernel"] not in KERNELS
        ):
            raise ValueError("Unknown planned OS/kernel.")
        fqdn = target["fqdn"]
        if fqdn:
            labels = canonical_fqdn(fqdn).split(".")
            try:
                ipaddress.ip_address(canonical_fqdn(fqdn))
                is_ip = True
            except ValueError:
                is_ip = False
            if (
                is_ip
                or len(labels) < 2
                or any(
                    not re.fullmatch(
                        r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label
                    )
                    for label in labels
                )
            ):
                raise ValueError(
                    "Use a fully qualified hostname with valid DNS labels, not an IP address or URL."
                )
    for name in ("inventory_id", "fqdn"):
        normalize = canonical_fqdn if name == "fqdn" else str.lower
        values = [normalize(t[name]) for t in plan["targets"] if t[name]]
        if len(values) != len(set(values)):
            raise ValueError("Target identities must be unique.")
    profile = plan["profile"]
    if not shape(profile, set(template["profile"])) or not all(
        text(v, 1000) for v in profile.values()
    ):
        raise ValueError("Invalid profile fields.")
    if profile["guest_os"] not in ("unknown", "8", "9") or profile["security"] not in (
        "unknown",
        "standard",
        "FIPS",
    ):
        raise ValueError("Unknown security/guest profile.")
    if not isinstance(plan["resources"], list) or len(plan["resources"]) != len(
        template["resources"]
    ):
        raise ValueError("Invalid storage resource set.")
    for resource, expected in zip(plan["resources"], template["resources"]):
        if (
            not shape(resource, set(expected))
            or resource["id"] != expected["id"]
            or not all(text(v, 1000) for v in resource.values())
        ):
            raise ValueError("Invalid storage binding.")
        if resource["protocol"] not in ("unknown", "NFS", "iSCSI", "FC"):
            raise ValueError("Unknown storage protocol.")


def bindings(plan: dict) -> list[str]:
    if not plan["topology"]:
        return []
    existing = [t["id"] for t in plan["targets"] if t["id"] != "engine-vm"]
    hosts = ["host01", "host02"]
    result = []
    for i in range(1, 24):
        check = f"R{i:02}"
        if i <= 2:
            pairs = [("plan", "")]
        elif i in (6,):
            pairs = [(t, "") for t in hosts]
        elif i <= 15:
            pairs = [(t, "") for t in existing]
        elif i == 16:
            pairs = [("plan", "vm-data")]
        elif i <= 19:
            pairs = [(t, r["id"]) for t in hosts for r in plan["resources"]]
        elif plan["topology"] != "she":
            pairs = []
        elif i in (20, 21):
            pairs = [("engine-vm", "")]
        elif i == 22:
            pairs = [(t, "engine-storage") for t in hosts]
        else:
            pairs = [("host01", "")]
        result.extend(f"{check}|{t}|{r}" for t, r in pairs)
    return result


def profile_issues(plan: dict) -> list[str]:
    issues = []
    if not plan["topology"]:
        return ["Choose a topology."]
    p = plan["profile"]
    for target in plan["targets"]:
        if not target["inventory_id"] or "." not in target["fqdn"]:
            issues.append(f"{target['id']}: confirm a unique inventory ID and FQDN.")
        if target["os_major"] == "unknown" or (
            target["id"] != "engine-vm" and target["kernel"] == "unknown"
        ):
            issues.append(f"{target['id']}: select the planned OS/kernel.")
        if (
            target["id"] != "engine-vm"
            and target["os_major"] == "9"
            and target["kernel"] != "UEK R8"
        ):
            issues.append(
                f"{target['id']}: OL9 requires UEK R8 in the inspected role requirements."
            )
        if target["os_major"] == "8" and target["kernel"] == "UEK R8":
            issues.append(f"{target['id']}: OL8 UEK R8 remains unresolved (S02/S05).")
    if not p["qualification"]:
        issues.append("Exact role/build profile qualification reference is required.")
    if p["security"] == "unknown":
        issues.append("Security profile is unresolved.")
    # Recognize only the documented package family; unknown suffixes need qualification.
    version = re.fullmatch(
        r"(?:ovirt-engine-)?4\.5\.5-1\.(\d+)(?:\.el([89]))?", p["engine_build"]
    )
    if not version:
        issues.append(
            "Engine build is unrecognized; qualify the exact 4.5.5-1.build package family."
        )
    else:
        threshold = (
            71
            if plan["topology"] == "standalone"
            and plan["targets"][0]["os_major"] == "9"
            else 65
        )
        if (
            any(t["os_major"] == "9" for t in plan["targets"])
            and int(version[1]) < threshold
        ):
            issues.append(
                f"Engine build is below the documented OL9 role threshold 1.{threshold}."
            )
        engine_os = next(
            t["os_major"] for t in plan["targets"] if t["id"] in ("engine", "engine-vm")
        )
        if version[2] and version[2] != engine_os:
            issues.append("Engine package OS suffix conflicts with planned Engine OS.")
    if (
        any(t["os_major"] == "9" for t in plan["targets"] if t["id"].startswith("host"))
        and p["cluster"] != "4.7"
    ):
        issues.append(
            "OL9 hosts require the qualified cluster compatibility 4.7 profile."
        )
    if p["security"] == "FIPS" and any(
        t["os_major"] == "9"
        for t in plan["targets"]
        if t["id"] in ("engine", "engine-vm")
    ):
        issues.append("OL9 Engine FIPS issue remains unresolved (S16).")
    if plan["topology"] == "she":
        majors = {t["os_major"] for t in plan["targets"]}
        if len(majors) != 1 or p["guest_os"] not in majors:
            issues.append(
                "Mixed SHE host/guest OS guidance remains unresolved (S06/S07)."
            )
        if not p["appliance_build"]:
            issues.append("Exact appliance build and guest qualification are missing.")
    for resource in plan["resources"]:
        if not resource["identity"] or resource["protocol"] == "unknown":
            issues.append(
                f"{resource['id']}: identify the prepared resource and protocol."
            )
        if resource["protocol"] == "iSCSI" and not resource["target"]:
            issues.append(f"{resource['id']}: iSCSI target identity is missing.")
    if len(plan["resources"]) == 2:
        a, b = plan["resources"]
        if a["identity"] == b["identity"]:
            issues.append("SHE Engine and VM-data resources must be distinct.")
        if a["protocol"] == b["protocol"] == "iSCSI" and a["target"] == b["target"]:
            issues.append("SHE Engine requires a separate iSCSI target.")
    return issues


def validate_observation(key: str, obs: object) -> None:
    keys = {
        "check",
        "target",
        "resource",
        "revision",
        "cycle_id",
        "observed_at",
        "supplied_at",
        "interpreted_at",
        "origin",
        "values",
        "outcome",
        "reviewer",
        "rationale",
        "binding",
    }
    if (
        not shape(obs, keys)
        or key != f"{obs['check']}|{obs['target']}|{obs['resource']}"
    ):
        raise ValueError("Observation identity does not match its key.")
    if not all(text(obs[k], 100) for k in ("check", "target", "resource")):
        raise ValueError("Check, target and resource identities must be text.")
    if not shape(obs["binding"], {"plan", "source_review_date"}):
        raise ValueError("Missing immutable plan/source binding.")
    validate_plan(obs["binding"]["plan"])
    if obs["binding"]["source_review_date"] != "2026-11-18" or key not in bindings(
        obs["binding"]["plan"]
    ):
        raise ValueError(
            "Observation does not belong to its captured plan/source revision."
        )
    if not all(text(obs[k], 100) for k in ("check", "target", "resource")):
        raise ValueError("Check, target and resource identities must be text.")
    if (
        obs["check"] not in CHECKS
        or obs["target"] not in ("plan", "engine", "engine-vm", "host01", "host02")
        or obs["resource"] not in ("", "vm-data", "engine-storage")
    ):
        raise ValueError("Unknown check/target/resource binding.")
    if type(obs["revision"]) is not int or not 1 <= obs["revision"] <= 1000000:
        raise ValueError("Invalid evidence revision.")
    for name in (
        "cycle_id",
        "observed_at",
        "supplied_at",
        "interpreted_at",
        "origin",
        "outcome",
        "reviewer",
        "rationale",
    ):
        if not text(obs[name]):
            raise ValueError("Invalid observation text.")
    if obs["origin"] not in ORIGINS or obs["outcome"] not in (
        "PASS",
        "FAIL",
        "BLOCKED",
    ):
        raise ValueError("Unknown origin or manual review outcome.")
    for name in ("observed_at", "supplied_at", "interpreted_at"):
        stamp(obs[name])
    fields = CHECKS[obs["check"]]["fields"]
    if not shape(obs["values"], {f[0] for f in fields}) or not all(
        text(v) for v in obs["values"].values()
    ):
        raise ValueError("Observed fields do not match the check or exceed limits.")
    for name, _, kind in fields:
        value = obs["values"][name]
        choices = {
            "bool": ("unknown", "yes", "no"),
            "bool_optional": ("unknown", "yes", "no"),
            "kernel": KERNELS,
            "vendor": ("unknown", "Intel", "AMD"),
        }
        if kind in choices and value not in choices[kind]:
            raise ValueError(f"Unrecognized value for {name}.")


@dataclass
class Session:
    plan: dict = field(default_factory=empty_plan)
    revision: int = 1
    cycle: dict = field(default_factory=lambda: {"id": "", "start": "", "expiry": ""})
    observations: dict = field(default_factory=dict)
    history: list = field(default_factory=list)
    invalidated_at: str = ""
    needs_new_cycle: bool = False
    pending_keys: set[str] = field(default_factory=set, repr=False)
    _reopened_at: datetime | None = field(default=None, init=False, repr=False)

    def configure(self, plan: dict, now: datetime | None = None) -> None:
        validate_plan(plan)
        if plan != self.plan:
            self.plan = deepcopy(plan)
            self.revision += 1
            self.invalidated_at = (now or utcnow()).isoformat()

    def begin_cycle(self, name: str, start: datetime, expiry: datetime) -> None:
        if (
            not text(name, 100)
            or not name.strip()
            or start.tzinfo is None
            or expiry.tzinfo is None
            or expiry <= start
        ):
            raise ValueError(
                "Name the cycle and supply timezone-aware start/expiry, with expiry after start."
            )
        if self.needs_new_cycle and start < (
            self._reopened_at or stamp(self.invalidated_at)
        ):
            raise ValueError(
                "A reopened record requires a new cycle starting at or after it was reopened."
            )
        cycle = {"id": name, "start": start.isoformat(), "expiry": expiry.isoformat()}
        if self.needs_new_cycle or cycle != self.cycle:
            self.revision += 1
            self.cycle = cycle
            self.needs_new_cycle = False

    def bindings(self) -> list[str]:
        return bindings(self.plan)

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
    ) -> None:
        now = now or utcnow()
        if key not in self.bindings():
            raise ValueError(
                "This check/target/resource is not applicable to the active plan."
            )
        check, target, resource = key.split("|")
        previous = self.observations.get(key)
        changed_facts = previous is not None and (
            previous["values"] != values or previous["origin"] != origin
        )
        next_revision = self.revision + int(changed_facts)
        obs = dict(
            check=check,
            target=target,
            resource=resource,
            revision=next_revision,
            cycle_id=self.cycle["id"],
            observed_at=observed_at,
            supplied_at=now.isoformat(),
            interpreted_at=now.isoformat(),
            origin=origin,
            values=deepcopy(values),
            outcome=outcome,
            reviewer=reviewer,
            rationale=rationale,
            binding={"plan": deepcopy(self.plan), "source_review_date": "2026-11-18"},
        )
        validate_observation(key, obs)
        if key in self.observations:
            if len(self.history) >= MAX_HISTORY:
                raise ValueError(
                    "History limit reached; preserve this record and begin a separate record."
                )
            self.history.append(deepcopy(self.observations[key]))
        # Conservative dependency map: changed observed facts invalidate the
        # entire checkpoint. Unchanged recollection does not invalidate peers.
        self.revision = next_revision
        if changed_facts:
            boundary = stamp(observed_at)
            if self.invalidated_at:
                boundary = max(boundary, stamp(self.invalidated_at))
            self.invalidated_at = boundary.isoformat()
        self.observations[key] = obs

    def result(self, key: str, now: datetime | None = None) -> tuple[str, str]:
        now = now or utcnow()
        if key not in self.bindings():
            return "NOT APPLICABLE", "Excluded by the selected topology/role."
        obs = self.observations.get(key)
        if obs is None:
            return "NOT TESTED", "No observation supplied for this target and resource."
        if key in self.pending_keys:
            return (
                "STALE",
                "Unrecorded form edits require recording or explicit discard.",
            )
        if self.needs_new_cycle:
            return (
                "STALE",
                "Reopened record requires a new verification cycle and current observations.",
            )
        if (
            obs["revision"] != self.revision
            or obs["cycle_id"] != self.cycle["id"]
            or obs["binding"]["plan"] != self.plan
        ):
            return (
                "STALE",
                "Plan, configuration, cycle or reopened record requires new observations.",
            )
        try:
            start, expiry, observed = (
                stamp(self.cycle["start"]),
                stamp(self.cycle["expiry"]),
                stamp(obs["observed_at"]),
            )
            supplied, interpreted = stamp(obs["supplied_at"]), stamp(
                obs["interpreted_at"]
            )
        except ValueError:
            return (
                "BLOCKED",
                "A named verification cycle and timezone-aware observation times are required.",
            )
        if (
            not self.cycle["id"]
            or start > now
            or expiry <= start
            or observed > now
            or supplied > now
            or interpreted > now
            or observed > supplied
        ):
            return (
                "BLOCKED",
                "Future or inconsistent cycle/observation times cannot establish readiness.",
            )
        if self.invalidated_at and observed < stamp(self.invalidated_at):
            return (
                "STALE",
                "Observation predates the configuration/evidence-change or reopen boundary.",
            )
        if now >= expiry or observed < start or observed >= expiry:
            return "STALE", "Observation is outside the active verification window."
        if not obs["reviewer"].strip() or not obs["rationale"].strip():
            return "BLOCKED", "Record the manual reviewer and evidence-based rationale."
        v = obs["values"]
        check = obs["check"]
        numbers = {}
        for name, label, kind in CHECKS[check]["fields"]:
            value = v[name]
            optional = kind == "bool_optional" and (
                (name == "ipv6" and obs["target"] != "engine")
                or (
                    name == "fresh_lun"
                    and next(
                        r for r in self.plan["resources"] if r["id"] == "engine-storage"
                    )["protocol"]
                    != "FC"
                )
            )
            if optional:
                continue  # Explicitly not applicable to this role/protocol.
            if not value.strip() or value == "unknown":
                return "BLOCKED", f"Missing or unknown observation: {label}."
            if kind == "bool" and value != "yes":
                return "FAIL", f"Observed mismatch: {label}."
            if kind == "number":
                try:
                    number = Decimal(value)
                    if not number.is_finite() or number < 0:
                        raise InvalidOperation
                    numbers[name] = number
                except InvalidOperation:
                    return (
                        "BLOCKED",
                        f"Use a finite nonnegative observed number for {label}.",
                    )
        target = next(
            (t for t in self.plan["targets"] if t["id"] == obs["target"]), None
        )
        if check in ("R01", "R02"):
            issues = profile_issues(self.plan)
            if issues:
                return "BLOCKED", "; ".join(issues)
        if check == "R05":
            if v["architecture"] != "x86_64":
                return (
                    "FAIL",
                    "Observed architecture differs from this qualified x86_64 profile (S01/S02); qualify another profile before proceeding.",
                )
            match = re.fullmatch(r"([89])\.(\d+)", v["os_version"])
            if v["distro"] != "ol" or not match:
                return (
                    "FAIL",
                    "Observed identity does not satisfy an Oracle Linux 8/9 role release.",
                )
            major, minor = int(match[1]), int(match[2])
            minimum = (
                7 if target["id"] == "engine" and major == 9 else 6 if major == 9 else 8
            )
            if minor < minimum:
                return (
                    "FAIL",
                    f"This role requires OL{major}.{minimum} or later in that major.",
                )
            if str(major) != target["os_major"] or v["kernel"] != target["kernel"]:
                return (
                    "FAIL",
                    "Observed release/kernel differs from the qualified plan.",
                )
            if major == 8 and v["kernel"] == "UEK R8":
                return "BLOCKED", "OL8 UEK R8 source conflict requires qualification."
            if major == 9 and v["kernel"] != "UEK R8":
                return "FAIL", "OL9 role requires UEK R8."
        if check == "R06":
            peer = self.observations.get(
                f"R06|{'host02' if obs['target']=='host01' else 'host01'}|"
            )
            if (
                peer
                and peer["revision"] == self.revision
                and peer["values"]["cpu_vendor"] != v["cpu_vendor"]
            ):
                return "FAIL", "The two hosts have different CPU vendors."
        if check == "R07":
            engine = obs["target"] == "engine"
            floors = {
                "cores": 2,
                "ram_gib": 4 if engine else 2,
                "disk_gib": 25 if engine else 60,
                "nic_gbps": 1,
            }
            if (
                any(numbers[k] < n for k, n in floors.items())
                or numbers["required_ram_gib"] <= 0
                or numbers["required_disk_gib"] <= 0
                or numbers["ram_gib"] < numbers["required_ram_gib"]
                or numbers["disk_gib"] < numbers["required_disk_gib"]
            ):
                return (
                    "FAIL",
                    "Observed resources do not satisfy the documented floor and chosen workload budget.",
                )
        if check in ("R09", "R21") and canonical_fqdn(v["fqdn"]) != canonical_fqdn(
            target["fqdn"]
        ):
            return "FAIL", "Observed/reserved FQDN differs from the bound target."
        if check == "R13":
            if (v["fips"] == "yes") != (self.plan["profile"]["security"] == "FIPS"):
                return (
                    "FAIL",
                    "Observed FIPS state differs from the selected security profile.",
                )
            if obs["target"] == "engine" and v["ipv6"] != "yes":
                return "FAIL", "Manager IPv6 must remain enabled."
        if check == "R16" and (
            numbers["required_gib"] <= 0
            or numbers["capacity_gib"] < numbers["required_gib"]
        ):
            return "FAIL", "Assigned VM-data capacity is below the chosen budget."
        if check == "R22":
            resource = next(
                r for r in self.plan["resources"] if r["id"] == "engine-storage"
            )
            if numbers["capacity_gib"] < 74:
                return "FAIL", "Dedicated Engine storage requires at least 74 GB."
            if resource["protocol"] == "FC" and v["fresh_lun"] != "yes":
                return "FAIL", "SHE FC requires a LUN without existing data."
        if check == "R23" and numbers["free_gib"] < 5:
            return "FAIL", "Appliance extraction requires at least 5 GB available."
        if obs["outcome"] != "PASS":
            return obs["outcome"], obs["rationale"]
        return (
            "PASS",
            "Supplied observations and explicit manual review satisfy this check; not independently observed.",
        )

    def summary(self, now: datetime | None = None) -> dict:
        now = now or utcnow()
        results = [(key, *self.result(key, now)) for key in self.bindings()]
        gaps = [r for r in results if r[1] != "PASS"]
        origins = {o["origin"] for o in self.observations.values()} | {
            o["origin"] for o in self.history
        }
        issues = profile_issues(self.plan)
        ready = bool(results) and not gaps and not issues
        if len(origins) > 1:
            state = "Mixed provenance — readiness not established"
        elif origins == {"synthetic"}:
            state = (
                "Practice only — would be ready for native preparation"
                if ready
                else "Practice only — readiness not established"
            )
        elif ready:
            state = "Ready for native preparation — administrator-supplied evidence"
        else:
            state = (
                "Not ready — failed checks"
                if any(r[1] == "FAIL" for r in results)
                else "Readiness not established"
            )
        return dict(
            state=state,
            gaps=gaps,
            issues=issues,
            passed=len(results) - len(gaps),
            total=len(results),
            assessed_at=now.isoformat(),
        )

    def to_dict(self) -> dict:
        return deepcopy(
            dict(
                schema=2,
                plan=self.plan,
                revision=self.revision,
                cycle=self.cycle,
                observations=self.observations,
                history=self.history,
                invalidated_at=self.invalidated_at,
                needs_new_cycle=self.needs_new_cycle,
            )
        )

    @classmethod
    def from_dict(
        cls, data: object, now: datetime | None = None, *, reopen: bool = True
    ) -> Session:
        if (
            not shape(
                data,
                {
                    "schema",
                    "plan",
                    "revision",
                    "cycle",
                    "observations",
                    "history",
                    "invalidated_at",
                    "needs_new_cycle",
                },
            )
            or type(data["schema"]) is not int
            or data["schema"] != 2
        ):
            raise ValueError(
                "Select a schema 2 readiness record; legacy records are historical only."
            )
        if (
            not text(data["invalidated_at"], 100)
            or type(data["needs_new_cycle"]) is not bool
        ):
            raise ValueError("Invalid freshness boundary.")
        if data["invalidated_at"]:
            stamp(data["invalidated_at"])
        validate_plan(data["plan"])
        if type(data["revision"]) is not int or not 1 <= data["revision"] < 1000000:
            raise ValueError("Invalid configuration revision.")
        cycle = data["cycle"]
        if not shape(cycle, {"id", "start", "expiry"}) or not all(
            text(v, 100) for v in cycle.values()
        ):
            raise ValueError("Invalid verification cycle.")
        if any(cycle.values()):
            if not cycle["id"] or stamp(cycle["expiry"]) <= stamp(cycle["start"]):
                raise ValueError("Invalid cycle interval.")
        obs = data["observations"]
        history = data["history"]
        if (
            not isinstance(obs, dict)
            or len(obs) > 200
            or not isinstance(history, list)
            or len(history) > MAX_HISTORY
        ):
            raise ValueError("Evidence collection exceeds its bounded schema.")
        for key, value in obs.items():
            validate_observation(key, value)
            if value["revision"] > data["revision"]:
                raise ValueError("Observation revision exceeds the plan revision.")
            if value["revision"] == data["revision"] and (
                key not in bindings(data["plan"])
                or value["binding"]["plan"] != data["plan"]
            ):
                raise ValueError("Observation belongs to a different plan.")
        for value in history:
            if not isinstance(value, dict):
                raise ValueError("Invalid history entry.")
            validate_observation(
                f"{value.get('check')}|{value.get('target')}|{value.get('resource')}",
                value,
            )
        result = cls(
            **deepcopy(
                {
                    k: data[k]
                    for k in (
                        "plan",
                        "revision",
                        "cycle",
                        "observations",
                        "history",
                        "invalidated_at",
                        "needs_new_cycle",
                    )
                }
            )
        )
        if reopen:
            result.revision += 1
            result._reopened_at = now or utcnow()
            result.invalidated_at = result._reopened_at.isoformat()
            result.needs_new_cycle = True
        return result


def save_session(session: Session, directory: Path) -> Path:
    data = session.to_dict()
    Session.from_dict(data)
    content = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    if len(content.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Record exceeds 4 MiB; preserve a smaller bounded record.")
    return write_new(directory, "json", content)


def unique_object(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field.")
        result[key] = value
    return result


def read_payload(path: Path) -> object:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("Select a regular JSON record no larger than 4 MiB.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Record exceeds 4 MiB.")
    try:
        return json.loads(
            raw,
            object_pairs_hook=unique_object,
            parse_constant=lambda _: (_ for _ in ()).throw(
                ValueError("Nonfinite JSON number.")
            ),
        )
    except (RecursionError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("Malformed JSON record.") from error


def load_session(path: Path, now: datetime | None = None) -> Session:
    return Session.from_dict(read_payload(path), now)


def report_html(session: Session, now: datetime | None = None) -> str:
    """Human-readable static review; raw audit history is secondary and escaped."""
    now = now or utcnow()
    summary = session.summary(now)
    esc = lambda x: escape(str(x))

    def table(items):
        return (
            "<table>"
            + "".join(f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in items)
            + "</table>"
        )

    plan = session.plan
    body = [
        f'<h2>{esc(summary["state"])}</h2>',
        "<p>Checkpoint A: readiness for native preparation. Administrator-supplied observations and manual review; no target actions performed by this notebook.</p>",
        table(
            [
                ("Assessed at", summary["assessed_at"]),
                ("Verification cycle", session.cycle["id"] or "Unset"),
                ("Cycle start", session.cycle["start"] or "Unset"),
                ("Cycle expiry", session.cycle["expiry"] or "Unset"),
                (
                    "Progress",
                    f"{summary['passed']}/{summary['total']} applicable observations pass",
                ),
            ]
        ),
        "<p>Saved conclusions are historical. Reopen requires a new cycle and current observations.</p>",
        architecture(plan["topology"]),
        "<h2>Planned deployment</h2>",
    ]
    for target in plan["targets"]:
        body += [
            f'<h3>{esc(target["id"])}</h3>',
            table(
                [
                    ("Inventory ID", target["inventory_id"]),
                    ("FQDN", target["fqdn"]),
                    ("Oracle Linux major", target["os_major"]),
                    ("Kernel", target["kernel"]),
                ]
            ),
        ]
    body += [
        "<h3>Software qualification</h3>",
        table(
            [
                (k.replace("_", " ").title(), v or "Unset")
                for k, v in plan["profile"].items()
            ]
        ),
    ]
    for resource in plan["resources"]:
        body += [
            f'<h3>{esc(resource["id"])}</h3>',
            table([(k.title(), v or "Not selected") for k, v in resource.items()]),
        ]
    body += [
        "<h2>R24 · Readiness and blockers</h2>",
        "".join(f"<p>{esc(i)}</p>" for i in summary["issues"]),
    ]
    if summary["gaps"]:
        body += [
            table(
                [
                    (key + " · " + status, reason)
                    for key, status, reason in summary["gaps"]
                ]
            )
        ]
    else:
        body += [
            "<p>No unresolved applicable observations in this assessment. Synthetic evidence remains Practice only.</p>"
        ]
    if plan["topology"] == "standalone":
        body += ["<p>R20–R23: NOT APPLICABLE — standalone topology.</p>"]
    body += [
        "<h2>Evidence by check and target</h2><p>Expand a check for observations, collection time and correction guidance.</p>"
    ]
    for key in session.bindings():
        check = CHECKS[key[:3]]
        status, reason = session.result(key, now)
        obs = session.observations.get(key)
        body += [
            f'<details><summary>{esc(key)} · {esc(check["title"])} · <b>{esc(status)}</b></summary>',
            f'<p>{esc(reason)}</p><p><b>Expected:</b> {esc(check["expected"])}</p>',
        ]
        if obs:
            bound = next(
                (
                    t
                    for t in obs["binding"]["plan"]["targets"]
                    if t["id"] == obs["target"]
                ),
                None,
            )
            body += [
                table(
                    [
                        (
                            "Observed target binding",
                            (
                                f"{bound['inventory_id']} / {bound['fqdn']}"
                                if bound
                                else obs["target"]
                            ),
                        ),
                        ("Origin", obs["origin"]),
                        ("Observed at", obs["observed_at"]),
                        ("Supplied at", obs["supplied_at"]),
                        ("Interpreted at", obs["interpreted_at"]),
                        ("Manual reviewer", obs["reviewer"]),
                        ("Manual conclusion", obs["outcome"]),
                        ("Rationale / issue", obs["rationale"]),
                    ]
                ),
                table(
                    [(label, obs["values"][name]) for name, label, _ in check["fields"]]
                ),
            ]
        else:
            body += ["<p>No evidence supplied for this binding.</p>"]
        body += [
            f'<p><b>Correction and recheck:</b> {esc(check["correction"])}</p></details>'
        ]
    body += [
        "<h2>Later steps — Not due yet</h2><ul>"
        + "".join("<li>" + esc(x) + "</li>" for x in future_checks(plan))
        + "</ul>",
        "<details><summary>Audit history and immutable binding snapshots</summary><pre>"
        + esc(
            json.dumps(
                {
                    "history": session.history,
                    "bindings": {
                        k: o["binding"] for k, o in session.observations.items()
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        + "</pre></details>",
        "<p>Source baseline: Oracle documentation inspected 18 November 2026. Source/build qualifications remain open where noted. A readiness record is not deployment acceptance.</p>",
    ]
    body += [
        "<h2>Primary sources · reviewed 18 November 2026</h2><ul>"
        + "".join(
            f'<li><a href="{escape(url, quote=True)}">{esc(sid)} · {esc(url)}</a></li>'
            for sid, url in SOURCES.items()
        )
        + "</ul>"
    ]
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>OLVM Checkpoint A record</title>"
        + STYLE
        + '<body><main class="poc"><h1>OLVM Checkpoint A</h1>'
        + "".join(body)
        + "</main></body></html>"
    )


def future_checks(plan: dict) -> list[str]:
    return [
        "P01 · Prepared software — Not due yet",
        "P02 · Stage-specific dependencies — Not due yet",
        "P03 · Vendor precheck — Not due yet",
    ] + [
        f"P04|{host}|{r['id']} · Prepared storage visibility/access/paths — Not due yet"
        for host in ("host01", "host02")
        for r in plan["resources"]
    ]


def synthetic_session(topology: str, now: datetime | None = None) -> Session:
    now = now or utcnow()
    plan = empty_plan(topology)
    if not plan["targets"]:
        raise ValueError("Choose a topology before loading a synthetic scenario.")
    for target in plan["targets"]:
        target.update(
            inventory_id="sample-" + target["id"],
            fqdn=target["id"] + ".example.test",
            os_major="9",
            kernel="UEK R8",
        )
    plan["profile"].update(
        engine_build="4.5.5-1.71",
        cluster="4.7",
        guest_os="9",
        appliance_build="synthetic-appliance",
        qualification="SYNTHETIC qualification for practice; no real build validated",
        security="standard",
    )
    for resource in plan["resources"]:
        resource.update(identity="sample-" + resource["id"], protocol="NFS", target="")
    from uuid import uuid4

    session = Session(plan)
    session.begin_cycle(
        "Synthetic practice " + uuid4().hex[:12],
        now - timedelta(minutes=5),
        now + timedelta(hours=2),
    )
    for key in session.bindings():
        check, target, resource = key.split("|")
        values = {}
        for name, label, kind in CHECKS[check]["fields"]:
            values[name] = {
                "bool": "yes",
                "bool_optional": "no",
                "kernel": "UEK R8",
                "vendor": "Intel",
                "number": "100",
            }.get(kind, "Synthetic observation: " + label)
        values.update(
            {
                name: value
                for name, value in {
                    "distro": "ol",
                    "os_version": "9.7",
                    "architecture": "x86_64",
                    "fqdn": target + ".example.test",
                    "cores": "8",
                    "ram_gib": "64",
                    "disk_gib": "500",
                    "nic_gbps": "10",
                    "required_ram_gib": "32",
                    "required_disk_gib": "100",
                    "required_gib": "50",
                    "ipv6": "yes",
                    "fips": "no",
                }.items()
                if name in values
            }
        )
        session.submit(
            key,
            values,
            (now - timedelta(minutes=1)).isoformat(),
            "synthetic",
            "PASS",
            "Synthetic reviewer",
            "Synthetic evidence satisfies the example only; no target inspection.",
            now,
        )
    return session
