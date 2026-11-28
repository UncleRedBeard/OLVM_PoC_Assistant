"""Strict schema6 persistence; older validators keep their original limits."""

from copy import deepcopy
from html import escape
import json
from deployment_records import report_json
import os
import stat

from preparation_model import require
from preparation_records import MAX_BYTES, safe_path
from poc_workbook import write_new
from readiness_model import stamp, utcnow
from storage_network_model import all_origins, retained_ids
from storage_network_records import (
    validate_payload as validate_storage,
    historical_record as old_preview,
)
from deployment_model import count_preparation_updates
from template_vm_catalog import (
    RULESET,
    STANDALONE_RULESET,
    SHE_RULESET,
    SOURCES,
    exact,
    identifier,
    limits,
)

CAPS = dict(
    events=2500,
    actions=500,
    observations=1000,
    snapshots=100,
    issues=200,
    transitions=500,
)


def counts(data):
    totals = dict.fromkeys(CAPS, 0)

    def visit(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if isinstance(x, (dict, list)):
                    if k == "events":
                        totals["events"] += len(x)
                        for e in x:
                            kind = e["kind"]
                            if kind == "preparation" and "updates" in e["payload"]:
                                count_preparation_updates(
                                    e["payload"]["updates"], totals
                                )
                            totals["actions"] += kind in (
                                "action",
                                "review",
                                "action-progress",
                            )
                            totals["snapshots"] += kind in (
                                "review",
                                "base-reconcile",
                                "upstream-reconcile",
                            )
                            totals["observations"] += kind in ("observe", "observation")
                            totals["issues"] += kind == "issue"
                            totals["transitions"] += kind in (
                                "correction",
                                "resolve",
                                "resolution",
                            )
                    for names, budget in (
                        (("actions", "receipts"), "actions"),
                        (("observations", "history"), "observations"),
                        (("snapshots",), "snapshots"),
                        (("issues",), "issues"),
                        (("transitions", "corrections", "resolutions"), "transitions"),
                    ):
                        if k in names:
                            totals[budget] += len(x)
                visit(x)
        elif isinstance(v, list):
            for x in v:
                visit(x)

    visit(data)
    return totals


def check_bounds(data):
    limits(data)
    require(
        len(
            json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False).encode(
                "utf-8"
            )
        )
        <= MAX_BYTES,
        "Canonical record exceeds 4 MiB.",
    )
    totals = counts(data)
    for name, cap in CAPS.items():
        require(
            totals[name] <= cap,
            f"Aggregate {name} limit exceeded; preserve full history.",
        )
    return totals


def owner_inventory(data):
    owners = {}
    original = {}
    bases = {}

    def visit(v):
        if isinstance(v, dict):
            if (
                type(v.get("schema")) is int
                and v["schema"] in (3, 4, 5, 6)
                and "record_id" in v
            ):
                owner = v["record_id"]
                signature = (v["schema"], v.get("created_at"))
                require(
                    owner not in owners or owners[owner] == signature,
                    "Record ID belongs to distinct owners.",
                )
                owners[owner] = signature
                if v["schema"] in (4, 5, 6):
                    ext = {4: "deployment", 5: "storage_networking", 6: "template_vm"}[
                        v["schema"]
                    ]
                    immutable = {k: x for k, x in v.items() if k != ext}
                    prior = bases.setdefault(owner, immutable)
                    require(prior == immutable, "Changed immutable owner base.")
                    for event in v[ext]["events"]:
                        key = (owner, event["id"])
                        prior = original.setdefault(key, event)
                        require(
                            prior == event, "Changed original same-owner event bytes."
                        )
            for x in v.values():
                visit(x)
        elif isinstance(v, list):
            for x in v:
                visit(x)

    visit(data)
    for key, event in original.items():
        require(key[1] not in owners, "Event ID collides with reserved record ID.")
    return owners


def validate_payload(data, now=None, *, historical=False):
    from template_vm_model import TemplateVMSession

    now = now or utcnow()
    try:
        check_bounds(data)
        exact(
            data,
            ("schema", "record_id", "created_at", "base", "template_vm"),
            "schema6 envelope",
        )
        require(
            type(data["schema"]) is int and data["schema"] == 6, "Unsupported schema."
        )
        identifier(data["record_id"])
        created = stamp(data["created_at"])
        require(created <= now, "Future envelope creation.")
        ext = data["template_vm"]
        require(isinstance(ext, dict), "Invalid schema6 extension.")
        fields = ["ruleset", "sources", "events"]
        if ext.get("ruleset") == STANDALONE_RULESET and "legacy_events" in ext:
            fields.append("legacy_events")
        exact(ext, fields, "schema6 extension")
        require(
            ext["ruleset"] in (RULESET, STANDALONE_RULESET, SHE_RULESET)
            and ext["sources"] == SOURCES,
            "Unsupported rules/source revision.",
        )
        require(isinstance(ext["events"], list), "Invalid event journal.")
        prefix = ext.get("legacy_events", 0)
        if "legacy_events" in ext:
            require(
                type(prefix) is int and 0 < prefix < len(ext["events"]),
                "Invalid legacy event boundary.",
            )
        owners = owner_inventory(data)
        embedded_ids = retained_ids(data["base"])
        for event in ext["events"]:
            if event.get("kind") == "upstream-reconcile":
                embedded_ids.update(retained_ids(event["payload"]))
        require(
            data["record_id"] not in embedded_ids,
            "Outer owner collides with retained embedded identity.",
        )
        base = validate_storage(data["base"], created)
        require(
            ext["ruleset"] == RULESET
            or ext["ruleset"] == STANDALONE_RULESET
            and base.base.plan["topology"] == "standalone"
            or ext["ruleset"] == SHE_RULESET
            and base.she_host_walkthrough(),
            "Template rules must match the upstream deployment and storage.",
        )
        s = TemplateVMSession._empty(
            base, created, data["record_id"], RULESET if prefix else ext["ruleset"]
        )
        s._data["template_vm"]["ruleset"] = ext["ruleset"]
        if prefix:
            s._data["template_vm"]["legacy_events"] = prefix
        s._data["created_at"] = data["created_at"]
        s._data["base"] = deepcopy(data["base"])
        for index, e in enumerate(ext["events"]):
            if prefix and index == prefix:
                s.apply_current_rules()
            require(stamp(e["at"]) <= now, "Future event.")
            require(e["id"] not in owners, "Event ID collides with reserved record ID.")
            s._apply(deepcopy(e))
            s._data["template_vm"]["events"].append(deepcopy(e))
        if not historical:
            s.apply_current_rules()
        s.check_projection_bounds()
        return s
    except (KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        raise ValueError("Malformed template/VM structure or reference.") from exc


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON object key.")
        result[key] = value
    return result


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
        require(len(content) <= MAX_BYTES, "Input exceeds 4 MiB.")
        data = json.loads(
            content.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=lambda v: (_ for _ in ()).throw(
                ValueError("Nonfinite number.")
            ),
        )
        limits(data)
        return data
    except (UnicodeError, RecursionError, OverflowError) as exc:
        raise ValueError("Malformed UTF-8 or excessively nested record.") from exc
    finally:
        os.close(fd)


def historical_record(data, now=None):
    if (
        isinstance(data, dict)
        and type(data.get("schema")) is int
        and data["schema"] == 5
    ):
        validate_storage(data, now)
        return dict(
            label="Historical Storage and networks — explicit Continue schema5 required",
            data=deepcopy(data),
        )
    return old_preview(data, now)


def from_dict(data, now=None, origin="administrator-supplied"):
    now = now or utcnow()
    s = validate_payload(data, now)
    try:
        s.reopen(origin, now)
    except ValueError as exc:
        if "limit" not in str(exc).lower() and "MiB" not in str(exc):
            raise
        return dict(
            label="Immutable schema6 preview — no room for reopen; preserve original",
            data=deepcopy(data),
        )
    return s


def load_record(path, now=None, origin="administrator-supplied"):
    data = read_payload(path)
    if (
        isinstance(data, dict)
        and type(data.get("schema")) is int
        and data["schema"] == 6
    ):
        return from_dict(data, now, origin)
    return historical_record(data, now)


def continue_storage(data, now=None):
    from template_vm_model import TemplateVMSession

    now = now or utcnow()
    session = TemplateVMSession.from_storage(validate_storage(data, now), now)
    session._data["base"] = deepcopy(data)
    check_bounds(session._data)
    owner_inventory(session._data)
    return session


def save_record(session, directory, now=None):
    require(
        not session.pending,
        "Record or explicitly discard unfinished drafts before saving.",
    )
    data = session.to_dict()
    validate_payload(data, now)
    return write_new(
        safe_path(directory),
        "json",
        json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False),
    )


def report_html(session, now=None):
    require(
        not session.pending,
        "Record or explicitly discard unfinished drafts before exporting.",
    )
    now = now or utcnow()
    s = validate_payload(session.to_dict(), now)
    summary = s.summary(now)
    esc = lambda v: escape(str(v), quote=True)
    facts = (
        lambda v: "<pre>" + esc(report_json(v, indent=2, ensure_ascii=False)) + "</pre>"
    )

    def table(headers, rows):
        return (
            "<table><tr>"
            + "".join("<th>" + esc(x) + "</th>" for x in headers)
            + "</tr>"
            + "".join(
                "<tr>" + "".join("<td>" + esc(x) + "</td>" for x in row) + "</tr>"
                for row in rows
            )
            + "</table>"
        )

    html = "<!doctype html><html lang='en'><meta charset='utf-8'><title>OLVM Template and test VM</title><style>body{font:16px system-ui;max-width:1200px;margin:2rem auto;padding:1rem}table{width:100%;table-layout:fixed;border-collapse:collapse}th,td{border:1px solid #aaa;padding:.5rem;vertical-align:top;overflow-wrap:anywhere}pre{white-space:pre-wrap;overflow-wrap:anywhere}summary{overflow-wrap:anywhere}</style><main><h1>Template and test VM</h1>"
    html += (
        "<p>"
        + esc(summary["state"])
        + "</p><p>"
        + esc(summary["provenance"])
        + "</p><p>Assessed: "
        + esc(now.isoformat())
        + "</p><h2>Intended plan and actual binding</h2>"
        + facts(dict(plan=s.plan, binding=s.binding))
    )
    html += "<h2>Current checks</h2>" + table(
        ("Check", "Status", "Reason"), summary["results"]
    )
    html += "<h2>Native executions — actual versus qualified</h2>" + table(
        (
            "Operation / owner / ID",
            "Start / end / supplied",
            "Outcome / valid at start / eligible",
            "Effects",
        ),
        [
            (
                a["action"] + " / " + s.owner + " / " + a["id"],
                a["started_at"]
                + " / "
                + str(s.operation_state(s.ref(a["id"]))["report"]["ended_at"])
                + " / "
                + a["at"],
                s.operation_state(s.ref(a["id"]))["report"]["outcome"]
                + " / "
                + str(s.valid_at_start(a))
                + " / "
                + str(s.eligible(s.ref(a["id"]))),
                json.dumps(s.operation_state(s.ref(a["id"]))["report"]["effects"]),
            )
            for a in s.actions.values()
        ],
    )
    html += "<h2>Retained evidence — original observation and supply times</h2>"
    for event in s.events.values():
        html += (
            "<details><summary>"
            + esc(
                f"{event['sequence']} · {event['kind']} · {s.owner}/{event['id']} · {event['at']} · {event['origin']}"
            )
            + "</summary>"
            + facts(event)
            + "</details>"
        )
    html += (
        "<details><summary>Immutable schema5 seed — original upstream evidence</summary>"
        + facts(s.to_dict()["base"])
        + "</details>"
    )
    html += (
        "<h2>Blocking obligations</h2>"
        + facts(summary["blockers"])
        + "<h2>Remaining PoC work</h2>"
        + facts(list(s.pending_work))
        + "<p>Supplied comparisons are reviewed operator judgments. The notebook has not inspected a target. A small cached write/read proves neither durability nor performance. Migration, maintenance, scripts and live acceptance remain unverified.</p></main></html>"
    )
    return html


def export_report(session, directory, now=None):
    return write_new(safe_path(directory), "html", report_html(session, now))
