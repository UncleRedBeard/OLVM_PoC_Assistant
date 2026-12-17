"""Six guided maintenance stages; all native actions remain administrator-run."""

from copy import deepcopy
from datetime import timedelta
from html import escape
import session_mode as modes
import json
from pathlib import Path
from session_mode import widgets as w
from preparation_model import require, identifier
from readiness_model import stamp, utcnow
from storage_network_model import all_origins, digest
from poc_workbook import architecture
from template_vm_ui import full_layout
from template_vm_catalog import nullable
from live_migration_ui import LiveMigrationWorkbook, PoCWorkbook as MigrationWorkbook
import standalone_host_maintenance_guide as guide
from host_maintenance_forms import MaintenanceForm, form_initial as initial

STAGES = (
    (
        "Select host",
        "Continue qualified live-migration evidence. Choose exactly one selected host and its peer. Record original host, test and Engine boots and complete workload inventory. Select automatic, separately reviewed manual test evacuation, or already clear. An already-clear host still needs actual maintenance entry and normal return.",
    ),
    (
        "Qualify workloads and SHE",
        "Collect fresh inventory, both hosts' shared storage, networks and management access, peer capacity and route eligibility. On SHE retain the distinct Engine, independent Manager access and both HA duties. Unknown, stopped, pinned, extra or ineligible workloads stop this exercise. Refresh guest identity, storage, DNS and every endpoint before aggregating HM05.",
    ),
    (
        "Review evacuation/entry",
        "Start the original test and Manager observers outside the notebook. Record positive first samples and current collector statuses. Review the exact action and expiry before the administrator performs it. The qualified status horizon is separate from sampling cadence; a frozen review never renews itself. Manual evacuation requires new destination guest checks before entry.",
    ),
    (
        "Observe maintenance",
        "Record the parent entry and separately attributed child moves from that same native execution. Verify actual Maintenance, empty selected-host inventory and healthy peer/Manager duties independently. Engine already on the peer needs stable placement evidence, not a fabricated move. Keep partial, failed and unknown outcomes.",
    ),
    (
        "Return host",
        "Review the one normal Activate only after qualified successful entry, resolved evacuation and fresh maintenance safety facts. Known monitoring loss strictly after entry may permit this normal return while continuity remains incomplete. Failed or uncertain entry, actual Manager loss and unrelated issues remain stops. Record actual Up and restored HA without moving VMs back.",
    ),
    (
        "Verify and review",
        "Collect fresh returned host/guest checks and every endpoint. Retain both original monitors through the frozen postreturn cutoff; coverage, successful samples and collection success are distinct. Reopen needs fresh current checks but does not extend the old coverage window. Practice evidence never proves live maintenance or zero downtime.",
    ),
)

EVENT_KINDS = (
    "action",
    "action-progress",
    "monitor-status",
    "evacuation-report",
    "change",
    "issue",
    "correction",
    "resolve",
    "upstream-refresh",
)


def wholly_synthetic(data):
    # Schemas 1–6 and 7–8 use different labels for administrator evidence.
    return all_origins(
        data, ("administrator", "administrator-supplied", "synthetic")
    ) == {"synthetic"}


class HostMaintenanceWorkbook(LiveMigrationWorkbook):
    """Compose the prior workbook while preserving independent transaction drafts."""

    record_schema = 8

    def __init__(self, directory, migration, clock=utcnow):
        self.directory = Path(directory)
        self.lm = migration
        self.clock = clock
        self.practice_at = None
        self.practice_time = w.Text(description="Practice time", layout=full_layout())
        self.practice_panel = w.VBox(
            [
                w.HTML(
                    "<b>Practice only · simulated timeline</b><p>Use this time for the next synthetic observation, review or action. Enter an ISO 8601 timestamp with its offset, then click Apply practice time. Practice time can advance up to the current time. Open record uses the current clock.</p>"
                ),
                self.practice_time,
                self.button("Apply practice time", self.apply_practice_time),
            ]
        )
        self.practice_panel.layout.display = "none"
        self.session = self.preview = self.linked_digest = None
        self.last_json = None
        self.retained = []
        self.dirty = set()
        self.forms = {}
        self.updating = False
        self.message, self.status, self.history, self.placement = (
            w.HTML() for _ in range(4)
        )
        self.diagram = w.HTML()
        self.origin = w.Dropdown(
            options=("administrator", "synthetic"), description="Evidence origin"
        )
        self.import_path = w.Text(description="Record path", layout=full_layout())
        self.import_path.observe(lambda c: self.mark("import"), names="value")
        self.refresh_path = w.Text(
            description="Schema5 record path", layout=full_layout()
        )
        self.refresh_path.observe(
            lambda c: self.mark("upstream-refresh"), names="value"
        )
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
        self.stage_controls = [w.VBox() for _ in STAGES]
        for index, ((title, _), controls) in enumerate(
            zip(STAGES, self.stage_controls)
        ):
            self.stages.set_title(index, str(index + 1) + " · " + title)
            self.stages.children[index].children = (
                *self.stages.children[index].children,
                controls,
            )
        self.selector = w.Dropdown(
            options=tuple("HM%02d" % index for index in range(1, 15)),
            description="Observation",
        )
        self.selector.observe(lambda c: self.show_observation(), names="value")
        self.observation_box = w.VBox()
        self.action_selector = w.Dropdown(
            options=(
                "monitor",
                "migrate-test",
                "enter",
                "activate",
                "file-probe",
                "endpoint-probe",
            ),
            description="Action",
        )
        self.target_selector = w.Dropdown(
            options=("test", "manager"), description="Monitor target"
        )
        self.endpoint = w.Text(description="Endpoint ID", layout=full_layout())
        self.artifact = w.Text(description="New artifact ID", layout=full_layout())
        self.reviewed_steps = w.HTML()
        for picker in (
            self.action_selector,
            self.target_selector,
            self.endpoint,
            self.artifact,
        ):
            picker.observe(lambda c: self.clear_steps(), names="value")
        self.sample_logs = {
            target: w.Textarea(
                description=target + " sample rows", layout=full_layout()
            )
            for target in ("test", "manager")
        }
        for box in self.sample_logs.values():
            box.observe(lambda c: self.mark("observe/HM14"), names="value")
        self.event_selector = w.Dropdown(
            options=EVENT_KINDS, description="Record event"
        )
        self.event_selector.observe(lambda c: self.show_event(), names="value")
        self.event_box = w.VBox()
        self.report_source = w.Dropdown(
            options=(), description="Original review / action", layout=full_layout()
        )
        self.discard_group = w.Dropdown(
            options=(
                "plan",
                "cycle",
                "review",
                *EVENT_KINDS,
                "import",
                *("observe/HM%02d" % i for i in range(1, 15)),
            ),
            description="Draft group",
        )
        self.practice_route = w.Dropdown(
            options=("automatic", "manual", "already-clear"),
            description="Practice route",
        )
        self.practice_engine = w.Dropdown(
            options=(
                ("Engine initially selected", True),
                ("Engine initially peer", False),
            ),
            description="SHE placement",
        )
        self.timeline_button = self.button(
            "Practice on saved timeline", lambda: self.continue_history(practice=True)
        )
        self.examples = (
            self.button("Standalone practice", lambda: self.practice("standalone")),
            self.button("SHE practice", lambda: self.practice("she")),
        )
        self.example_controls = (
            self.practice_route,
            self.practice_engine,
            *self.examples,
        )
        self.view = w.VBox(
            [
                w.HTML(
                    '<h2>Planned host maintenance</h2><p>One selected-host cycle. No notebook control connects to a target or executes a native action.</p><p>Read the <a href="../docs/NATIVE_HOST_MAINTENANCE.md">native maintenance walkthrough</a> and <a href="../docs/HOST_MAINTENANCE_WORKFLOW_DESIGN.md">approved maintenance evidence design</a> before qualifying the installed build, route and stopping points.</p>'
                ),
                w.HTML(guide.HANDOFF),
                self.button("Continue qualified live migration", self.start),
                self.practice_route,
                self.practice_engine,
                w.HBox(
                    [
                        *self.examples,
                    ]
                ),
                self.origin,
                self.practice_panel,
                self.message,
                self.status,
                self.diagram,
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
                            "Continue qualified schema7 preview", self.continue_history
                        ),
                    ]
                ),
                self.timeline_button,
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

    @property
    def standalone(self):
        return bool(
            self.session
            and not self.session.template.plan["context"]["she_engine_vm_id"]
        )

    @property
    def clear_route(self):
        s = self.session
        return bool(s and s.guided_peer and (not s.plan or s.strict_clear))

    def linked_pending(self):
        return bool(
            self.lm
            and (
                self.lm.dirty
                or self.lm.linked_pending()
                or self.lm.session
                and self.lm.session.pending
            )
        )

    def mark(self, group):
        super().mark(group)
        if not self.updating and self.session:
            self.status.value = (
                "<p>Unsubmitted drafts: "
                + escape(", ".join(sorted(self.dirty)))
                + ". Record or explicitly discard each draft before relying on readiness.</p>"
            )

    def check_link(self):
        self.check_editable_preview()
        require(not self.linked_pending(), "Settle linked upstream drafts first.")
        if self.linked_digest and self.lm and self.lm.session:
            require(
                digest(self.lm.session.to_dict()) == self.linked_digest,
                "Linked immutable migration record changed. Review its lineage before maintenance.",
            )

    def evidence_time(self):
        return self.practice_at if self.practice_at is not None else self.clock()

    def apply_practice_time(self):
        require(
            self.practice_at is not None,
            "Open a wholly synthetic migration in practice mode first.",
        )
        proposed = stamp(self.practice_time.value)
        require(proposed >= self.practice_at, "Practice time can only move forward.")
        require(proposed <= self.clock(), "Practice time cannot be in the future.")
        self.practice_at = proposed
        self.clear_steps()
        self.refresh()
        self.message.value = (
            "<p>Practice only. Active evidence time "
            + escape(proposed.isoformat())
            + "</p>"
        )

    def install(self, session, linked=False, practice_at=None):
        modes.check_record(self, session)
        known = self.retained + ([self.session.to_dict()] if self.session else [])
        session.retain_attempt_history(known)
        require(
            not session.retained_attempts,
            "This record omits retained maintenance attempt history. Reopen the original record.",
        )
        if self.session:
            self.retained.append(self.session.to_dict())
        self.session, self.preview = session, None
        self.last_json = None
        self.forms = {}
        self.dirty.clear()
        session.pending = False
        self.linked_digest = digest(self.lm.session.to_dict()) if linked else None
        self.practice_at = practice_at
        self.practice_panel.layout.display = "" if practice_at is not None else "none"
        self.practice_time.value = (
            practice_at.isoformat() if practice_at is not None else ""
        )
        if not hasattr(self, "session_mode"):
            self.origin.options = (
                ("synthetic",)
                if practice_at is not None
                else ("administrator", "synthetic")
            )
            self.origin.disabled = practice_at is not None
        self.origin.value = (
            "synthetic" if "synthetic" in session.origins() else "administrator"
        )
        self.render()
        self.refresh()

    def start(self):
        from host_maintenance_model import HostMaintenanceSession

        self.settled()
        require(
            self.lm is not None and self.lm.session is not None,
            "Finish Live migration first.",
        )
        candidate = HostMaintenanceSession.from_migration(
            self.lm.session,
            self.clock(),
            retained=self.retained + ([self.session] if self.session else []),
        )
        self.install(candidate, linked=True)

    def practice(self, topology):
        modes.require_practice(self)
        from host_maintenance_practice import complete_practice

        self.settled()
        session, _ = complete_practice(
            topology,
            self.clock() - timedelta(seconds=90),
            route=self.practice_route.value,
            engine_selected=self.practice_engine.value,
            lineage_id=identifier(),
        )
        self.install(session)
        self.message.value = "<p>Practice only. A distinct synthetic VM lineage demonstrates supplied evidence; no native operation was performed.</p>"

    def group_form(self, group, schema, value):
        if group not in self.forms:
            self.forms[group] = MaintenanceForm(
                schema, value, lambda: self.mark(group), clock_hints=self.clear_route
            )
        return self.forms[group]

    def refresh_pristine_forms(self):
        """Re-derive untouched defaults without replacing any independent draft."""
        self.forms = {
            group: form for group, form in self.forms.items() if group in self.dirty
        }

    def plan_value(self):
        from host_maintenance_catalog import PLAN

        s = self.session
        value = initial(PLAN)
        value.update(
            context=deepcopy(s.seed.plan["context"]),
            seed_certificate=deepcopy(s.certificate),
            test_binding=s.binding(),
        )
        hosts = value["context"]["host_ids"]
        value.update(
            selected_host_id=s.binding()["host_id"],
            peer_host_id=next(h for h in hosts if h != s.binding()["host_id"]),
        )
        value["protocols"] = [
            dict(
                target=target,
                protocol=initial(PLAN["protocols"].item_schema["protocol"]),
                status_horizon_ms=60000,
            )
            for target in ("test", "manager")
        ]
        for row in value["protocols"]:
            row["protocol"].update(
                interval_ms=1000,
                max_samples=600,
                max_duration_ms=600000,
                uncertainty_ms=0,
            )
        if self.clear_route:
            from deployment_catalog import engine_target

            occupied = s.binding()["host_id"]
            value.update(
                selected_host_id=next(host for host in hosts if host != occupied),
                peer_host_id=occupied,
                route="already-clear",
            )
            value["host_boots"] = [dict(host_id=h, boot_id="") for h in hosts]
            if s.she_guide:
                value["engine"] = dict(
                    vm_id=value["context"]["she_engine_vm_id"],
                    domain_id=value["context"]["she_domain_id"],
                    host_id=occupied,
                    boot_id="",
                )
            manager = value["context"]["engine_id"]
            e01 = s.upstream.base.observations[
                "E01|" + engine_target(s.upstream.base.plan)
            ]
            value["manager_target"].update(id=manager, url=e01["values"]["portal"])
            prior = s.seed.plan["observation_protocol"]
            for row in value["protocols"]:
                protocol = row["protocol"]
                protocol.update(
                    interval_ms=5000, max_samples=120, max_duration_ms=600000
                )
                if row["target"] == "test":
                    for key in ("endpoint_id", "interface", "method"):
                        protocol[key] = prior[key]
                else:
                    protocol.update(endpoint_id=manager, method="qualified-service")
        return value

    def render(self):
        self.clear_steps()
        if not self.session:
            self.status.value = "<p>Continue qualified live migration or open a saved maintenance record before recording, saving or exporting maintenance evidence.</p>"
            return
        from host_maintenance_catalog import PAYLOADS

        s = self.session
        self.stage_controls[0].children = (
            *((w.HTML(guide.plan_help(s)),) if self.clear_route else ()),
            self.draft_panel(
                "plan", PAYLOADS["plan"], self.plan_value(), lambda: self.submit("plan")
            ),
        )
        cycle = dict(
            plan_ref=s.plan_ref or s.ref(s.owner),
            phase=s.cycle["phase"] if s.cycle else "baseline",
            started_at="",
            expires_at="",
            generation=s.generation,
            upstream_ref=s.upstream_ref,
        )
        if self.clear_route and s.plan:
            if (
                s.action_refs("activate")
                and s.host_states[s.plan["selected_host_id"]] == "Up"
            ):
                cycle["phase"] = "returned"
            elif s.host_states[s.plan["selected_host_id"]] == "Maintenance":
                cycle["phase"] = "maintenance"
        self.stage_controls[1].children = (
            self.draft_panel(
                "cycle", PAYLOADS["cycle"], cycle, lambda: self.submit("cycle")
            ),
            w.HTML(
                "<p>Collection times begin blank; comparisons begin unverified. Changing stages never discards evidence drafts. Record current HM09–13 before HM05 when a fresh guest baseline is needed.</p>"
            ),
            self.selector,
            self.observation_box,
        )
        review = initial(PAYLOADS["review"])
        review.update(
            action="monitor",
            plan_ref=s.plan_ref or s.ref(s.owner),
            cycle_ref=s.cycle_ref or s.ref(s.owner),
        )
        self.stage_controls[2].children = (
            self.action_selector,
            self.target_selector,
            self.endpoint,
            self.artifact,
            self.button("Prepare review draft", self.prepare_review),
            self.draft_panel(
                "review", PAYLOADS["review"], review, lambda: self.submit("review")
            ),
        )
        if self.clear_route:
            self.stage_controls[2].children += (
                self.button("Show reviewed steps", self.show_reviewed_steps),
                self.reviewed_steps,
            )
        self.stage_controls[3].children = (
            self.event_selector,
            self.report_source,
            self.button("Prepare actual report draft", self.prepare_report),
            self.event_box,
        )
        self.stage_controls[4].children = (
            w.HTML(
                "<p>Use Qualify workloads and SHE to record a fresh maintenance cycle and HM01–04/07. Select Activate under Review evacuation/entry. After actual Up, collect returned HM01–04/08–13. A monitoring-only return leaves coverage failure visible.</p>"
            ),
        )
        self.stage_controls[5].children = (self.history,)
        if self.clear_route:
            for controls, text in zip(self.stage_controls, guide.STAGES):
                controls.children = (
                    w.HTML("<p>" + escape(text) + "</p>"),
                    *controls.children,
                )
        self.show_observation()
        self.show_event()

    def show_observation(self):
        if not self.session:
            return
        from host_maintenance_catalog import PAYLOADS, observation_schema

        s, check = self.session, self.selector.value
        value_schema = deepcopy(
            observation_schema(check, s.she_guide and self.clear_route)
        )
        group = "observe/" + check
        payload = initial(PAYLOADS["observe"])
        payload.update(
            check=check,
            subject_ref=s.ref(s.owner),
            plan_ref=s.plan_ref or s.ref(s.owner),
            cycle_ref=s.cycle_ref or s.ref(s.owner),
            values=initial(value_schema),
            evidence_refs=[""],
        )
        if self.clear_route:
            endpoints = s.template.plan["guest"]["endpoints"]
            endpoint = self.endpoint.value or next(
                (ep["id"] for ep in endpoints if ep["required"]), ""
            )
            guide.bind_observation(s, payload, endpoint)
        if check == "HM01":
            value_schema.pop("seed_certificate")
            value_schema.pop("upstream_ref")
        schema = deepcopy(PAYLOADS["observe"])
        schema["values"] = nullable(value_schema)
        self.observation_box.children = (
            *(
                (w.HTML(guide.observation(check, she=s.she_guide)),)
                if self.clear_route
                else ()
            ),
            self.draft_panel(
                group, schema, payload, lambda: self.submit("observe", group)
            ),
        )

        if self.clear_route and check == "HM14":
            self.observation_box.children += (
                *self.sample_logs.values(),
                self.button("Record HM14 using pasted samples", self.submit_logs),
            )

    def submit_logs(self):
        from live_migration_catalog import SAMPLE, validate
        from template_vm_records import unique_object

        samples = {}
        for target, box in self.sample_logs.items():
            raw = box.value
            require(
                len(raw.encode()) <= 256 * 1024,
                "Sample text exceeds the bounded input size.",
            )
            lines = raw.splitlines()
            require(
                2
                <= len(lines)
                <= self.session.protocol_for(target)["protocol"]["max_samples"],
                "Paste the original "
                + target
                + " sample rows without header or footer.",
            )
            samples[target] = [
                json.loads(line, object_pairs_hook=unique_object) for line in lines
            ]
            for sample in samples[target]:
                validate(sample, SAMPLE)
        self.submit("observe", "observe/HM14", samples=samples)

    def clear_logs(self):
        self.updating = True
        try:
            for box in self.sample_logs.values():
                box.value = ""
        finally:
            self.updating = False

    def show_reviewed_steps(self):
        self.clear_steps()
        self.settled()
        self.check_link()
        s, action, now = self.session, self.action_selector.value, self.evidence_time()
        scope = s.scope_for(
            action,
            target=self.target_selector.value if action == "monitor" else None,
            endpoint=self.endpoint.value or None,
            artifact=self.artifact.value or None,
        )
        receipt = next(
            (
                r
                for r in reversed(s.events.values())
                if r["kind"] == "review"
                and r["action"] == action
                and r["scope"] == scope
            ),
            None,
        )
        require(receipt, "Record a review for this exact action and target first.")
        ref = s.ref(receipt["id"])
        require(
            not any(a["receipt_ref"] == ref for a in s.actions.values()),
            "This review has already been used.",
        )
        gaps = s.gate(action, scope, now, receipt["recovery_of"])
        require(not gaps, "Review blocked: " + "; ".join(gaps[:4]))
        require(
            receipt["plan_ref"] == s.plan_ref
            and receipt["cycle_ref"] == s.cycle_ref
            and receipt["prerequisite_refs"]
            == s.requirements(action, scope, now, receipt["recovery_of"])
            and s.valid_at_start(
                dict(
                    id=None,
                    seq=len(s.events) + 1,
                    action=action,
                    scope=scope,
                    receipt_ref=ref,
                    started_at=now.isoformat(),
                )
            ),
            "Review expired or current evidence differs. Recheck and record a fresh review.",
        )
        self.reviewed_steps.value = (
            "<p>Reviewed at "
            + escape(now.isoformat())
            + ". Recheck immediately before acting. Review expires at "
            + escape(receipt["expires_at"])
            + ".</p>"
            + guide.action_steps(s, action, scope)
        )

    def show_event(self):
        if not self.session:
            return
        from host_maintenance_catalog import PAYLOADS

        kind = self.event_selector.value
        source_kind = "review" if kind == "action" else "action"
        previous = self.report_source.value
        options = [
            (row["action"] + " · " + row["id"], row["id"])
            for row in self.session.events.values()
            if row["kind"] == source_kind
        ]
        self.report_source.options = options
        if previous in {value for _, value in options}:
            self.report_source.value = previous
        if kind == "upstream-refresh":
            self.event_box.children = (
                self.refresh_path,
                self.button("Record exact schema5 refresh", self.submit_refresh),
            )
        else:
            self.event_box.children = (
                self.draft_panel(
                    kind,
                    PAYLOADS[kind],
                    initial(PAYLOADS[kind]),
                    lambda: self.submit(kind),
                ),
            )

    def prepare_review(self):
        from host_maintenance_catalog import PAYLOADS

        require(self.session is not None, "Open maintenance evidence first.")
        require(
            "review" not in self.dirty,
            "Record or discard the existing review draft first.",
        )
        self.check_link()
        s, action, now = self.session, self.action_selector.value, self.evidence_time()
        scope = s.scope_for(
            action,
            target=self.target_selector.value if action == "monitor" else None,
            endpoint=self.endpoint.value or None,
            artifact=self.artifact.value or None,
        )
        refs = s.requirements(action, scope, now)
        payload = dict(
            action=action,
            plan_ref=s.plan_ref,
            cycle_ref=s.cycle_ref,
            scope=scope,
            prerequisite_refs=refs,
            monitor_status_refs=(
                s.monitor_status_refs(now)
                if action in ("migrate-test", "enter")
                else []
            ),
            recovery_of=None,
            reviewed_at=now.isoformat(),
            expires_at=s.review_horizon(action, scope, now),
            reviewer="",
            rationale="",
        )
        self.forms.pop("review", None)
        self.group_form("review", PAYLOADS["review"], payload)
        self.mark("review")
        self.render()

    def prepare_report(self):
        from host_maintenance_catalog import PAYLOADS

        kind = self.event_selector.value
        require(
            kind
            in ("action", "action-progress", "monitor-status", "evacuation-report"),
            "Select an action, progress, monitor status or evacuation report.",
        )
        require(kind not in self.dirty, "Record or discard this report draft first.")
        require(
            self.report_source.value is not None,
            "Select the original review or operation.",
        )
        s = self.session
        source = s.events[self.report_source.value]
        payload = initial(PAYLOADS[kind])
        if kind == "action":
            payload.update(
                action=source["action"],
                receipt_ref=s.ref(source["id"]),
                scope=deepcopy(source["scope"]),
                outcome="unknown",
            )
        elif kind == "action-progress":
            state = s.action_state(s.ref(source["id"]))
            latest = state["latest"]
            payload.update(
                action_ref=s.ref(source["id"]),
                previous_report_ref=s.ref(latest["id"]),
                **{
                    key: deepcopy(latest[key])
                    for key in ("returned", "effects", "ended_at", "outcome")
                },
            )
        elif kind == "monitor-status":
            require(source["action"] == "monitor", "Select an original monitor action.")
            payload.update(
                monitor_ref=s.ref(source["id"]),
                collector_state="unknown",
                latest_sample=None,
            )
        else:
            require(source["action"] == "enter", "Select the parent entry action.")
            payload.update(entry_ref=s.ref(source["id"]), outcome="unknown")
        self.forms.pop(kind, None)
        self.group_form(kind, PAYLOADS[kind], payload)
        self.mark(kind)
        self.show_event()

    def submit(self, kind, group=None, samples=None):
        group = group or kind
        require(self.session is not None, "Open maintenance evidence first.")
        self.check_link()
        if kind == "review":
            self.settled(exclude=group)
        candidate = deepcopy(self.session)
        candidate.pending = False
        payload = self.forms[group].value()
        if group == "observe/HM14" and any(
            box.value for box in self.sample_logs.values()
        ):
            require(
                samples and payload["values"],
                "Use Record HM14 using pasted samples, or clear both pasted logs.",
            )
            for row in payload["values"]["coverage"]:
                row["samples"] = samples[row["target"]]

        if (
            kind == "observe"
            and payload["check"] == "HM01"
            and payload["values"] is not None
        ):
            payload["values"].update(
                seed_certificate=deepcopy(candidate.certificate),
                upstream_ref=candidate.upstream_ref,
            )
        ref = self.record_event(candidate, kind, payload, self.evidence_time())
        self.session = candidate
        if group == "observe/HM14":
            self.clear_logs()
        self.dirty.discard(group)
        self.forms.pop(group, None)
        candidate.pending = bool(self.dirty)
        self.refresh_pristine_forms()
        self.render()
        self.refresh()
        self.message.value = (
            "<p>Recorded "
            + escape(ref["id"])
            + ". Native execution remains external.</p>"
        )

    def submit_refresh(self):
        from host_maintenance_records import read_payload

        self.check_link()
        require(self.session is not None, "Open maintenance evidence first.")
        payload = dict(record=read_payload(Path(self.refresh_path.value)))
        modes.check_record(self, payload["record"])
        if self.practice_at is not None:
            require(
                wholly_synthetic(payload["record"]),
                "The practice timeline accepts only wholly synthetic upstream history.",
            )
        candidate = deepcopy(self.session)
        candidate.pending = False
        self.record_event(candidate, "upstream-refresh", payload, self.evidence_time())
        self.session = candidate
        self.dirty.discard("upstream-refresh")
        candidate.pending = bool(self.dirty)
        self.refresh_pristine_forms()
        self.render()
        self.refresh()

    def discard(self, group):
        if group == "observe/HM14":
            self.clear_logs()
        self.updating = True
        try:
            self.forms.pop(group, None)
            self.dirty.discard(group)
            if group == "import":
                self.import_path.value = ""
            elif group == "upstream-refresh":
                self.refresh_path.value = ""
        finally:
            self.updating = False
        if self.session:
            self.session.pending = bool(self.dirty)
            self.render()
            self.refresh()

    def refresh(self):
        if not self.session:
            return
        from host_maintenance_records import report_html

        s = self.session
        summary = s.summary(self.evidence_time())
        topology = "she" if s.seed.plan["context"]["she_engine_vm_id"] else "standalone"
        self.diagram.value = (
            "<h3>Selected deployment topology</h3>"
            + architecture(topology)
            + "<p>The topology diagram is illustrative. The recorded selected host, peer and actual workload placements are shown below.</p>"
        )
        self.status.value = (
            "<h3>"
            + escape(summary["label"])
            + "</h3><p>Current evidence and historical qualification are separate. Synthetic or mixed history remains Practice only.</p>"
        )
        if s.plan:
            placements = "; ".join(
                escape(vm) + " → " + escape(str(host))
                for vm, host in s.positions.items()
            )
            self.placement.value = (
                '<div style="overflow-wrap:anywhere"><p>Selected: '
                + escape(s.plan["selected_host_id"])
                + "; peer: "
                + escape(s.plan["peer_host_id"])
                + "; route: "
                + escape(s.plan["route"])
                + "</p><p>Actual placement: "
                + placements
                + "</p><p>Original host boots: "
                + escape(json.dumps(s.plan["host_boots"]))
                + "</p></div>"
            )
        content = report_html(s, self.evidence_time())
        self.history.value = (
            '<div style="overflow-wrap:anywhere">'
            + content.split("<body>", 1)[-1].rsplit("</body>", 1)[0]
            + "</div>"
        )

    def active_for_save(self):
        self.check_link()
        if self.session is None:
            guidance = "Continue qualified live migration or open a saved maintenance record before saving or exporting maintenance evidence."
            if modes.practice_allowed(self):
                guidance += " For practice, choose a host maintenance example."
            raise ValueError(guidance)
        self.settled()

    def save_current(self):
        from host_maintenance_records import save_record

        self.active_for_save()
        return self.write_json(save_record, self.evidence_time())

    def export_current(self):
        from host_maintenance_records import export_html

        self.active_for_save()
        path = export_html(self.session, modes.destination(self), self.evidence_time())
        self.message.value = "<p>Exported " + escape(str(path)) + "</p>"
        return path

    def load_current(self):
        self.clear_preview()
        from host_maintenance_records import load_record

        self.settled(exclude="import")
        path = Path(self.import_path.value).absolute()
        result = load_record(
            path,
            self.clock(),
            (
                "administrator"
                if self.practice_at is not None and not hasattr(self, "session_mode")
                else self.origin.value
            ),
        )
        modes.check_record(self, result, path)
        if isinstance(result, dict):
            self.show_preview(result, path)
        else:
            self.install(result)
            self.last_json = path
            self.message.value = "<p>Reopened the saved maintenance record. Review the host return and guest history before collecting current evidence.</p>"

    def continue_history(self, practice=False):
        from live_migration_records import validate_payload
        from host_maintenance_model import HostMaintenanceSession

        self.settled()
        require(
            self.preview and self.preview["data"].get("schema") == 7,
            "Select a qualified schema7 historical preview.",
        )
        data = self.preview["data"]
        now = self.clock()
        if practice:
            modes.require_practice(self)
            require(
                wholly_synthetic(data),
                "Practice on saved timeline requires wholly synthetic history.",
            )
            events = data["live_migration"]["events"]
            require(events, "The saved migration has no recorded timeline.")
            now = stamp(events[-1]["at"])
        seed = validate_payload(data, now)
        candidate = HostMaintenanceSession.from_migration(
            seed,
            now,
            retained=self.retained + ([self.session] if self.session else []),
        )
        if practice:
            modes.require_practice(self)
            require(
                candidate.she_guide,
                "This practice timeline requires the SHE handoff with both VMs on host01.",
            )
        self.install(candidate, practice_at=now if practice else None)
        self.message.value = "<p>Continued the saved migration. In Select host, verify the maintenance host, peer and current VM placement.</p>"


class PoCWorkbook(MigrationWorkbook):
    def __init__(self, session_dir):
        super().__init__(session_dir)
        self.hm = HostMaintenanceWorkbook(session_dir, self.lm)
        self.tabs.children = (*self.tabs.children, self.hm.view)
        self.tabs.set_title(6, "Host maintenance")


def build_notebook(session_dir):
    return PoCWorkbook(session_dir)
