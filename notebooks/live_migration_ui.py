"""Six-stage local migration workbook with independent transactional drafts."""

from copy import deepcopy
from datetime import timedelta
from html import escape
import session_mode as modes
import json
from pathlib import Path
from deployment_records import report_json
from session_mode import widgets as w
from preparation_model import require
from readiness_model import utcnow
from template_vm_ui import (
    PoCWorkbook as TemplateWorkbook,
    TypedForm,
    initial,
    full_layout,
)
from template_vm_catalog import COMPARISON
from storage_network_model import digest
from storage_network_records import save_record as save_storage_record
from live_migration_forms import MigrationForm
from live_migration_catalog import PAYLOADS, CHECKS, LABELS, observation_schema
from live_migration_model import LiveMigrationSession
import standalone_live_migration_guide as guide
from live_migration_records import (
    load_record,
    save_record,
    export_html,
    report_html,
    architecture_html,
)

STAGES = (
    (
        "Identify move",
        "Continue from qualified Template and test VM evidence. Identify the running test VM and its observed source host, then choose the peer. The standalone Manager or separate SHE Engine keeps its existing duties.",
    ),
    (
        "Check both hosts",
        "Verify both hosts independently: Up state, cluster/CPU compatibility, current capacity and policy, shared storage, exact VM networks and the actual migration path. Stop if any source qualification or peer evidence is missing.",
    ),
    (
        "Establish guest baseline",
        "Refresh exact VM/boot, guest filesystem, NIC, resolver and every required endpoint. Agree bounded sampling, clock uncertainty and installed-tool semantics. Start observation outside the notebook and retain its first positive sample before migration review.",
    ),
    (
        "Review and migrate",
        "Review one exact VM/source/peer move with current facts and active observation. The administrator performs the qualified portal action outside this notebook. Record actual outcomes even if unreviewed. Progress belongs to the same native execution; no retry or reverse move is offered.",
    ),
    (
        "Verify destination",
        "After completion and an observed destination effect, start a fresh destination cycle. Independently collect Up/host/boot/mappings, then new storage and endpoint probes. Retain every monitoring slot through stop. A reboot or missing coverage is not repaired by later connectivity.",
    ),
    (
        "Review evidence",
        "Read current results beside original creation/start, actual actions, corrections and sampling limits. Save or export after recording or explicitly discarding drafts. Practice evidence is never live OLVM acceptance.",
    ),
)


def form_initial(schema):
    value = initial(schema)
    if isinstance(schema, dict):
        return {k: form_initial(v) for k, v in schema.items()}
    if hasattr(schema, "item_schema"):
        return [form_initial(schema.item_schema) for _ in range(schema.minimum)]
    if hasattr(schema, "nullable") or hasattr(schema, "choices"):
        return value
    # Anonymous bounded numeric validators are identified by their declared field
    # via a value template below; all other observations begin as blank text.
    return value


class LiveMigrationWorkbook:
    record_schema = 7

    def __init__(self, directory, template, clock=utcnow):
        self.directory = Path(directory)
        self.tv = template
        self.clock = clock
        self.session = None
        self.last_json = None
        self.preview = None
        self.retained = []
        self.dirty = set()
        self.forms = {}
        self.linked_digest = None
        self.updating = False
        self.message = w.HTML()
        self.status = w.HTML()
        self.history = w.HTML()
        self.placement = w.HTML()
        self.reviewed_steps = w.HTML()
        self.sample_log = w.Textarea(description="Sample rows", layout=full_layout())
        self.sample_log.observe(lambda c: self.mark("observe/LM11"), names="value")
        self.origin = w.Dropdown(
            options=("administrator", "synthetic"), description="Evidence origin"
        )
        self.import_path = w.Text(description="Record path", layout=full_layout())
        self.import_path.observe(lambda c: self.mark("import"), names="value")
        self.controls = w.VBox()
        self.stages = w.Tab(
            children=[
                w.VBox(
                    [
                        w.HTML(
                            "<h3>" + escape(title) + "</h3><p>" + escape(body) + "</p>"
                        )
                    ]
                )
                for title, body in STAGES
            ]
        )
        for i, (title, _) in enumerate(STAGES):
            self.stages.set_title(i, str(i + 1) + " · " + title)
        self.stage_controls = [w.VBox() for _ in STAGES]
        for i, box in enumerate(self.stage_controls):
            self.stages.children[i].children = (*self.stages.children[i].children, box)
        self.selector = w.Dropdown(
            options=tuple((c + " · " + LABELS[c], c) for c in CHECKS),
            description="Observation",
        )
        self.selector.observe(lambda c: self.show_observation(), names="value")
        self.observation_box = w.VBox()
        self.action_selector = w.Dropdown(
            options=("monitor", "migrate", "file-probe", "endpoint-probe"),
            description="Action",
        )
        self.action_selector.observe(lambda c: self.clear_steps(), names="value")
        self.event_selector = w.Dropdown(
            options=(
                "action",
                "action-progress",
                "change",
                "issue",
                "correction",
                "resolve",
                "upstream-refresh",
            ),
            description="Record event",
        )
        self.event_selector.observe(lambda c: self.show_event(), names="value")
        self.event_box = w.VBox()
        self.report_source = w.Dropdown(
            options=(), description="Existing review / action", layout=full_layout()
        )
        self.discard_group = w.Dropdown(
            options=(
                "plan",
                "cycle",
                "review",
                "action",
                "action-progress",
                "observe",
                "issue",
                "correction",
                "resolve",
                "change",
                "upstream-refresh",
                "import",
            ),
            description="Draft group",
        )
        self.examples = (
            self.button("Standalone practice", lambda: self.practice("standalone")),
            self.button("SHE practice", lambda: self.practice("she")),
        )
        self.example_controls = (*self.examples,)
        self.view = w.VBox(
            [
                w.HTML(
                    "<h2>Live migration</h2><p>One test VM, one observed move, fresh destination checks. Native actions remain administrator-run.</p>"
                    + guide.HANDOFF
                ),
                w.HBox(
                    [
                        self.button("Continue qualified template/VM", self.start),
                        *self.examples,
                    ]
                ),
                self.origin,
                self.message,
                self.status,
                self.placement,
                self.stages,
                w.HBox(
                    [
                        self.button("Save JSON", self.save_current),
                        self.button("Export HTML", self.export_current),
                    ]
                ),
                self.import_path,
                w.HBox(
                    [
                        self.button("Open record", self.load_current),
                        self.button(
                            "Continue qualified schema6 preview", self.continue_history
                        ),
                    ]
                ),
                w.HBox(
                    [
                        self.discard_group,
                        self.button(
                            "Discard selected draft",
                            lambda: self.discard(self.discard_group.value),
                        ),
                    ]
                ),
            ]
        )
        self.render()

    def button(self, label, callback):
        button = w.Button(
            description=label, layout=w.Layout(width="auto", min_width="180px")
        )

        def click(_):
            try:
                callback()
            except (ValueError, OSError, KeyError, TypeError) as exc:
                self.message.value = "<p>" + escape(str(exc)) + "</p>"

        button.on_click(click)
        return button

    def clear_preview(self):
        if self.preview is not None:
            self.preview = None
            self.message.value = "Open the JSON at the current path to preview it."

    def mark(self, group):
        if group == "import":
            self.clear_preview()
        if not self.updating:
            self.clear_steps()
            self.dirty.add(group)
            if self.session:
                self.session.pending = True

    def clear_steps(self):
        if hasattr(self, "reviewed_steps"):
            self.reviewed_steps.value = ""

    @property
    def guided(self):
        return self.session and (
            self.session.seed.base.base.plan["topology"] == "standalone"
            or self.session.she_walkthrough
        )

    def linked_pending(self):
        return bool(
            self.tv
            and (
                self.tv.dirty
                or self.tv.linked_pending()
                or self.tv.session
                and self.tv.session.pending
            )
        )

    def settled(self, exclude=None):
        pending = self.dirty - ({exclude} if exclude else set())
        require(
            not pending,
            "Record or explicitly discard pending drafts: "
            + ", ".join(sorted(pending)),
        )
        require(not self.linked_pending(), "Settle linked upstream drafts first.")

    def check_link(self):
        self.check_editable_preview()
        require(not self.linked_pending(), "Settle linked upstream drafts first.")
        if self.linked_digest and self.tv and self.tv.session:
            require(
                digest(self.tv.session.to_dict()) == self.linked_digest,
                "Linked immutable template/VM record changed. Review that lineage; do not substitute its current facts.",
            )

    def install(self, session, linked=False):
        modes.check_record(self, session)
        known = self.retained + ([self.session.to_dict()] if self.session else [])
        session.retain_attempt_history(known)
        require(
            not session.retained_attempts,
            "This record omits a retained migration attempt. Reopen the record containing the original attempt.",
        )
        if self.session:
            self.retained.append(self.session.to_dict())
        self.session = session
        self.last_json = None
        self.preview = None
        self.forms = {}
        self.reset_sample_log()
        self.dirty.clear()
        session.pending = False
        self.linked_digest = digest(self.tv.session.to_dict()) if linked else None
        self.origin.value = (
            "synthetic" if "synthetic" in session.origins() else "administrator"
        )
        self.render()
        self.refresh()

    def start(self):
        self.settled()
        require(
            self.tv is not None and self.tv.session is not None,
            "Finish Template and test VM first.",
        )
        candidate = LiveMigrationSession.from_template(
            self.tv.session,
            self.clock(),
            retained=self.retained + ([self.session] if self.session else []),
        )
        self.install(candidate, linked=True)

    def practice(self, topology):
        modes.require_practice(self)
        from live_migration_practice import complete_practice
        from preparation_model import identifier

        self.settled()
        session, _ = complete_practice(
            topology, self.clock() - timedelta(seconds=30), lineage_id=identifier()
        )
        self.install(session)
        self.message.value = "<p>Practice only. This exercise uses a distinct synthetic VM lineage. No native operation was performed.</p>"

    def group_form(self, group, schema, value):
        if group not in self.forms:
            self.forms[group] = MigrationForm(
                schema,
                value,
                lambda: self.mark(group),
                clock_hints=bool(self.guided),
            )
        return self.forms[group]

    def draft_panel(self, group, schema, value, submit):
        form = self.group_form(group, schema, value)
        return w.VBox(
            [
                form.view,
                w.HBox(
                    [
                        self.button("Record " + group, submit),
                        self.button(
                            "Discard " + group + " draft", lambda: self.discard(group)
                        ),
                    ]
                ),
            ]
        )

    def plan_value(self):
        from live_migration_practice import practice_plan

        p = practice_plan(self.session)
        # Copy only intended identities; qualification is an independent new judgment.
        p["qualification_refs"] = [""]
        p["reviewer"] = ""
        p["rationale"] = ""
        p["observation_protocol"] = dict(
            endpoint_id=self.session.seed.plan["guest"]["endpoints"][0]["id"],
            interface="",
            method="icmp",
            tool_version="",
            qualification=initial(COMPARISON),
            interval_ms=1000,
            max_samples=600,
            max_duration_ms=600000,
            clock="",
            uncertainty_ms=0,
        )
        if self.guided:
            p["observation_protocol"].update(
                method=self.session.seed.plan["guest"]["endpoints"][0]["method"],
                interval_ms=5000,
                max_samples=60,
                max_duration_ms=300000,
            )
        if self.session.she_walkthrough:
            used, cap, other_rows = self.session.monitor_budget()
            count = max(2, min(60, cap - used - other_rows - 2))
            p["observation_protocol"].update(
                max_samples=count, max_duration_ms=count * 5000
            )
        return p

    def render(self):
        if not self.session:
            self.status.value = "<p>Continue a qualified template/VM record or open a saved migration.</p>"
            return
        s = self.session
        # Defaults refer to the plan, cycle and placement that exist now. Only
        # forms actually edited by the administrator retain their old bindings.
        self.forms = {
            key: form for key, form in self.forms.items() if key in self.dirty
        }
        self.clear_steps()
        self.stage_controls[0].children = (
            self.draft_panel(
                "plan", PAYLOADS["plan"], self.plan_value(), lambda: self.submit("plan")
            ),
        )
        cycle = dict(
            plan_ref=s.plan_ref or s.ref(s.owner),
            started_at="",
            expires_at="",
            upstream_ref=s.upstream_ref,
            phase="destination" if s.migration() else "baseline",
            placement_generation=s.generation,
        )
        self.cycle_panel = self.draft_panel(
            "cycle", PAYLOADS["cycle"], cycle, lambda: self.submit("cycle")
        )
        self.stage_controls[1].children = (
            w.HTML(
                "<p>To renew expired prerequisites, save the storage record held by this "
                "migration. Copy the displayed path into <b>Storage and networks</b> "
                "and click <b>Open / preview record</b>. Follow the renewal instructions "
                "there and click <b>Save new record</b>. In <b>Review and migrate</b>, "
                "set <b>Record event</b> to <b>upstream-refresh</b>, paste the new path "
                "into <b>Schema5 record path</b>, and click "
                "<b>Record exact schema5 refresh</b>.</p>"
            ),
            self.button("Save retained storage JSON", self.save_retained_storage),
            self.cycle_panel,
        )
        self.stage_controls[2].children = (
            w.HTML(
                "<p>New observation editors have blank collection times and unverified comparisons. Original facts remain in Review evidence.</p>"
            ),
            self.selector,
            self.observation_box,
        )
        review = dict(
            action="monitor",
            plan_ref=s.plan_ref or s.ref(s.owner),
            cycle_ref=s.cycle_ref or s.ref(s.owner),
            scope=(
                s.scope_for("monitor")
                if s.plan
                else initial(PAYLOADS["review"]["scope"])
            ),
            prerequisite_refs=[],
            recovery_of=None,
            reviewed_at="",
            expires_at="",
            reviewer="",
            rationale="",
        )
        self.stage_controls[3].children = (
            w.HTML(
                "<p>Use Prepare review to capture the exact currently passing references, then review the scope and expiry. This records a review; it does not execute anything.</p>"
            ),
            self.action_selector,
            self.button("Prepare review draft", self.prepare_review),
            self.draft_panel(
                "review", PAYLOADS["review"], review, lambda: self.submit("review")
            ),
            *(
                [
                    self.button("Show reviewed steps", self.show_reviewed_steps),
                    self.reviewed_steps,
                    w.HTML(guide.REPORT_HELP),
                ]
                if self.guided
                else []
            ),
            self.event_selector,
            self.report_source,
            self.button("Prepare actual report draft", self.prepare_report),
            self.event_box,
        )
        self.stage_controls[4].children = (
            w.HTML(
                "<p>Use Check both hosts to record a destination cycle, then Establish guest baseline to collect destination LM01–03/06–10. LM11 uses the original baseline cycle and source Binding. Retain every scheduled sample through stop.</p>"
            ),
        )
        self.stage_controls[5].children = (self.history,)
        if self.guided:
            for index, text in enumerate(guide.STAGES):
                help_html = "<p>" + escape(text) + "</p>"
                if index == 0:
                    help_html += guide.plan_help(s)
                if index == 1:
                    help_html += (
                        "<p>Current upstream evidence horizon: "
                        + escape(str(s.upstream.horizon()))
                        + "</p>"
                        + guide.CLOCK
                    )
                box = self.stage_controls[index]
                box.children = (w.HTML(help_html), *box.children)
        self.show_observation()
        self.show_event()

    def show_observation(self):
        if not self.session:
            return
        s = self.session
        check = self.selector.value
        group = "observe/" + check
        shape = observation_schema(
            check, s.current_rules(len(s.events) + 1), s.she_walkthrough
        )
        v = initial(shape)
        if check == "LM01":
            v.update(
                upstream_ref=s.upstream_ref, seed_certificate=deepcopy(s.certificate)
            )
        if check in ("LM07", "LM08", "LM09", "LM10"):
            v["phase"] = s.cycle["phase"] if s.cycle else "baseline"
        b = deepcopy(s.seed.binding)
        if s.cycle and s.cycle["phase"] == "destination":
            b["host_id"] = s.plan["destination_host_id"]
        payload = dict(
            check=check,
            subject=s.ref(s.owner),
            plan_ref=s.plan_ref or s.ref(s.owner),
            cycle_ref=s.cycle_ref or s.ref(s.owner),
            binding=b,
            dependency_refs=[],
            observed_at="",
            method="portal",
            reviewer="",
            rationale="",
            outcome="observed",
            values=v,
            evidence_refs=[""],
        )
        schema = deepcopy(PAYLOADS["observe"])
        from template_vm_catalog import nullable

        value_schema = deepcopy(shape)
        if check == "LM01":
            value_schema.pop("seed_certificate")
            value_schema.pop("upstream_ref")
        schema["values"] = nullable(value_schema)
        if self.guided and s.plan and s.cycle:
            self.bind_observation(check, payload)
        self.observation_box.children = (
            *([w.HTML(guide.observation(s, check))] if self.guided else []),
            self.draft_panel(
                group, schema, payload, lambda: self.submit("observe", group)
            ),
        )
        if self.guided and check == "LM11":
            self.observation_box.children += (
                w.HTML(
                    "<p>Alternatively paste just the JSON sample rows, one per line. Keep the header and footer for the operation times. This button uses the pasted series in place of the manual samples for this observation.</p>"
                ),
                self.sample_log,
                self.button("Record LM11 using pasted samples", self.submit_sample_log),
            )

    def bind_observation(self, check, payload):
        """Suggest record links only. Measurements and judgments are independent."""
        s = self.session
        v = payload["values"]
        phase = s.cycle["phase"]
        needed = {
            "LM01": (),
            "LM02": ("LM01",),
            "LM03": ("LM01", "LM02"),
            "LM04": ("LM01", "LM02", "LM03"),
            "LM05": ("LM04",),
            "LM06": ("LM01", "LM02", "LM03"),
            "LM07": ("LM06" if phase == "destination" else "LM01",),
            "LM08": ("LM07",),
            "LM09": ("LM06" if phase == "destination" else "LM01",),
            "LM10": ("LM09",),
            "LM11": ("LM05", "LM06"),
        }[check]
        refs = [s.ref(row["id"]) for name in needed if (row := s.current(name))]
        if check == "LM03":
            v["host_checks"] = [
                dict(host_id=h, **paths) for h, paths in s.host_refs().items()
            ]
        if check in ("LM02", "LM03") and s.current_rules(len(s.events) + 1):
            hosts = s.plan["context"]["host_ids"]
            key = "host_facts" if check == "LM02" else "direction_checks"
            shape = observation_schema(check, True, s.she_walkthrough)[key].item_schema
            for i, host in enumerate(hosts):
                item = initial(shape)
                if check == "LM02":
                    item["host_id"] = host
                else:
                    item.update(from_host=host, to_host=hosts[1 - i])
                v[key].append(item)
        if check == "LM04":
            if any(
                e["kind"] in ("reopen", "upstream-refresh") for e in s.events.values()
            ):
                rows = [
                    s.current(name, phase="baseline")
                    for name in ("LM07", "LM08", "LM09")
                ]
                rows += [
                    s.current("LM10", ep["id"], "baseline")
                    for ep in s.seed.plan["guest"]["endpoints"]
                ]
                v["guest_refs"] = [s.ref(row["id"]) for row in rows if row]
            else:
                rows = [
                    s.seed.current(name) for name in ("TV05", "TV06", "TV07", "TV08")
                ]
                rows += [
                    s.seed.current("TV09", q["id"])
                    for q in s.seed.plan["guest"]["dns_questions"]
                ]
                rows += [
                    s.seed.current("TV10", ep["id"])
                    for ep in s.seed.plan["guest"]["endpoints"]
                ]
                v["guest_refs"] = [s.seed.ref(row["id"]) for row in rows if row]
        if check == "LM11" and (first := s.current("LM05")):
            payload.update(
                cycle_ref=first["cycle_ref"], binding=deepcopy(first["binding"])
            )
        targets = {
            "LM05": ("monitor", "monitor_ref"),
            "LM06": ("migrate", "migration_ref"),
            "LM08": ("file-probe", "probe_ref"),
            "LM10": ("endpoint-probe", "probe_ref"),
            "LM11": ("monitor", "monitor_ref"),
        }
        if check in targets:
            action, key = targets[check]
            op = next(
                (a for a in reversed(s.actions.values()) if a["action"] == action), None
            )
            if op:
                ref = s.ref(op["id"])
                v[key] = ref
                refs += [ref, s.ref(s.operation_state(ref)["latest"]["id"])]
                if check == "LM10":
                    v["endpoint_id"] = op["scope"]["endpoint_id"]
        payload["dependency_refs"] = []
        for ref in refs:
            if ref not in payload["dependency_refs"]:
                payload["dependency_refs"].append(ref)

    def show_reviewed_steps(self):
        self.clear_steps()
        self.settled()
        self.check_link()
        s = self.session
        now = self.clock()
        action = self.action_selector.value
        receipt = next(
            (r for r in reversed(s.receipts.values()) if r["action"] == action), None
        )
        require(receipt, "Record the review for this action first.")
        scope = receipt["scope"]
        gaps = s.gate(action, scope, now, receipt["recovery_of"])
        require(not gaps, "Review blocked: " + "; ".join(gaps[:4]))
        rows = [s.ref(r["id"]) for r in s.required_rows(action) if r]
        require(
            receipt["prerequisite_refs"] == rows
            and receipt["cycle_ref"] == s.cycle_ref
            and receipt["plan_ref"] == s.plan_ref,
            "Current evidence differs. Record a fresh review.",
        )
        prospective = dict(
            id=None,
            seq=len(s.events) + 1,
            action=action,
            scope=scope,
            receipt_ref=s.ref(receipt["id"]),
            started_at=now.isoformat(),
        )
        require(
            s.valid_at_start(prospective),
            "This review has expired, was consumed or no longer covers the start. Recheck and record a fresh review.",
        )
        self.reviewed_steps.value = (
            "<p>Reviewed scope at "
            + escape(now.isoformat())
            + ". Recheck immediately before acting. Review expires at "
            + escape(receipt["expires_at"])
            + ".</p>"
            + guide.action_steps(s, action, scope)
        )

    def reset_sample_log(self):
        self.updating = True
        try:
            self.sample_log.value = ""
        finally:
            self.updating = False

    def submit_sample_log(self):
        from template_vm_records import unique_object
        from live_migration_catalog import SAMPLE, validate

        raw = self.sample_log.value
        require(len(raw.encode("utf-8")) <= 256 * 1024, "Sample text is too large.")
        lines = raw.splitlines()
        require(
            2 <= len(lines) <= self.session.plan["observation_protocol"]["max_samples"],
            "Paste the agreed number of sample rows.",
        )
        samples = [json.loads(line, object_pairs_hook=unique_object) for line in lines]
        for sample in samples:
            validate(sample, SAMPLE)
        self.submit("observe", "observe/LM11", samples=samples)

    def show_event(self):
        if not self.session:
            return
        kind = self.event_selector.value
        source_kind = "review" if kind == "action" else "action"
        self.report_source.options = [
            (e["action"] + " · " + e["id"], e["id"])
            for e in self.session.events.values()
            if e["kind"] == source_kind
        ]
        if kind == "upstream-refresh":
            if not hasattr(self, "refresh_path"):
                self.refresh_path = w.Text(
                    description="Schema5 record path", layout=full_layout()
                )
                self.refresh_path.observe(
                    lambda c: self.mark("upstream-refresh"), names="value"
                )
            self.event_box.children = (
                self.refresh_path,
                self.button("Record exact schema5 refresh", self.submit_refresh),
            )
            return
        self.event_box.children = (
            self.draft_panel(
                kind, PAYLOADS[kind], initial(PAYLOADS[kind]), lambda: self.submit(kind)
            ),
        )

    def prepare_report(self):
        kind = self.event_selector.value
        require(
            kind in ("action", "action-progress"),
            "Select action or action-progress first.",
        )
        require(kind not in self.dirty, "Record or discard this report draft first.")
        require(
            self.report_source.value is not None,
            "Select the original review or operation.",
        )
        s = self.session
        source = s.events[self.report_source.value]
        payload = initial(PAYLOADS[kind])
        payload["outcome"] = "unknown"
        if kind == "action":
            payload.update(
                action=source["action"],
                receipt_ref=s.ref(source["id"]),
                scope=deepcopy(source["scope"]),
            )
        else:
            state = s.operation_state(s.ref(source["id"]))
            payload.update(
                action_ref=s.ref(source["id"]),
                previous_report_ref=s.ref(state["latest"]["id"]),
                returned=deepcopy(state["report"]["returned"]),
                effects=deepcopy(state["report"]["effects"]),
                ended_at=state["report"]["ended_at"],
                outcome=state["report"]["outcome"],
            )
        self.forms.pop(kind, None)
        self.group_form(kind, PAYLOADS[kind], payload)
        self.mark(kind)
        self.show_event()

    def submit_refresh(self):
        from live_migration_records import read_payload

        self.check_link()
        payload = dict(record=read_payload(Path(self.refresh_path.value)))
        modes.check_record(self, payload["record"])
        candidate = deepcopy(self.session)
        candidate.pending = False
        self.record_event(candidate, "upstream-refresh", payload, self.clock())
        self.session = candidate
        self.dirty.discard("upstream-refresh")
        candidate.pending = bool(self.dirty)
        self.render()
        self.refresh()

    def prepare_review(self):
        require(
            "review" not in self.dirty,
            "Record or discard the existing review draft first.",
        )
        s = self.session
        action = self.action_selector.value
        now = self.clock()
        scope = s.scope_for(action)
        payload = dict(
            action=action,
            plan_ref=s.plan_ref,
            cycle_ref=s.cycle_ref,
            scope=scope,
            prerequisite_refs=[s.ref(r["id"]) for r in s.required_rows(action) if r],
            recovery_of=None,
            reviewed_at=now.isoformat(),
            expires_at=s.review_horizon(action),
            reviewer="",
            rationale="",
        )
        self.forms.pop("review", None)
        self.group_form("review", PAYLOADS["review"], payload)
        self.mark("review")
        self.render()

    def submit(self, kind, group=None, samples=None):
        group = group or kind
        require(self.session is not None, "Open a migration record first.")
        self.check_link()
        if kind == "review":
            self.settled(exclude=group)
        # Unrelated drafts survive a submission; their pending status is restored.
        candidate = deepcopy(self.session)
        candidate.pending = False
        payload = self.forms[group].value()
        if group == "observe/LM11" and self.sample_log.value:
            require(
                samples is not None,
                "Use Record LM11 using pasted samples or clear the sample text before recording manual samples.",
            )
            require(
                payload["values"] is not None,
                "Select collected values before recording samples.",
            )
            payload["values"]["samples"] = samples
        if (
            kind == "observe"
            and payload["values"] is not None
            and payload["check"] == "LM01"
        ):
            payload["values"].update(
                seed_certificate=deepcopy(candidate.certificate),
                upstream_ref=candidate.upstream_ref,
            )
        ref = self.record_event(candidate, kind, payload, self.clock())
        if group == "observe/LM11":
            self.reset_sample_log()
        self.session = candidate
        self.dirty.discard(group)
        self.forms.pop(group, None)
        candidate.pending = bool(self.dirty)
        self.render()
        self.refresh()
        self.message.value = (
            "<p>Recorded "
            + escape(ref["id"])
            + ". Native action execution remains external.</p>"
        )

    def discard(self, group):
        groups = (
            [g for g in self.forms if g.startswith("observe/")]
            if group == "observe"
            else [group]
        )
        self.updating = True
        try:
            for g in groups:
                self.forms.pop(g, None)
                self.dirty.discard(g)
            if group == "import":
                self.import_path.value = ""
            if group in ("observe", "observe/LM11"):
                self.sample_log.value = ""
        finally:
            self.updating = False
        if self.session:
            self.session.pending = bool(self.dirty)
            self.render()
            self.refresh()

    def refresh(self):
        if not self.session:
            return
        s = self.session
        summary = s.summary(self.clock())
        self.status.value = (
            "<h3>"
            + escape(summary["state"])
            + "</h3><p>"
            + escape(summary["limits"])
            + "</p>"
        )
        self.placement.value = architecture_html(s)
        self.history.value = (
            '<div style="overflow-wrap:anywhere">'
            + report_html(s, self.clock()).split("<body>", 1)[1].rsplit("</body>", 1)[0]
            + "</div>"
        )

    def recovery_instructions(self):
        preserve = (
            "Copy any unsaved observations into your issue notes before restarting."
        )
        if self.last_json is None:
            return (
                f"{preserve} No JSON has been saved or reopened for this session. "
                "Keep the upstream files and review the next step with your SC."
            )
        return (
            f"{preserve} In a fresh kernel, run the notebook, return to this tab, "
            f"paste {self.last_json} into Record path and click Open record. "
            "If it opens read-only, keep that file and review the next step with your SC."
        )

    def record_event(self, candidate, kind, payload, now):
        try:
            return candidate.append(kind, payload, self.origin.value, now)
        except ValueError as exc:
            if str(exc) != "Canonical record exceeds 4 MiB.":
                raise
            raise ValueError(
                f"Draft was not recorded. {exc} {self.recovery_instructions()}"
            ) from exc

    def write_json(self, writer, now):
        try:
            path = writer(self.session, modes.destination(self), now)
        except (ValueError, OSError) as exc:
            raise ValueError(
                f"Save JSON failed. {exc} {self.recovery_instructions()}"
            ) from exc
        self.last_json = path
        self.message.value = "<p>Saved " + escape(str(path)) + "</p>"
        return path

    def save_current(self):
        self.settled()
        self.check_link()
        require(self.session is not None, "No active migration record.")
        return self.write_json(save_record, self.clock())

    def save_retained_storage(self):
        self.settled()
        self.check_link()
        require(self.session is not None, "Open a migration record first.")
        path = save_storage_record(
            self.session.upstream, modes.destination(self), self.clock()
        )
        self.message.value = (
            "<p>Saved retained storage JSON. Copy this path into "
            "<b>Storage and networks</b> and click <b>Open / preview record</b>.</p>"
            "<p><code>" + escape(str(path)) + "</code></p>"
        )
        return path

    def export_current(self):
        self.settled()
        self.check_link()
        require(self.session is not None, "No active migration record.")
        path = export_html(self.session, modes.destination(self), self.clock())
        self.message.value = "<p>Exported " + escape(str(path)) + "</p>"
        return path

    def check_editable_preview(self):
        require(
            not self.preview
            or self.preview["data"].get("schema") != self.record_schema,
            "This preview is read-only. To edit or save, open a JSON with room for another event.",
        )

    def show_preview(self, result, path):
        self.preview = result
        self.dirty.discard("import")
        if self.session:
            self.session.pending = bool(self.dirty)
        description = ". Read-only historical preview."
        if result["data"].get("schema") == self.record_schema:
            description = (
                ". Saved history opened read-only from "
                + escape(str(path))
                + ". Appending the reopen event would exceed a record limit. "
                "Keep this JSON and any new observations for review with your SC."
            )
        self.message.value = (
            "<p>"
            + escape(result["label"])
            + description
            + "</p><details><summary>Historical record contents</summary><pre style='white-space:pre-wrap;overflow-wrap:anywhere'>"
            + escape(report_json(result["data"], indent=2))
            + "</pre></details>"
        )

    def load_current(self):
        self.clear_preview()
        self.settled(exclude="import")
        path = Path(self.import_path.value).absolute()
        result = load_record(path, self.clock(), self.origin.value)
        modes.check_record(self, result, path)
        if isinstance(result, dict):
            self.show_preview(result, path)
        else:
            self.install(result)
            self.last_json = path
            self.message.value = "<p>Reopened the saved migration. Review its action history and collect fresh observations in a new cycle.</p>"

    def continue_history(self):
        from template_vm_records import validate_payload

        self.settled()
        require(
            self.preview and self.preview["data"].get("schema") == 6,
            "Select a schema6 historical preview.",
        )
        seed = validate_payload(self.preview["data"], self.clock())
        session = LiveMigrationSession.from_template(
            seed, self.clock(), self.retained + ([self.session] if self.session else [])
        )
        self.install(session)
        self.message.value = "<p>Continued the saved test VM. In Identify move, verify the running guest and its source and destination hosts.</p>"


class PoCWorkbook(TemplateWorkbook):
    def __init__(self, session_dir):
        super().__init__(session_dir)
        self.lm = LiveMigrationWorkbook(session_dir, self.tv)
        self.tabs.children = (*self.tabs.children, self.lm.view)
        self.tabs.set_title(5, "Live migration")
