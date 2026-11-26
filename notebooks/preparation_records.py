"""Strict, transactional local record boundary and escaped static reports."""

from copy import deepcopy
from datetime import datetime
from decimal import Decimal, InvalidOperation
from html import escape
import json
import math
import os
from pathlib import Path
import stat

from preparation_catalog import (
    RULESET,
    REVISION,
    SOURCE,
    ORIGINS,
    OUTCOMES,
    STAGES,
    all_specs,
    specs,
    SOURCE_MANIFEST,
)
from preparation_model import (
    PreparationSession,
    storage_client,
    require,
    bounded_text,
    validate_profiles,
    validate_fields,
    restore_a,
    ISSUE_STATES,
    ACTION_TYPES,
    validate_attempt,
)
from readiness_model import stamp, utcnow, validate_plan, unique_object
from poc_workbook import STYLE, write_new, validate_record

MAX_BYTES = 4 * 1024 * 1024
ENVELOPE = set(
    "schema record_id created_at imported_at ruleset_id ruleset_revision source_snapshot_id revision cycle invalidated_at needs_new_cycle stage target resource role plan baseline current_a profiles snapshots observations history actions issues obligations".split()
)
OBSERVATION = set(
    "id key values observed_at supplied_at interpreted_at origin outcome reviewer rationale method observed_from time_basis issue_id binding".split()
)
BINDING = set(
    "snapshot_id revision cycle_id cycle_start cycle_expiry ruleset_id ruleset_revision source_snapshot_id".split()
)
ACTION = set(
    "id stage target resource role start end supplied_at outcome identity details origin receipt snapshot_id".split()
)
ISSUE = set(
    "id key expected observed owner reference impact origin created_at transitions".split()
)
TRANSITION = set("id state details evidence origin at snapshot_id attempt".split())
SNAPSHOT = set(
    "id created_at plan profiles ruleset_id ruleset_revision source_snapshot_id source_catalog".split()
)


def shape(value, keys, label):
    require(isinstance(value, dict) and set(value) == keys, f"Invalid {label} fields.")


def limits(value, depth=0):
    require(depth <= 24, "Record nesting exceeds 24.")
    if isinstance(value, str):
        require(
            bounded_text(value),
            "Record string exceeds 2000 characters or contains null.",
        )
    elif isinstance(value, float):
        require(math.isfinite(value), "Nonfinite number.")
    elif isinstance(value, (list, dict)):
        for item in (value.items() if isinstance(value, dict) else enumerate(value)):
            if isinstance(value, dict):
                require(bounded_text(item[0]), "Invalid object key.")
            limits(item[1], depth + 1)
    else:
        require(
            value is None or type(value) in (int, bool), "Unsupported record value."
        )


def time_value(value, optional=False):
    require(bounded_text(value, 100, optional), "Invalid timestamp.")
    if value:
        try:
            return stamp(value)
        except (ValueError, OverflowError, OSError) as exc:
            raise ValueError("Invalid timezone-aware timestamp.") from exc
    return None


def known_source(value):
    require(
        (value["ruleset_id"], value["ruleset_revision"], value["source_snapshot_id"])
        == (RULESET, REVISION, SOURCE),
        "Unsupported source or ruleset binding.",
    )


def _validate_payload(data):
    """Validate the entire candidate without updating any active object or time."""
    limits(data)
    require(
        len(json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8"))
        <= MAX_BYTES,
        "Record exceeds 4 MiB.",
    )
    shape(data, ENVELOPE, "schema 3 envelope")
    require(
        type(data["schema"]) is int and data["schema"] == 3,
        "Unsupported record schema.",
    )
    known_source(data)
    require(
        type(data["revision"]) is int and 1 <= data["revision"] < 1000000,
        "Invalid revision.",
    )
    require(type(data["needs_new_cycle"]) is bool, "Invalid reopen marker.")
    for key in ("created_at", "imported_at", "invalidated_at"):
        time_value(data[key], key != "created_at")
    shape(data["cycle"], {"id", "start", "expiry"}, "cycle")
    require(
        all(bounded_text(v, 100) for v in data["cycle"].values()),
        "Invalid cycle values.",
    )
    if any(data["cycle"].values()):
        require(
            bool(data["cycle"]["id"])
            and time_value(data["cycle"]["start"])
            < time_value(data["cycle"]["expiry"]),
            "Invalid cycle interval.",
        )
    validate_plan(data["plan"])
    validate_profiles(data["plan"], data["profiles"])
    require(
        bool(specs(data["plan"], data["stage"], data["target"], data["resource"])),
        "Invalid selected stage/target/resource.",
    )
    require(
        data["role"] in ("ordinary KVM", "additional SHE"), "Invalid selected role."
    )
    if data["stage"] == "host-enroll":
        require(
            (data["role"] == "additional SHE") == (data["plan"]["topology"] == "she"),
            "Role does not fit enrollment.",
        )
    shape(data["baseline"], {"accepted_at", "record"}, "initial baseline")
    baseline = restore_a(data["baseline"]["record"])
    current = restore_a(data["current_a"])
    accepted = time_value(data["baseline"]["accepted_at"], True)
    if accepted:
        initial = baseline.summary(accepted)
        require(
            initial["total"] > 0 and not initial["gaps"] and not initial["issues"],
            "Initial A acceptance is not established by its receipt.",
        )
    require(current.plan == data["plan"], "Current A and preparation plan conflict.")
    # Bounds count all nested A observations/history, including repeated snapshots.
    a_records = [data["baseline"]["record"], data["current_a"]]
    for a in a_records:
        for o in [*a["observations"].values(), *a["history"]]:
            if all(o[k] for k in ("observed_at", "supplied_at", "interpreted_at")):
                require(
                    time_value(o["observed_at"])
                    <= time_value(o["supplied_at"])
                    <= time_value(o["interpreted_at"]),
                    "Nested A observation times out of order.",
                )
    require(
        sum(len(a["observations"]) for a in a_records) <= 200,
        "Aggregate current A limit exceeded.",
    )
    for key, maximum, kind in (
        ("snapshots", 100, list),
        ("observations", 200, dict),
        ("history", 1000, list),
        ("actions", 500, list),
        ("issues", 200, list),
        ("obligations", 200, list),
    ):
        require(
            isinstance(data[key], kind) and len(data[key]) <= maximum,
            f"{key} limit/type invalid.",
        )
    require(
        len(data["history"]) + sum(len(a["history"]) for a in a_records) <= 1000,
        "Aggregate history limit exceeded.",
    )
    identifiers = set()

    def add_id(value):
        require(
            bounded_text(value, 100, False) and value not in identifiers,
            "Duplicate or invalid object ID.",
        )
        identifiers.add(value)

    add_id(data["record_id"])
    snapshots = {}
    prior = None
    for snap in data["snapshots"]:
        shape(snap, SNAPSHOT, "snapshot")
        require(
            snap["source_catalog"] == SOURCE_MANIFEST,
            "Source catalog content does not match its immutable revision.",
        )
        add_id(snap["id"])
        known_source(snap)
        when = time_value(snap["created_at"])
        require(prior is None or prior <= when, "Snapshot times out of order.")
        prior = when
        validate_plan(snap["plan"])
        validate_profiles(snap["plan"], snap["profiles"])
        snapshots[snap["id"]] = snap
    require(bool(snapshots), "Missing plan/source snapshot.")
    latest = data["snapshots"][-1]
    require(
        all(
            latest[k] == data[k]
            for k in (
                "plan",
                "profiles",
                "ruleset_id",
                "ruleset_revision",
                "source_snapshot_id",
            )
        ),
        "Latest snapshot conflicts with active profile.",
    )
    observations = {}
    for active_key, obs in [(k, v) for k, v in data["observations"].items()] + [
        (None, v) for v in data["history"]
    ]:
        shape(
            obs,
            OBSERVATION
            | ({"client_fqdn", "r16_budget"} if "client_fqdn" in obs else set()),
            "observation",
        )
        add_id(obs["id"])
        require(
            active_key is None or active_key == obs["key"], "Observation key mismatch."
        )
        require(
            bounded_text(obs["key"], 100, False) and bounded_text(obs["issue_id"], 100),
            "Invalid observation reference.",
        )
        shape(obs["binding"], BINDING, "observation binding")
        b = obs["binding"]
        known_source(b)
        require(
            b["snapshot_id"] in snapshots and bounded_text(b["cycle_id"], 100),
            "Unknown snapshot/cycle reference.",
        )
        require(
            time_value(b["cycle_start"]) < time_value(b["cycle_expiry"]),
            "Invalid bound cycle window.",
        )
        require(
            type(b["revision"]) is int and 1 <= b["revision"] <= data["revision"],
            "Invalid observation revision.",
        )
        snap = snapshots[b["snapshot_id"]]
        fields = all_specs(snap["plan"]).get(obs["key"])
        require(
            fields is not None, "Observation binding is not applicable in its snapshot."
        )
        if "client_fqdn" in obs:
            budget = obs["r16_budget"]
            if budget is not None:
                shape(budget, {"required_gib", "observed_at", "cycle_id"}, "R16 budget")
                require(
                    bounded_text(budget["cycle_id"], 100, False)
                    and bounded_text(budget["required_gib"], empty=False)
                    and time_value(budget["observed_at"])
                    <= time_value(obs["supplied_at"]),
                    "Invalid bound R16 source or timing.",
                )
                try:
                    amount = Decimal(budget["required_gib"])
                    require(
                        amount.is_finite() and amount > 0, "Invalid bound R16 budget."
                    )
                except InvalidOperation as exc:
                    raise ValueError("Invalid bound R16 budget.") from exc
            client = storage_client(snap["plan"], obs["key"])
            require(
                client is not None and obs["client_fqdn"] == client,
                "Invalid NFS client binding.",
            )
        validate_fields(fields, obs["values"])
        require(
            obs["origin"] in ORIGINS
            and obs["outcome"] in OUTCOMES
            and obs["time_basis"] == "actual observation",
            "Invalid observation origin/outcome/time basis.",
        )
        require(
            all(
                bounded_text(obs[k])
                for k in ("reviewer", "rationale", "method", "observed_from")
            ),
            "Invalid review text.",
        )
        require(
            time_value(obs["observed_at"])
            <= time_value(obs["supplied_at"])
            <= time_value(obs["interpreted_at"]),
            "Observation times out of order.",
        )
        if b["revision"] == data["revision"]:
            require(b["snapshot_id"] == latest["id"], "Conflicting current binding.")
        observations[obs["id"]] = obs
    # Original prechecks are leaf receipts; no self/cyclic/rebound references.
    for obs in observations.values():
        if obs["key"].split("|")[1] != "P03":
            continue
        reference = obs["values"]["receipt_id"]
        if reference:
            require(
                reference in observations and reference != obs["id"],
                "Missing/cyclic precheck receipt.",
            )
            original = observations[reference]
            require(
                original["key"].split("|")[1:3] == obs["key"].split("|")[1:3]
                and not original["values"].get("receipt_id"),
                "Receipt must identify the original precheck for this host.",
            )
            require(
                time_value(original["supplied_at"]) <= time_value(obs["supplied_at"]),
                "Receipt cannot come from the future.",
            )
            require(
                original["binding"]["snapshot_id"] == obs["binding"]["snapshot_id"],
                "Receipt identity/profile changed; requalification is required.",
            )
            require(
                all(
                    obs["values"][k] == original["values"][k]
                    for k in (
                        "tool",
                        "invocation",
                        "run_start",
                        "run_end",
                        "exit_status",
                        "findings",
                    )
                ),
                "Reconciliation altered its original receipt.",
            )
    previous_time = None
    prior_actions = []
    for action in data["actions"]:
        shape(action, ACTION, "action")
        add_id(action["id"])
        require(action["snapshot_id"] in snapshots, "Unknown action snapshot.")
        snap = snapshots[action["snapshot_id"]]
        required = specs(
            snap["plan"], action["stage"], action["target"], action["resource"]
        )
        require(
            action["stage"] in ACTION_TYPES and bool(required),
            "Invalid action applicability.",
        )
        require(
            action["stage"] != "host-enroll"
            or (
                (action["role"] == "additional SHE")
                == (snap["plan"]["topology"] == "she")
            ),
            "Action role does not match topology.",
        )
        require(
            action["role"] in ("ordinary KVM", "additional SHE")
            and action["origin"] in ORIGINS
            and action["outcome"] in ("completed", "failed", "partial"),
            "Invalid action enum.",
        )
        start, end, supplied = (
            time_value(action[k]) for k in ("start", "end", "supplied_at")
        )
        require(
            start <= end <= supplied
            and (previous_time is None or previous_time <= supplied),
            "Action times out of order.",
        )
        previous_time = supplied
        require(
            bounded_text(action["identity"], 1000, False)
            and bounded_text(action["details"], 2000, False),
            "Action identity/effects missing.",
        )
        refs = action["receipt"]
        require(
            isinstance(refs, list)
            and len(refs) <= 200
            and len(set(refs)) == len(refs)
            and all(r in observations for r in refs),
            "Invalid action receipt references.",
        )
        linked = [observations[r] for r in refs]
        require(
            all(
                o["key"] in required
                and o["binding"]["snapshot_id"] == action["snapshot_id"]
                and time_value(o["observed_at"]) <= start
                for o in linked
            ),
            "Action receipt belongs to another stage/profile/time.",
        )
        if action["outcome"] == "completed":
            require(
                {o["key"] for o in linked} == set(required)
                and all(o["outcome"] == "PASS" for o in linked),
                "Completed action is missing passing stage receipts.",
            )
            # Reevaluate typed historical evidence at handoff, using immutable bindings.
            receipt = PreparationSession()
            receipt._data = deepcopy(data)
            receipt.pending = False
            first = linked[0]["binding"]
            require(
                all(o["binding"] == first for o in linked),
                "Completed receipt mixes verification bindings.",
            )
            receipt._data.update(
                plan=deepcopy(snap["plan"]),
                profiles=deepcopy(snap["profiles"]),
                snapshots=[deepcopy(snap)],
                revision=first["revision"],
                cycle={
                    "id": first["cycle_id"],
                    "start": first["cycle_start"],
                    "expiry": first["cycle_expiry"],
                },
                invalidated_at="",
                needs_new_cycle=False,
                stage=action["stage"],
                target=action["target"],
                resource=action["resource"],
                actions=deepcopy(prior_actions),
                observations={o["key"]: deepcopy(o) for o in linked},
                history=[
                    deepcopy(o) for oid, o in observations.items() if oid not in refs
                ],
            )
            require(
                not receipt.qualifications() and not receipt.lifecycle_gaps(),
                "Completed action has unqualified or absent lifecycle prerequisites.",
            )
            # Older completed Manager actions retain the policy used at handoff.
            # Newly acquired Manager observations always carry engine_install_state.
            legacy = any(
                "|P01|engine|" in o["key"] and "engine_install_state" not in o["values"]
                for o in linked
            )
            require(
                all(
                    receipt.result(
                        o["key"], start, legacy=legacy, historical_receipt=True
                    )[0]
                    == "PASS"
                    for o in linked
                ),
                "Completed action references failing/stale typed evidence.",
            )
        prior_actions.append(action)
    transitions = 0
    issue_ids = set()
    for issue in data["issues"]:
        shape(issue, ISSUE, "issue")
        add_id(issue["id"])
        issue_ids.add(issue["id"])
        require(
            bounded_text(issue["key"], 100, False)
            and any(issue["key"] in all_specs(s["plan"]) for s in snapshots.values()),
            "Invalid issue binding.",
        )
        require(
            issue["origin"] in ORIGINS
            and all(
                bounded_text(issue[k], 2000, False)
                for k in ("expected", "observed", "owner", "reference", "impact")
            ),
            "Invalid issue details.",
        )
        prior = time_value(issue["created_at"])
        require(
            isinstance(issue["transitions"], list) and bool(issue["transitions"]),
            "Issue needs transition history.",
        )
        last_state = None
        correction = None
        for transition in issue["transitions"]:
            transitions += 1
            shape(transition, TRANSITION, "issue transition")
            add_id(transition["id"])
            require(
                transition["state"] in ISSUE_STATES
                and transition["origin"] in ORIGINS
                and transition["snapshot_id"] in snapshots,
                "Invalid issue transition enum/binding.",
            )
            when = time_value(transition["at"])
            require(prior <= when, "Issue times out of order.")
            prior = when
            state = transition["state"]
            allowed = {
                None: {"Open"},
                "Open": {"Investigating"},
                "Investigating": {"Correction recorded"},
                "Correction recorded": {"Awaiting recheck"},
                "Awaiting recheck": {"Investigating", "Resolved"},
                "Resolved": {"Investigating"},
            }
            require(state in allowed[last_state], "Invalid issue transition order.")
            last_state = state
            require(
                bounded_text(transition["details"], 2000, False)
                and bounded_text(transition["evidence"], 100),
                "Invalid transition detail/reference.",
            )
            if state == "Correction recorded":
                validate_attempt(transition["attempt"], when)
                correction = when
            else:
                require(
                    transition["attempt"] is None,
                    "Unexpected correction-attempt fields.",
                )
            if state == "Resolved":
                require(
                    transition["evidence"] in observations and correction is not None,
                    "Resolution lacks evidence/correction.",
                )
                last_attempt = next(
                    t["attempt"]
                    for t in reversed(
                        issue["transitions"][: issue["transitions"].index(transition)]
                    )
                    if t["state"] == "Correction recorded"
                )
                require(
                    last_attempt["result"] == "successful",
                    "Resolution cannot waive an unsuccessful correction.",
                )
                o = observations[transition["evidence"]]
                require(
                    o["key"] == issue["key"]
                    and o["outcome"] == "PASS"
                    and correction <= time_value(o["observed_at"]) <= when
                    and o["binding"]["snapshot_id"] == transition["snapshot_id"],
                    "Resolution is not a same-binding recheck after correction.",
                )
            else:
                require(transition["evidence"] == "", "Unexpected transition evidence.")
    require(transitions <= 500, "Aggregate issue-transition limit exceeded.")
    require(
        all(
            not o["issue_id"] or o["issue_id"] in issue_ids
            for o in observations.values()
        ),
        "Unknown observation issue reference.",
    )
    candidate = PreparationSession()
    candidate._data = deepcopy(data)
    candidate.pending = False
    require(
        data["obligations"] == candidate.to_dict()["obligations"],
        "Stored obligation applicability conflicts with lifecycle.",
    )
    return candidate


def validate_payload(data):
    try:
        return _validate_payload(data)
    except (KeyError, TypeError, OverflowError, RecursionError) as exc:
        raise ValueError("Malformed record structure or reference.") from exc


def from_dict(data, now=None):
    candidate = validate_payload(data)
    now = now or utcnow()
    candidate._data["imported_at"] = now.isoformat()
    candidate.invalidate(now)
    candidate._data["needs_new_cycle"] = True
    return candidate


def safe_path(path):
    path = Path(os.path.abspath(path))
    require(
        not any(p.is_symlink() for p in (path, *path.parents)),
        "Symbolic links are not accepted for local records.",
    )
    return path


def read_payload(path):
    path = safe_path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        require(
            stat.S_ISREG(info.st_mode) and info.st_size <= MAX_BYTES,
            "Select a regular record no larger than 4 MiB.",
        )
        with os.fdopen(fd, "rb", closefd=False) as stream:
            content = stream.read(MAX_BYTES + 1)
        require(len(content) <= MAX_BYTES, "Record exceeds 4 MiB.")
        data = json.loads(
            content.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=lambda x: (_ for _ in ()).throw(
                ValueError("Nonfinite number.")
            ),
        )
        limits(data)
        return data
    except (UnicodeError, RecursionError, OverflowError) as exc:
        raise ValueError("Malformed or excessively nested record.") from exc
    finally:
        os.close(fd)


def historical_record(data):
    limits(data)
    require(
        isinstance(data, dict) and type(data.get("schema")) is int,
        "Invalid historical envelope.",
    )
    if data["schema"] == 2:
        restore_a(data)
        return {
            "label": "Historical Checkpoint A record — legacy date-only source binding",
            "data": deepcopy(data),
        }
    if data["schema"] == 1:
        shape(data, {"schema", "record"}, "legacy envelope")
        validate_record(data["record"])
        return {"label": "Historical single-check preview only", "data": deepcopy(data)}
    raise ValueError("Unsupported historical schema.")


def load_record(path, now=None):
    data = read_payload(path)
    return (
        from_dict(data, now)
        if isinstance(data, dict) and data.get("schema") == 3
        else historical_record(data)
    )


def save_record(session, directory):
    require(not session.pending, "Settle unrecorded edits before saving.")
    data = session.to_dict()
    validate_payload(data)
    content = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    require(
        len(content.encode("utf-8")) <= MAX_BYTES,
        "Formatted record exceeds 4 MiB; no file was written.",
    )
    return write_new(safe_path(directory), "json", content)


def report_html(session, now=None):
    require(not session.pending, "Settle unrecorded edits before exporting.")
    now = now or utcnow()
    summary = session.summary(now)
    e = lambda v: escape(str(v), quote=True)

    def table(headers, rows):
        return (
            "<table><thead><tr>"
            + "".join("<th>" + e(h) + "</th>" for h in headers)
            + "</tr></thead><tbody>"
            + "".join(
                "<tr>" + "".join("<td>" + e(v) + "</td>" for v in row) + "</tr>"
                for row in rows
            )
            + "</tbody></table>"
        )

    parts = [
        '<!doctype html><html><head><meta charset="utf-8"><title>OLVM preparation record</title>'
        + STYLE
        + '</head><body><main class="poc">',
        '<h1>OLVM preparation record</h1><p class="notice">Historical export assessed at '
        + e(summary["assessed_at"])
        + ". This report does not establish readiness at a later time. Native actions and evidence are administrator supplied; no target was inspected by this notebook.</p>",
        table(
            ("Topology", "Stage", "Target", "Resource"),
            [
                (
                    session.plan["topology"],
                    STAGES[session.stage],
                    session.target,
                    session.resource,
                )
            ],
        ),
        "<h2>" + e(summary["state"]) + "</h2>",
        table(
            ("Cycle", "Start", "Expiry", "Provenance"),
            [
                (
                    session.cycle["id"],
                    session.cycle["start"],
                    session.cycle["expiry"],
                    ", ".join(sorted(session.origins())),
                )
            ],
        ),
        "<h2>Current stage and blockers</h2>",
        table(("Check binding", "State", "Reason"), summary["results"]),
        "<ul>"
        + "".join("<li>" + e(x) + "</li>" for x in summary["blockers"])
        + "</ul>",
        "<h2>Mandatory storage obligations</h2>",
        table(
            ("Host", "Resource", "Subcheck", "Due", "State", "Reason"),
            [
                (
                    r["host"],
                    r["resource"],
                    r["subcheck"],
                    r["due"],
                    r["state"],
                    r["reason"],
                )
                for r in summary["obligations"]
            ],
        ),
        "<h2>Source and profile qualification</h2>",
        table(
            ("Ruleset", "Revision", "Source snapshot"),
            [
                (
                    session._data["ruleset_id"],
                    session._data["ruleset_revision"],
                    session._data["source_snapshot_id"],
                )
            ],
        ),
    ]
    parts.extend(
        [
            "<h2>Observed native action history</h2>",
            table(
                (
                    "Stage",
                    "Host / resource",
                    "Start",
                    "End",
                    "Outcome",
                    "Observed identity",
                    "Effects",
                ),
                [
                    (
                        STAGES[a["stage"]],
                        a["target"] + " / " + a["resource"],
                        a["start"],
                        a["end"],
                        a["outcome"],
                        a["identity"],
                        a["details"],
                    )
                    for a in session.actions
                ],
            ),
            "<h2>Issues and verification</h2>",
            table(
                (
                    "Check / host / resource",
                    "Impact",
                    "Expected / observed",
                    "Owner",
                    "Current status",
                ),
                [
                    (
                        i["key"],
                        i["impact"],
                        i["expected"] + " / " + i["observed"],
                        i["owner"],
                        session.issue_state(i, now),
                    )
                    for i in session.issues
                ],
            ),
        ]
    )
    for issue in session.issues:
        parts.extend(
            [
                "<h3>Issue " + e(issue["id"]) + "</h3>",
                table(
                    (
                        "Time",
                        "State",
                        "Details",
                        "Correction / result",
                        "Recheck evidence",
                    ),
                    [
                        (
                            t["at"],
                            t["state"],
                            t["details"],
                            (
                                (
                                    t["attempt"]["actual_action"]
                                    + " / "
                                    + t["attempt"]["result"]
                                )
                                if t["attempt"]
                                else ""
                            ),
                            t["evidence"],
                        )
                        for t in issue["transitions"]
                    ],
                ),
            ]
        )
    parts.append(
        "<details><summary>Detailed evidence, original receipts and source bindings</summary>"
    )
    for title, value in [
        ("Qualified manifests", session.profiles),
        ("Immutable initial A receipt", session.baseline),
        ("Current A dependencies", session._data["current_a"]),
        (
            "Current B observations (P03 references original receipts)",
            session.observations,
        ),
        ("Historical observations", session.history),
        ("Observed native actions", session.actions),
        ("Issue / correction / recheck history", session.issues),
        ("Plan and source snapshots", session._data["snapshots"]),
    ]:
        parts.extend(
            [
                "<h2>"
                + e(title)
                + "</h2><pre>"
                + e(json.dumps(value, indent=2, ensure_ascii=False))
                + "</pre>"
            ]
        )
    parts.append(
        "</details><p>PoC acceptance still requires VM networking, template/VM creation, live migration, host maintenance and separately validated customer handoff scripts.</p></main></body></html>"
    )
    return "".join(parts)


def export_report(session, directory, now=None):
    validate_payload(session.to_dict())
    return write_new(safe_path(directory), "html", report_html(session, now))
