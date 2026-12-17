"""Strict schema4 replay and escaped local artifacts, without execution."""

from copy import deepcopy
from html import escape
import json
from deployment_catalog import RULESET, SOURCE
from deployment_model import DeploymentSession, display_values
from preparation_model import require, bounded_text
from preparation_records import (
    validate_payload as validate_b,
    historical_record as legacy_preview,
    limits,
    read_payload,
    safe_path,
    MAX_BYTES,
)
from poc_workbook import write_new
from readiness_model import stamp, utcnow


def validate_payload(data, now=None):
    now = now or utcnow()
    try:
        limits(data)
        require(
            isinstance(data, dict)
            and set(data)
            == {"schema", "record_id", "created_at", "preparation", "deployment"}
            and type(data["schema"]) is int
            and data["schema"] == 4,
            "Invalid deployment envelope.",
        )
        require(
            bounded_text(data["record_id"], 100, False)
            and bounded_text(data["created_at"], 100, False),
            "Invalid record identity/time.",
        )
        require(stamp(data["created_at"]) <= now, "Future record creation.")
        d = data["deployment"]
        require(
            isinstance(d, dict)
            and set(d) == {"ruleset", "source", "events"}
            and d["ruleset"] == RULESET
            and d["source"] == SOURCE,
            "Unsupported deployment source/ruleset.",
        )
        require(
            isinstance(d["events"], list) and len(d["events"]) <= 2500,
            "Invalid journal size/type.",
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
        s = DeploymentSession.from_b(
            validate_b(data["preparation"]), stamp(data["created_at"])
        )
        s._data["record_id"] = data["record_id"]
        for event in d["events"]:
            require(
                bounded_text(event.get("at"), 100, False) and stamp(event["at"]) <= now,
                "Invalid/future journal time.",
            )
            s._apply(deepcopy(event))
            s._data["deployment"]["events"].append(deepcopy(event))
            s.check_bounds()
        validate_b(s.b.to_dict())
        s.check_bounds()
        return s
    except (KeyError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        raise ValueError("Malformed deployment record structure/reference.") from exc


def from_dict(data, now=None, origin="administrator-supplied"):
    now = now or utcnow()
    candidate = validate_payload(data, now)
    candidate.reopen(now, origin)
    return candidate


def historical_record(data):
    if (
        isinstance(data, dict)
        and type(data.get("schema")) is int
        and data["schema"] == 3
    ):
        validate_b(data)
        return dict(
            label="Historical Checkpoint B — deployment verification and pre-action reviews absent",
            data=deepcopy(data),
        )
    return legacy_preview(data)


def load_record(path, now=None, origin="administrator-supplied"):
    data = read_payload(path)
    return (
        from_dict(data, now, origin)
        if isinstance(data, dict) and data.get("schema") == 4
        else historical_record(data)
    )


def continue_b(data, now=None, origin="administrator-supplied"):
    now = now or utcnow()
    b = validate_b(data)
    s = DeploymentSession.from_b(b, now)
    s.reopen(now, origin)
    return s


def save_record(session, directory):
    require(
        not session.pending and not session.b.pending, "Settle drafts before saving."
    )
    data = session.to_dict()
    validate_payload(data)
    return write_new(
        safe_path(directory),
        "json",
        json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False),
    )


def report_json(value, **options):
    """Render nested historical evidence without disclosing retained sign-in URLs."""

    def safe(item):
        if isinstance(item, list):
            return [safe(child) for child in item]
        if isinstance(item, dict):
            return {
                key: safe(child)
                for key, child in display_values(
                    item, "[historical endpoint withheld]"
                ).items()
            }
        return item

    return json.dumps(safe(value), **options)


def report_html(session, now=None):
    require(
        not session.pending and not session.b.pending, "Settle drafts before exporting."
    )
    now = now or utcnow()
    validate_payload(session.to_dict(), now)
    summary = session.summary(now)

    def e(value):
        return escape(str(value), quote=True)

    def table(headers, rows):
        return (
            "<table><thead><tr>"
            + "".join("<th>" + e(h) + "</th>" for h in headers)
            + "</tr></thead><tbody>"
            + "".join(
                "<tr>" + "".join("<td>" + e(c) + "</td>" for c in row) + "</tr>"
                for row in rows
            )
            + "</tbody></table>"
        )

    chunks = [
        "<!doctype html><html lang='en'><meta charset='utf-8'><title>OLVM Deploy and verify</title><style>body{font:16px system-ui;max-width:1200px;margin:2rem auto;padding:1rem;color:#243333}table{border-collapse:collapse;width:100%;table-layout:fixed}th,td{border:1px solid #bbb;padding:.5rem;text-align:left;vertical-align:top;overflow-wrap:anywhere}pre{white-space:pre-wrap;overflow-wrap:anywhere}h2{margin-top:2rem}</style><main><h1>OLVM Deploy and verify</h1>",
        "<p>"
        + e(summary["state"])
        + "</p><p>Assessment time: "
        + e(now.isoformat())
        + "</p>",
        "<h2>Topology and intended bindings</h2><p>"
        + e(session.plan["topology"])
        + "</p>",
        table(
            ["Target", "Inventory", "FQDN"],
            [(t["id"], t["inventory_id"], t["fqdn"]) for t in session.plan["targets"]],
        ),
        table(["Choice", "Intended value"], session.choices.items()),
        "<h2>Independent verification</h2>",
        table(["Binding", "State", "Reason"], summary["results"]),
        "<h2>Observations and original collection times</h2>",
    ]
    chunks.append(
        table(
            [
                "Binding / ID",
                "Observed / supplied",
                "Action / provenance",
                "Typed observed values",
            ],
            [
                (
                    o["key"] + " / " + o["id"],
                    o["observed_at"] + " / " + o["at"],
                    o["action_id"] + " / " + o["origin"],
                    report_json(o["values"], ensure_ascii=False),
                )
                for o in session.observations.values()
            ],
        )
    )
    chunks += [
        "<h2>Pre-action reviews</h2>",
        table(
            ["ID / action / target", "Reviewed / expiry", "Reviewer / rationale"],
            [
                (
                    r["id"] + " / " + r["action"] + " / " + r["target"],
                    r["at"] + " / " + r["expiry"],
                    r["reviewer"] + " / " + r["rationale"],
                )
                for r in session.receipts
            ],
        ),
        "<h2>Actual native outcomes</h2>",
        table(
            [
                "Action / target",
                "Actual start / end / reported",
                "Receipt / qualified",
                "Outcome / details",
            ],
            [
                (
                    a["action"] + " / " + a["target"],
                    a["start"] + " / " + a["end"] + " / " + a["at"],
                    a["receipt_id"] + " / " + str(a["qualified"]),
                    a["outcome"] + " / " + a["details"],
                )
                for a in session.actions
            ],
        ),
        "<h2>Issues and corrections</h2>",
        table(
            ["ID / affected", "State / facts", "Correction / resolution history"],
            [
                (
                    i["id"] + " / " + ", ".join(i["keys"]),
                    session.issue_state(i, now) + " / " + i["observed"],
                    json.dumps(
                        dict(
                            corrections=i["corrections"], resolutions=i["resolutions"]
                        ),
                        ensure_ascii=False,
                    ),
                )
                for i in session.issues
            ],
        ),
        "<h2>Retained observation history</h2><pre>"
        + e(report_json(session.history, indent=2, ensure_ascii=False))
        + "</pre>",
        "<h2>Current blockers</h2><ul>"
        + "".join("<li>" + e(x) + "</li>" for x in summary["blockers"])
        + "</ul>",
        "<h2>Later PoC work remains pending</h2><ul>"
        + "".join("<li>" + e(x) + "</li>" for x in summary["pending"])
        + "</ul><p>Supplied evidence only; no live target inspected by this notebook.</p></main></html>",
    ]
    return "".join(chunks)


def export_report(session, directory, now=None):
    return write_new(safe_path(directory), "html", report_html(session, now))
