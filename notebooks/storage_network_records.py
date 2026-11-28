"""Detached schema5 replay and escaped local records; no target access."""

from copy import deepcopy
from html import escape
import json
from deployment_records import report_json
from deployment_records import (
    validate_payload as validate_deployment,
    historical_record as legacy_preview,
)
from preparation_records import limits, read_payload, safe_path, MAX_BYTES
from preparation_model import require, bounded_text
from poc_workbook import write_new
from readiness_model import stamp, utcnow
from storage_network_catalog import RULESET, SHE_NFS_RULESET, SOURCES, exact
from storage_network_model import StorageNetworkSession, retained_ids, record_owners


def validate_payload(data, now=None):
    now = now or utcnow()
    try:
        limits(data)
        exact(
            data,
            ("schema", "record_id", "created_at", "base", "storage_networking"),
            "schema5 envelope",
        )
        require(
            type(data["schema"]) is int and data["schema"] == 5, "Unsupported schema."
        )
        require(bounded_text(data["record_id"], 100, False), "Invalid record ID.")
        created = stamp(data["created_at"])
        require(created <= now, "Future envelope creation.")
        ext = data["storage_networking"]
        exact(ext, ("ruleset", "sources", "events"), "extension")
        require(
            ext["ruleset"] in (RULESET, SHE_NFS_RULESET) and ext["sources"] == SOURCES,
            "Unsupported rules/source revision.",
        )
        require(
            isinstance(ext["events"], list) and len(ext["events"]) <= 2500,
            "Invalid event collection.",
        )
        require(
            len(
                json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False).encode(
                    "utf-8"
                )
            )
            <= MAX_BYTES,
            "Serialized record exceeds 4 MiB.",
        )
        record_owners(data)
        seed = validate_deployment(data["base"], created)
        require(
            data["record_id"] not in retained_ids(seed.to_dict()),
            "Duplicate seed/envelope identity.",
        )
        s = StorageNetworkSession.from_deployment(seed, created, ruleset=ext["ruleset"])
        s.ids.discard(s._data["record_id"])
        s._data["record_id"] = data["record_id"]
        s.ids.add(data["record_id"])
        for event in ext["events"]:
            require(stamp(event["at"]) <= now, "Future event.")
            s._apply(deepcopy(event))
            s._data["storage_networking"]["events"].append(deepcopy(event))
            s.check_bounds()
        s.check_bounds()
        return s
    except (KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        raise ValueError("Malformed storage/network structure or reference.") from exc


def from_dict(data, now=None, origin="administrator-supplied"):
    now = now or utcnow()
    candidate = validate_payload(data, now)
    candidate.reopen(origin, now)
    return candidate


def historical_record(data, now=None):
    if (
        isinstance(data, dict)
        and type(data.get("schema")) is int
        and data["schema"] == 4
    ):
        validate_deployment(data, now)
        return dict(
            label="Historical deployment — storage/network extension absent",
            data=deepcopy(data),
        )
    return legacy_preview(data)


def load_record(path, now=None, origin="administrator-supplied"):
    data = read_payload(path)
    return (
        from_dict(data, now, origin)
        if isinstance(data, dict) and data.get("schema") == 5
        else historical_record(data, now)
    )


def continue_deployment(data, now=None):
    now = now or utcnow()
    return StorageNetworkSession.from_deployment(validate_deployment(data, now), now)


def save_record(session, directory, now=None):
    require(not session.pending, "Record or discard unfinished drafts before saving.")
    data = session.to_dict()
    validate_payload(data, now)
    return write_new(
        safe_path(directory),
        "json",
        json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False),
    )


def report_html(session, now=None):
    require(
        not session.pending, "Record or discard unfinished drafts before exporting."
    )
    now = now or utcnow()
    checked = validate_payload(session.to_dict(), now)
    summary = checked.summary(now)

    def e(v):
        return escape(str(v), quote=True)

    def table(headers, rows):
        return (
            "<table><tr>"
            + "".join("<th>" + e(h) + "</th>" for h in headers)
            + "</tr>"
            + "".join(
                "<tr>" + "".join("<td>" + e(v) + "</td>" for v in row) + "</tr>"
                for row in rows
            )
            + "</table>"
        )

    return (
        "<!doctype html><html lang='en'><meta charset='utf-8'><title>OLVM Storage and networks</title><style>body{font:16px system-ui;max-width:1200px;margin:2rem auto;padding:1rem}table{width:100%;table-layout:fixed;border-collapse:collapse}th,td{border:1px solid #aaa;padding:.5rem;vertical-align:top;overflow-wrap:anywhere}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><main><h1>OLVM Storage and networks</h1>"
        + "<p>"
        + e(summary["state"])
        + "</p><p>"
        + e(summary["provenance"])
        + "</p><p>Assessed: "
        + e(now.isoformat())
        + "</p>"
        + "<h2>Topology and plan</h2><pre>"
        + e(json.dumps(session.plan, indent=2))
        + "</pre>"
        + "<h2>Independent host and object evidence</h2>"
        + table(["Binding", "Status", "Reason"], summary["results"])
        + "<h2>Current observations and original collection times</h2>"
        + table(
            [
                "Binding / observation ID",
                "Observed / supplied",
                "Origin / action",
                "Observed values",
            ],
            [
                (
                    k + " / " + o["id"],
                    o["observed_at"] + " / " + o["at"],
                    o["origin"] + " / " + o["action_id"],
                    json.dumps(o["values"]),
                )
                for k, o in checked.observations.items()
            ],
        )
        + "<h2>Actual native outcomes</h2>"
        + table(
            ["Action/host", "Start/end/reported", "Outcome/qualified", "Effects"],
            [
                (
                    a["action"] + "/" + a["host"],
                    a["start"] + " / " + a["end"] + " / " + a["at"],
                    a["outcome"] + " / " + str(checked.qualified(a)),
                    json.dumps(a["effects"]),
                )
                for a in checked.actions.values()
            ],
        )
        + "<h2>Existing-state attempts</h2><pre>"
        + e(json.dumps(checked.existing_attempts, indent=2))
        + "</pre>"
        + "<h2>Review receipts</h2><pre>"
        + e(json.dumps(checked.receipts, indent=2))
        + "</pre>"
        + "<h2>Issues, corrections and rechecks</h2><pre>"
        + e(json.dumps(checked.issues, indent=2))
        + "</pre>"
        + "<h2>Retained event history and provenance</h2>"
        + table(
            ["ID/kind", "Time/origin", "Facts"],
            [
                (
                    ev["id"] + "/" + ev["kind"],
                    ev["at"] + " / " + ev["origin"],
                    report_json(ev["payload"]),
                )
                for ev in checked._data["storage_networking"]["events"]
            ],
        )
        + "<h2>Blockers</h2><ul>"
        + "".join("<li>" + e(v) + "</li>" for v in summary["blockers"])
        + "</ul>"
        + "<h2>Later — not verified</h2><ul>"
        + "".join("<li>" + e(v) + "</li>" for v in summary["pending"])
        + "</ul><p>Administrator-supplied observations only. No target inspected or changed by this notebook.</p></main></html>"
    )


def export_report(session, directory, now=None):
    return write_new(safe_path(directory), "html", report_html(session, now))
