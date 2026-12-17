"""Customer-run supplied-evidence controls. No connection or executor controls."""

from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from html import escape
import session_mode as modes
import json
from session_mode import widgets as w
import standalone_guide
import she_guide
import standalone_storage_network_guide as sn_guide
import standalone_field_help as field_help
from deployment_catalog import (
    ACTIONS,
    CHOICES,
    FIELDS,
    ORIGINS,
    OUTCOMES,
    bindings,
    action_targets,
)
from deployment_model import DeploymentSession, display_values
from deployment_records import (
    validate_payload,
    load_record,
    save_record,
    export_report,
    continue_b,
)
from deployment_practice import practice_choices
from preparation_model import require, restore_a, synthetic_preparation
from preparation_ui import PoCWorkbook as PreparationWorkbook, Entry
from preparation_catalog import Field
from readiness_model import utcnow, stamp


class DeploymentWorkbook:
    def __init__(self, session_dir, b):
        self.directory, self.b = session_dir, b
        self.session = None
        self.historical = None
        self._dirty = set()
        self._updating = False
        self._linked = None
        self._watched = set()
        self.status, self.message = w.HTML(), w.HTML()
        self.forms = w.VBox()
        self.path = w.Text(description="Record path", layout=w.Layout(width="95%"))
        self.path.observe(self.clear_preview, names="value")
        self.topology = w.Dropdown(
            options=[("Standalone practice", "standalone"), ("SHE practice", "she")]
        )
        self.origin = w.Dropdown(
            options=ORIGINS,
            value="administrator-supplied",
            description="Evidence origin",
        )
        self.example_button = self.button(
            "Start synthetic practice", self.load_practice
        )
        self.example_controls = (self.topology, self.example_button)
        self.view = w.VBox(
            [
                w.HTML(
                    "<h2>Deploy and verify</h2><p>You run the native procedure, then record what happened and verify each result. Keep credentials and answer files out of this notebook. Save incomplete results whenever useful.</p>"
                ),
                self.status,
                self.message,
                w.HBox(
                    [
                        self.button("Continue current preparation", self.start),
                        self.topology,
                        self.example_button,
                    ]
                ),
                self.origin,
                self.forms,
                self.path,
                w.HBox(
                    [
                        self.button("Save new local record", self.save_current),
                        self.button("Export static report", self.export_current),
                        self.button("Open record / preview", self.load_current),
                    ]
                ),
                self.button("Continue historical B explicitly", self.continue_history),
            ]
        )
        self.watch(self.b.view)
        self.watch(self.b.a.view)
        self.refresh()

    def button(self, label, callback):
        control = w.Button(description=label, layout=w.Layout(width="240px"))

        def run(_):
            try:
                callback()
            except (ValueError, OSError, KeyError, TypeError) as exc:
                self.message.value = "<p>" + escape(str(exc)) + "</p>"

        control.on_click(run)
        return control

    def watch(self, widget):
        if id(widget) in self._watched:
            return
        self._watched.add(id(widget))
        if "value" in widget.traits():
            widget.observe(lambda change: self.sync_link(), names="value")
        if "children" in widget.traits():
            widget.observe(
                lambda change: [self.watch(c) for c in change["new"]], names="children"
            )
            for child in widget.children:
                self.watch(child)

    def sync_link(self):
        if self._updating or self.session is None or self._linked is None:
            return
        self.b.sync_a()
        dirty = bool(self.b._dirty or (self.b.session and self.b.session.pending))
        raw = self.b.session.to_dict() if self.b.session else None
        if dirty or raw != self._linked:
            self.session.pending = True
            self.status.value = "<p><strong>Linked preparation changed — deployment review is stale.</strong> Settle A/B edits and use Reconcile preparation.</p>"
            if hasattr(self, "card"):
                self.card.value = self.status.value

    def mark(self, section):
        if not self._updating:
            self._dirty.add(section)
            if hasattr(self, "evidence_key"):
                self.evidence_key.disabled = "evidence" in self._dirty
            if self.session:
                self.session.pending = True
                if section == "choices":
                    self.card.value = "<p>Record or discard the intended choices before using action instructions.</p>"
            self.refresh()

    def settled(self, section=None):
        self.sync_link()
        require(
            not self._dirty - {section},
            "Record or discard the other form drafts first.",
        )
        require(
            self.session is not None,
            "Continue from Checkpoint B or open a deployment record.",
        )
        require(
            not self.b._dirty and not (self.b.session and self.b.session.pending),
            "Settle linked A/B drafts first.",
        )
        require(
            self._linked == (self.b.session.to_dict() if self.b.session else None),
            "Reconcile changed preparation first.",
        )

    def commit(self, candidate, *, restore_links=False):
        modes.check_record(self, candidate)
        validate_payload(candidate.to_dict())
        self._updating = True
        try:
            candidate.pending = False
            self.session = candidate
            self.b.session = deepcopy(candidate.b)
            self.b._dirty.clear()
            if restore_links:
                self.b.a.show_saved_session(restore_a(candidate.b._data["current_a"]))
                self.b.link_a()
            self.b.render()
            self._linked = self.b.session.to_dict()
            self._dirty.clear()
            self.render()
            self.historical = None
        finally:
            self._updating = False

    def mutate(self, section, method, *args, **kwargs):
        self.settled(section)
        candidate = deepcopy(self.session)
        candidate.pending = False
        result = getattr(candidate, method)(*args, **kwargs)
        self.commit(candidate)
        self.message.value = "<p>Recorded: " + escape(str(result)) + "</p>"
        return result

    def start(self):
        require(
            self.session is None,
            "Use a separate notebook instance to start another record.",
        )
        self.b.settled()
        require(self.b.session is not None, "Create a Checkpoint B record first.")
        self.commit(DeploymentSession.from_b(self.b.session))

    def load_practice(self):
        modes.require_practice(self)
        require(
            self.session is None,
            "Use a separate notebook instance for another practice record.",
        )
        self.guard_linked_drafts()
        now = utcnow()
        s = DeploymentSession.from_b(
            synthetic_preparation(self.topology.value, now), now
        )
        s.configure_choices(practice_choices(), "synthetic", now)
        self.origin.value = "synthetic"
        self.commit(s)

    def reconcile(self):
        require(
            self.session is not None and not self._dirty,
            "Settle deployment drafts first.",
        )
        self.b.settled()
        candidate = deepcopy(self.session)
        candidate.pending = False
        candidate.sync_b(self.b.session, self.origin.value)
        self.commit(candidate)

    def discard(self):
        require(self.session is not None, "No active record.")
        self._dirty.clear()
        self.session.pending = False
        self._updating = True
        try:
            self.render()
        finally:
            self._updating = False
        self.sync_link()

    def refresh(self):
        if self.session is None:
            self.status.value = "<p>Deployment actions have not been recorded.</p>"
            return
        summary = self.session.summary()
        self.status.value = (
            "<h3>"
            + escape(summary["state"])
            + "</h3><ul>"
            + "".join("<li>" + escape(x) + "</li>" for x in summary["blockers"])
            + "</ul><p><strong>Later work:</strong> "
            + escape("; ".join(summary["pending"]))
            + "</p>"
        )

        def table(headers, rows):
            return (
                '<table style="width:100%;table-layout:fixed"><tr>'
                + "".join("<th>" + escape(h) + "</th>" for h in headers)
                + "</tr>"
                + "".join(
                    "<tr>"
                    + "".join(
                        '<td style="vertical-align:top;overflow-wrap:anywhere;padding:.4em">'
                        + escape(str(v))
                        + "</td>"
                        for v in row
                    )
                    + "</tr>"
                    for row in rows
                )
                + "</table>"
            )

        self.status.value += table(
            ["Independent check", "Current state", "Interpretation"], summary["results"]
        )
        self.status.value += (
            "<details><summary>Pre-action reviews, outcomes and issues</summary>"
        )
        self.status.value += table(
            ["Review ID / action / target", "Reviewed / expires", "Reviewer"],
            [
                (
                    r["id"] + " / " + r["action"] + " / " + r["target"],
                    r["at"] + " / " + r["expiry"],
                    r["reviewer"],
                )
                for r in self.session.receipts
            ],
        )
        self.status.value += table(
            ["Actual action / target", "Start / end", "Outcome / qualified review"],
            [
                (
                    a["action"] + " / " + a["target"],
                    a["start"] + " / " + a["end"],
                    a["outcome"] + " / " + str(a["qualified"]),
                )
                for a in self.session.actions
            ],
        )
        self.status.value += (
            table(
                ["Issue / owner", "Current state", "Observed discrepancy"],
                [
                    (
                        i["id"] + " / " + i["owner"],
                        self.session.issue_state(i),
                        i["observed"],
                    )
                    for i in self.session.issues
                ],
            )
            + "</details>"
        )

    def entries(self, fields, values, section):
        return {
            f.name: Entry(
                f,
                values.get(
                    f.name,
                    None if f.kind == "bool" else [] if f.kind == "lines" else "",
                ),
                lambda *args: self.mark(section),
            )
            for f in fields
        }

    def text(self, label, value="", section="action"):
        control = w.Text(
            description=label,
            value=value,
            layout=w.Layout(width="95%"),
            style={"description_width": "180px"},
        )
        control.observe(lambda change: self.mark(section), names="value")
        return control

    def render(self):
        s = self.session
        now = utcnow()
        standalone = s.plan["topology"] == "standalone"
        # Until the admin observes the event, its actual time is unknown.
        initial_event_time = ""

        def notes(html):
            return [w.HTML(html)]

        choice_fields = CHOICES
        if standalone:
            choice_fields = tuple(
                (
                    replace(f, label="Authentication mode · Keycloak for new setup")
                    if f.name == "auth_mode"
                    else f
                )
                for f in CHOICES
            )
        self.choice_entries = self.entries(choice_fields, s.choices, "choices")
        choices = w.VBox(
            [
                w.HTML(
                    standalone_guide.CHOICE_HELP
                    if s.plan["topology"] == "standalone"
                    else she_guide.CHOICE_HELP
                ),
                *notes(
                    field_help.field_map(
                        ((f.name, f.label) for f in choice_fields),
                        field_help.CHOICES if standalone else she_guide.CHOICES,
                    )
                ),
                *[x.view for x in self.choice_entries.values()],
                self.button(
                    "Record intended choices",
                    lambda: self.mutate(
                        "choices",
                        "configure_choices",
                        {k: v.value() for k, v in self.choice_entries.items()},
                        self.origin.value,
                    ),
                ),
            ]
        )
        options = [
            (ACTIONS[a][0] + " · " + t, a + "|" + t)
            for a in ACTIONS
            for t in action_targets(s.plan, a)
        ]
        previous_action = getattr(getattr(self, "action_select", None), "value", None)
        self.action_select = w.Dropdown(
            options=options, description="Next action", layout=w.Layout(width="95%")
        )
        if previous_action in dict(options).values():
            self.action_select.value = previous_action
        self.card = w.HTML()
        self.reviewer = self.text("Reviewer", section="review")
        self.rationale = self.text("Review rationale", section="review")

        def card(change=None):
            action, target = self.action_select.value.split("|")
            gaps = s.gate(action, target)
            self.card.value = standalone_guide.deployment_action(
                s, action, target, gaps
            )

        self.action_select.observe(card, names="value")
        card()

        def capture():
            a, t = self.action_select.value.split("|")
            self.mutate(
                "review",
                "capture_review",
                a,
                t,
                self.reviewer.value,
                self.rationale.value,
                self.origin.value,
            )

        self.receipt = self.text("Pre-action review ID")
        self.start_time = self.text("Actual start", initial_event_time)
        self.end_time = self.text("Actual end", initial_event_time)
        self.action_outcome = w.Dropdown(
            options=["completed", "failed", "partial", "uncertain"],
            description="Actual outcome",
        )
        self.action_outcome.observe(lambda change: self.mark("action"), names="value")
        self.identity = self.text("Actual object identity")
        self.details = self.text("Actual outcome details")

        def record_action():
            a, t = self.action_select.value.split("|")
            self.mutate(
                "action",
                "record_action",
                a,
                t,
                self.receipt.value,
                self.action_outcome.value,
                self.start_time.value,
                self.end_time.value,
                self.identity.value,
                self.details.value,
                self.origin.value,
            )

        actions = w.VBox(
            [
                self.action_select,
                self.card,
                *notes(
                    "<p>In <b>Reviewer</b> enter the person authorizing this specific target/action. In <b>Review rationale</b> cite the current prerequisites and explain the proceed/hold decision. After capture, copy the returned ID into <b>Pre-action review ID</b> for this action.</p>"
                ),
                self.reviewer,
                self.rationale,
                self.button("Capture pre-action review", capture),
                w.HTML(
                    "<p>Record actual facts even if the action failed or the review expired while you were away. A missing/invalid review stays visibly unqualified.</p>"
                ),
                self.receipt,
                self.start_time,
                self.end_time,
                *notes(field_help.time_help("action") + field_help.ACTION_HELP),
                self.action_outcome,
                self.identity,
                self.details,
                self.button("Record native outcome", record_action),
            ]
        )
        self.evidence_key = w.Dropdown(
            options=bindings(s.plan), description="Verify binding"
        )
        self.evidence_box = w.VBox()

        def evidence_form(change=None):
            if "evidence" in self._dirty:
                if change and change["new"] != change["old"]:
                    self.evidence_key.unobserve(evidence_form, names="value")
                    self.evidence_key.value = change["old"]
                    self.evidence_key.observe(evidence_form, names="value")
                self.message.value = (
                    "Record or discard the evidence draft before changing binding."
                )
                return
            key = self.evidence_key.value
            old = s.observations.get(key, {})
            self.evidence_entries = self.entries(
                FIELDS[key.split("|")[0]],
                display_values(old.get("values", {})),
                "evidence",
            )
            action = s._last_action(*s.expected_action(key))
            self.evidence_action = self.text(
                "Native action ID", action["id"] if action else "", "evidence"
            )
            self.observed_time = self.text(
                "Actually observed at", initial_event_time, "evidence"
            )
            self.evidence_outcome = w.Dropdown(
                options=OUTCOMES, description="Observed outcome"
            )
            self.evidence_outcome.observe(
                lambda change: self.mark("evidence"), names="value"
            )
            self.evidence_reviewer = self.text("Reviewer", section="evidence")
            self.evidence_rationale = self.text(
                "Evidence rationale", section="evidence"
            )
            self.evidence_method = self.text("Location / method", section="evidence")
            self.evidence_issue = self.text("Issue ID (if recheck)", section="evidence")

            def submit():
                self.mutate(
                    "evidence",
                    "submit",
                    key,
                    {k: v.value() for k, v in self.evidence_entries.items()},
                    self.observed_time.value,
                    self.evidence_action.value,
                    self.origin.value,
                    self.evidence_outcome.value,
                    self.evidence_reviewer.value,
                    self.evidence_rationale.value,
                    self.evidence_method.value,
                    issue_id=self.evidence_issue.value,
                )

            self.evidence_box.children = (
                *(
                    [
                        w.HTML(
                            (
                                she_guide.verification(s, key)
                                if key.startswith(("E04|", "E05|"))
                                else standalone_guide.deployment_check(s, key)
                            )
                            + (
                                sn_guide.HANDOFF
                                + (
                                    sn_guide.SHE_HANDOFF
                                    if s.plan["topology"] == "she"
                                    else ""
                                )
                                if key in ("E03|host02", "E05|host02")
                                and sn_guide.applies(s.plan)
                                else (
                                    she_guide.guest_repositories(s.plan)
                                    if key == "E01|engine-vm"
                                    else ""
                                )
                            )
                        ),
                        w.HTML(
                            field_help.field_map(
                                (
                                    (e.field.name, e.field.label)
                                    for e in self.evidence_entries.values()
                                ),
                                (
                                    field_help.DEPLOYMENT
                                    if standalone
                                    else she_guide.DEPLOYMENT
                                ),
                            )
                        ),
                    ]
                ),
                *[v.view for v in self.evidence_entries.values()],
                self.evidence_action,
                self.observed_time,
                *notes(
                    field_help.time_help("observed")
                    + field_help.REVIEW_HELP
                    + field_help.METHOD_HELP
                ),
                self.evidence_outcome,
                self.evidence_reviewer,
                self.evidence_rationale,
                self.evidence_method,
                self.evidence_issue,
                self.button("Record independent observation", submit),
            )

        self.evidence_key.observe(evidence_form, names="value")
        evidence_form()
        evidence = w.VBox(
            [
                w.HTML(
                    "<p>Collect each host independently. Unknown values block verification. Observation entry does not execute a command or refresh another host.</p>"
                ),
                self.evidence_key,
                self.evidence_box,
            ]
        )
        issue_fields = [
            Field(k, label)
            for k, label in (
                ("expected", "Expected facts"),
                ("observed", "Observed discrepancy"),
                ("owner", "Owner"),
                ("impact", "Impact"),
                ("reference", "Source / support reference"),
            )
        ]
        self.issue_entries = self.entries(issue_fields, {}, "issue")
        self.issue_keys = w.SelectMultiple(
            options=bindings(s.plan), description="Affected checks"
        )
        self.issue_keys.observe(lambda change: self.mark("issue"), names="value")

        def create_issue():
            values = {k: v.value() for k, v in self.issue_entries.items()}
            self.mutate(
                "issue",
                "record_issue",
                list(self.issue_keys.value),
                origin=self.origin.value,
                **values
            )

        self.issue_id = self.text("Issue ID", section="correction")
        self.correction_target = self.text(
            "Actual correction target", section="correction"
        )
        self.correction_start = self.text(
            "Correction start", initial_event_time, "correction"
        )
        self.correction_end = self.text(
            "Correction end", initial_event_time, "correction"
        )
        self.correction_outcome = w.Dropdown(
            options=["completed", "failed", "partial", "uncertain"],
            description="Correction outcome",
        )
        self.correction_outcome.observe(
            lambda change: self.mark("correction"), names="value"
        )
        self.correction_details = self.text("Correction details", section="correction")

        def correct():
            self.mutate(
                "correction",
                "correct",
                self.issue_id.value,
                self.correction_target.value,
                self.correction_start.value,
                self.correction_end.value,
                self.correction_outcome.value,
                self.correction_details.value,
                self.origin.value,
            )

        issues = w.VBox(
            [
                self.issue_keys,
                *notes(field_help.ISSUE_HELP),
                *[v.view for v in self.issue_entries.values()],
                self.button("Record issue", create_issue),
                self.issue_id,
                self.correction_target,
                self.correction_start,
                self.correction_end,
                *notes(field_help.time_help("correction")),
                self.correction_outcome,
                self.correction_details,
                self.button("Record correction attempt", correct),
                self.button(
                    "Resolve from fresh rechecks",
                    lambda: self.mutate(
                        "correction", "resolve", self.issue_id.value, self.origin.value
                    ),
                ),
            ]
        )
        self.cycle_name = self.text("New cycle name", section="cycle")
        self.cycle_start = self.text("Cycle start", now.isoformat(), "cycle")
        self.cycle_expiry = self.text(
            "Cycle expiry", (now + timedelta(hours=2)).isoformat(), "cycle"
        )
        cycle = w.VBox(
            [
                self.cycle_name,
                self.cycle_start,
                self.cycle_expiry,
                *notes(field_help.time_help("cycle")),
                self.button(
                    "Begin fresh observation cycle",
                    lambda: self.mutate(
                        "cycle",
                        "begin_cycle",
                        self.cycle_name.value,
                        stamp(self.cycle_start.value),
                        stamp(self.cycle_expiry.value),
                        self.origin.value,
                    ),
                ),
                self.button("Reconcile preparation", self.reconcile),
                self.button("Discard deployment form drafts", self.discard),
            ]
        )
        accordion = w.Accordion(children=[choices, actions, evidence, issues, cycle])
        for index, title in enumerate(
            [
                "Intended identities and choices",
                "Review and record native action",
                "Verify independent postconditions",
                "Issues, corrections and rechecks",
                "Fresh cycle and linked preparation",
            ]
        ):
            accordion.set_title(index, title)
        self.forms.children = (accordion,)
        self.refresh()

    def save_current(self):
        self.settled()
        self.message.value = "Saved " + escape(
            str(save_record(self.session, modes.destination(self)))
        )

    def export_current(self):
        self.settled()
        self.message.value = "Exported " + escape(
            str(export_report(self.session, modes.destination(self)))
        )

    def clear_preview(self, _=None):
        if self.historical is not None:
            self.historical = None
            self.message.value = "Open the JSON at the current path to preview it."

    def load_current(self):
        self.clear_preview()
        candidate = load_record(self.path.value, origin=self.origin.value)
        modes.check_record(self, candidate, self.path.value)
        require(
            not self._dirty,
            "Valid record inspected; retain active drafts until recorded/discarded.",
        )
        self.guard_linked_drafts()
        if isinstance(candidate, DeploymentSession):
            self.commit(
                candidate,
                restore_links=hasattr(self, "session_mode")
                or sn_guide.applies(candidate.plan),
            )
            self.message.value = "Reopened as stale historical evidence. Begin a new cycle and recollect observations."
        else:
            self.historical = candidate
            self.message.value = (
                escape(candidate["label"]) + ". Active record retained."
            )

    def continue_history(self):
        require(
            self.session is None
            and self.historical
            and self.historical["data"]["schema"] == 3,
            "Use a separate notebook instance with a historical B preview to continue explicitly.",
        )
        self.guard_linked_drafts()
        self.commit(continue_b(self.historical["data"], origin=self.origin.value))
        self.message.value = "Continued the saved preparation. Record the intended deployment identities and choices."

    def guard_linked_drafts(self):
        self.b.sync_a()
        require(
            not self.b._dirty
            and not (self.b.session and self.b.session.pending)
            and not (self.b.a._dirty or self.b.a._cycle_dirty or self.b.a._drafts),
            "Preserve linked A/B drafts: record or discard them before replacing the active record.",
        )


class PoCWorkbook(PreparationWorkbook):
    def __init__(self, session_dir):
        super().__init__(session_dir)
        self.d = DeploymentWorkbook(session_dir, self.b)
        self.tabs.children = (*self.tabs.children, self.d.view)
        self.tabs.set_title(2, "Deploy and verify")
