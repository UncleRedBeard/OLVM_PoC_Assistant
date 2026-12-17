"""Labeled notebook controls for local, administrator-run Checkpoint A."""

from __future__ import annotations

from copy import deepcopy
from datetime import timedelta
from html import escape
import session_mode as modes
from pathlib import Path
import re

from session_mode import widgets

from poc_workbook import (
    STYLE,
    TOPOLOGIES,
    architecture,
    report_html as legacy_report,
    validate_record,
    write_new,
)
from readiness_catalog import CHECKS, SOURCES
import standalone_guide
import she_guide
import standalone_field_help as field_help
from readiness_model import (
    KERNELS,
    ORIGINS,
    Session,
    empty_plan,
    future_checks,
    read_payload,
    report_html,
    save_session,
    stamp,
    synthetic_session,
    utcnow,
)

STYLE_DESC = {"description_width": "initial"}
FULL = widgets.Layout(width="98%")


def paragraph(content: str) -> widgets.HTML:
    return widgets.HTML('<div class="poc">' + content + "</div>")


def input_field(label: str, kind: str = "text", value: str = "") -> widgets.Widget:
    if kind in ("bool", "bool_optional"):
        return widgets.Dropdown(
            description=label,
            options=[
                ("Unknown / not observed", "unknown"),
                ("Yes", "yes"),
                ("No", "no"),
            ],
            value=value or "unknown",
            style=STYLE_DESC,
            layout=FULL,
        )
    options = {
        "kernel": KERNELS,
        "vendor": ("unknown", "Intel", "AMD"),
        "os": ("unknown", "8", "9"),
        "security": ("unknown", "standard", "FIPS"),
        "protocol": ("unknown", "NFS", "iSCSI", "FC"),
    }
    if kind in options:
        return widgets.Dropdown(
            description=label,
            options=options[kind],
            value=value or "unknown",
            style=STYLE_DESC,
            layout=FULL,
        )
    cls = widgets.Textarea if kind == "long" else widgets.Text
    return cls(description=label, value=value, style=STYLE_DESC, layout=FULL)


class ReadinessWorkbook:
    """One active session; imports validate completely before replacing it."""

    def __init__(self, session_dir: Path):
        self.session_dir = Path(session_dir)
        self.session = Session()
        self._updating = False
        self._dirty = False
        self._cycle_dirty = False
        self._pending_old = None
        self._drafts = {}
        self.fields = {}
        self.message = paragraph("")
        self.diagram = paragraph(architecture(""))
        self.status = paragraph("")
        self.topology = widgets.Dropdown(
            description="Deployment",
            options=[
                ("Choose deployment…", ""),
                *[(v, k) for k, v in TOPOLOGIES.items()],
            ],
            style=STYLE_DESC,
            layout=FULL,
        )
        self.plan_controls = widgets.VBox()
        self.node_fields = {}
        self.resource_fields = {}
        self.profile_fields = {}
        self.cycle_name = input_field("Verification cycle name")
        self.cycle_start = input_field("Cycle start · ISO time with timezone")
        self.cycle_expiry = input_field("Cycle expiry · ISO time with timezone")
        self.cycle_help = widgets.HTML()
        self.observation_help = widgets.HTML()
        self.start_cycle = widgets.Button(
            description="Apply verification cycle", layout=widgets.Layout(width="220px")
        )
        self.apply_plan = widgets.Button(
            description="Apply plan changes", button_style="primary"
        )
        self.scenario = widgets.Dropdown(
            description="Synthetic practice",
            options=[
                ("Complete example", "complete"),
                ("Missing host02 storage", "missing"),
                ("Wrong host OS", "failure"),
            ],
            style=STYLE_DESC,
            layout=FULL,
        )
        self.sample = widgets.Button(
            description="Load synthetic walkthrough",
            layout=widgets.Layout(width="240px"),
        )
        self.group = widgets.Dropdown(
            description="Check group", options=[], style=STYLE_DESC, layout=FULL
        )
        self.check = widgets.Dropdown(
            description="Check / target / resource",
            options=[],
            style=STYLE_DESC,
            layout=FULL,
        )
        self.guidance = paragraph("Choose a deployment first.")
        self.evidence_controls = widgets.VBox()
        self.origin = widgets.Dropdown(
            description="Evidence origin",
            options=ORIGINS,
            value="synthetic",
            style=STYLE_DESC,
            layout=FULL,
        )
        self.observed_at = input_field("Actual observation time · ISO with timezone")
        self.outcome = widgets.Dropdown(
            description="Manual review conclusion",
            options=["BLOCKED", "FAIL", "PASS"],
            style=STYLE_DESC,
            layout=FULL,
        )
        self.reviewer = input_field("Reviewer")
        self.rationale = input_field(
            "Evidence-based rationale / issue / correction owner", "long"
        )
        self.discard = widgets.Button(
            description="Discard unrecorded edits", layout=widgets.Layout(width="230px")
        )
        self.submit = widgets.Button(
            description="Record and evaluate",
            button_style="primary",
            layout=widgets.Layout(width="210px"),
        )
        self.detail_result = paragraph("")
        self.files = widgets.Dropdown(
            description="Saved local record",
            options=[("Choose a record…", "")],
            style=STYLE_DESC,
            layout=FULL,
        )
        self.save_button = widgets.Button(description="Save new record")
        self.reload_button = widgets.Button(description="Reopen selected")
        self.export_button = widgets.Button(description="Export HTML record")
        self.refresh_button = widgets.Button(description="Refresh review")
        self.review = paragraph("")
        self.example_intro = paragraph(
            "<h3>Try the workflow with synthetic data</h3><p>Loads a separate example for the chosen topology. Prior evidence remains in history.</p>"
        )
        self.example_controls = (self.example_intro, self.scenario, self.sample)
        plan_view = widgets.VBox(
            [
                paragraph(
                    "<h2>Plan and verification cycle</h2><p>Confirm the intended identities and qualified software profile. Physical nodes already have Minimal Install and prepared infrastructure. Changing the plan invalidates previous evidence.</p>"
                ),
                self.topology,
                self.diagram,
                self.plan_controls,
                self.apply_plan,
                paragraph(
                    "<h3>Observation window</h3><p>Agree the start and expiry with your SC. Enter actual observation times separately; reopening or reinterpreting old evidence does not refresh it. Use an explicit timezone, for example <code>2026-11-18T12:00:00-06:00</code>.</p>"
                ),
                self.cycle_name,
                self.cycle_start,
                self.cycle_expiry,
                self.cycle_help,
                self.start_cycle,
                self.example_intro,
                self.scenario,
                self.sample,
            ]
        )
        checks_view = widgets.VBox(
            [
                paragraph(
                    "<h2>Guided checks</h2><p>Select a group, check and target. Check the session origin before entering readings. Save your work and restart the kernel to change modes. Inspect the indicated system and enter the requested observations. A manual PASS cannot override a mismatch or missing qualification.</p>"
                ),
                self.group,
                self.check,
                self.guidance,
                self.origin,
                self.evidence_controls,
                self.observed_at,
                self.observation_help,
                self.outcome,
                self.reviewer,
                self.rationale,
                widgets.HBox([self.submit, self.discard]),
                self.detail_result,
            ]
        )
        files_view = widgets.VBox(
            [
                self.refresh_button,
                self.review,
                paragraph(
                    "<h2>Keep the record</h2><p>Save writes a new local JSON record. Reopen preserves observations as stale history; new collection is required. Legacy single-check records open as historical previews only. Save your current work before reopening another record. HTML export is static and shows all gaps.</p>"
                ),
                widgets.HBox([self.save_button, self.export_button]),
                self.files,
                self.reload_button,
            ]
        )
        self.tabs = widgets.Tab(children=[plan_view, checks_view, files_view])
        for index, title in enumerate(
            ("1 · Plan", "2 · Checks", "3 · Review and files")
        ):
            self.tabs.set_title(index, title)
        self.view = widgets.VBox(
            [
                widgets.HTML(STYLE),
                paragraph('<p class="tag">OLVM PoC Assistant / Checkpoint A</p>'),
                self.status,
                self.tabs,
                self.message,
            ],
            layout=widgets.Layout(max_width="1040px", width="100%"),
        )
        self.topology.observe(self._topology_changed, names="value")
        self.group.observe(self._group_changed, names="value")
        self.check.observe(self._select_check, names="value")
        self.origin.observe(self._origin_changed, names="value")
        self.apply_plan.on_click(self._apply_plan)
        self.start_cycle.on_click(self._cycle)
        self.sample.on_click(self._sample)
        self.submit.on_click(self._submit)
        self.discard.on_click(self._discard)
        self.save_button.on_click(self._save)
        self.reload_button.on_click(self._reload)
        self.export_button.on_click(self._export)
        self.refresh_button.on_click(lambda _: self._render())
        for control in (self.cycle_name, self.cycle_start, self.cycle_expiry):
            control.observe(self._cycle_edited, names="value")
        for control in (self.observed_at, self.outcome, self.reviewer, self.rationale):
            control.observe(self._evidence_edited, names="value")
        self.refresh_files()
        self._render()

    def _tell(self, message: str) -> None:
        self.message.value = (
            '<div class="poc"><p class="notice">' + escape(message) + "</p></div>"
        )

    def _topology_changed(self, _: object) -> None:
        if self._updating:
            return
        if self._drafts or self._dirty or self._cycle_dirty:
            self._updating = True
            self.topology.value = self.session.plan["topology"]
            self._updating = False
            self._tell(
                "Record or discard unrecorded evidence and apply plan edits before changing topology."
            )
            return
        self.session.configure(empty_plan(self.topology.value))
        self._load_plan_controls()
        self._navigation()
        self._render()
        self._tell(
            "Topology changed. Previous evidence remains historical; confirm the new plan and collect fresh observations."
        )

    def show_saved_session(self, session):
        modes.check_record(self, session)
        self.session = session
        self._load_plan_controls()
        self._navigation()
        self._render()

    def _load_plan_controls(self) -> None:
        self._updating = True
        try:
            plan = self.session.plan
            self.topology.value = plan["topology"]
            rows = []
            guided = bool(plan["topology"])
            self.cycle_help.layout.display = self.observation_help.layout.display = (
                "" if guided else "none"
            )
            self.cycle_help.value = field_help.time_help("cycle") if guided else ""
            self.observation_help.value = (
                field_help.time_help("observed") + field_help.REVIEW_HELP
                if guided
                else ""
            )
            if plan["topology"] == "standalone":
                rows.append(paragraph(standalone_guide.PLAN))
                if modes.practice_allowed(self):
                    rows.append(paragraph(field_help.sample_sheet(utcnow())))
            elif plan["topology"] == "she" and modes.practice_allowed(self):
                rows.append(paragraph(she_guide.sample_sheet(utcnow())))
            self.node_fields = {}
            self.profile_fields = {}
            self.resource_fields = {}
            for target in plan["targets"]:
                fields = {
                    key: input_field(label, kind, target[key])
                    for key, label, kind in (
                        ("inventory_id", "Stable inventory ID", "text"),
                        ("fqdn", "Planned FQDN", "text"),
                        ("os_major", "Planned Oracle Linux major", "os"),
                        ("kernel", "Planned kernel family", "kernel"),
                    )
                }
                self.node_fields[target["id"]] = fields
                rows.append(
                    widgets.VBox(
                        [
                            paragraph(
                                "<h3>"
                                + escape(target["id"])
                                + (
                                    " · planned Engine VM"
                                    if target["id"] == "engine-vm"
                                    else " · physical node"
                                )
                                + "</h3>"
                            ),
                            *fields.values(),
                        ]
                    )
                )
            if plan["topology"]:
                self.profile_fields = {
                    key: input_field(label, kind, plan["profile"][key])
                    for key, label, kind in (
                        ("engine_build", "Qualified Engine package build", "text"),
                        ("cluster", "Planned cluster compatibility", "text"),
                        ("security", "Security profile", "security"),
                        (
                            "qualification",
                            "Profile/source qualification reference",
                            "long",
                        ),
                    )
                }
                if plan["topology"] == "she":
                    self.profile_fields.update(
                        {
                            key: input_field(label, kind, plan["profile"][key])
                            for key, label, kind in (
                                ("guest_os", "Engine guest OS major", "os"),
                                (
                                    "appliance_build",
                                    "Qualified appliance build",
                                    "text",
                                ),
                            )
                        }
                    )
                rows.append(
                    widgets.VBox(
                        [
                            paragraph(
                                "<h3>Role-specific software profile</h3><p>Exact builds need source qualification. Unknown combinations and documented conflicts remain blocked.</p>"
                            ),
                            *self.profile_fields.values(),
                        ]
                    )
                )
            for resource in plan["resources"]:
                fields = {
                    key: input_field(label, kind, resource[key])
                    for key, label, kind in (
                        ("identity", "Prepared resource identity", "text"),
                        ("protocol", "Storage protocol", "protocol"),
                        ("target", "iSCSI target identity (if selected)", "text"),
                    )
                }
                self.resource_fields[resource["id"]] = fields
                rows.append(
                    widgets.VBox(
                        [
                            paragraph("<h3>" + escape(resource["id"]) + "</h3>"),
                            *fields.values(),
                        ]
                    )
                )
            self.plan_controls.children = tuple(rows)
            self.cycle_name.value = self.session.cycle["id"]
            self.cycle_start.value = self.session.cycle["start"]
            self.cycle_expiry.value = self.session.cycle["expiry"]
            for fields in [
                *self.node_fields.values(),
                self.profile_fields,
                *self.resource_fields.values(),
            ]:
                for control in fields.values():
                    control.observe(self._plan_edited, names="value")
        finally:
            self._updating = False

    def _plan_edited(self, _: object) -> None:
        if self._updating:
            return
        # An unapplied edit still invalidates old readiness immediately.
        if not self._dirty:
            self.session.revision += 1
            self.session.invalidated_at = utcnow().isoformat()
        self._dirty = True
        if self.session.plan["topology"]:
            self.guidance.value = (
                "<p>Apply the plan changes before following target instructions.</p>"
            )
        self._render()

    def _apply_plan(self, _: object) -> None:
        if self._drafts or self._cycle_dirty:
            self._tell(
                "Record/discard evidence and apply the cycle before applying plan changes."
            )
            return
        plan = deepcopy(self.session.plan)
        for target in plan["targets"]:
            target.update(
                {k: c.value.strip() for k, c in self.node_fields[target["id"]].items()}
            )
        plan["profile"].update(
            {k: c.value.strip() for k, c in self.profile_fields.items()}
        )
        for resource in plan["resources"]:
            resource.update(
                {
                    k: c.value.strip()
                    for k, c in self.resource_fields[resource["id"]].items()
                }
            )
        try:
            self.session.configure(plan)
            self._dirty = False
            self._render()
            self._select_check(None)
            self._tell(
                "Plan saved locally in this session. Changed identities/profile invalidate previous observations."
            )
        except ValueError as error:
            self._tell(str(error))

    def _cycle_edited(self, _: object) -> None:
        if self._updating:
            return
        if not self._cycle_dirty:
            self.session.revision += 1
            if not self.session.needs_new_cycle:
                self.session.invalidated_at = utcnow().isoformat()
        self._cycle_dirty = True
        self._render()

    def _cycle(self, _: object) -> None:
        try:
            if self._drafts:
                raise ValueError(
                    "Record or discard unrecorded evidence before changing the cycle."
                )
            self.session.begin_cycle(
                self.cycle_name.value,
                stamp(self.cycle_start.value),
                stamp(self.cycle_expiry.value),
            )
            self._cycle_dirty = False
            self._render()
            self._select_check(None)
            self._tell(
                "Cycle applied. Collect new observations; old evidence was not refreshed."
            )
        except ValueError as error:
            self._tell(str(error))

    def _navigation(self) -> None:
        groups = list(
            dict.fromkeys(CHECKS[key[:3]]["group"] for key in self.session.bindings())
        )
        self.group.options = groups
        if groups:
            self.group.value = groups[0]
        self._group_changed(None)

    def _group_changed(self, _: object) -> None:
        options = [
            (
                f"{k[:3]} · {CHECKS[k[:3]]['title']} · {k.split('|')[1]}"
                + (f" / {k.split('|')[2]}" if k.split("|")[2] else ""),
                k,
            )
            for k in self.session.bindings()
            if CHECKS[k[:3]]["group"] == self.group.value
        ]
        self.check.options = options
        self.check.value = options[0][1] if options else None
        self._select_check(None)

    def _select_check(self, _: object) -> None:
        if self._updating:
            return
        self._updating = True
        try:
            key = self.check.value
            self.fields = {}
            self._pending_old = None
            if not key:
                self.evidence_controls.children = ()
                self.guidance.value = "<p>Choose a deployment first.</p>"
                return
            check = CHECKS[key[:3]]
            obs = self._drafts.get(key) or self.session.observations.get(key)
            source_ids = set(
                re.findall(r"S\d\d", check["expected"] + " " + check["action"])
            )
            links = " · ".join(
                f'<a href="{SOURCES[s]}">{s}</a>'
                for s in sorted(source_ids)
                if s in SOURCES
            )
            planned = next(
                (
                    t
                    for t in self.session.plan["targets"]
                    if t["id"] == key.split("|")[1]
                ),
                None,
            )
            plantext = (
                "; ".join(f'{k}: {v or "unknown"}' for k, v in planned.items())
                if planned
                else "Plan/resource check — review the selected assignments in Plan."
            )
            self.guidance.value = (
                '<div class="poc">'
                + f'<h3>{escape(check["title"])}</h3><p><b>Planned:</b> {escape(plantext)}</p><p><b>Observe:</b> {escape(check["action"])}</p><p><b>Expected evidence:</b> {escape(check["expected"])}</p><p><b>Stop/correct/recheck:</b> {escape(check["correction"])}</p><p>Sources: {links or "Project evidence rule"}</p>'
                + "</div>"
            )
            if self._dirty:
                self.guidance.value = "<p>Apply the plan changes before following target instructions.</p>"
            else:
                self.guidance.value += (
                    she_guide.readiness(self.session.plan, key)
                    if key[:3] in ("R20", "R21", "R22", "R23")
                    else standalone_guide.readiness(self.session.plan, key)
                )
            for name, label, kind in check["fields"]:
                value = obs["values"][name] if obs else ""
                optional = kind == "bool_optional" and (
                    (name == "ipv6" and key.split("|")[1] != "engine")
                    or (
                        name == "fresh_lun"
                        and next(
                            r
                            for r in self.session.plan["resources"]
                            if r["id"] == "engine-storage"
                        )["protocol"]
                        != "FC"
                    )
                )
                if optional:
                    label += " · not applicable to this role/protocol"
                control = input_field(label, kind, value)
                control.disabled = optional
                control.observe(self._evidence_edited, names="value")
                self.fields[name] = control
            rows = []
            if key[:3] in ("R20", "R21", "R22", "R23"):
                rows.append(
                    paragraph(
                        field_help.field_map(
                            ((n, label) for n, label, _ in check["fields"]),
                            she_guide.READY_FIELDS,
                        )
                    )
                )
            else:
                rows.append(
                    paragraph(field_help.readiness_map(key[:3], check["fields"]))
                )
            self.evidence_controls.children = (*rows, *self.fields.values())
            if not hasattr(self, "session_mode"):
                self.origin.value = obs["origin"] if obs else "synthetic"
            self.observed_at.value = obs["observed_at"] if obs else ""
            self.outcome.value = obs["outcome"] if obs else "BLOCKED"
            self.reviewer.value = obs["reviewer"] if obs else ""
            self.rationale.value = obs["rationale"] if obs else ""
            self._detail()
        finally:
            self._updating = False

    def _evidence_edited(self, _: object) -> None:
        if self._updating or not self.check.value:
            return
        key = self.check.value
        self.session.pending_keys.add(key)
        self._drafts[key] = {
            "values": {k: c.value for k, c in self.fields.items()},
            "origin": self.origin.value,
            "observed_at": self.observed_at.value,
            "outcome": self.outcome.value,
            "reviewer": self.reviewer.value,
            "rationale": self.rationale.value,
        }
        self._detail()
        self._render()

    def _discard(self, _: object) -> None:
        if self._drafts:
            self.session.revision += 1
        self.session.pending_keys.clear()
        self._drafts.clear()
        self._select_check(None)
        self._render()
        self._tell(
            "Unrecorded form edits discarded. Recorded history is retained and remains stale after edits."
        )

    def _origin_changed(self, _: object) -> None:
        if self._updating:
            return
        self._evidence_edited(None)
        self._updating = True
        try:
            for name, _, kind in CHECKS.get((self.check.value or "")[:3], {}).get(
                "fields", []
            ):
                self.fields[name].value = (
                    "unknown"
                    if kind in ("bool", "bool_optional", "kernel", "vendor")
                    else ""
                )
            self.observed_at.value = ""
            self.rationale.value = ""
            self.outcome.value = "BLOCKED"
        finally:
            self._updating = False
        self._evidence_edited(None)
        self._tell(
            "Origin changed. Enter newly collected evidence; earlier observations retain their original provenance."
        )

    def _detail(self) -> None:
        if self.check.value:
            status, reason = self.session.result(self.check.value)
            self.detail_result.value = f'<div class="poc"><p class="result"><b>{escape(status)}</b> — {escape(reason)}</p></div>'

    def _submit(self, _: object) -> None:
        try:
            if self._dirty or self._cycle_dirty:
                raise ValueError(
                    "Apply or correct the pending plan changes before recording evidence."
                )
            self.session.submit(
                self.check.value,
                {k: c.value for k, c in self.fields.items()},
                self.observed_at.value,
                self.origin.value,
                self.outcome.value,
                self.reviewer.value,
                self.rationale.value,
            )
            self._pending_old = None
            self._drafts.pop(self.check.value, None)
            self.session.pending_keys.discard(self.check.value)
            self._detail()
            self._render()
            self._tell(
                "Observation recorded. Review the rule result and remaining blockers; a chosen PASS is not an override."
            )
        except (ValueError, TypeError) as error:
            self._tell(str(error))

    def _sample(self, _: object) -> None:
        try:
            modes.require_practice(self)
            if self._drafts or self._dirty or self._cycle_dirty:
                raise ValueError(
                    "Record/discard evidence edits and apply plan edits before loading a scenario."
                )
            candidate = synthetic_session(self.topology.value)
            # Retain existing provenance; a fixture never launders real evidence.
            retained = self.session.history + list(self.session.observations.values())
            if len(retained) > 1000:
                raise ValueError(
                    "History limit reached; preserve this record and start a separate practice session."
                )
            candidate.history = deepcopy(retained)
            if self.scenario.value == "missing":
                del candidate.observations["R17|host02|vm-data"]
            if self.scenario.value == "failure":
                candidate.observations["R05|host01|"]["values"]["os_version"] = "9.4"
            self.session = candidate
            self._dirty = False
            self._load_plan_controls()
            self._navigation()
            self._render()
            self._tell(
                "Synthetic walkthrough loaded. All observations are illustrative and cannot establish a real deployment result."
            )
        except ValueError as error:
            self._tell(str(error))

    def _render(self) -> None:
        self._detail()
        summary = self.session.summary()
        pending = (
            (" · unapplied plan edits" if self._dirty else "")
            + (" · unrecorded evidence edits" if self._drafts else "")
            + (" · unapplied cycle edits" if self._cycle_dirty else "")
        )
        self.diagram.value = (
            '<div class="poc">' + architecture(self.session.plan["topology"]) + "</div>"
        )
        self.status.value = f'<div class="poc"><p class="result"><b>{escape(summary["state"]+pending)}</b><br>{summary["passed"]}/{summary["total"]} applicable observations pass · R24 is derived.</p></div>'
        rows = "".join(
            f"<tr><td>{escape(k)}</td><td>{escape(s)}</td><td>{escape(r)}</td></tr>"
            for k, s, r in summary["gaps"]
        )
        issues = "".join("<li>" + escape(i) + "</li>" for i in summary["issues"])
        exclusions = (
            "<p>R20–R23: NOT APPLICABLE — standalone topology.</p>"
            if self.session.plan["topology"] == "standalone"
            else ""
        )
        self.review.value = (
            '<div class="poc"><h2>Checkpoint A review</h2>'
            + f'<p>{escape(summary["state"])}</p><p>Assessed at {escape(summary["assessed_at"])}. Cycle: {escape(self.session.cycle["id"] or "unset")}; expires {escape(self.session.cycle["expiry"] or "unset")}.</p><ul>{issues}</ul><table><tr><th>Check / target / resource</th><th>Status</th><th>Next issue to resolve</th></tr>{rows}</table>'
            + exclusions
            + "<h3>Later preparation checks</h3><ul>"
            + "".join(
                "<li>" + escape(x) + "</li>" for x in future_checks(self.session.plan)
            )
            + "</ul><p>Checkpoint A does not establish deployment, VM I/O or application success. The origin of each reading is preserved.</p></div>"
        )

    def refresh_files(self, selected: str = "") -> None:
        names = sorted(
            p.name
            for p in self.session_dir.glob("poc-*.json")
            if p.is_file() and not p.is_symlink()
        )
        self.files.options = [("Choose a record…", ""), *[(n, n) for n in names]]
        self.files.value = selected if selected in names else ""

    def _save(self, _: object) -> None:
        try:
            if self._dirty or self._drafts or self._cycle_dirty:
                raise ValueError(
                    "Apply plan changes and record or discard unrecorded evidence before saving. Drafts are retained in the form."
                )
            path = save_session(self.session, modes.destination(self))
            self.refresh_files(path.name)
            self._tell("Saved new record: " + str(path))
        except (ValueError, OSError) as error:
            self._tell(str(error))

    def _reload(self, _: object) -> None:
        try:
            if self._dirty or self._drafts or self._cycle_dirty:
                raise ValueError(
                    "Apply plan changes and record or discard unrecorded evidence before reopening."
                )
            if not re.fullmatch(r"poc-[0-9a-f]{12}\.json", self.files.value):
                raise ValueError("Choose a saved local record.")
            path = self.session_dir / self.files.value
            payload = read_payload(path)
            if not isinstance(payload, dict):
                raise ValueError(
                    "Choose a Companion record. The JSON must contain an object."
                )
            modes.check_record(self, payload, path)
            stage_by_schema = {
                3: "Checkpoint B · Preparation → Open local record",
                4: "Deploy and verify → Open record / preview",
                5: "Storage and networks → Open / preview record",
                6: "Template and test VM → Open / preview record",
                7: "Live migration → Open record",
                8: "Host maintenance → Open record",
            }
            schema = payload.get("schema")
            if type(schema) is int and schema in stage_by_schema:
                self._tell(
                    f"To resume this stage, paste {path} into the record path under "
                    f"{stage_by_schema[schema]}. Your Checkpoint A record is still active."
                )
                return
            if (
                type(schema) is int
                and schema == 1
                and set(payload) == {"schema", "record"}
            ):
                legacy = validate_record(payload["record"])
                self.review.value = (
                    '<div class="poc"><h2>Historical single-check prototype — active readiness unchanged</h2></div>'
                    + legacy_report(legacy)
                )
                self._tell(
                    "Legacy record opened as a historical preview only. It cannot populate readiness."
                )
                return
            candidate = Session.from_dict(payload)
            self.session = candidate
            self._dirty = False
            self._load_plan_controls()
            self._navigation()
            self._render()
            self._tell(
                "Reopened historical observations. Every previous result is stale; begin a new cycle and collect fresh evidence."
            )
        except (ValueError, OSError) as error:
            self._tell("Active record preserved. " + str(error))

    def _export(self, _: object) -> None:
        try:
            if self._dirty or self._drafts or self._cycle_dirty:
                raise ValueError(
                    "Apply plan changes and record or discard unrecorded evidence before exporting."
                )
            path = write_new(modes.destination(self), "html", report_html(self.session))
            self._tell(
                "Exported static record: "
                + str(path)
                + ". Open this file in a browser or VS Code integrated browser."
            )
        except (ValueError, OSError) as error:
            self._tell(str(error))
