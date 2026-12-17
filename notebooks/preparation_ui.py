"""Labeled preparation notebook controls. All external actions remain manual."""

from copy import deepcopy
from datetime import timedelta
from html import escape
import session_mode as modes
from pathlib import Path
import json
from session_mode import widgets as w
import standalone_guide
import she_guide
import standalone_storage_network_guide as sn_guide
import standalone_field_help as field_help
from readiness_ui import ReadinessWorkbook, paragraph, FULL, STYLE_DESC
from readiness_model import utcnow, stamp
from preparation_catalog import (
    Field,
    STAGES,
    specs,
    preparation_card,
    ORIGINS,
    OUTCOMES,
)
from preparation_model import (
    PreparationSession,
    synthetic_preparation,
    fill_synthetic_stage,
    restore_a,
    require,
)
from preparation_records import load_record, save_record, export_report


class Entry:
    """A typed labeled field, including bounded structured row editors."""

    def __init__(self, field, value, changed):
        self.field = field
        self.rows = []
        self.changed = changed
        kind = field.kind
        if kind in ("packages", "services", "findings", "profile_services"):
            self.columns = {
                "packages": (
                    "name",
                    "epoch",
                    "version",
                    "release",
                    "architecture",
                    "source",
                ),
                "services": ("name", "expected", "observed"),
                "findings": ("category", "severity", "observed", "disposition"),
                "profile_services": ("name", "expected"),
            }[kind]
            self.body = w.VBox()
            self.add = w.Button(description="Add row")
            self.add.on_click(lambda _: self.add_row({}, True))
            self.view = w.VBox(
                [paragraph("<b>" + escape(field.label) + "</b>"), self.body, self.add]
            )
            for row in value or []:
                self.add_row(row, False)
        elif kind in ("bool", "install_state"):
            self.control = w.Dropdown(
                description=field.label,
                options=(
                    [("Unknown", None), ("Yes", True), ("No", False)]
                    if kind == "bool"
                    else [
                        ("Unknown", ""),
                        ("Confirmed not started", "not started"),
                        ("Installed", "installed"),
                        ("Failed or uncertain", "failed or uncertain"),
                    ]
                ),
                value=value if kind == "bool" else value or "",
                style=STYLE_DESC,
                layout=FULL,
            )
            self.view = self.control
            self.control.observe(changed, names="value")
        else:
            cls = w.Textarea if kind in ("lines", "text") else w.Text
            displayed = (
                "\n".join(value or [])
                if kind == "lines"
                else "" if value is None else str(value)
            )
            self.control = cls(
                description=field.label, value=displayed, style=STYLE_DESC, layout=FULL
            )
            self.view = self.control
            self.control.observe(changed, names="value")

    def add_row(self, value, dirty):
        if len(self.rows) >= 100:
            return
        fields = {}
        for name in self.columns:
            options = {"severity": ["PASS", "WARN", "FAIL"]}
            fields[name] = (
                w.Dropdown(
                    description=name,
                    options=options[name],
                    value=value.get(name, "PASS"),
                    style=STYLE_DESC,
                    layout=FULL,
                )
                if name in options
                else w.Text(
                    description=name,
                    value=str(value.get(name, "")),
                    style=STYLE_DESC,
                    layout=FULL,
                )
            )
            fields[name].observe(self.changed, names="value")
        self.rows.append(fields)
        self.body.children = tuple(
            w.VBox([paragraph("Row " + str(i + 1)), *r.values()])
            for i, r in enumerate(self.rows)
        )
        if dirty:
            self.changed({})

    def value(self):
        kind = self.field.kind
        if self.rows or kind in (
            "packages",
            "services",
            "findings",
            "profile_services",
        ):
            result = []
            for row in self.rows:
                item = {k: v.value.strip() for k, v in row.items()}
                if not any(v for k, v in item.items() if k != "severity"):
                    continue
                if kind == "packages":
                    require(
                        item["epoch"].isdigit(),
                        "Package epoch must be a nonnegative integer.",
                    )
                    item["epoch"] = int(item["epoch"])
                result.append(item)
            return result
        value = self.control.value
        if kind == "int":
            require(
                value == "" or value.isdigit(),
                self.field.label + ": enter a nonnegative integer.",
            )
            return None if value == "" else int(value)
        if kind == "lines":
            return [line.strip() for line in value.splitlines() if line.strip()]
        return value


class PreparationWorkbook:
    def __init__(self, session_dir, a_workbook):
        self.session_dir = Path(session_dir)
        self.a = a_workbook
        self.session = None
        self.historical = None
        self._linked_a = None
        self._a_changed = False
        self._watched = set()
        self._updating = False
        self._dirty = set()
        self.entries = {}
        self.profile_entries = {}
        self.message = paragraph("Start with a reviewed Checkpoint A record.")
        self.status = paragraph("No preparation record.")
        self.guidance = paragraph("")
        self.fields_box = w.VBox()
        self.profile_box = w.VBox()
        self.create = self.button("Create B from current A", self.create_from_a)
        self.transfer = self.button("Refresh current A dependencies", self.transfer_a)
        self.topology = w.Dropdown(
            description="Practice topology",
            options=[
                ("Choose deployment…", ""),
                ("Three-node standalone", "standalone"),
                ("Two-node SHE", "she"),
            ],
            style=STYLE_DESC,
            layout=FULL,
        )
        self.sample = self.button("Load synthetic preparation", self.load_sample)
        self.example_controls = (self.topology, self.sample)
        self.stage = w.Dropdown(
            description="Stage / target / resource",
            options=[],
            style=STYLE_DESC,
            layout=FULL,
        )
        self.stage.observe(self.change_stage, names="value")
        self.check = w.Dropdown(
            description="Check binding", options=[], style=STYLE_DESC, layout=FULL
        )
        self.check.observe(self.change_check, names="value")
        self.origin = w.Dropdown(
            description="Origin",
            options=ORIGINS,
            value="administrator-supplied",
            style=STYLE_DESC,
        )
        self.outcome = w.Dropdown(
            description="Review outcome",
            options=OUTCOMES,
            value="NOT TESTED",
            style=STYLE_DESC,
        )
        self.metadata = {
            k: Entry(Field(k, label), "", lambda c: self.mark("evidence"))
            for k, label in [
                ("observed_at", "Actual observation time with timezone"),
                ("reviewer", "Reviewer"),
                ("rationale", "Evidence-based rationale"),
                ("method", "Observation method"),
                ("observed_from", "Observed from target/interface"),
                ("issue_id", "Related issue ID (optional)"),
            ]
        }
        for control in (self.origin, self.outcome):
            control.observe(lambda c: self.mark("evidence"), names="value")
        self.record = self.button("Record and evaluate check", self.record_check)
        self.discard = self.button("Discard unrecorded edits", self.discard_edits)
        self.profile_target = w.Dropdown(
            description="Manifest target", options=[], style=STYLE_DESC, layout=FULL
        )
        self.profile_target.observe(self.change_profile, names="value")
        self.apply_profile = self.button(
            "Apply qualified manifest", self.record_profile
        )
        self.cycle_fields = {
            k: Entry(Field(k, label), "", lambda c: self.mark("cycle"))
            for k, label in [
                ("id", "Cycle name"),
                ("start", "Cycle start with timezone"),
                ("expiry", "Cycle expiry with timezone"),
            ]
        }
        self.cycle_apply = self.button(
            "Apply new verification cycle", self.record_cycle
        )
        self.action_fields = {
            k: Entry(Field(k, label), "", lambda c: self.mark("action"))
            for k, label in [
                ("start", "Actual native action start"),
                ("end", "Actual native action end"),
                ("identity", "Observed Engine / host / domain identity"),
                ("details", "Actual outcome, effects and evidence reference"),
            ]
        }
        self.action_outcome = w.Dropdown(
            description="Observed action outcome",
            options=["completed", "failed", "partial"],
            style=STYLE_DESC,
        )
        self.action_outcome.observe(lambda c: self.mark("action"), names="value")
        self.action_origin = w.Dropdown(
            description="Action origin",
            options=ORIGINS,
            value="administrator-supplied",
            style=STYLE_DESC,
        )
        self.action_origin.observe(lambda c: self.mark("action"), names="value")
        self.action_record = self.button(
            "Record observed native outcome", self.record_action
        )
        self.issue_fields = {
            k: Entry(Field(k, label), "", lambda c: self.mark("issue"))
            for k, label in [
                ("expected", "Expected condition"),
                ("observed", "Observed problem"),
                ("impact", "Impact / blocked action"),
                ("owner", "Responsible owner"),
                ("reference", "Source / support reference"),
            ]
        }
        self.issue_origin = w.Dropdown(
            description="Issue / correction origin",
            options=ORIGINS,
            value="administrator-supplied",
            style=STYLE_DESC,
        )
        self.issue_origin.observe(lambda c: self.mark("issue"), names="value")
        self.issue_new = self.button("Open issue for selected check", self.record_issue)
        self.issue_select = w.Dropdown(
            description="Issue", options=[], style=STYLE_DESC, layout=FULL
        )
        self.attempt_fields = {
            k: Entry(Field(k, label), "", lambda c: self.mark("correction"))
            for k, label in [
                ("proposed_reference", "Proposed correction / action reference"),
                ("actual_action", "Actual action performed"),
                ("start", "Actual correction start"),
                ("end", "Actual correction end"),
                ("changed_dependencies", "Changed dependencies / required rechecks"),
            ]
        }
        self.decision = w.Dropdown(
            description="Administrator decision",
            options=["approved", "declined", "deferred"],
            style=STYLE_DESC,
        )
        self.attempt_result = w.Dropdown(
            description="Actual correction result",
            options=["successful", "failed", "partial", "not performed"],
            style=STYLE_DESC,
        )
        for control in (self.decision, self.attempt_result):
            control.observe(lambda c: self.mark("correction"), names="value")
        self.correct = self.button("Record correction attempt", self.record_correction)
        self.resolve = self.button("Verify issue resolution", self.resolve_issue)
        self.path = w.Text(
            description="Local record path", style=STYLE_DESC, layout=FULL
        )
        self.path.observe(self.clear_preview, names="value")
        self.save = self.button("Save new B record", self.save_current)
        self.load = self.button("Open local record", self.load_current)
        self.migrate = self.button(
            "Create B draft from historical A", self.migrate_history
        )
        self.export = self.button("Export static HTML", self.export_current)
        self.refresh = self.button("Refresh B review", self.refresh_review)
        self.practice_fill = self.button(
            "Supply synthetic stage evidence", self.fill_practice
        )
        self.standalone_notes = {
            name: w.HTML(layout=w.Layout(display="none"))
            for name in ("observed", "cycle", "action", "correction")
        }

        def with_time_note(entries, after, name):
            rows = []
            for key, entry in entries.items():
                rows.append(entry.view)
                if key == after:
                    rows.append(self.standalone_notes[name])
            return rows

        self.tabs = w.Tab(
            children=[
                w.VBox(
                    [
                        self.stage,
                        self.guidance,
                        self.check,
                        self.fields_box,
                        *with_time_note(self.metadata, "observed_at", "observed"),
                        self.origin,
                        self.outcome,
                        self.record,
                        self.practice_fill,
                    ]
                ),
                w.VBox(
                    [
                        self.profile_target,
                        self.profile_box,
                        self.apply_profile,
                        *with_time_note(self.cycle_fields, "expiry", "cycle"),
                        self.cycle_apply,
                    ]
                ),
                w.VBox(
                    [
                        paragraph(
                            "Perform native actions yourself using the linked walkthrough. Record their actual outcome here; this button runs no command."
                        ),
                        *with_time_note(self.action_fields, "end", "action"),
                        self.action_outcome,
                        self.action_origin,
                        self.action_record,
                    ]
                ),
                w.VBox(
                    [
                        *[x.view for x in self.issue_fields.values()],
                        self.issue_origin,
                        self.issue_new,
                        self.issue_select,
                        *with_time_note(self.attempt_fields, "end", "correction"),
                        self.decision,
                        self.attempt_result,
                        self.correct,
                        self.resolve,
                    ]
                ),
                w.VBox(
                    [
                        self.refresh,
                        self.status,
                        self.path,
                        w.HBox([self.save, self.load, self.export]),
                        self.migrate,
                    ]
                ),
            ]
        )
        for i, title in enumerate(
            (
                "1 · Preparation checks",
                "2 · Manifest and cycle",
                "3 · Native outcomes",
                "4 · Issues and rechecks",
                "5 · Review and files",
            )
        ):
            self.tabs.set_title(i, title)
        self.view = w.VBox(
            [
                paragraph(
                    "<h2>Checkpoint B · Native preparation</h2><p>Choose the specific next action. Future attachment-created evidence remains mandatory and becomes due after the native event. This notebook records supplied evidence; it does not execute target commands.</p>"
                ),
                w.HBox([self.create, self.transfer]),
                self.topology,
                self.sample,
                self.message,
                self.discard,
                self.tabs,
            ]
        )

    def watch_a(self, widget=None):
        widget = widget or self.a.view
        if id(widget) in self._watched:
            return
        self._watched.add(id(widget))
        if "value" in widget.traits():
            widget.observe(self.a_changed, names="value")
        if "children" in widget.traits():
            widget.observe(
                lambda change: [self.watch_a(c) for c in change["new"]],
                names="children",
            )
            for child in widget.children:
                self.watch_a(child)

    def a_changed(self, change):
        if self._linked_a is not None and not self.a._updating:
            self.sync_a()
            self.refresh_review()

    def a_fingerprint(self):
        return json.dumps(self.a.session.to_dict(), sort_keys=True)

    def cycle_expired(self):
        expiry = self.session.cycle["expiry"]
        return bool(expiry and stamp(expiry) <= utcnow())

    def sync_a(self):
        if self._linked_a is None or self.session is None:
            return
        changed = (
            bool(self.a._dirty or self.a._cycle_dirty or self.a._drafts)
            or self.a_fingerprint() != self._linked_a
        )
        if changed and not self._a_changed:
            if not self.cycle_expired():
                self.session.invalidate()
            self._a_changed = True
        if self._a_changed:
            self.session.pending = True
            if self.guided_stage():
                self.guidance.value = "<p>Checkpoint A changed. Apply or discard its edits, then refresh current A dependencies before using preparation instructions.</p>"

    def link_a(self):
        self._linked_a = self.a_fingerprint()
        self._a_changed = False
        self.watch_a()

    def button(self, label, callback):
        b = w.Button(description=label, layout=w.Layout(width="285px"))

        def guarded(_):
            try:
                callback()
            except (ValueError, OSError, KeyError, TypeError) as exc:
                self.message.value = (
                    '<div class="poc notice">' + escape(str(exc)) + "</div>"
                )

        b.on_click(guarded)
        return b

    def mark(self, section):
        if self._updating:
            return
        if (
            self.session
            and section in ("evidence", "profile", "cycle")
            and section not in self._dirty
            and not self.cycle_expired()
        ):
            if section == "evidence":
                # Drafts already block the entire review. Filling a previously
                # empty row has no accepted interpretation to invalidate.
                first_walkthrough_entry = (
                    self.guided_stage()
                    and self.check.value not in self.session.observations
                )
                # For SHE, the two host-specific Engine P04 rows must be renewable
                # independently. Drafts block reviews until settled. submit()
                # advances the revision when the actual facts or origin change.
                row = self.session.observations.get(self.check.value, {})
                binding = row.get("binding", {})
                prior_cycle = bool(row) and (
                    binding.get("cycle_id") != self.session.cycle["id"]
                    or binding.get("cycle_start") != self.session.cycle["start"]
                    or binding.get("cycle_expiry") != self.session.cycle["expiry"]
                )
                if (
                    not prior_cycle
                    and not first_walkthrough_entry
                    and self.session.plan["topology"] != "she"
                ):
                    self.session._data["revision"] += 1
            else:
                self.session.invalidate()
        self._dirty.add(section)
        if self.session:
            self.session.pending = True
            if section in ("profile", "cycle") and self.guided_stage():
                self.guidance.value = "<p>Record or discard the pending draft before using preparation instructions.</p>"
            elif section == "evidence" and self.session.stage in (
                "engine-deploy",
                "she-first-deploy",
            ):
                before, marker, after = self.guidance.value.partition("<details open>")
                if marker:
                    _, _, readback = after.partition("</details>")
                    self.guidance.value = (
                        before
                        + "<p>Record or discard the current evidence draft before using package-change instructions.</p>"
                        + readback
                    )

    def settled(self, section=None, allow_a=False):
        self.sync_a()
        require(
            allow_a or not self._a_changed,
            "Checkpoint A changed. Settle A drafts and refresh current A dependencies before continuing B.",
        )
        require(
            not (self._dirty - ({section} if section else set())),
            "Record or explicitly discard other pending edits first; active work was preserved.",
        )

    def complete_edit(self, section):
        self._dirty.discard(section)
        if self.session:
            self.session.pending = bool(self._dirty)

    def commit_candidate(self, candidate):
        modes.check_record(self, candidate)
        # Preconstruct controls and summaries before changing the active object.
        require(
            bool(candidate.required()), "Candidate has no supported selected checks."
        )
        candidate.summary()
        for key, fields in candidate.required().items():
            values = candidate.observations.get(key, {}).get("values", {})
            for field in fields:
                default = (
                    None
                    if field.kind in ("bool", "int")
                    else (
                        []
                        if field.kind in ("packages", "lines", "services", "findings")
                        else ""
                    )
                )
                Entry(field, values.get(field.name, default), lambda change: None)
        self.session = candidate
        self._dirty.clear()
        self.render()
        self.historical = None

    def a_settled(self):
        require(
            not self.a._dirty and not self.a._cycle_dirty and not self.a._drafts,
            "Record/discard Checkpoint A drafts first.",
        )

    def create_from_a(self):
        self.settled()
        self.a_settled()
        require(
            self.session is None,
            "A preparation record is already active. Save it and use a new notebook instance for another real deployment.",
        )
        modes.check_record(self, self.a.session)
        self.commit_candidate(PreparationSession.from_a(self.a.session))
        self.link_a()

    def transfer_a(self):
        self.settled(allow_a=True)
        self.a_settled()
        require(self.session is not None, "Create a B record first.")
        candidate = deepcopy(self.session)
        if candidate.plan != self.a.session.plan:
            profiles = {
                t["id"]: candidate.profiles.get(t["id"], {})
                for t in self.a.session.plan["targets"]
                if t["id"] != "engine-vm"
            }
            from preparation_model import empty_profile

            profiles = {
                t["id"]: profiles.get(t["id"]) or empty_profile(t)
                for t in self.a.session.plan["targets"]
                if t["id"] != "engine-vm"
            }
            candidate.configure(self.a.session.plan, profiles)
        modes.check_record(self, self.a.session)
        candidate.update_a(self.a.session)
        candidate.pending = False
        self.link_a()
        self.commit_candidate(candidate)

    def load_sample(self):
        modes.require_practice(self)
        self.settled()
        require(self.topology.value, "Choose the practice deployment first.")
        require(
            self.session is None or self.session.origins() <= {"synthetic"},
            "Preserve this real/mixed record; use a separate notebook for practice.",
        )
        self._linked_a = None
        self._a_changed = False
        self.commit_candidate(synthetic_preparation(self.topology.value))
        self.message.value = '<div class="poc notice">Practice only. All supplied values are synthetic; no target was inspected.</div>'

    def available(self):
        s = self.session
        choices = []
        if not s:
            return choices
        for stage in STAGES:
            for target in ("engine", "host01", "host02"):
                resource = "vm-data" if stage == "storage-attach" else ""
                if not specs(s.plan, stage, target, resource):
                    continue
                candidate = deepcopy(s)
                candidate.select_stage(
                    stage,
                    target,
                    resource,
                    (
                        "additional SHE"
                        if s.plan["topology"] == "she" and stage == "host-enroll"
                        else "ordinary KVM"
                    ),
                )
                # Completed stages remain inspectable only as the currently selected receipt.
                engine_storage_due = (
                    stage == "host-storage-complete"
                    and s.plan["topology"] == "she"
                    and candidate.attached(target, "engine-storage")
                )
                if (
                    engine_storage_due
                    or not candidate.lifecycle_gaps()
                    or (stage, target, resource)
                    == (
                        s.stage,
                        s.target,
                        s.resource,
                    )
                ):
                    choices.append(
                        (
                            STAGES[stage]
                            + " · "
                            + target
                            + (" · " + resource if resource else ""),
                            (stage, target, resource),
                        )
                    )
        return choices

    def change_stage(self, change):
        if self._updating or not change["new"] or not self.session:
            return
        try:
            self.settled()
            stage, target, resource = change["new"]
            require(
                change["new"] in [v for _, v in self.available()],
                "Stage is unavailable until its observed lifecycle prerequisites exist.",
            )
            self.session.select_stage(
                stage,
                target,
                resource,
                (
                    "additional SHE"
                    if self.session.plan["topology"] == "she" and stage == "host-enroll"
                    else "ordinary KVM"
                ),
            )
            self.render()
        except ValueError as exc:
            self._updating = True
            self.stage.value = change["old"]
            self._updating = False
            self.message.value = escape(str(exc))

    def change_check(self, change):
        if self._updating or not change["new"]:
            return
        if self._dirty:
            self._updating = True
            self.check.value = change["old"]
            self._updating = False
            self.message.value = "Record or discard edits before changing the check."
            return
        self.render_check()

    def change_profile(self, change):
        if self._updating or not change["new"]:
            return
        if self._dirty:
            self._updating = True
            self.profile_target.value = change["old"]
            self._updating = False
            self.message.value = (
                "Record or discard edits before changing the manifest target."
            )
            return
        self.render_profile()

    def render(self):
        if not self.session:
            return
        self._updating = True
        try:
            s = self.session
            for name, note in self.standalone_notes.items():
                if self.guided_stage():
                    context = {
                        "observed": field_help.REVIEW_HELP + field_help.METHOD_HELP,
                        "action": field_help.ACTION_HELP,
                        "correction": field_help.ISSUE_HELP,
                        "cycle": "",
                    }[name]
                    note.value = field_help.time_help(name) + context
                    note.layout.display = ""
                else:
                    note.value = ""
                    note.layout.display = "none"
            self.stage.options = self.available()
            self.stage.value = (s.stage, s.target, s.resource)
            previous = self.check.value
            self.check.options = list(s.required())
            self.check.value = (
                previous if previous in s.required() else next(iter(s.required()))
            )
            previous = self.profile_target.value
            self.profile_target.options = list(s.profiles)
            self.profile_target.value = previous if previous in s.profiles else s.target
            for k, entry in self.cycle_fields.items():
                entry.control.value = s.cycle[k]
            self.issue_select.options = [
                (i["key"] + " · " + s.issue_state(i), i["id"]) for i in s.issues
            ]
            self.render_check()
            self.render_profile()
            self.refresh_review()
        finally:
            self._updating = False

    def render_check(self):
        if not self.session or not self.check.value:
            return
        old = self._updating
        self._updating = True
        try:
            s = self.session
            key = self.check.value
            o = s.observations.get(key)
            values = o["values"] if o else {}
            self.entries = {
                f.name: Entry(
                    f,
                    values.get(
                        f.name,
                        (
                            None
                            if f.kind in ("int", "bool")
                            else (
                                []
                                if f.kind
                                in ("lines", "services", "packages", "findings")
                                else ""
                            )
                        ),
                    ),
                    lambda c: self.mark("evidence"),
                )
                for f in s.required()[key]
            }
            if "receipt_id" in self.entries:
                originals = [
                    r
                    for r in [*s.history, *s.observations.values()]
                    if r["key"].split("|")[1:3] == ["P03", s.target]
                    and not r["values"]["receipt_id"]
                    and r["binding"]["snapshot_id"] == s._data["snapshots"][-1]["id"]
                ]
                options = [("Original run / no earlier receipt", "")] + [
                    (
                        s.target
                        + " · "
                        + r["values"]["run_end"]
                        + " · "
                        + r["binding"]["source_snapshot_id"]
                        + " · "
                        + r["id"],
                        r["id"],
                    )
                    for r in originals
                ]
                selected = values.get("receipt_id", "")
                if selected and selected not in {v for _, v in options}:
                    options.append(
                        ("Unavailable required receipt: " + selected, selected)
                    )
                picker = w.Dropdown(
                    description="Original precheck receipt",
                    options=options,
                    value=selected,
                    style=STYLE_DESC,
                    layout=FULL,
                )
                picker.observe(self.choose_receipt, names="value")
                self.entries["receipt_id"].control = picker
                self.entries["receipt_id"].view = picker
            self.show_evidence_fields()
            for k, entry in self.metadata.items():
                entry.control.value = o.get(k, "") if o else ""
            if self.guided_stage() and values.get("receipt_id"):
                self.metadata["observed_at"].control.value = ""
            if not hasattr(self, "session_mode"):
                self.origin.value = o["origin"] if o else "administrator-supplied"
            self.outcome.value = o["outcome"] if o else "NOT TESTED"
            card = preparation_card(s.stage)
            self.guidance.value = (
                '<div class="poc">'
                + "".join(
                    "<p><b>" + escape(k.title()) + ":</b> " + escape(str(v)) + "</p>"
                    for k, v in card.items()
                    if k not in ("source", "walkthrough")
                )
                + '<p><a href="'
                + escape(card["source"], quote=True)
                + '" target="_blank">Oracle source</a> · <a href="'
                + escape(card["walkthrough"], quote=True)
                + '">Native preparation walkthrough</a></p></div>'
            )
            if s.stage == "storage-attach" and sn_guide.applies(s.plan):
                self.guidance.value += sn_guide.preparation(s, key)
            elif s.plan["topology"] == "she" and self.guided_stage():
                _, check, _, _, _ = key.split("|")
                if check in ("P01", "P03") and s.stage != "host-storage-complete":
                    self.guidance.value += standalone_guide.preparation(s, key)
                elif s.stage == "host-storage-complete" and check == "P01":
                    self.guidance.value += she_guide.installed_state(s)
                else:
                    self.guidance.value += she_guide.preparation(s, key)
            else:
                self.guidance.value += standalone_guide.preparation(
                    s, key
                ) + sn_guide.preparation(s, key)
        finally:
            self._updating = old

    def choose_receipt(self, change):
        if self._updating:
            return
        self.mark("evidence")
        if not change["new"]:
            return
        receipt = self.session.observation(change["new"])
        if receipt is None:
            return
        for name in (
            "run_start",
            "run_end",
            "tool",
            "invocation",
            "findings",
            "exit_status",
        ):
            field = self.entries[name].field
            self.entries[name] = Entry(
                field,
                deepcopy(receipt["values"][name]),
                lambda c: self.mark("evidence"),
            )
        self.show_evidence_fields()
        if self.guided_stage():
            self.metadata["observed_at"].control.value = ""
        self.message.value = "Original receipt fields copied unchanged. Supply your current observation time, reviewer, reconciliation and rationale; selecting a receipt does not establish readiness."

    def guided_stage(self):
        if self.session.stage == "storage-attach":
            return sn_guide.applies(self.session.plan)
        if self.session.plan["topology"] == "she":
            return self.session.stage in (
                "she-first-deploy",
                "host-enroll",
                "host-storage-complete",
            )
        return self.session.stage in (
            "engine-deploy",
            "host-enroll",
        )

    def show_evidence_fields(self):
        entries = self.entries.values()
        she = self.session.plan["topology"] == "she"
        if not self.guided_stage() or (
            "|P04|" in self.check.value
            and (not she or self.session.stage == "storage-attach")
        ):
            self.fields_box.children = tuple(e.view for e in entries)
            return
        rows = [
            paragraph(
                field_help.field_map(
                    ((e.field.name, e.field.label) for e in entries),
                    she_guide.PREPARATION if she else field_help.PREPARATION,
                )
            )
        ]
        for entry in entries:
            rows.append(entry.view)
            if entry.field.kind == "time":
                rows.append(paragraph(field_help.time_help(entry.field.name)))
        self.fields_box.children = tuple(rows)

    def render_profile(self):
        if not self.session or not self.profile_target.value:
            return
        p = self.session.profiles[self.profile_target.value]
        kinds = {
            "packages": "packages",
            "repositories": "lines",
            "modules": "lines",
            "services": "profile_services",
            "guest_cpu": "int",
            "guest_ram": "int",
            "guest_disk": "int",
        }
        self.profile_entries = {
            k: Entry(
                Field(k, "Qualified " + k.replace("_", " "), kinds.get(k, "text")),
                v,
                lambda c: self.mark("profile"),
            )
            for k, v in p.items()
        }
        rows = [e.view for e in self.profile_entries.values()]
        if self.session.plan["topology"] == "standalone":
            rows.insert(0, paragraph(standalone_guide.MANIFEST))
        else:
            rows.insert(0, paragraph(she_guide.MANIFEST))
        if self.guided_stage():
            rows.insert(
                1,
                paragraph(
                    field_help.field_map(
                        (
                            (e.field.name, e.field.label)
                            for e in self.profile_entries.values()
                        ),
                        (
                            she_guide.PROFILE
                            if self.session.plan["topology"] == "she"
                            else field_help.PROFILE
                        ),
                    )
                ),
            )
        self.profile_box.children = tuple(rows)

    def record_check(self):
        self.settled("evidence")
        require(self.session is not None, "Create a B record first.")
        values = {k: e.value() for k, e in self.entries.items()}
        meta = {k: e.value() for k, e in self.metadata.items()}
        if self.guided_stage() and values.get("receipt_id"):
            require(
                meta["observed_at"],
                "Enter the actual observation time for this reconciliation. The original precheck times remain on its receipt.",
            )
        self.session.submit(
            self.check.value,
            values,
            meta.pop("observed_at"),
            self.origin.value,
            self.outcome.value,
            meta.pop("reviewer"),
            meta.pop("rationale"),
            **meta
        )
        self.complete_edit("evidence")
        self.render()
        self.message.value = (
            "Observation retained and reevaluated. Review blockers before continuing."
        )

    def record_profile(self):
        self.settled("profile")
        require(self.session is not None, "Create a B record first.")
        profiles = deepcopy(self.session.profiles)
        profiles[self.profile_target.value] = {
            k: e.value() for k, e in self.profile_entries.items()
        }
        self.session.configure(self.session.plan, profiles)
        self.complete_edit("profile")
        self.render()

    def record_cycle(self):
        self.settled("cycle")
        require(self.session is not None, "Create a B record first.")
        v = {k: e.value() for k, e in self.cycle_fields.items()}
        self.session.begin_cycle(v["id"], stamp(v["start"]), stamp(v["expiry"]))
        self.complete_edit("cycle")
        self.render()

    def record_action(self):
        self.settled("action")
        require(self.session is not None, "Create a B record first.")
        candidate = deepcopy(self.session)
        candidate.pending = False
        candidate.record_action(
            self.action_outcome.value,
            origin=self.action_origin.value,
            **{k: e.value() for k, e in self.action_fields.items()}
        )
        self.complete_edit("action")
        self.commit_candidate(candidate)
        self.message.value = "Observed outcome retained. Native changes invalidate current checks; select the next available stage and collect fresh evidence."

    def record_issue(self):
        self.settled("issue")
        require(self.session is not None, "Create a B record first.")
        self.session.record_issue(
            self.check.value,
            origin=self.issue_origin.value,
            **{k: e.value() for k, e in self.issue_fields.items()}
        )
        self.complete_edit("issue")
        self.render()

    def record_correction(self):
        self.settled("correction")
        require(
            self.session is not None and self.issue_select.value, "Select an issue."
        )
        attempt = {k: e.value() for k, e in self.attempt_fields.items()}
        attempt.update(decision=self.decision.value, result=self.attempt_result.value)
        self.session.correct_issue(
            self.issue_select.value,
            attempt["actual_action"],
            self.issue_origin.value,
            attempt=attempt,
        )
        self.complete_edit("correction")
        self.render()

    def resolve_issue(self):
        self.settled()
        require(
            self.session is not None and self.issue_select.value, "Select an issue."
        )
        self.session.resolve_issue(self.issue_select.value)
        self.render()

    def discard_edits(self):
        self._dirty.clear()
        if self.session:
            self.session.pending = False
            self.render()
        self._updating = True
        for group in (self.action_fields, self.issue_fields, self.attempt_fields):
            for entry in group.values():
                entry.control.value = ""
        self._updating = False
        self.message.value = (
            "Unrecorded drafts discarded; stored evidence and history retained."
        )

    def refresh_review(self):
        if not self.session:
            return
        self.sync_a()
        s = self.session
        summary = s.summary()
        self.status.value = (
            '<div class="poc"><h3>'
            + escape(summary["state"])
            + "</h3><p>Stage: "
            + escape(s.stage)
            + " · "
            + escape(s.target)
            + " · "
            + escape(s.resource)
            + "</p><p>Both-host storage complete: "
            + str(summary["storage_complete"])
            + "</p><ul>"
            + "".join("<li>" + escape(x) + "</li>" for x in summary["blockers"])
            + "</ul><h4>Mandatory later storage evidence</h4><ul>"
            + "".join(
                "<li>"
                + escape(
                    r["host"]
                    + " / "
                    + r["resource"]
                    + " / "
                    + r["subcheck"]
                    + ": "
                    + r["state"]
                )
                + "</li>"
                for r in summary["obligations"]
            )
            + "</ul></div>"
        )

    def save_current(self):
        self.settled()
        require(self.session is not None, "No B record to save.")
        path = save_record(self.session, modes.destination(self))
        self.path.value = str(path)
        self.message.value = "Saved new local record: " + escape(str(path))

    def export_current(self):
        self.settled()
        require(self.session is not None, "No B record to export.")
        path = export_report(self.session, modes.destination(self))
        self.message.value = "Static HTML report: " + escape(str(path))

    def clear_preview(self, _=None):
        if self.historical is not None:
            self.historical = None
            self.message.value = "Open the JSON at the current path to preview it."

    def load_current(self):
        self.clear_preview()
        self.settled()
        candidate = load_record(Path(self.path.value))
        modes.check_record(self, candidate, self.path.value)
        if isinstance(candidate, PreparationSession):
            self._linked_a = None
            self._a_changed = False
            self.commit_candidate(candidate)
            self.message.value = "Reopened historical evidence. Start a new cycle and collect fresh observations; timestamps were preserved."
        else:
            self.historical = candidate
            self.message.value = (
                escape(candidate["label"])
                + ". Active B record retained. Schema 2 requires explicit draft creation; schema 1 is preview only."
            )

    def migrate_history(self):
        self.settled()
        require(
            self.historical is not None and self.historical["data"]["schema"] == 2,
            "Open a historical schema 2 A record first.",
        )
        require(
            self.session is None,
            "Use a separate notebook instance to create a historical draft without replacing the active B record.",
        )
        self.commit_candidate(
            PreparationSession.from_a(
                restore_a(self.historical["data"]), historical=True
            )
        )
        self.message.value = "Created a preparation draft from the saved readiness plan. Review the historical evidence and collect current readings."

    def fill_practice(self):
        modes.require_practice(self)
        self.settled()
        require(
            self.session is not None and self.session.origins() <= {"synthetic"},
            "This control is only for a synthetic practice record.",
        )
        fill_synthetic_stage(self.session, utcnow())
        self.render()


class PoCWorkbook:
    def __init__(self, session_dir):
        self.a = ReadinessWorkbook(session_dir)
        self.b = PreparationWorkbook(session_dir, self.a)
        self.tabs = w.Tab(children=[self.a.view, self.b.view])
        self.tabs.set_title(0, "Checkpoint A · Baseline readiness")
        self.tabs.set_title(1, "Checkpoint B · Preparation")
        self.view = self.tabs
