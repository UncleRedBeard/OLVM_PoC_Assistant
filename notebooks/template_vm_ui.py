"""Five-stage customer evidence forms, with native actions performed externally."""

from copy import deepcopy
from html import escape
import session_mode as modes
import json
import standalone_template_vm_guide as guide
from standalone_field_help import time_help
from deployment_records import report_json
from pathlib import Path
from session_mode import widgets as w

from preparation_model import require
from readiness_model import utcnow, stamp
from storage_network_model import digest
from storage_network_ui import PoCWorkbook as StorageWorkbook
from template_vm_catalog import (
    plan_schema,
    MARKER_SHA256,
    BINDING,
    observation_schema,
    PAYLOADS,
    ORIGINS,
    CHECKS,
    ACTIONS,
    LABELS,
    REQUIRES,
    REQUIRED_ACTION,
    METHODS,
    BOOL,
    integer,
    POS,
    QUALREF,
    REF,
    text,
)
from template_vm_model import TemplateVMSession
from template_vm_records import (
    load_record,
    save_record,
    export_report,
    continue_storage,
)
from template_vm_practice import start_practice, values as practice_values

STYLE = {"description_width": "220px"}
# These bounded integer validators are anonymous functions in the contract.
INTEGER_FIELDS = {"vcpu", "probe_bytes", "mtu", "port", "byte_count"}
STAGES = (
    "Qualify artifact",
    "Register template",
    "Create VM",
    "Boot and check guest",
    "Review",
)
GUIDANCE = (
    "Agree the exact Oracle OLVM OVA, publisher SHA-256, installed builds, firmware and direct Templates import route. The artifact README VM importer differs from the Templates route: retain the explicit source decision. Check one appliance, current capacity, importer access and both hosts. Wrong bytes or unresolved compatibility stops import.",
    "In the qualified Administration Portal use Compute → Templates → Import, select OVA, intended staging host/path and one appliance. Review cluster/domain/settings. Record task IDs and partial effects; report the same operation with Action progress. Verify registered template/version, disk/domain and final usable state with no pending jobs/errors. An imported VM is not this template.",
    "Use Compute → Virtual Machines → New VM from the verified template/version. Review explicit sizing, firmware, clone mode, disk/profile and NIC before creation. Keep credentials and cloud-init secrets in the native secure workflow. Record the new VM ID, exact ancestry and initial stopped state. An existing appliance VM cannot replace new creation.",
    "Review before native start and record actual VM/host/boot, usable console/login and guest identity. Map the portal disk through guest serial/device to filesystem; then review a small new-file probe in a distinct private directory, at most 4096 bytes. Review intended NIC/address/route, configured resolver queries and each endpoint probe separately. Self-ping is not network proof. No cleanup or target command is executed here.",
    "Review current checks and retained history, actual outcomes and valid-at-start qualification. Save/reopen preserves facts but requires a new cycle and fresh observations. Migration, peer-host checks, maintenance, scripts and live acceptance remain later work. Synthetic or mixed history always remains Practice only.",
)


def full_layout():
    """Give each control independent mutable visibility and sizing state."""
    return w.Layout(width="98%")


def initial(schema):
    if isinstance(schema, dict):
        return {k: initial(v) for k, v in schema.items()}
    if hasattr(schema, "nullable"):
        return None
    if hasattr(schema, "choices"):
        return "unverified" if "unverified" in schema.choices else schema.choices[0]
    if hasattr(schema, "item_schema"):
        return [initial(schema.item_schema) for _ in range(schema.minimum)]
    if schema is BOOL:
        return False
    if schema in (integer, POS):
        return 0
    return ""


class TypedForm:
    """Recursive labeled controls; object lists retain individual typed fields."""

    def __init__(self, schema, value, changed, label=""):
        self.schema = schema
        self.changed = changed
        self.children = {}
        self.items = []
        self.optional = None
        self.control = None
        self.reference_kind = None
        if schema is QUALREF:
            self.reference_kind = w.Dropdown(
                options=("Source decision", "Earlier TV02 reference"),
                value=(
                    "Earlier TV02 reference"
                    if isinstance(value, dict)
                    else "Source decision"
                ),
                description="Qualification type",
                style=STYLE,
                layout=full_layout(),
            )
            self.reference_text = TypedForm(
                text,
                value if isinstance(value, str) else "",
                changed,
                "Source decision",
            )
            self.reference_ref = TypedForm(
                REF, value if isinstance(value, dict) else initial(REF), changed
            )
            self.reference_box = w.VBox()

            def show_reference(change=None):
                self.reference_box.children = (
                    (
                        self.reference_ref.view
                        if self.reference_kind.value == "Earlier TV02 reference"
                        else self.reference_text.view
                    ),
                )
                if change is not None:
                    changed()

            self.reference_kind.observe(show_reference, names="value")
            show_reference()
            self.view = w.VBox([self.reference_kind, self.reference_box])
        elif hasattr(schema, "nullable"):
            self.optional = w.Checkbox(
                value=value is None,
                description="Not collected / not applicable",
                indent=False,
            )
            self.inner = TypedForm(
                schema.nullable,
                initial(schema.nullable) if value is None else value,
                changed,
                label,
            )
            self.optional.observe(lambda c: changed(), names="value")
            self.view = w.VBox(
                [
                    w.HTML("<b>" + escape(label.replace("_", " ")) + "</b>"),
                    self.optional,
                    self.inner.view,
                ]
            )
        elif isinstance(schema, dict):
            value = value if isinstance(value, dict) else initial(schema)
            for key, sub in schema.items():
                self.children[key] = TypedForm(
                    sub, value.get(key, initial(sub)), changed, key
                )
            content = w.VBox([child.view for child in self.children.values()])
            self.view = (
                w.VBox(
                    [
                        w.HTML("<h4>" + escape(label.replace("_", " ")) + "</h4>"),
                        content,
                    ]
                )
                if label
                else content
            )
        elif hasattr(schema, "item_schema"):
            value = value if isinstance(value, list) else []
            self.items = [
                TypedForm(schema.item_schema, v, changed, f"{label} {i+1}")
                for i, v in enumerate(value)
            ]
            self.listbox = w.VBox([i.view for i in self.items])
            add = w.Button(description="Add item", layout=w.Layout(width="140px"))
            remove = w.Button(
                description="Remove last draft item", layout=w.Layout(width="220px")
            )

            def add_item(_):
                require(len(self.items) < schema.maximum, "Collection limit reached.")
                self.items.append(
                    TypedForm(
                        schema.item_schema,
                        initial(schema.item_schema),
                        changed,
                        f"{label} {len(self.items)+1}",
                    )
                )
                self.listbox.children = tuple(i.view for i in self.items)
                changed()

            def remove_item(_):
                require(
                    len(self.items) > schema.minimum,
                    "Required collection item cannot be removed.",
                )
                self.items.pop()
                self.listbox.children = tuple(i.view for i in self.items)
                changed()

            add.on_click(add_item)
            remove.on_click(remove_item)
            self.view = w.VBox(
                [
                    w.HTML("<h4>" + escape(label.replace("_", " ")) + "</h4>"),
                    self.listbox,
                    w.HBox([add, remove]),
                ]
            )
        else:
            kwargs = dict(
                description=label.replace("_", " "), layout=full_layout(), style=STYLE
            )
            if hasattr(schema, "choices"):
                self.control = w.Dropdown(
                    options=schema.choices,
                    value=value if value in schema.choices else schema.choices[0],
                    **kwargs,
                )
            elif type(value) is bool or schema is BOOL:
                self.control = w.Checkbox(value=bool(value), indent=False, **kwargs)
            elif (
                type(value) is int
                or schema in (integer, POS)
                or label in INTEGER_FIELDS
            ):
                self.control = w.IntText(
                    value=value if type(value) is int else 0, **kwargs
                )
            elif isinstance(value, dict):
                self.children = {
                    k: TypedForm(integer, v, changed, k) for k, v in value.items()
                }
                self.view = w.VBox(
                    [w.HTML("<b>" + escape(label) + "</b>")]
                    + [i.view for i in self.children.values()]
                )
                return
            else:
                self.control = w.Text(
                    value="" if value is None else str(value), **kwargs
                )
            self.control.observe(lambda c: changed(), names="value")
            self.view = self.control

    def value(self):
        if self.reference_kind is not None:
            return (
                self.reference_ref.value()
                if self.reference_kind.value == "Earlier TV02 reference"
                else self.reference_text.value()
            )
        if self.optional is not None:
            return None if self.optional.value else self.inner.value()
        if self.children:
            return {k: v.value() for k, v in self.children.items()}
        if hasattr(self.schema, "item_schema"):
            return [i.value() for i in self.items]
        return self.control.value


def retained_evidence_html(session, now=None):
    now = now or utcnow()
    esc = lambda v: escape(str(v), quote=True)
    rendered = "<h3>Retained evidence — read only</h3><p>Original owner/event IDs, collection and supply times remain unchanged. New observations below start with a blank collection time.</p>"
    for row in session.events.values():
        if row["kind"] != "observe":
            continue
        rendered += (
            "<details><summary>"
            + esc(
                row["check"]
                + " · "
                + row["id"]
                + " · collected "
                + row["observed_at"]
                + " · "
                + session.assess(row, now)[0]
            )
            + '</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'
            + esc(json.dumps(row, indent=2))
            + "</pre></details>"
        )
    rendered += "<h3>Native executions and immutable reports</h3>"
    for a in session.actions.values():
        state = session.operation_state(session.ref(a["id"]))
        rendered += (
            "<details><summary>"
            + esc(
                a["action"]
                + " · "
                + a["id"]
                + " · actual "
                + state["report"]["outcome"]
                + " · valid at start "
                + str(session.valid_at_start(a))
                + " · eligible "
                + str(session.eligible(session.ref(a["id"])))
            )
            + '</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'
            + esc(json.dumps(state, indent=2))
            + "</pre></details>"
        )
    rendered += (
        '<details><summary>All original events, origins, issues and corrections</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'
        + esc(report_json(session.to_dict()["template_vm"], indent=2))
        + "</pre></details>"
    )
    return rendered


class TemplateVMWorkbook:
    def __init__(self, directory, storage, clock=utcnow):
        self.directory = Path(directory)
        self.sn = storage
        self.clock = clock
        self.session = None
        self.historical = None
        self.dirty = set()
        self._updating = False
        self._linked_digest = None
        self.event_forms = {}
        self.message = w.HTML()
        self.status = w.HTML()
        self.context = w.HTML()
        self.history = w.HTML()
        self.forms = w.VBox()
        self.origin = w.Dropdown(
            options=ORIGINS,
            value="administrator-supplied",
            description="Evidence origin",
            style=STYLE,
            layout=full_layout(),
        )
        self.topology = w.Dropdown(
            options=[("Standalone practice", "standalone"), ("SHE practice", "she")]
        )
        self.path = w.Text(
            description="Local record path", style=STYLE, layout=full_layout()
        )
        self.path.observe(self.clear_preview, names="value")
        self.stages = w.Tab(
            children=[
                w.HTML(
                    "<h3>"
                    + str(i + 1)
                    + " · "
                    + name
                    + "</h3><p>"
                    + GUIDANCE[i]
                    + "</p>"
                )
                for i, name in enumerate(STAGES)
            ]
        )
        for i, name in enumerate(STAGES):
            self.stages.set_title(i, name)
        self.stages.observe(self.stage_changed, names="selected_index")
        self.example_button = self.button(
            "Start synthetic practice", self.load_practice
        )
        self.example_controls = (self.topology, self.example_button)
        self.view = w.VBox(
            [
                w.HTML(
                    "<h2>Template and test VM</h2><p>The administrator performs native actions outside this notebook. Store nonsecret decisions and sanitized evidence references only. No target connection or command is performed.</p>"
                ),
                w.HTML(guide.HANDOFF),
                w.Box(
                    [
                        self.button("Continue Storage and networks", self.start),
                        self.topology,
                        self.example_button,
                    ],
                    layout=w.Layout(display="flex", flex_flow="row wrap"),
                ),
                self.origin,
                self.context,
                self.status,
                self.message,
                self.stages,
                self.forms,
                self.path,
                w.HBox(
                    [
                        self.button("Save new record", self.save_current),
                        self.button("Export HTML", self.export_current),
                        self.button("Open / preview record", self.load_current),
                    ]
                ),
                self.button("Continue saved storage record", self.continue_history),
                self.history,
            ]
        )
        self.refresh()

    def button(self, label, callback):
        button = w.Button(
            description=label,
            layout=w.Layout(width="auto", min_width="220px", flex="0 0 auto"),
        )

        def call(_):
            try:
                callback()
            except (ValueError, OSError, KeyError, TypeError) as exc:
                self.message.value = "<p>" + escape(str(exc)) + "</p>"

        button.on_click(call)
        return button

    def mark(self, group):
        if not self._updating:
            was_dirty = group in self.dirty
            self.dirty.add(group)
            if self.guided:
                self.reviewed_steps.value = ""
            if not was_dirty:
                self.refresh_status()

    def linked_pending(self):
        return self.sn is not None and (
            bool(self.sn._dirty)
            or self.sn.linked_pending()
            or self.sn.session is not None
            and self.sn.session.pending
        )

    def settled(self):
        require(
            not self.dirty,
            "Record or explicitly discard pending groups: "
            + ", ".join(sorted(self.dirty)),
        )
        require(not self.linked_pending(), "Settle linked upstream drafts first.")

    def check_link(self):
        require(not self.linked_pending(), "Settle linked upstream drafts first.")
        if self._linked_digest and self.sn and self.sn.session:
            require(
                digest(self.sn.session.to_dict()) == self._linked_digest,
                "Reconcile changed Storage and networks first.",
            )

    def install(self, session, linked=False):
        modes.check_record(self, session)
        self.session = session
        self.dirty.clear()
        self.event_forms = {}
        self.origin.value = (
            "synthetic"
            if session.origins() == {"synthetic"}
            else "administrator-supplied"
        )
        self._linked_digest = (
            digest(self.sn.session.to_dict())
            if linked and self.sn and self.sn.session
            else None
        )
        self.render()
        self.refresh()
        self.historical = None

    def start(self):
        self.settled()
        require(
            self.sn is not None and self.sn.session is not None,
            "Complete or open Storage and networks first.",
        )
        self.install(
            TemplateVMSession.from_storage(self.sn.session, self.clock()), True
        )

    def load_practice(self):
        modes.require_practice(self)
        self.settled()
        s, at = start_practice(self.topology.value, self.clock())
        self.install(s)
        self.message.value = (
            "<p>Synthetic practice only. Forms retain explicit synthetic origin.</p>"
        )
        self.origin.value = "synthetic"

    def reconcile(self):
        self.check_link_reconcile()
        self.session.reconcile(self.sn.session, self.origin.value, self.clock())
        self._linked_digest = digest(self.sn.session.to_dict())
        self.refresh()

    def check_link_reconcile(self):
        self.settled()
        require(
            self.sn is not None and self.sn.session is not None,
            "No linked upstream record. Open the same saved storage JSON in Storage and networks → Record path → Open / preview record. Renew its due checks there, then return and reconcile.",
        )

    def mutate(self, group, callback):
        self.check_link()
        require(
            self.session is not None,
            "Continue Storage and networks or open a saved record.",
        )
        candidate = deepcopy(self.session)
        candidate.pending = False
        result = callback(candidate)
        self.session = candidate
        self.dirty.discard(group)
        for kind in tuple(self.event_forms):
            if kind not in self.dirty:
                self.event_forms.pop(kind)
        self.refresh()
        self.render_event()
        return result

    def field(self, label, group, value="", multiline=False):
        kind = w.Textarea if multiline else w.Text
        control = kind(
            description=label, value=value, layout=full_layout(), style=STYLE
        )
        control.observe(lambda c: self.mark(group), names="value")
        return control

    @property
    def guided(self):
        return self.session is not None and (
            self.session.base.base.plan["topology"] == "standalone"
            or self.session.she_walkthrough
        )

    def observation_help(self, check):
        hosts = (
            self.session.base.plan["hosts"] if self.session.she_walkthrough else None
        )
        return guide.observation(check, hosts)

    def new_plan_form(self):
        s = self.session
        schema = plan_schema(s.she_walkthrough)
        plan = deepcopy(s.plan) if s.plan else initial(schema)
        if not s.plan:
            plan["context"] = s.expected_context()
            if s.she_walkthrough:
                plan["guest"]["marker"]["expected_sha256"] = MARKER_SHA256
                plan["guest"]["probe_bytes"] = 23
        return TypedForm(schema, plan, lambda: self.mark("plan"))

    def guide_widgets(self, markup):
        return [w.HTML(markup)] if self.guided else []

    def render(self):
        self._updating = True
        s = self.session
        for i, stage in enumerate(self.stages.children):
            steps = guide.STAGE_STEPS[i] if self.guided else GUIDANCE[i]
            stage.value = f"<h3>{i + 1} · {STAGES[i]}</h3><p>{escape(steps)}</p>"
        self.reviewed_steps = w.HTML()
        self.plan_form = self.new_plan_form()
        self.plan_effect = self.field("Actual plan effective time", "plan")
        self.cycle_name = self.field("Cycle name", "lifecycle")
        self.cycle_start = self.field("Cycle start", "lifecycle")
        self.cycle_expiry = self.field("Cycle expiry", "lifecycle")
        self.cycle_reviewer = self.field("Cycle reviewer", "lifecycle")
        self.cycle_rationale = self.field(
            "Cycle rationale", "lifecycle", multiline=True
        )
        self.check = w.Dropdown(
            options=[(k + " · " + LABELS[k], k) for k in CHECKS],
            value="TV01",
            description="Check",
            style=STYLE,
            layout=full_layout(),
        )
        self.check.observe(self.check_changed, names="value")
        self.check_scope = w.Dropdown(
            description="Question or endpoint", style=STYLE, layout=full_layout()
        )
        self.check_scope.observe(self.check_scope_changed, names="value")
        self.observed_at = self.field("Actual collection time", "observation")
        self.reviewer = self.field("Reviewer", "observation")
        self.rationale = self.field("Comparison rationale", "observation")
        self.evidence = self.field(
            "Evidence refs (one per line)", "observation", multiline=True
        )
        self.method = w.Dropdown(
            options=METHODS["TV01"],
            description="Collection method",
            style=STYLE,
            layout=full_layout(),
        )
        self.method.observe(lambda c: self.mark("observation"), names="value")
        self.outcome = w.Dropdown(
            options=("observed", "failed", "unavailable"),
            description="Observed outcome",
            style=STYLE,
        )
        self.outcome.observe(lambda c: self.mark("observation"), names="value")
        self.observation_box = w.VBox()
        self.render_observation()
        self.issue_subject = w.Dropdown(
            options=self.ref_options(),
            description="Issue subject",
            style=STYLE,
            layout=full_layout(),
        )
        self.issue_check = w.Dropdown(
            options=[("No specific check", None)] + [(k, k) for k in CHECKS],
            description="Issue check",
            style=STYLE,
        )
        self.issue_expected = self.field("Expected", "issue")
        self.issue_observed = self.field("Observed failure / unknown", "issue")
        self.issue_impact = self.field("Impact", "issue")
        self.issue_owner = self.field("Resolution owner", "issue")
        self.issue_evidence = self.field(
            "Issue evidence references", "issue", multiline=True
        )
        self.issue_blocking = w.Checkbox(
            value=True, description="Blocks current acceptance"
        )
        for control in (self.issue_subject, self.issue_check, self.issue_blocking):
            control.observe(lambda c: self.mark("issue"), names="value")
        self.action = w.Dropdown(
            options=ACTIONS,
            description="Native action",
            style=STYLE,
            layout=full_layout(),
        )
        self.action.observe(self.action_changed, names="value")
        self.endpoint = w.Dropdown(
            options=[
                (e["name"], e["id"])
                for e in (s.plan["guest"]["endpoints"] if s.plan else [])
            ],
            description="Endpoint scope",
            style=STYLE,
            layout=full_layout(),
        )
        self.endpoint.observe(self.endpoint_changed, names="value")
        self.request = self.field("Unique operation request ID", "review")
        self.review_reviewer = self.field("Review administrator", "review")
        self.review_rationale = self.field("Review rationale", "review", multiline=True)
        self.inspection_object = self.field("Existing template ID", "review")
        self.review_gate = w.HTML()
        self.recovery = w.Dropdown(
            options=[("No recovery", None)]
            + [
                (a["action"] + " / " + a["id"], s.ref(a["id"]))
                for a in s.actions.values()
                if a["action"].startswith("guest-")
            ],
            description="Recover ended probe",
            style=STYLE,
            layout=full_layout(),
        )
        self.recovery.observe(lambda c: self.mark("review"), names="value")
        self.event_kind = w.Dropdown(
            options=[
                ("Native outcome", "action"),
                ("Same-operation progress", "action-progress"),
                ("Actual resource binding", "bind"),
                ("Correction attempt", "correction"),
                ("Resolve with fresh rechecks", "resolve"),
            ],
            description="Retained event",
            style=STYLE,
            layout=full_layout(),
        )
        self.event_kind.observe(self.event_changed, names="value")
        self.event_box = w.VBox()
        self.render_event()
        self.discard_group = w.Dropdown(
            options=(
                "plan",
                "binding",
                "review",
                "action",
                "action-progress",
                "observation",
                "issue",
                "correction",
                "resolve",
                "lifecycle",
            ),
            description="Draft to discard",
            style=STYLE,
        )
        panels = [
            w.VBox(
                [
                    *self.guide_widgets(guide.plan_help(s.she_walkthrough)),
                    self.plan_form.view,
                    self.plan_effect,
                    *self.guide_widgets(
                        guide.clock_help(
                            "When the recorded plan actually took effect. Use the documented original time for an earlier decision."
                        )
                    ),
                    self.button("Record qualified plan", self.submit_plan),
                ]
            ),
            w.VBox(
                [
                    self.cycle_name,
                    self.cycle_start,
                    self.cycle_expiry,
                    *self.guide_widgets(
                        time_help("cycle")
                        + "<p>Choose an expiry no later than the upstream storage verification window.</p>"
                    ),
                    self.cycle_reviewer,
                    self.cycle_rationale,
                    self.button("Open fresh cycle", self.submit_cycle),
                    self.button("Reconcile Storage and networks", self.reconcile),
                ]
            ),
            w.VBox(
                [
                    self.check,
                    self.check_scope,
                    self.observation_box,
                    self.observed_at,
                    *self.guide_widgets(
                        guide.clock_help(
                            "Paste the full line from the target at collection, or your synchronized workstation while inspecting Manager. For an earlier observation enter its documented time."
                        )
                    ),
                    self.method,
                    self.reviewer,
                    self.rationale,
                    self.evidence,
                    self.outcome,
                    self.button("Record observation", self.submit_observation),
                    *(
                        [self.button("Fill synthetic values", self.fill_synthetic)]
                        if modes.practice_allowed(self)
                        else []
                    ),
                ]
            ),
            w.VBox(
                [
                    self.action,
                    self.endpoint,
                    self.inspection_object,
                    self.request,
                    self.recovery,
                    self.review_reviewer,
                    self.review_rationale,
                    self.review_gate,
                    self.button(
                        "Refresh prerequisite status", self.refresh_review_gate
                    ),
                    self.button("Record prerequisite review", self.submit_review),
                    self.reviewed_steps,
                    self.event_kind,
                    self.event_box,
                    self.button("Record native event", self.submit_event),
                ]
            ),
            w.VBox(
                [
                    *self.guide_widgets(
                        "<p>" + escape(guide.EVENT_HELP["correction"]) + "</p>"
                    ),
                    self.issue_subject,
                    self.issue_check,
                    self.issue_expected,
                    self.issue_observed,
                    self.issue_impact,
                    self.issue_owner,
                    self.issue_evidence,
                    self.issue_blocking,
                    self.button("Record issue", self.submit_issue),
                ]
            ),
        ]
        self.accordion = w.Accordion(children=panels)
        for i, title in enumerate(
            (
                "Intended plan",
                "Verification cycle",
                "New observation",
                "Native reviews, outcomes and bindings",
                "Issue draft",
            )
        ):
            self.accordion.set_title(i, title)
        self.forms.children = (
            self.accordion,
            w.HBox(
                [
                    self.discard_group,
                    self.button("Discard selected draft", self.discard),
                ]
            ),
        )
        self._updating = False

    def ref_options(self):
        s = self.session
        return [("This template and VM record", s.ref(s.owner))] + [
            (e["kind"] + " / " + e["id"], s.ref(e["id"]))
            for e in s.events.values()
            if e["kind"] in ("plan", "bind", "action", "observe")
        ]

    def render_observation(self):
        check = self.check.value
        groups = {
            "TV09": ("dns_questions", "question_id"),
            "TV10": ("endpoints", "endpoint_id"),
        }
        scoped = self.guided and check in groups and self.session.plan is not None
        self.check_scope.layout.display = "" if scoped else "none"
        if scoped:
            group, field = groups[check]
            choices = [
                (item["name"] + " · " + item["id"], item["id"])
                for item in self.session.plan["guest"][group]
            ]
            selected = self.check_scope.value
            self.check_scope.options = choices
            self.check_scope.value = (
                selected if selected in dict(choices).values() else choices[0][1]
            )
        row = self.session.current(check, self.check_scope.value if scoped else None)
        schema = observation_schema(check, self.session.she_walkthrough)
        v = (
            deepcopy(row["values"])
            if row and row["values"] is not None
            else initial(schema)
        )
        if check == "TV02" and not (row and row["values"]):
            for key in ("host_available_memory_bytes", "host_required_memory_bytes"):
                v["capacity"][key] = {
                    h: 0 for h in self.session.expected_context()["host_ids"]
                }
        if scoped:
            v[field] = self.check_scope.value
        self.observation_form = TypedForm(schema, v, lambda: self.mark("observation"))
        if scoped:
            self.observation_form.children[field].control.disabled = True
        self.method.options = METHODS[check]
        self.method.value = METHODS[check][0]
        self.observation_box.children = (
            *self.guide_widgets(self.observation_help(check)),
            w.HTML(
                "<p>Supply exact actual facts; retained values may be copied for a recheck, but collection time is blank. PASS is derived. Native guidance is above.</p>"
            ),
            self.observation_form.view,
        )

    def check_changed(self, change):
        if self._updating:
            return
        if "observation" in self.dirty:
            self._updating = True
            self.check.value = change["old"]
            self._updating = False
            self.message.value = "<p>Record or explicitly discard the observation draft before switching checks.</p>"
            return
        self._updating = True
        self.observed_at.value = ""
        self.render_observation()
        self._updating = False

    def check_scope_changed(self, change):
        if self._updating:
            return
        self._updating = True
        try:
            if "observation" in self.dirty:
                self.check_scope.value = change["old"]
                self.message.value = "<p>Record or discard this observation before choosing a different question or endpoint.</p>"
                return
            self.observed_at.value = ""
            self.render_observation()
        finally:
            self._updating = False

    def action_changed(self, change):
        if self._updating:
            return
        pending = self.dirty & {"review", "action", "action-progress"}
        if pending:
            self._updating = True
            self.action.value = change["old"]
            self._updating = False
            self.message.value = (
                "<p>Record or discard "
                + escape(", ".join(sorted(pending)))
                + " before switching action.</p>"
            )
            return
        self.event_forms.pop("action", None)
        self.event_forms.pop("action-progress", None)
        self.render_event()
        self.refresh_review_gate()

    def endpoint_changed(self, change):
        if self._updating:
            return
        pending = self.dirty & {"review", "action", "action-progress"}
        if pending:
            self._updating = True
            self.endpoint.value = change["old"]
            self._updating = False
            self.message.value = "<p>Settle the native review or outcome draft before changing endpoint scope.</p>"
            return
        self.event_forms.pop("action", None)
        self.event_forms.pop("action-progress", None)
        self.render_event()
        self.mark("review")

    def event_changed(self, change):
        if not self._updating:
            self.render_event()

    def event_initial(self, kind):
        s = self.session
        p = initial(PAYLOADS[kind])
        if kind == "bind":
            p.update(
                binding=deepcopy(s.binding) if s.binding else initial(BINDING),
                plan_ref=s.plan_ref,
                action_refs=[],
                evidence_refs=[""],
                reviewer="",
                rationale="",
                effective_at=None,
            )
        elif kind == "action":
            receipt = next(
                (
                    r
                    for r in reversed(list(s.receipts.values()))
                    if self.matches_selected_action(r)
                ),
                None,
            )
            p.update(
                action=self.action.value,
                receipt_ref=s.ref(receipt["id"]) if receipt else None,
                plan_ref=receipt["plan_ref"] if receipt else s.plan_ref,
                binding_ref=receipt["binding_ref"] if receipt else s.binding_ref,
                scope=(
                    deepcopy(receipt["scope"])
                    if receipt
                    else (
                        s.scope_for(
                            self.action.value,
                            self.endpoint.value,
                            self.inspection_object.value or None,
                        )
                        if s.plan
                        else {}
                    )
                ),
                request_id=receipt["request_id"] if receipt else "",
                started_at="",
                ended_at=None,
                outcome="unknown",
            )
        elif kind == "action-progress":
            a = next(
                (
                    a
                    for a in reversed(list(s.actions.values()))
                    if self.matches_selected_action(a)
                ),
                None,
            )
            if a:
                state = s.operation_state(s.ref(a["id"]))
                p.update(
                    {
                        k: deepcopy(state["report"][k])
                        for k in (
                            "outcome",
                            "ended_at",
                            "effects",
                            "returned",
                            "details",
                            "evidence_refs",
                        )
                    }
                )
                p.update(
                    action_ref=s.ref(a["id"]),
                    previous_report_ref=s.ref(state["latest"]["id"]),
                )
        return p

    def matches_selected_action(self, event):
        return event["action"] == self.action.value and (
            self.action.value != "guest-connectivity-probe"
            or event["scope"].get("endpoint_id") == self.endpoint.value
        )

    def render_event(self):
        kind = self.event_kind.value
        if kind not in self.event_forms:
            schema = deepcopy(PAYLOADS[kind])
            value = self.event_initial(kind)
            if kind == "action":
                from template_vm_catalog import SCOPES, enum

                schema["scope"] = dict(
                    kind=enum(self.action.value), **SCOPES[self.action.value]
                )
            self.event_forms[kind] = TypedForm(schema, value, lambda: self.mark(kind))
            if kind == "action":
                self.event_forms[kind].children["action"].control.disabled = True
                self.event_forms[kind].children["scope"].children[
                    "kind"
                ].control.disabled = True
        self.event_box.children = (
            *self.guide_widgets(
                "<p>"
                + escape(guide.EVENT_HELP[kind])
                + "</p>"
                + guide.clock_help(
                    "Use the actual event time. For a native action capture its start and end separately; leave the end uncollected while pending."
                )
            ),
            self.event_forms[kind].view,
        )

    def refresh_review_gate(self):
        if not hasattr(self, "review_gate"):
            return
        self.reviewed_steps.value = ""
        self.endpoint.layout.display = (
            "" if self.action.value == "guest-connectivity-probe" else "none"
        )
        self.inspection_object.layout.display = (
            "" if self.action.value == "inspect-existing" else "none"
        )
        try:
            scope = self.session.scope_for(
                self.action.value,
                self.endpoint.value,
                self.inspection_object.value or None,
            )
            candidate = deepcopy(self.session)
            candidate.pending = bool(self.dirty - {"review"}) or self.linked_pending()
            now = self.clock()
            gaps = candidate.gate(self.action.value, scope, now, self.recovery.value)
            if self.guided and not gaps and not self.dirty:
                self.check_link()
                self.reviewed_steps.value = self.current_action_steps(scope, now)
            self.review_gate.value = (
                "<p><b>Prerequisite review:</b> "
                + (
                    "; ".join(escape(gap) for gap in gaps)
                    if gaps
                    else "Current prerequisites permit recording this review. Perform the native action separately."
                )
                + "</p><pre style='white-space:pre-wrap;overflow-wrap:anywhere'>"
                + escape(json.dumps(scope, indent=2))
                + "</pre>"
            )
        except ValueError as exc:
            self.review_gate.value = "<p>Review not ready: " + escape(str(exc)) + "</p>"

    def current_action_steps(self, scope, now):
        s = self.session
        receipt = next(
            (
                r
                for r in reversed(s.receipts.values())
                if r["request_id"] == self.request.value
            ),
            None,
        )
        if not receipt or (
            receipt["scope"] != scope
            or receipt["recovery_of"] != self.recovery.value
            or receipt["plan_ref"] != s.plan_ref
            or receipt["binding_ref"] != s.binding_ref
            or receipt["generations"] != s.generations
            or receipt["cycle_ref"] != s.cycle_ref
            or not s.import_review_covers(receipt, now)
            or stamp(receipt["expiry"]) <= now
            or any(a["request_id"] == receipt["request_id"] for a in s.actions.values())
        ):
            return ""
        return (
            "<p>Refresh prerequisite status immediately before acting. This review expires at "
            + escape(receipt["expiry"])
            + ".</p>"
            + guide.action_steps(self.action.value, s.plan, scope)
        )

    def submit_plan(self):
        self.mutate(
            "plan",
            lambda s: s.configure(
                self.plan_form.value(),
                self.origin.value,
                self.clock(),
                self.plan_effect.value or None,
            ),
        )

    def submit_cycle(self):
        self.mutate(
            "lifecycle",
            lambda s: s.begin_cycle(
                self.cycle_name.value,
                stamp(self.cycle_start.value),
                stamp(self.cycle_expiry.value),
                self.origin.value,
                self.clock(),
                reviewer=self.cycle_reviewer.value,
                rationale=self.cycle_rationale.value,
            ),
        )

    def observation_refs(self, check, values):
        s = self.session
        refs = [s.ref(s.current(c)["id"]) for c in REQUIRES[check] if s.current(c)]
        if check == "TV10":
            refs += [
                s.ref(r["id"]) for r in s.observations.values() if r["check"] == "TV09"
            ]
        for action in reversed(list(s.actions.values())):
            if action["action"] in REQUIRED_ACTION.get(check, ()) and (
                check != "TV10"
                or action["scope"]["endpoint_id"] == values.get("endpoint_id")
            ):
                refs.append(s.ref(action["id"]))
                latest = s.operation_state(s.ref(action["id"]))["latest"]
                if latest["id"] != action["id"]:
                    refs.append(s.ref(latest["id"]))
                break
        return refs

    def submit_observation(self):
        require(
            bool(self.reviewer.value.strip())
            and bool(self.rationale.value.strip())
            and bool(self.evidence.value.strip()),
            "Supply the reviewer, comparison rationale and evidence references.",
        )
        check = self.check.value
        v = (
            None
            if self.outcome.value == "unavailable"
            else self.observation_form.value()
        )
        scoped = self.guided and check in ("TV09", "TV10")
        selected = self.check_scope.value if scoped else None
        if scoped and v is not None:
            field = "question_id" if check == "TV09" else "endpoint_id"
            require(
                v[field] == selected,
                "The reading must identify the selected question or endpoint.",
            )
        refs = self.observation_refs(check, v or {"endpoint_id": selected})
        self.mutate(
            "observation",
            lambda s: s.observe(
                check,
                v,
                self.observed_at.value,
                self.origin.value,
                self.clock(),
                prerequisite_refs=refs,
                method=self.method.value,
                reviewer=self.reviewer.value,
                rationale=self.rationale.value,
                evidence_refs=self.evidence.value.splitlines(),
                outcome=self.outcome.value,
                obligation_id=selected if v is None else None,
            ),
        )
        self._updating = True
        self.observed_at.value = ""
        self._updating = False

    def fill_synthetic(self):
        modes.require_practice(self)
        require(
            self.session.origins() == {"synthetic"},
            "Synthetic assistance is available only in an entirely synthetic record.",
        )
        scoped = self.guided and self.check.value in ("TV09", "TV10")
        v = practice_values(
            self.session,
            self.check.value,
            self.clock(),
            self.check_scope.value if scoped else None,
        )
        self.observation_form = TypedForm(
            observation_schema(self.check.value, self.session.she_walkthrough),
            v,
            lambda: self.mark("observation"),
        )
        if scoped:
            field = "question_id" if self.check.value == "TV09" else "endpoint_id"
            self.observation_form.children[field].control.disabled = True
        self.observation_box.children = (
            *self.guide_widgets(self.observation_help(self.check.value)),
            self.observation_form.view,
        )
        self.mark("observation")
        self.origin.value = "synthetic"

    def submit_review(self):
        require(
            not self.dirty - {"review"},
            "Settle other drafts before recording a prerequisite review: "
            + ", ".join(sorted(self.dirty - {"review"})),
        )
        scope = self.session.scope_for(
            self.action.value, self.endpoint.value, self.inspection_object.value or None
        )
        self.mutate(
            "review",
            lambda s: s.review(
                self.action.value,
                scope,
                self.request.value,
                self.origin.value,
                self.clock(),
                self.recovery.value,
                reviewer=self.review_reviewer.value,
                rationale=self.review_rationale.value,
            ),
        )
        if "action" not in self.dirty:
            self.event_forms.pop("action", None)
        self.render_event()

    def submit_event(self):
        kind = self.event_kind.value
        payload = self.event_forms[kind].value()
        self.mutate(
            kind, lambda s: s.append(kind, payload, self.origin.value, self.clock())
        )
        self.event_forms.pop(kind, None)
        self.render_event()

    def submit_issue(self):
        self.mutate(
            "issue",
            lambda s: s.record_issue(
                self.issue_subject.value,
                self.issue_check.value,
                self.issue_expected.value,
                self.issue_observed.value,
                self.issue_impact.value,
                self.issue_owner.value,
                self.issue_blocking.value,
                self.issue_evidence.value.splitlines(),
                self.origin.value,
                self.clock(),
            ),
        )
        self._updating = True
        for c in (
            self.issue_expected,
            self.issue_observed,
            self.issue_impact,
            self.issue_owner,
            self.issue_evidence,
        ):
            c.value = ""
        self._updating = False

    def discard(self):
        group = (
            "bind"
            if self.discard_group.value == "binding"
            else self.discard_group.value
        )
        self._updating = True
        try:
            if group == "observation":
                for control in (
                    self.observed_at,
                    self.reviewer,
                    self.rationale,
                    self.evidence,
                ):
                    control.value = ""
                self.outcome.value = "observed"
                self.render_observation()
            elif group == "issue":
                for control in (
                    self.issue_expected,
                    self.issue_observed,
                    self.issue_impact,
                    self.issue_owner,
                    self.issue_evidence,
                ):
                    control.value = ""
                self.issue_check.value = None
                self.issue_blocking.value = True
            elif group == "review":
                for control in (
                    self.request,
                    self.review_reviewer,
                    self.review_rationale,
                    self.inspection_object,
                ):
                    control.value = ""
                self.recovery.value = None
            elif group == "lifecycle":
                for control in (
                    self.cycle_name,
                    self.cycle_start,
                    self.cycle_expiry,
                    self.cycle_reviewer,
                    self.cycle_rationale,
                ):
                    control.value = ""
            elif group in self.event_forms:
                self.event_forms.pop(group, None)
                self.render_event()
            elif group == "plan":
                self.plan_form = self.new_plan_form()
                self.plan_effect.value = ""
                self.accordion.children = (
                    w.VBox(
                        [
                            *self.guide_widgets(
                                guide.plan_help(self.session.she_walkthrough)
                            ),
                            self.plan_form.view,
                            self.plan_effect,
                            *self.guide_widgets(
                                guide.clock_help(
                                    "When the recorded plan actually took effect."
                                )
                            ),
                            self.button("Record qualified plan", self.submit_plan),
                        ]
                    ),
                    *self.accordion.children[1:],
                )
        finally:
            self._updating = False
        self.dirty.discard(group)
        self.refresh()

    def stage_changed(self, change):
        if not hasattr(self, "accordion"):
            return
        self.accordion.selected_index = {0: 0, 1: 3, 2: 3, 3: 2, 4: None}[change["new"]]

    def refresh_status(self):
        if not self.session:
            self.status.value = "<p>Continue Storage and networks or open a saved template and VM record.</p>"
            return
        self.session.pending = bool(self.dirty) or self.linked_pending()
        summary = self.session.summary(self.clock())
        self.status.value = (
            "<p><b>"
            + escape(summary["state"])
            + "</b> · "
            + escape(summary["provenance"])
            + "</p><p>"
            + escape(
                "Pending drafts: " + ", ".join(sorted(self.dirty))
                if self.dirty
                else "All drafts settled."
            )
            + "</p><ul>"
            + "".join(
                "<li>" + escape(k + " — " + status + " — " + reason) + "</li>"
                for k, status, reason in summary["results"]
            )
            + "</ul>"
        )

    def refresh_choices(self):
        self._updating = True
        try:
            current = self.issue_subject.value
            self.issue_subject.options = self.ref_options()
            self.issue_subject.value = current
            current = self.recovery.value
            self.recovery.options = [("No recovery", None)] + [
                (a["action"] + " / " + a["id"], self.session.ref(a["id"]))
                for a in self.session.actions.values()
                if a["action"].startswith("guest-")
            ]
            self.recovery.value = current
            if (
                not self.dirty & {"review", "action", "action-progress"}
                and self.session.plan
            ):
                current = self.endpoint.value
                endpoints = self.session.plan["guest"]["endpoints"]
                self.endpoint.options = [(e["name"], e["id"]) for e in endpoints]
                self.endpoint.value = (
                    current
                    if current in {e["id"] for e in endpoints}
                    else endpoints[0]["id"]
                )
            if (
                self.guided
                and self.session.plan
                and self.check.value in ("TV09", "TV10")
                and "observation" not in self.dirty
            ):
                group = "dns_questions" if self.check.value == "TV09" else "endpoints"
                ids = [item["id"] for item in self.session.plan["guest"][group]]
                if ids != [key for _, key in self.check_scope.options]:
                    self.render_observation()
        finally:
            self._updating = False

    def refresh(self):
        self.refresh_status()
        if self.session:
            self.refresh_choices()
            context = self.session.expected_context()
            self.context.value = (
                "<details><summary>Selected topology and intended resources</summary><pre style='white-space:pre-wrap;overflow-wrap:anywhere'>"
                + escape(
                    json.dumps(
                        {
                            "topology": (
                                "SHE" if context["she_engine_vm_id"] else "Standalone"
                            ),
                            "template_vm_record_owner": self.session.owner,
                            **context,
                        },
                        indent=2,
                    )
                )
                + "</pre></details>"
            )
            if self.guided:
                gaps = self.session.upstream_gaps(self.clock())
                if gaps:
                    self.context.value += (
                        "<details><summary>Storage and networks checks due</summary><ul>"
                        + "".join("<li>" + escape(gap) + "</li>" for gap in gaps)
                        + "</ul></details>"
                    )
            self.refresh_review_gate()
            self.history.value = retained_evidence_html(self.session, self.clock())

    def save_current(self):
        self.settled()
        self.check_link()
        self.session.pending = False
        path = save_record(self.session, modes.destination(self), self.clock())
        self.message.value = "<p>Saved " + escape(str(path)) + "</p>"
        return path

    def export_current(self):
        self.settled()
        self.check_link()
        self.session.pending = False
        path = export_report(self.session, modes.destination(self), self.clock())
        self.message.value = "<p>Exported " + escape(str(path)) + "</p>"
        return path

    def clear_preview(self, _=None):
        if self.historical is not None:
            self.historical = None
            self.message.value = "Open the JSON at the current path to preview it."

    def load_current(self):
        self.clear_preview()
        candidate = load_record(self.path.value, self.clock(), self.origin.value)
        modes.check_record(self, candidate, self.path.value)
        if isinstance(candidate, dict):
            self.historical = candidate
            self.message.value = (
                "<p>"
                + escape(candidate["label"])
                + " — active record and drafts retained.</p>"
            )
            return
        self.settled()
        self.install(candidate)
        self.message.value = (
            "<p>Reopened "
            + escape(self.path.value)
            + ". Review the retained history, open a fresh verification cycle and collect current evidence.</p>"
        )

    def continue_history(self):
        self.settled()
        require(
            self.historical is not None and self.historical["data"].get("schema") == 5,
            "Preview a valid schema5 first.",
        )
        self.install(continue_storage(self.historical["data"], self.clock()))
        self.message.value = "<p>Continued the saved storage and network record. Open Intended plan to verify the OVA and guest assignments.</p>"


class PoCWorkbook(StorageWorkbook):
    def __init__(self, session_dir):
        super().__init__(session_dir)
        self.tv = TemplateVMWorkbook(session_dir, self.sn)
        self.tabs.children = (*self.tabs.children, self.tv.view)
        self.tabs.set_title(4, "Template and test VM")
