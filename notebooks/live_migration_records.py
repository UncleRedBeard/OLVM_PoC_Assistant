"""Strict transactional schema7 persistence with independent embedded budgets."""

from copy import deepcopy
from datetime import timedelta
from html import escape
import json
from deployment_records import report_json
import math
import os
import stat
from preparation_model import require
from preparation_records import MAX_BYTES, safe_path
from readiness_model import stamp, utcnow
from poc_workbook import write_new
from template_vm_catalog import exact, identifier, text
from template_vm_records import (
    counts as old_counts,
    CAPS,
    owner_inventory as old_owners,
    unique_object,
    validate_payload as validate_seed,
    historical_record as old_preview,
)
from storage_network_model import retained_ids
from live_migration_catalog import RULESET, STANDALONE_RULESET, SHE_RULESET, SOURCES


def limits(value, depth=0):
    require(depth <= 30, "Record nesting exceeds 30.")
    if isinstance(value, dict):
        for k, v in value.items():
            text(k)
            limits(v, depth + 1)
    elif isinstance(value, list):
        for v in value:
            limits(v, depth + 1)
    elif isinstance(value, str):
        text(value, empty=True)
    elif isinstance(value, float):
        require(math.isfinite(value), "Nonfinite number.")
    else:
        require(value is None or type(value) in (int, bool), "Unsupported primitive.")


def counts(data):
    result = old_counts(data)

    def visit(value):
        if isinstance(value, dict):
            if value.get("kind") == "upstream-refresh":
                result["snapshots"] += 1
            for k, v in value.items():
                if k == "samples" and isinstance(v, list):
                    result["observations"] += len(v)
                if k == "first_sample" and isinstance(v, dict):
                    result["observations"] += 1
                visit(v)
        elif isinstance(value, list):
            for v in value:
                visit(v)

    visit(data)
    return result


def storage_form(data):
    from migration_snapshot import compact

    return compact(data, counts, CAPS["observations"])


def stored_input(data):
    from migration_snapshot import expand

    wire_bounds(data)
    return expand(data, counts, CAPS["observations"])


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
        len(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False).encode())
        <= MAX_BYTES,
        "Canonical record exceeds 4 MiB.",
    )
    result = counts(data)
    for name, cap in CAPS.items():
        require(
            result[name] <= cap,
            "Aggregate " + name + " limit exceeded; preserve original history.",
        )
    return result


def owner_inventory(data):
    owners = old_owners(data)
    owner = data["record_id"]
    require(
        owner not in owners and owner not in retained_ids(data["base"]),
        "Outer owner collides with retained identity.",
    )
    snapshots = {}

    def visit(v, storage_suffix=False):
        if isinstance(v, dict):
            if storage_suffix and "events" in v:
                require(
                    all(event["id"] not in owners for event in v["events"]),
                    "Storage suffix event ID collides with a retained record owner.",
                )
            if v.get("schema") in (4, 5, 6) and "record_id" in v:
                extension = {
                    4: "deployment",
                    5: "storage_networking",
                    6: "template_vm",
                }[v["schema"]]
                prior = snapshots.get(v["record_id"])
                events = v[extension]["events"]
                if prior is not None:
                    shorter, longer = sorted((prior, events), key=len)
                    require(
                        longer[: len(shorter)] == shorter,
                        "Same owner snapshots are not append-only prefixes.",
                    )
                snapshots[v["record_id"]] = events
            for key, item in v.items():
                compact = (
                    key == "payload"
                    and v.get("kind") == "upstream-refresh"
                    and "events" in item
                )
                visit(item, storage_suffix or compact)
        elif isinstance(v, list):
            for item in v:
                visit(item, storage_suffix)

    visit(data)
    for event in data["live_migration"]["events"]:
        require(
            event["id"] not in owners and event["id"] != owner,
            "Event ID collides with record owner.",
        )
        if event["kind"] == "upstream-refresh":
            require(
                owner not in retained_ids(event["payload"]),
                "Outer owner collides with refresh.",
            )
    return owners


def validate_payload(data, now=None):
    from live_migration_model import LiveMigrationSession

    from migration_snapshot import has_encoding

    now = now or utcnow()
    try:
        if has_encoding(data):
            data = stored_input(data)
        check_bounds(data)
        exact(data, ("schema", "record_id", "created_at", "base", "live_migration"))
        require(
            type(data["schema"]) is int and data["schema"] == 7,
            "Unsupported schema7 envelope.",
        )
        identifier(data["record_id"])
        created = stamp(data["created_at"])
        require(created <= now, "Future envelope creation.")
        ext = data["live_migration"]
        exact(ext, ("ruleset", "sources", "events"))
        require(
            ext["ruleset"] in (RULESET, STANDALONE_RULESET, SHE_RULESET)
            and isinstance(ext["sources"], list)
            and 1 <= len(ext["sources"]) <= 60
            and len(set(ext["sources"])) == len(ext["sources"])
            and all(x in SOURCES for x in ext["sources"]),
            "Unknown or duplicate source/ruleset.",
        )
        require(isinstance(ext["events"], list), "Invalid events.")
        owner_inventory(data)
        seed = validate_seed(data["base"], created, historical=True)
        s = LiveMigrationSession._empty(
            seed, created, data["record_id"], ext["ruleset"]
        )
        s._data["base"] = deepcopy(data["base"])
        s._data["live_migration"]["sources"] = list(ext["sources"])
        for event in ext["events"]:
            require(stamp(event["at"]) <= now, "Future event.")
            s._apply(deepcopy(event))
            s._data["live_migration"]["events"].append(deepcopy(event))
        s.projection_bounds()
        return s
    except (KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        raise ValueError("Malformed migration structure or reference.") from exc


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
            parse_constant=lambda v: (_ for _ in ()).throw(
                ValueError("Nonfinite number.")
            ),
        )
        limits(data)
        if isinstance(data, dict) and data.get("schema") == 7:
            return stored_input(data)
        return data
    except (KeyError, TypeError, AttributeError, IndexError) as exc:
        raise ValueError("Malformed snapshot encoding or envelope.") from exc
    except (UnicodeError, RecursionError, OverflowError) as exc:
        raise ValueError("Malformed UTF-8 or excessive nesting.") from exc
    finally:
        os.close(fd)


def historical_record(data, now=None):
    if type(data.get("schema")) is int and data["schema"] == 6:
        validate_seed(data, now)
        return dict(
            label="Historical Template and test VM — explicit Continue qualified schema6 required",
            data=deepcopy(data),
        )
    return old_preview(data, now)


def from_dict(data, now=None, origin="administrator"):
    now = now or utcnow()
    s = validate_payload(data, now)
    try:
        s.reopen(origin, now)
    except ValueError as exc:
        if not any(word in str(exc) for word in ("limit", "MiB")):
            raise
        return dict(
            label="Immutable schema7 preview — no room for reopen", data=deepcopy(data)
        )
    return s


def load_record(path, now=None, origin="administrator"):
    data = read_payload(path)
    require(isinstance(data, dict), "Record root must be an object.")
    return (
        from_dict(data, now, origin)
        if type(data.get("schema")) is int and data["schema"] == 7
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


def architecture_html(session):
    """Draw retained topology and label intention separately from observed facts."""
    plan = session.plan
    if not plan:
        return "<p>Select the observed source and intended peer before the move diagram appears.</p>"
    ctx = plan["context"]
    hosts = ctx["host_ids"]
    she = ctx["she_engine_vm_id"] is not None
    observed = session.placement
    owner = "unknown"
    if she:
        owners = {
            row["values"]["owner"]
            for key, row in session.upstream.base.observations.items()
            if key.startswith("E05|")
        }
        if len(owners) == 1:
            owner = next(iter(owners))
    engine_label = "Separate SHE Engine VM" if she else "Dedicated Engine node"
    engine_x = 80 if owner == "host01" else 460 if owner == "host02" else 270
    engine_y = 135 if she and owner in ("host01", "host02") else 15
    direction = (
        "host01 → host02" if plan["source_host_id"] == hosts[0] else "host02 → host01"
    )
    boxes = ""
    for index, x in enumerate((40, 420)):
        label = "host0" + str(index + 1)
        vm = "Observed test VM" if observed == hosts[index] else "KVM host"
        boxes += f'<rect x="{x}" y="100" width="340" height="160" rx="12" fill="#eef4f8" stroke="#42677e"/><text x="{x+170}" y="127" text-anchor="middle">{label}</text><text x="{x+170}" y="232" text-anchor="middle">{vm}</text>'
    svg = f'<svg viewBox="0 0 800 340" role="img" aria-label="Retained deployment and intended migration" style="width:100%;max-width:850px;font:16px system-ui;fill:#17374a" xmlns="http://www.w3.org/2000/svg">{boxes}<rect x="{engine_x}" y="{engine_y}" width="260" height="50" rx="8" fill="#d8e8ec" stroke="#326cac"/><text x="{engine_x+130}" y="{engine_y+30}" text-anchor="middle">{engine_label}</text><text x="400" y="85" text-anchor="middle">Intended move: {direction}</text><path d="M210 260V280H590V260" fill="none" stroke="#42677e"/><rect x="200" y="285" width="400" height="40" rx="8" fill="#e8eeea" stroke="#42677e"/><text x="400" y="311" text-anchor="middle">Shared VM data — same disk and network</text></svg>'
    details = (
        "<p>Topology: "
        + ("two-host SHE" if she else "three-node standalone Manager")
        + ". Intended source: "
        + escape(plan["source_host_id"])
        + "; destination: "
        + escape(plan["destination_host_id"])
        + ". Observed test VM: "
        + escape(observed or "unknown / in transit")
        + ".</p>"
    )
    if she:
        details += (
            "<p>Separate Engine VM: "
            + escape(ctx["she_engine_vm_id"])
            + "; retained observed Engine owner: "
            + escape(owner)
            + "; separate Engine domain: "
            + escape(ctx["she_domain_id"])
            + ". These are supplied observations, not a new live poll.</p>"
        )
    return svg + details


def report_html(session, now=None):
    summary = session.summary(now)
    esc = lambda v: escape(str(v))
    rows = "".join(
        "<tr><td>" + esc(k) + "</td><td>" + esc(s) + "</td><td>" + esc(r) + "</td></tr>"
        for k, s, r in summary["results"]
    )
    plan = session.plan or {}
    placement = f"Intended {plan.get('source_host_id','unselected')} → {plan.get('destination_host_id','unselected')}; observed {session.placement or 'unknown/in transit'}; generation {session.generation}"
    outcome = ""
    if session.strict_from is not None and session.migration():
        move = session.migration()
        report = session.operation_state(session.ref(move["id"]))["report"]
        dest = session.current("LM06")
        boot = ((dest or {}).get("values") or {}).get("boot_id")
        boot_status = (
            "Changed boot identity retained"
            if session.continuity_broken
            else (
                "Same boot ID observed"
                if boot == session.boot
                else "Awaiting destination boot evidence"
            )
        )
        outcome = (
            "<h2>Migration outcome</h2><p>Native outcome: "
            + esc(report["outcome"])
            + ". Original boot: "
            + esc(session.seed.binding["boot_id"])
            + ". Destination boot: "
            + esc(boot or "unobserved")
            + ". "
            + boot_status
            + ".</p>"
        )
        series = (session.current("LM11") or {}).get("values")
        if series:
            from live_migration_catalog import coverage_result

            samples = series["samples"]
            monitor = session.resolve_ref(series["monitor_ref"], ("action",))
            start, end = stamp(monitor["started_at"]), stamp(series["ended_at"])
            if report["ended_at"] and session.plan:
                protocol = session.plan["observation_protocol"]
                metrics = coverage_result(
                    protocol,
                    start,
                    end,
                    samples,
                    stamp(move["started_at"]),
                    stamp(report["ended_at"]),
                    check_responses=session.she_walkthrough
                    and session.current_rules(move["seq"]),
                )
                slots = 1 + (end - start) // timedelta(
                    milliseconds=protocol["interval_ms"]
                )
                unobserved = max(
                    0, slots - len({x["index"] for x in samples if x["index"] <= slots})
                )
                outcome += (
                    f"<p>Samples supplied: {len(samples)}. Failed exchanges: {metrics['failures']}. "
                    f"Explicitly missing: {metrics['missing']}. Scheduled slots without a row: {unobserved}. "
                    f"Longest consecutive sampled failure span: {metrics['longest_failure_span_ms']} ms. "
                    f"Clock uncertainty: {protocol['uncertainty_ms']} ms. "
                    "Read LM11 below for coverage qualification.</p>"
                )
        if series and series.get("observer"):
            observer = series["observer"]
            outcome += (
                "<p>Independent observer "
                + esc(observer["client_fqdn"])
                + " → guest "
                + esc(observer["guest_address"])
                + ": "
                + esc(observer["received"])
                + " replies from "
                + esc(observer["sent"])
                + " packets sent. Last positive reply "
                + esc(observer["last_reply_at"])
                + ".</p>"
            )
    if session.she_walkthrough and session.plan:
        health = session.current("LM01")
        if health and (views := health.get("values")) and "host01" in views:
            status, _ = session.assess(health, now or utcnow())
            outcome += (
                "<h2>Hosted Engine observations</h2><p>LM01 " + esc(status) + "</p><ul>"
            )
            for role in ("host01", "host02"):
                view = views[role]
                outcome += (
                    "<li>"
                    + esc(
                        f"{role} · {view['client_fqdn']} · {view['collected_at']} · host {view['portal_state']} · Manager {view['manager_vm_id']} on {view['owner']} · healthy/current {view['healthy_current']} · local maintenance {view['local_maintenance']} · global maintenance {view['global_maintenance']}"
                    )
                    + "</li>"
                )
            outcome += "</ul>"
    history = "".join(
        "<details><summary>"
        + esc(e["seq"])
        + " · "
        + esc(e["kind"])
        + " · "
        + esc(e["at"])
        + " · "
        + esc(e["origin"])
        + "</summary><pre>"
        + esc(report_json(e, indent=2, ensure_ascii=False))
        + "</pre></details>"
        for e in session.to_dict()["live_migration"]["events"]
    )
    return (
        '<!doctype html><html><head><meta charset="utf-8"><title>OLVM live migration record</title><style>body{font:16px system-ui;max-width:1200px;margin:2rem auto;padding:1rem}td,th{border:1px solid #ccc;padding:.5rem;vertical-align:top}table{border-collapse:collapse;width:100%}pre,td,p,summary{white-space:pre-wrap;overflow-wrap:anywhere}details{margin:1rem 0}</style></head><body><h1>Live migration</h1><h2>'
        + esc(summary["state"])
        + "</h2><p>"
        + esc(summary["provenance"])
        + "</p>"
        + architecture_html(session)
        + "<p>"
        + esc(placement)
        + "</p>"
        + outcome
        + "<p>"
        + esc(summary["limits"])
        + "</p><table><tr><th>Check</th><th>Result</th><th>Reason</th></tr>"
        + rows
        + "</table><h2>Unresolved obligations</h2><ul>"
        + "".join("<li>" + esc(g) + "</li>" for g in summary["blockers"])
        + "</ul><h2>Native actions, observations and issue history</h2>"
        + history
        + "<h2>Remaining work</h2><p>"
        + esc("; ".join(summary["pending"]))
        + "</p><details><summary>Immutable template/VM seed</summary><pre>"
        + esc(report_json(session.to_dict()["base"], indent=2, ensure_ascii=False))
        + "</pre></details></body></html>"
    )


def export_html(session, directory, now=None):
    require(not session.pending, "Record or discard pending edits before export.")
    validate_payload(session.to_dict(), now)
    return write_new(safe_path(directory), "html", report_html(session, now))
