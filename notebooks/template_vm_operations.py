"""Sequence-aware operation projections and historical start qualification."""

from copy import copy, deepcopy
from pathlib import PurePosixPath
from readiness_model import stamp
from template_vm_catalog import ACTION_CHECKS, EFFECTS


def terminal(report):
    return report["outcome"] in ("succeeded", "failed") or (
        report["outcome"] == "partial" and report["ended_at"] is not None
    )


def report_facts(report):
    return {k: report[k] for k in ("outcome", "ended_at", "effects", "returned")}


def report_conflict(previous, new):
    if new.get("operation_match", {}).get("result") != "match":
        return "Operation attribution is not a supplied match."
    if terminal(previous):
        return (
            ""
            if report_facts(previous) == report_facts(new)
            else "Conflicting terminal report."
        )
    if previous["ended_at"] is not None and new["ended_at"] != previous["ended_at"]:
        return "Known end time changed."
    for key, value in previous["returned"].items():
        incoming = new["returned"][key]
        if isinstance(value, list):
            if not set(value).issubset(incoming):
                return "Known returned identities removed or replaced."
        elif value is not None and incoming != value:
            return "Known returned identity changed."
    old = [
        e for e in previous["effects"] if e["kind"] not in ("unknown", "none-observed")
    ]
    if any(e not in new["effects"] for e in old):
        return "Known positive effect removed or rewritten."
    return ""


class Operations:
    def operation_state(self, reference, sequence=None):
        action = self.resolve_ref(reference, ("action",))
        limit = sequence if sequence is not None else len(self.events) + 1
        report = action
        latest = action
        conflicts = []
        material = action["sequence"]
        for e in self.events.values():
            if (
                e["sequence"] > limit
                or e["kind"] != "action-progress"
                or e["action_ref"] != reference
            ):
                continue
            latest = e
            conflict = report_conflict(report, e)
            if conflict:
                conflicts.append((e["id"], conflict))
            elif not conflicts:
                if report_facts(report) != report_facts(e):
                    material = e["sequence"]
                report = e
        return dict(
            action=action,
            report=report,
            latest=latest,
            conflicts=conflicts,
            material_sequence=material,
        )

    def import_review_covers(self, receipt, started):
        """A later good reading cannot repair a mismatch at the time of import."""
        if receipt["action"] != "import-template" or not self.current_rules:
            return True
        frozen = copy(self)
        frozen.plan = self.resolve_ref(receipt["plan_ref"], ("plan",))["plan"]
        readings = {
            e["check"]: (stamp(e["observed_at"]), e["sequence"])
            for ref in receipt["prerequisite_refs"]
            if (e := self.resolve_ref(ref))["kind"] == "observe"
        }
        for row in self.events.values():
            if row["kind"] != "observe" or row["check"] not in ("TV01", "TV02"):
                continue
            collected = stamp(row["observed_at"])
            if (
                collected > started
                or (collected, row["sequence"]) <= readings[row["check"]]
            ):
                continue
            row_plan = self.resolve_ref(row["plan_ref"], ("plan",))["plan"]
            if (
                row_plan["artifact"] != frozen.plan["artifact"]
                or row_plan["context"] != frozen.plan["context"]
            ):
                continue
            # Include late reports of earlier facts even if a newer current row
            # already exists. Re-evaluate against the reviewed artifact/context.
            if row["outcome"] != "observed" or not frozen.compare(row)[0]:
                return False
        return True

    def valid_at_start(self, action):
        receipt = action["receipt_ref"]
        if receipt is None:
            return False
        r = self.resolve_ref(receipt, ("review",))
        if not (stamp(r["at"]) <= stamp(action["started_at"]) < stamp(r["expiry"])):
            return False
        if any(
            action[k] != r[k]
            for k in ("action", "request_id", "plan_ref", "binding_ref", "scope")
        ):
            return False
        if not self.import_review_covers(r, stamp(action["started_at"])):
            return False
        original = self.resolve_ref(action["plan_ref"], ("plan",))["plan"]
        for event in self.events.values():
            if event["kind"] != "plan" or event["sequence"] <= r["sequence"]:
                continue
            current = event["plan"]
            kind = action["action"]
            keys = ["context", "artifact"]
            if kind in ("create-test-vm", "start-test-vm"):
                keys += [
                    "sizing",
                    "template_name",
                    "template_version_policy",
                    "vm_name",
                ]
            changed = any(original[k] != current[k] for k in keys)
            if kind == "start-test-vm":
                changed |= any(
                    original["guest"][k] != current["guest"][k]
                    for k in (
                        "hostname",
                        "initialization",
                        "auth_method",
                        "expected_initialization_status",
                        "agent_policy",
                        "expected_agent_status",
                    )
                )
            if changed and (
                event["effective_at"] is None
                or stamp(event["effective_at"]) <= stamp(action["started_at"])
            ):
                return False
        required = set(ACTION_CHECKS[action["action"]])
        for change in self.changes:
            if (
                change["kind"] in ("cycle", "reopen")
                and change["sequence"] > action["sequence"]
            ):
                continue
            if change["sequence"] <= r["sequence"] or not required.intersection(
                change["checks"]
            ):
                continue
            if change["effective_at"] is None or stamp(change["effective_at"]) <= stamp(
                action["started_at"]
            ):
                return False
        return True

    def operation_identity(self, action, report):
        plan = self.resolve_ref(action["plan_ref"], ("plan",))["plan"]
        scope = action["scope"]
        ret = report["returned"]
        kind = action["action"]
        effects = [e for e in report["effects"] if e["kind"] == EFFECTS[kind]]
        if not effects:
            return False
        if kind == "import-template":
            return (
                bool(
                    ret["template_id"]
                    and ret["template_version"]
                    and (
                        not self.she_walkthrough
                        or ret["template_id"] != plan["context"]["she_engine_vm_id"]
                    )
                    and len(ret["disk_ids"]) == 1
                )
                and ret["vm_id"] is None
                and all(e["object_ids"] == [ret["template_id"]] for e in effects)
            )
        if kind == "create-test-vm":
            return (
                bool(
                    ret["vm_id"]
                    and len(ret["disk_ids"]) == 1
                    and len(ret["nic_ids"]) == 1
                )
                and all(e["object_ids"] == [ret["vm_id"]] for e in effects)
                and ret["template_id"] == scope["template_id"]
                and ret["template_version"] == scope["template_version"]
                and ret["vm_id"]
                not in (scope["template_id"], plan["context"]["she_engine_vm_id"])
            )
        if kind == "start-test-vm":
            return ret["vm_id"] == scope["vm_id"] and any(
                scope["vm_id"] in e["object_ids"] for e in effects
            )
        if kind == "guest-file-probe":
            if ret["vm_id"] != scope["vm_id"] or len(ret["file_paths"]) != 1:
                return False
            file = PurePosixPath(ret["file_paths"][0])
            parent = PurePosixPath(scope["test_directory"])
            # Every new execution needs a previously unused private directory/file,
            # even when no failure or recovery issue prompted it.
            for prior in self.actions.values():
                if prior["action"] != kind or prior["sequence"] >= action["sequence"]:
                    continue
                if any(
                    prior["scope"][key] != scope[key]
                    for key in ("vm_id", "disk_id", "filesystem_uuid")
                ):
                    continue
                reports = [prior] + [
                    event
                    for event in self.events.values()
                    if event["kind"] == "action-progress"
                    and event["action_ref"] == self.ref(prior["id"])
                ]
                for earlier in reports:
                    for known in earlier["returned"]["file_paths"]:
                        if (
                            file == PurePosixPath(known)
                            or file.parent == PurePosixPath(known).parent
                        ):
                            return False
            return len(file.parts) > len(parent.parts) + 1 and parent in file.parents
        if kind == "guest-connectivity-probe":
            return ret["vm_id"] == scope["vm_id"] and any(
                scope["endpoint_id"] in e["object_ids"] for e in effects
            )
        return (
            scope["object_kind"] == "template"
            and ret["template_id"] == scope["object_id"]
            and bool(ret["template_version"])
        )

    def eligible(self, reference, sequence=None):
        if (
            sequence is not None
            and sequence < self.resolve_ref(reference, ("action",))["sequence"]
        ):
            return False
        state = self.operation_state(reference, sequence)
        a, r = state["action"], state["report"]
        return bool(
            not state["conflicts"]
            and r["outcome"] == "succeeded"
            and r["ended_at"] is not None
            and self.valid_at_start(a)
            and self.operation_identity(a, r)
        )

    def recovery_matches(self, old, new):
        if (
            old["action"] not in ("guest-file-probe", "guest-connectivity-probe")
            or old["action"] != new["action"]
        ):
            return False
        a, b = old["scope"], new["scope"]
        keys = (
            ("vm_id", "disk_id", "filesystem_uuid", "test_directory", "probe_bytes")
            if old["action"] == "guest-file-probe"
            else ("vm_id", "nic_id", "endpoint_id")
        )
        if any(a[k] != b[k] for k in keys):
            return False
        if old["action"] == "guest-connectivity-probe":
            pa = self.resolve_ref(old["plan_ref"], ("plan",))["plan"]
            pb = self.resolve_ref(new["plan_ref"], ("plan",))["plan"]
            ea = next(
                e for e in pa["guest"]["endpoints"] if e["id"] == a["endpoint_id"]
            )
            eb = next(
                e for e in pb["guest"]["endpoints"] if e["id"] == b["endpoint_id"]
            )
            if ea != eb:
                return False
        return True

    def probe_recovered(self, action, now):
        ref = self.ref(action["id"])
        state = self.operation_state(ref)
        if (
            action["action"] not in ("guest-file-probe", "guest-connectivity-probe")
            or state["report"]["ended_at"] is None
            or state["conflicts"]
        ):
            return False
        issues = [
            i for i in self.issues.values() if i["subject_ref"] == ref and i["blocking"]
        ]
        if not issues:
            return False
        for issue in issues:
            resolution = self.resolution_for(issue, now)
            if resolution is None:
                return False
            correction = self.resolve_ref(resolution["correction_ref"], ("correction",))
            if correction["action_ref"] is None:
                return False
            new = self.resolve_ref(correction["action_ref"], ("action",))
            receipt = (
                self.resolve_ref(new["receipt_ref"], ("review",))
                if new["receipt_ref"]
                else None
            )
            if (
                not receipt
                or receipt["recovery_of"] != ref
                or not self.recovery_matches(action, new)
                or not self.eligible(self.ref(new["id"]))
            ):
                return False
            if action["action"] == "guest-file-probe":
                oldfiles = set(state["report"]["returned"]["file_paths"])
                newfiles = set(
                    self.operation_state(self.ref(new["id"]))["report"]["returned"][
                        "file_paths"
                    ]
                )
                if oldfiles & newfiles or {
                    str(PurePosixPath(x).parent) for x in oldfiles
                } & {str(PurePosixPath(x).parent) for x in newfiles}:
                    return False
        return True

    def history_blockers(self, now, recovery_of=None):
        gaps = []
        for action in self.actions.values():
            ref = self.ref(action["id"])
            if ref == recovery_of:
                continue
            failures = self.probe_failures.get(action["id"], ())
            if failures and not self.probe_recovered(action, now):
                gaps.append(
                    "Unresolved failed probe checks for operation "
                    + action["id"]
                    + ": "
                    + ", ".join(failures)
                )
            elif not self.eligible(ref) and not self.probe_recovered(action, now):
                gaps.append(
                    "Unqualified, incomplete or conflicting operation: " + action["id"]
                )
        for issue in self.issues.values():
            if (
                issue["blocking"]
                and issue["subject_ref"] != recovery_of
                and self.resolution_for(issue, now) is None
            ):
                gaps.append("Unresolved blocking issue: " + issue["id"])
        return gaps
