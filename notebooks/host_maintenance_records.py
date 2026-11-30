"""Detached schema8 replay, occurrence budgets and escaped local persistence."""

from copy import deepcopy
from html import escape
import json
from deployment_records import report_json
import math
import os
import stat

from preparation_model import require
from preparation_records import MAX_BYTES, safe_path
from readiness_model import stamp, utcnow
from poc_workbook import architecture, write_new
from template_vm_catalog import exact, identifier, text
from template_vm_records import CAPS, owner_inventory as old_owners, unique_object
from live_migration_records import (
    counts as old_counts,
    validate_payload as validate_seed,
    historical_record as old_preview,
)
from storage_network_records import validate_payload as validate_storage
from storage_network_model import retained_ids
from host_maintenance_catalog import RULESET, STANDALONE_RULESET, SHE_RULESET, SOURCES


def limits(value, depth=0):
    """The outer schema8 reader has its own depth; embedded readers stay unchanged."""
    require(depth <= 31, "Record nesting exceeds 31.")
    if isinstance(value, dict):
        for key, item in value.items():
            text(key)
            limits(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            limits(item, depth + 1)
    elif isinstance(value, str):
        text(value, empty=True)
    elif isinstance(value, float):
        require(math.isfinite(value), "Nonfinite number.")
    else:
        require(value is None or type(value) in (int, bool), "Unsupported primitive.")


def counts(data):
    """Count repeated serialized snapshots and their contents, never unique IDs."""
    totals = old_counts(data)

    def visit(value):
        if isinstance(value, dict):
            if value.get("check") == "HM04" and isinstance(value.get("values"), dict):
                totals["observations"] += sum(
                    isinstance(value["values"].get(role), dict)
                    for role in ("host01", "host02")
                )
            if value.get("kind") == "monitor-status":
                totals["observations"] += 1
            if value.get("kind") == "evacuation-report":
                totals["actions"] += 1
            for key, item in value.items():
                if key == "latest_sample" and isinstance(item, dict):
                    totals["observations"] += 1
                if key in ("hosts", "workloads", "host_checks", "ha") and isinstance(
                    item, list
                ):
                    # Reference-only host_checks in HM08 are not observation rows.
                    totals["observations"] += sum(
                        isinstance(row, dict) and set(row) != {"owner", "id"}
                        for row in item
                    )
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)

    visit(data)
    return totals


def storage_form(data):
    from live_migration_records import storage_form as migration_storage

    if (
        not isinstance(data, dict)
        or data.get("schema") != 8
        or not isinstance(data.get("base"), dict)
    ):
        return data
    base = data["base"]
    migration = migration_storage(base)
    return data if migration is base else {**data, "base": migration}


def stored_input(data):
    from live_migration_records import stored_input as read_migration

    if data.get("schema") == 7:
        return read_migration(data)
    wire_bounds(data)
    base = data["base"]
    migration = read_migration(base)
    return data if migration is base else {**data, "base": migration}


def check_bounds(data):
    try:
        return wire_bounds(data)
    except ValueError as exc:
        if str(exc) not in {
            "Canonical record exceeds 4 MiB.",
            "Inherited migration observations limit exceeded.",
            "Aggregate observations limit exceeded; preserve original history.",
        }:
            raise
        stored = storage_form(data)
        if stored is data:
            raise
        return wire_bounds(stored)


def wire_bounds(data):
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
    if (
        isinstance(data, dict)
        and data.get("schema") == 8
        and isinstance(data.get("host_maintenance"), dict)
        and data["host_maintenance"].get("ruleset") == SHE_RULESET
    ):
        # Schema 7 owns its original observations. Only the immutable base gets
        # this allowance; every later occurrence, including refreshes, is charged.
        inherited = data["base"]
        require(
            old_counts(inherited)["observations"] <= CAPS["observations"],
            "Inherited migration observations limit exceeded.",
        )
        totals["observations"] -= counts(inherited)["observations"]
    for name, cap in CAPS.items():
        require(
            totals[name] <= cap,
            "Aggregate " + name + " limit exceeded; preserve original history.",
        )
    return totals


def owner_inventory(data):
    """Reserve every owner and retain immutable bases and same-owner prefixes."""
    owners = old_owners(data)
    snapshots = {}
    event_ids = set()
    extensions = {
        4: "deployment",
        5: "storage_networking",
        6: "template_vm",
        7: "live_migration",
        8: "host_maintenance",
    }

    def visit(value):
        if isinstance(value, dict):
            schema = value.get("schema")
            if type(schema) is int and schema in extensions and "record_id" in value:
                owner = value["record_id"]
                signature = (schema, value["created_at"])
                require(
                    owner not in owners or owners[owner] == signature,
                    "Record ID belongs to distinct owners.",
                )
                owners[owner] = signature
                extension = extensions[schema]
                events = value[extension]["events"]
                immutable = {
                    key: item for key, item in value.items() if key != extension
                }
                metadata = {
                    key: item
                    for key, item in value[extension].items()
                    if key != "events"
                }
                if owner in snapshots:
                    prior_immutable, prior_metadata, prior_events = snapshots[owner]
                    require(
                        immutable == prior_immutable and metadata == prior_metadata,
                        "Changed immutable owner base or source metadata.",
                    )
                    shorter, longer = sorted((prior_events, events), key=len)
                    require(
                        longer[: len(shorter)] == shorter,
                        "Same owner snapshots are not append-only prefixes.",
                    )
                snapshots[owner] = immutable, metadata, events
                event_ids.update(event["id"] for event in events)
            for item in value.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)

    visit(data)
    require(not event_ids.intersection(owners), "Event ID collides with record owner.")
    owner = data["record_id"]
    require(
        owner not in retained_ids(data["base"]),
        "Outer owner collides with retained identity.",
    )
    for event in data["host_maintenance"]["events"]:
        if event["kind"] == "upstream-refresh":
            require(
                owner not in retained_ids(event["payload"]["record"]),
                "Outer owner collides with refresh.",
            )
    return owners


def validate_payload(data, now=None):
    """Replay a detached candidate, without appending a synthetic reopen event."""
    from host_maintenance_model import HostMaintenanceSession

    from migration_snapshot import has_encoding

    now = now or utcnow()
    try:
        if has_encoding(data.get("base") if isinstance(data, dict) else None):
            data = stored_input(data)
        check_bounds(data)
        exact(data, ("schema", "record_id", "created_at", "base", "host_maintenance"))
        require(
            type(data["schema"]) is int and data["schema"] == 8,
            "Unsupported schema8 envelope.",
        )
        identifier(data["record_id"])
        created = stamp(data["created_at"])
        require(created <= now, "Future envelope creation.")
        ext = data["host_maintenance"]
        exact(ext, ("ruleset", "sources", "events"))
        require(
            ext["ruleset"] in (RULESET, STANDALONE_RULESET, SHE_RULESET)
            and isinstance(ext["sources"], list)
            and 1 <= len(ext["sources"]) <= 70
            and all(
                isinstance(source, str) and source in SOURCES
                for source in ext["sources"]
            )
            and len(set(ext["sources"])) == len(ext["sources"]),
            "Unknown or duplicate source/ruleset.",
        )
        require(isinstance(ext["events"], list), "Invalid events.")
        owner_inventory(data)
        # Pure schema7 validation recursively applies the original schema6/5 bounds
        # and certifies its history at this envelope's creation, not at import time.
        seed = validate_seed(data["base"], created)
        candidate = HostMaintenanceSession._empty(
            seed, created, data["record_id"], ruleset=ext["ruleset"]
        )
        candidate._data["created_at"] = data["created_at"]
        candidate._data["base"] = deepcopy(data["base"])
        candidate._data["host_maintenance"]["sources"] = list(ext["sources"])
        previous = created
        for event in ext["events"]:
            supplied = stamp(event["at"])
            require(
                previous <= supplied <= now,
                "Event supply must follow creation and prior supply, without future history.",
            )
            if event["kind"] == "upstream-refresh":
                validate_storage(event["payload"]["record"], supplied)
            candidate._apply(deepcopy(event))
            candidate._data["host_maintenance"]["events"].append(deepcopy(event))
            previous = supplied
        candidate.projection_bounds()
        return candidate
    except (KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        raise ValueError("Malformed maintenance structure or reference.") from exc


def read_payload(path):
    path = safe_path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        require(
            stat.S_ISREG(info.st_mode) and info.st_size <= MAX_BYTES,
            "Select a bounded regular file.",
        )
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "Input exceeds 4 MiB.")
        data = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=lambda value: (_ for _ in ()).throw(
                ValueError("Nonfinite number.")
            ),
        )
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
        if isinstance(data, dict) and data.get("schema") in (7, 8):
            return stored_input(data)
        return data
    except (KeyError, TypeError, AttributeError, IndexError) as exc:
        raise ValueError("Malformed snapshot encoding or envelope.") from exc
    except (UnicodeError, RecursionError, OverflowError) as exc:
        raise ValueError("Malformed UTF-8 or excessive nesting.") from exc
    finally:
        os.close(fd)


def historical_record(data, now=None):
    require(isinstance(data, dict), "Record root must be an object.")
    if type(data.get("schema")) is int and data["schema"] == 7:
        validate_seed(data, now)
        return dict(
            label="Historical Live migration — explicit Continue qualified schema7 required",
            data=deepcopy(data),
        )
    return old_preview(data, now)


def from_dict(data, now=None, origin="administrator"):
    now = now or utcnow()
    candidate = validate_payload(data, now)
    try:
        candidate.reopen(origin, now)
    except ValueError as exc:
        if not any(word in str(exc) for word in ("limit", "MiB")):
            raise
        return dict(
            label="Immutable schema8 preview — no room for reopen", data=deepcopy(data)
        )
    return candidate


def load_record(path, now=None, origin="administrator"):
    data = read_payload(path)
    require(isinstance(data, dict), "Record root must be an object.")
    return (
        from_dict(data, now, origin)
        if type(data.get("schema")) is int and data["schema"] == 8
        else historical_record(data, now)
    )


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
        json.dumps(storage_form(data), indent=2, ensure_ascii=False, allow_nan=False),
    )


def report_html(session, now=None):
    """Show supplied facts and retained history without promoting healthy return."""
    summary = session.summary(now)
    data = session.to_dict()
    esc = lambda value: escape(str(value))
    rows = summary["rows"]
    if isinstance(rows, dict):
        rows = list(rows.values())
    table = "".join(
        "<tr><td>"
        + esc(row["check"])
        + "</td><td>"
        + esc(row["status"])
        + "</td><td>"
        + esc(row["reason"])
        + "</td></tr>"
        for row in rows
    )
    plan = session.plan or {}
    context = plan.get("context", session.template.plan["context"])
    placement = dict(
        selected=plan.get("selected_host_id"),
        peer=plan.get("peer_host_id"),
        route=plan.get("route"),
        phase=session.cycle.get("phase") if session.cycle else None,
        actual_test_and_engine_hosts=session.positions,
        host_states=session.host_states,
        original_host_boots=plan.get("host_boots"),
        original_test_binding=plan.get("test_binding"),
        original_engine=plan.get("engine"),
        manager_target=plan.get("manager_target"),
    )
    operations = []
    for action in session.actions.values():
        ref = session.ref(action["id"])
        state = session.action_state(ref)
        operations.append(
            "<tr><td>"
            + esc(action["action"])
            + "</td><td>"
            + esc(action["scope"]["target"])
            + "</td><td>"
            + esc(action["started_at"])
            + "</td><td>"
            + esc(state["ended_at"] or "unresolved")
            + "</td><td>"
            + esc(state["outcome"])
            + "</td><td>"
            + ("Yes" if session.qualified(ref) else "No")
            + "</td></tr>"
        )
    history = "".join(
        "<details><summary>"
        + esc(event["seq"])
        + " · "
        + esc(event["kind"])
        + " · "
        + esc(event["at"])
        + " · "
        + esc(event["origin"])
        + "</summary><pre>"
        + esc(report_json(event, indent=2, ensure_ascii=False))
        + "</pre></details>"
        for event in data["host_maintenance"]["events"]
    )
    return (
        '<!doctype html><html><head><meta charset="utf-8"><title>OLVM planned host maintenance record</title>'
        "<style>body{font:16px system-ui;max-width:1200px;margin:2rem auto;padding:1rem}"
        "td,th{border:1px solid #ccc;padding:.5rem;vertical-align:top}table{border-collapse:collapse;width:100%}"
        "pre,td,p,summary{white-space:pre-wrap;overflow-wrap:anywhere}details{margin:1rem 0}</style></head><body>"
        "<h1>Planned host maintenance</h1><h2>"
        + esc(summary["label"])
        + "</h2><p>"
        + (
            "Practice only — synthetic or mixed supplied evidence."
            if summary["practice_only"]
            else "Administrator-supplied evidence; no independent target verification."
        )
        + "</p><p>"
        + (
            "Two-host self-hosted Engine"
            if context.get("she_engine_vm_id")
            else "Three-node standalone Manager"
        )
        + ". Native operations are performed by the administrator. Sampled observations cannot guarantee zero downtime.</p>"
        + architecture("she" if context.get("she_engine_vm_id") else "standalone")
        + "<p>The architecture is illustrative. Actual selected-host, test-VM and Engine placement is recorded below.</p>"
        + "<h2>Intended and actual placement, phase and original boots</h2><pre>"
        + esc(json.dumps(placement, indent=2, ensure_ascii=False))
        + "</pre><table><tr><th>Check</th><th>Result</th><th>Reason</th></tr>"
        + table
        + "</table><h2>Unresolved obligations</h2><ul>"
        + "".join("<li>" + esc(item) + "</li>" for item in summary["blockers"])
        + "</ul><h2>Actual versus qualified actions</h2><table><tr><th>Action</th><th>Target</th><th>Actual start</th><th>Actual end</th><th>Reported outcome</th><th>Result qualified</th></tr>"
        + "".join(operations)
        + "</table><h2>Native actions, correlated evacuation, monitoring and issue history</h2>"
        + history
        + "<h2>Remaining work</h2><p>"
        + esc("; ".join(summary["pending"]))
        + "</p><details><summary>Immutable live-migration seed and original creation/start history</summary><pre>"
        + esc(report_json(data["base"], indent=2, ensure_ascii=False))
        + "</pre></details></body></html>"
    )


def export_html(session, directory, now=None):
    require(
        not session.pending,
        "Record or explicitly discard unfinished drafts before export.",
    )
    validate_payload(session.to_dict(), now)
    return write_new(safe_path(directory), "html", report_html(session, now))
