"""Local presentation and evidence record for the representative PoC notebook.

This module does not connect to hosts, execute supplied text, or install OLVM.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
import re
import shlex
from uuid import uuid4

import ipywidgets as widgets


TOPOLOGIES = {
    "standalone": "Three-node standalone Manager · preferred",
    "she": "Two-node self-hosted engine (SHE)",
}
LIMITATION = (
    "This checks supplied OS identity only. Minimal Install, kernel eligibility, "
    "repositories, DNS/time, networking, storage, and OLVM support/readiness remain unverified."
)
SAMPLE = 'NAME="Oracle Linux Server"\nID="ol"\nVERSION_ID="9.4"\n'
STYLE = """
<style>
.poc {font:15px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
 color:#172f43; max-width:960px; background:#fff; padding:16px; box-sizing:border-box}
.poc h2,.poc h3 {color:#172f43; margin:8px 0 12px}
.poc .muted {color:#526272} .poc .notice {border-left:4px solid #a75b15;
 padding:10px 14px; background:#fff8ed; margin:12px 0}
.poc .result {border-left:4px solid #007e80; padding:12px 16px; background:#eef8f8}
.poc pre {white-space:pre-wrap;overflow-wrap:anywhere;background:#f6f8fa;
 color:#172f43;padding:12px;font:13px/1.5 Menlo,Consolas,monospace}
.poc table {border-collapse:collapse;width:100%;font-size:14px}
.poc th,.poc td {text-align:left;padding:9px;border-bottom:1px solid #dde5eb;vertical-align:top}
.poc svg {width:100%;height:auto;display:block} .poc .tag {font-size:12px;
 text-transform:uppercase;letter-spacing:.08em;color:#007e80;font-weight:700}
</style>
"""


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def targets(topology: str) -> tuple[str, ...]:
    return ("Engine", "KVM host01", "KVM host02") if topology == "standalone" else (
        ("KVM host01", "KVM host02") if topology == "she" else ()
    )


def assess_os_release(raw: str) -> tuple[str, str]:
    """Parse os-release as data, without sourcing or evaluating shell syntax."""
    if not raw.strip():
        return "No evidence", "Paste the target's OS-release output, then interpret it."
    if len(raw) > 8192:
        return "Malformed evidence", "Use only /etc/os-release output (at most 8,192 characters)."
    values: dict[str, str] = {}
    try:
        for line in raw.splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            key, separator, value = line.partition("=")
            if not separator or not re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
                raise ValueError("invalid assignment")
            # Full comment lines are handled above; retain inline identity suffixes.
            parts = shlex.split(value, comments=False, posix=True)
            if len(parts) > 1 or key in values:
                raise ValueError("ambiguous field")
            values[key] = parts[0] if parts else ""
        distro = values.get("ID", "")
        version = values.get("VERSION_ID", "")
        if not re.fullmatch(r"[a-z0-9._-]+", distro) or not re.fullmatch(r"\d+(?:\.\d+)*", version):
            raise ValueError("missing or invalid identity")
    except ValueError:
        return "Malformed evidence", "Expected unambiguous ID and VERSION_ID fields from /etc/os-release."
    if distro == "ol" and version.split(".")[0] in {"8", "9"}:
        return "Baseline identity matches", f"Supplied data identifies Oracle Linux {version}. " + LIMITATION
    return "Baseline mismatch", (
        f"Supplied ID={distro}, VERSION_ID={version} differs from the agreed Oracle Linux 8/9 baseline. "
        "Review the selected target and environment with the SC before proceeding."
    )


@dataclass
class Record:
    topology: str = ""
    target: str = ""
    origin: str = "administrator"
    evidence: str = ""
    note: str = ""
    reviewed_at: str = ""

    def update(self, **changes: str) -> None:
        """Invalidate an assessment whenever its inputs change."""
        for key, value in changes.items():
            if key not in {"topology", "target", "origin", "evidence", "note"}:
                raise ValueError("Unknown record field")
            if getattr(self, key) != value:
                setattr(self, key, value)
                self.reviewed_at = ""

    def interpret(self) -> tuple[str, str]:
        if not self.topology or self.target not in targets(self.topology):
            return "Choose a target", "Select the deployment type and the node whose output you are reviewing."
        self.reviewed_at = now_utc()
        return assess_os_release(self.evidence)

    def result(self) -> tuple[str, str]:
        if not self.reviewed_at:
            return "Not interpreted", "Inputs are new or changed. Interpret them before using this record."
        return assess_os_release(self.evidence)


def architecture(topology: str) -> str:
    """Return a generic SVG only after an explicit valid deployment choice."""
    if topology not in TOPOLOGIES:
        return '<p class="muted">Choose your deployment type to see the planned architecture.</p>'
    standalone = topology == "standalone"
    engine = (
        '<rect x="280" y="20" width="280" height="65" rx="8" fill="#e7eff8" stroke="#326cac"/>'
        '<text x="420" y="46" text-anchor="middle" font-weight="700">Dedicated Engine node</text>'
        '<text x="420" y="68" text-anchor="middle" font-size="13">Standalone Manager</text>'
        '<path d="M420 85V110" stroke="#326cac" stroke-width="2"/>'
    ) if standalone else (
        '<text x="420" y="45" text-anchor="middle" font-weight="700">Engine runs as a VM on these hosts</text>'
        '<text x="420" y="70" text-anchor="middle" font-size="13">Two physical KVM nodes · placement shown is illustrative</text>'
    )
    vm_engine = "" if standalone else (
        '<rect x="75" y="184" width="260" height="37" rx="5" fill="#e7eff8" stroke="#326cac"/>'
        '<text x="205" y="208" text-anchor="middle" font-size="14">Engine VM (SHE)</text>'
    )
    storage = "Shared VM-data storage" if standalone else "Shared VM-data storage + separate SHE Engine storage"
    title = "Three-node standalone Manager" if standalone else "Two-node self-hosted engine"
    return f'''<svg viewBox="0 0 840 440" role="img" aria-label="{title} planned architecture"
 xmlns="http://www.w3.org/2000/svg" style="font-family:system-ui,sans-serif;font-size:15px;fill:#172f43">
 <defs><marker id="poc-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto-start-reverse"><path d="M0 0L8 4L0 8" fill="#007e80"/></marker></defs>
 {engine}
 <path d="M205 132V110H635V132" fill="none" stroke="#326cac" stroke-width="2"/>
 <text x="420" y="102" text-anchor="middle" font-size="13">Management network</text>
 <rect x="50" y="132" width="310" height="175" rx="9" fill="#f6f8fa" stroke="#8395a5"/>
 <rect x="480" y="132" width="310" height="175" rx="9" fill="#f6f8fa" stroke="#8395a5"/>
 <text x="205" y="161" text-anchor="middle" font-weight="700">KVM host01</text>
 <text x="635" y="161" text-anchor="middle" font-weight="700">KVM host02</text>
 {vm_engine}
 <rect x="75" y="238" width="260" height="43" rx="5" fill="#e2f3ef" stroke="#007e80"/>
 <text x="205" y="265" text-anchor="middle">Oracle Linux test VM</text>
 <rect x="505" y="238" width="260" height="43" rx="5" fill="#fff" stroke="#007e80" stroke-dasharray="5 4"/>
 <text x="635" y="265" text-anchor="middle">Migration destination</text>
 <path d="M340 258H500" stroke="#007e80" stroke-width="2" marker-end="url(#poc-arrow)"/>
 <text x="420" y="230" text-anchor="middle" font-size="12">Live migration</text>
 <path d="M205 307V335H635V307" fill="none" stroke="#007e80" stroke-width="2"/>
 <text x="420" y="327" text-anchor="middle" font-size="13">VM network on both hosts</text>
 <path d="M100 307V370M740 307V370" stroke="#8395a5" stroke-width="2"/>
 <text x="420" y="359" text-anchor="middle" font-size="12">Shared-storage access from both hosts</text>
 <rect x="50" y="370" width="740" height="46" rx="8" fill="#edf2f6" stroke="#8395a5"/>
 <text x="420" y="399" text-anchor="middle" font-size="14">{storage}</text>
 </svg><p class="muted">Planned layout only. Storage type, VLANs, interfaces, and migration-network design are not selected here.</p>'''


def result_html(record: Record) -> str:
    status, detail = record.result()
    origin = "SYNTHETIC SAMPLE · not deployment evidence" if record.origin == "synthetic" else "Administrator-supplied · not independently observed"
    return (
        f'<div class="result"><strong>{escape(status)}</strong><p>{escape(detail)}</p></div>'
        f'<p class="notice">{origin}</p>'
        f'<p class="muted">Interpreted at: {escape(record.reviewed_at or "not yet")} (UTC). '
        'This is interpretation time, not the time the target was inspected.</p>'
    )


def report_html(record: Record) -> str:
    """Create a static, self-contained record with all supplied strings escaped."""
    fields = {
        "Deployment": TOPOLOGIES.get(record.topology, "Not selected"),
        "Target": record.target or "Not selected",
        "Native action": "cat /etc/os-release (administrator runs on the named target)",
        "Expected observation": "ID=ol and VERSION_ID identifying Oracle Linux 8 or 9",
        "Note": record.note or "None",
    }
    rows = "".join(f"<tr><th>{escape(k)}</th><td>{escape(v)}</td></tr>" for k, v in fields.items())
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>OLVM PoC · prototype record</title>' + STYLE + '<body><main class="poc">'
        '<p class="tag">OLVM PoC Assistant / representative prototype</p><h1>Deployment planning record</h1>'
        '<p>One OS-identity example. No installation or host connection was performed by this workbook.</p>'
        + architecture(record.topology) + f'<table>{rows}</table><h2>Supplied evidence</h2>'
        + f'<pre>{escape(record.evidence or "No evidence supplied")}</pre>' + result_html(record)
        + f'<p class="notice">{escape(LIMITATION)}</p>'
        '<h2>Next step</h2><p>Review missing prerequisites with the SC. The complete runbook and '
        'prerequisite-check and installation scripts are future deliverables. This report is a prototype record.</p>'
        '</main></body></html>'
    )


def validate_record(data: object) -> Record:
    """Accept only this bounded input schema; never trust a stored conclusion."""
    fields = set(Record.__dataclass_fields__)
    if not isinstance(data, dict) or set(data) != fields:
        raise ValueError("Session fields do not match this prototype.")
    if any(not isinstance(v, str) for v in data.values()):
        raise ValueError("Session values must be text.")
    if data["topology"] not in {"", *TOPOLOGIES} or data["origin"] not in {"administrator", "synthetic"}:
        raise ValueError("Unknown topology or evidence origin.")
    if data["target"] not in {"", *targets(data["topology"])}:
        raise ValueError("Target does not belong to the selected topology.")
    if len(data["evidence"]) > 8192 or len(data["note"]) > 1000 or len(data["reviewed_at"]) > 40:
        raise ValueError("Session exceeds the input limits.")
    # A restored record always requires interpretation in the current session.
    return Record(**{**data, "reviewed_at": ""})


def write_new(directory: Path, suffix: str, content: str) -> Path:
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.is_symlink():
        raise ValueError("Session directory must not be a symbolic link.")
    path = directory / f"poc-{uuid4().hex[:12]}.{suffix}"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(content)
    return path


def save_record(record: Record, directory: Path) -> Path:
    validate_record(asdict(record))
    return write_new(directory, "json", json.dumps({"schema": 1, "record": asdict(record)}, indent=2, ensure_ascii=False))


def load_record(path: Path) -> Record:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise ValueError("Select a regular prototype session JSON file smaller than 64 KiB.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != {"schema", "record"} or type(data["schema"]) is not int or data["schema"] != 1:
        raise ValueError("Unsupported session format.")
    return validate_record(data["record"])


class Workbook:
    """Small widget view; state is invalidated on edits and persisted only on request."""

    def __init__(self, session_dir: Path):
        self.session_dir = session_dir
        self.record = Record()
        self._updating = False
        width = widgets.Layout(width="100%")
        self.topology = widgets.Dropdown(options=[("Choose deployment type…", ""), *[(v, k) for k, v in TOPOLOGIES.items()]], layout=width)
        self.diagram = widgets.HTML()
        self.target = widgets.Dropdown(options=[("Choose target…", "")], layout=width)
        self.origin = widgets.Dropdown(options=[("Administrator-supplied output", "administrator"), ("Synthetic sample / practice only", "synthetic")], layout=width)
        self.evidence = widgets.Textarea(placeholder='Paste only /etc/os-release output here. No credentials or logs.', layout=widgets.Layout(width="100%", height="140px"))
        self.note = widgets.Text(placeholder="Optional note (no secrets; maximum 1,000 characters)", layout=width)
        self.sample = widgets.Button(description="Load synthetic sample", layout=widgets.Layout(width="200px"))
        self.interpret_button = widgets.Button(description="Interpret supplied output", button_style="info", layout=widgets.Layout(width="220px"))
        self.result = widgets.HTML()
        self.files = widgets.Dropdown(options=[("No saved session", "")], layout=width)
        self.save_button = widgets.Button(description="Save session")
        self.reload_button = widgets.Button(description="Reopen selected")
        self.export_button = widgets.Button(description="Export HTML record", layout=widgets.Layout(width="180px"))
        self.message = widgets.HTML()
        self.view = widgets.VBox([
            widgets.HTML(STYLE + '<div class="poc"><p class="tag">01 / Choose the deployment</p><h2>Your planned architecture</h2><p>Choose before the diagram is shown. Three-node standalone is the preferred PoC.</p></div>'),
            self.topology, self.diagram,
            widgets.HTML('<div class="poc"><p class="tag">02 / Inspect one prerequisite</p><h2>Identify the installed operating system</h2><p>OS identity helps avoid applying instructions for the wrong operating system; it does not establish OLVM eligibility.</p><p>For practice, choose a representative target below, click <b>Load synthetic sample</b>, then <b>Interpret supplied output</b>. Expect <b>Baseline identity matches</b> with the synthetic-sample label.</p><p>Illustrative administrator-run command for a future target check:</p><pre>cat /etc/os-release</pre><p>Expected fields: <code>ID=ol</code> and <code>VERSION_ID</code> identifying Oracle Linux 8 or 9. No target access is needed for this practice. This workbook does not execute the command.</p></div>'),
            widgets.HTML('<b>Target node</b>'), self.target,
            widgets.HTML('<b>Evidence source</b>'), self.origin, self.sample,
            self.evidence, self.note, self.interpret_button, self.result,
            widgets.HTML('<div class="poc"><p class="tag">03 / Keep a local record</p><h2>Save, reopen, or export</h2><p>Save creates a new local JSON file. Reopening replaces the current form; save edits first. Restored evidence must be interpreted again. Export displays the path to a new HTML file in <code>notebooks/.poc-sessions/</code>. Open that file in a web browser to read the static record; it has no interactive controls.</p></div>'),
            widgets.HBox([self.save_button, self.export_button]), self.files, self.reload_button, self.message,
        ], layout=widgets.Layout(max_width="960px", width="100%"))
        for control in (self.topology, self.target, self.origin, self.evidence, self.note):
            control.observe(self._changed, names="value")
        self.sample.on_click(self._sample)
        self.interpret_button.on_click(self._interpret)
        self.save_button.on_click(self._save)
        self.reload_button.on_click(self._reload)
        self.export_button.on_click(self._export)
        self.refresh_files()
        self._render()

    def _changed(self, change: dict) -> None:
        if self._updating:
            return
        # Evidence belongs to one target and origin; don't silently relabel it.
        if change["owner"] in (self.topology, self.target, self.origin):
            self._updating = True
            if change["owner"] is self.topology:
                self.target.options = [("Choose target…", ""), *[(t, t) for t in targets(self.topology.value)]]
                self.target.value = ""
            self.evidence.value = ""
            self.note.value = ""
            self._updating = False
        self.record.update(topology=self.topology.value, target=self.target.value,
                           origin=self.origin.value, evidence=self.evidence.value, note=self.note.value)
        self.message.value = ""
        self._render()

    def _render(self) -> None:
        self.diagram.value = '<div class="poc">' + architecture(self.record.topology) + '</div>'
        self.result.value = '<div class="poc">' + result_html(self.record) + f'<p class="muted">{LIMITATION}</p></div>'

    def _sample(self, _: object) -> None:
        self.origin.value = "synthetic"
        self.evidence.value = SAMPLE

    def _interpret(self, _: object) -> None:
        status, detail = self.record.interpret()
        self._render()
        if not self.record.reviewed_at:
            self.message.value = f'<p>{escape(status)}: {escape(detail)}</p>'

    def refresh_files(self, selected: str = "") -> None:
        entries = sorted(p.name for p in self.session_dir.glob("poc-*.json") if p.is_file() and not p.is_symlink())
        self.files.options = [("Choose a saved session…", ""), *[(name, name) for name in entries]]
        self.files.value = selected if selected in entries else ""

    def _save(self, _: object) -> None:
        try:
            path = save_record(self.record, self.session_dir)
            self.refresh_files(path.name)
            self.message.value = f'<p>Saved new session: <code>{escape(str(path))}</code></p>'
        except (OSError, ValueError) as error:
            self.message.value = f'<p>Session was not saved: {escape(str(error))}</p>'

    def _reload(self, _: object) -> None:
        try:
            name = self.files.value
            if not re.fullmatch(r"poc-[0-9a-f]{12}\.json", name):
                raise ValueError("Choose a saved session first.")
            record = load_record(self.session_dir / name)
            self._updating = True
            self.topology.value = record.topology
            self.target.options = [("Choose target…", ""), *[(t, t) for t in targets(record.topology)]]
            self.target.value = record.target
            self.origin.value = record.origin
            self.evidence.value = record.evidence
            self.note.value = record.note
            self.record = record
            self._render()
            self.message.value = '<p>Reopened inputs. Interpret the supplied output again; no stored conclusion was accepted.</p>'
        except (OSError, ValueError) as error:
            self.message.value = f'<p>Session was not reopened: {escape(str(error))}</p>'
        finally:
            self._updating = False

    def _export(self, _: object) -> None:
        try:
            validate_record(asdict(self.record))
            path = write_new(self.session_dir, "html", report_html(self.record))
            self.message.value = f'<p>Exported static record: <code>{escape(str(path))}</code>. Open it in a browser.</p>'
        except (OSError, ValueError) as error:
            self.message.value = f'<p>Record was not exported: {escape(str(error))}</p>'
