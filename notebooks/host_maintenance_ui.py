"""Six guided maintenance stages; all native actions remain administrator-run."""

from copy import deepcopy
from datetime import timedelta
from html import escape
import json
from deployment_records import report_json
from pathlib import Path
import ipywidgets as w
from preparation_model import require, identifier
from readiness_model import utcnow
from storage_network_model import digest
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


class HostMaintenanceWorkbook(LiveMigrationWorkbook):
    """Compose the prior workbook while preserving independent transaction drafts."""

    def __init__(self, directory, migration, clock=utcnow):
        self.directory = Path(directory)
        self.lm = migration
        self.clock = clock
        self.session = self.preview = self.linked_digest = None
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
                        self.button(
                            "Standalone practice", lambda: self.practice("standalone")
                        ),
                        self.button("SHE practice", lambda: self.practice("she")),
                    ]
                ),
                self.origin,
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
        if not self.standalone:
            return False
        host01, host02 = self.session.seed.plan["context"]["host_ids"]
        plan = self.session.plan
        return self.session.seed.placement == host02 and (
            not plan
            or (
                plan["route"] == "already-clear"
                and plan["selected_host_id"] == host01
                and plan["peer_host_id"] == host02
            )
        )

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
        require(not self.linked_pending(), "Settle linked upstream drafts first.")
        if self.linked_digest and self.lm and self.lm.session:
            require(
                digest(self.lm.session.to_dict()) == self.linked_digest,
                "Linked immutable migration record changed. Review its lineage before maintenance.",
            )

    def install(self, session, linked=False):
        known = self.retained + ([self.session.to_dict()] if self.session else [])
        session.retain_attempt_history(known)
        require(
            not session.retained_attempts,
            "This record omits retained maintenance attempt history. Reopen the original record.",
        )
        if self.session:
            self.retained.append(self.session.to_dict())
        self.session, self.preview = session, None
        self.forms = {}
        self.dirty.clear()
        session.pending = False
        self.linked_digest = digest(self.lm.session.to_dict()) if linked else None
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
            self.status.value = "<p>Continue qualified live migration or choose a labeled practice scenario before recording, saving or exporting maintenance evidence.</p>"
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
        from host_maintenance_catalog import PAYLOADS, VALUES

        s, check = self.session, self.selector.value
        group = "observe/" + check
        payload = initial(PAYLOADS["observe"])
        payload.update(
            check=check,
            subject_ref=s.ref(s.owner),
            plan_ref=s.plan_ref or s.ref(s.owner),
            cycle_ref=s.cycle_ref or s.ref(s.owner),
            values=initial(VALUES[check]),
            evidence_refs=[""],
        )
        if self.clear_route:
            endpoints = s.template.plan["guest"]["endpoints"]
            endpoint = self.endpoint.value or next(
                (ep["id"] for ep in endpoints if ep["required"]), ""
            )
            guide.bind_observation(s, payload, endpoint)
        value_schema = deepcopy(VALUES[check])
        if check == "HM01":
            value_schema.pop("seed_certificate")
            value_schema.pop("upstream_ref")
        schema = deepcopy(PAYLOADS["observe"])
        schema["values"] = nullable(value_schema)
        self.observation_box.children = (
            *((w.HTML(guide.observation(check)),) if self.clear_route else ()),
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
        s, action, now = self.session, self.action_selector.value, self.clock()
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
        s, action, now = self.session, self.action_selector.value, self.clock()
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
                }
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
        ref = candidate.append(kind, payload, self.origin.value, self.clock())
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
        candidate = deepcopy(self.session)
        candidate.pending = False
        candidate.append("upstream-refresh", payload, self.origin.value, self.clock())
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
        summary = s.summary(self.clock())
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
        content = report_html(s, self.clock())
        self.history.value = (
            '<div style="overflow-wrap:anywhere">'
            + content.split("<body>", 1)[-1].rsplit("</body>", 1)[0]
            + "</div>"
        )

    def active_for_save(self):
        require(
            self.session is not None,
            "Continue qualified live migration or choose a practice scenario before saving or exporting maintenance evidence.",
        )
        self.settled()
        self.check_link()

    def save_current(self):
        from host_maintenance_records import save_record

        self.active_for_save()
        path = save_record(self.session, self.directory, self.clock())
        self.message.value = "<p>Saved " + escape(str(path)) + "</p>"
        return path

    def export_current(self):
        from host_maintenance_records import export_html

        self.active_for_save()
        path = export_html(self.session, self.directory, self.clock())
        self.message.value = "<p>Exported " + escape(str(path)) + "</p>"
        return path

    def load_current(self):
        from host_maintenance_records import load_record

        self.settled(exclude="import")
        result = load_record(
            Path(self.import_path.value), self.clock(), self.origin.value
        )
        if isinstance(result, dict):
            self.preview = result
            self.dirty.discard("import")
            if self.session:
                self.session.pending = bool(self.dirty)
            self.message.value = (
                "<p>"
                + escape(result["label"])
                + ". Read-only historical preview.</p><details><summary>Historical record contents</summary><pre style='white-space:pre-wrap;overflow-wrap:anywhere'>"
                + escape(report_json(result["data"], indent=2))
                + "</pre></details>"
            )
        else:
            self.install(result)

    def continue_history(self):
        from live_migration_records import validate_payload
        from host_maintenance_model import HostMaintenanceSession

        self.settled()
        require(
            self.preview and self.preview["data"].get("schema") == 7,
            "Select a qualified schema7 historical preview.",
        )
        seed = validate_payload(self.preview["data"], self.clock())
        candidate = HostMaintenanceSession.from_migration(
            seed,
            self.clock(),
            retained=self.retained + ([self.session] if self.session else []),
        )
        self.install(candidate)


class PoCWorkbook(MigrationWorkbook):
    def __init__(self, session_dir):
        super().__init__(session_dir)
        self.hm = HostMaintenanceWorkbook(session_dir, self.lm)
        self.tabs.children = (*self.tabs.children, self.hm.view)
        self.tabs.set_title(6, "Host maintenance")


def build_notebook(session_dir):
    return PoCWorkbook(session_dir)
