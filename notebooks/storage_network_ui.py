"""Customer-run storage/network evidence forms; all native actions remain external."""

from copy import copy, deepcopy
from datetime import timedelta
from html import escape
import session_mode as modes
import json
from deployment_records import report_json
from session_mode import widgets as w
import standalone_storage_network_guide as guide
from deployment_ui import PoCWorkbook as DeploymentWorkbook
from preparation_catalog import specs
from preparation_model import require
from readiness_model import utcnow, stamp
from storage_network_catalog import (
    ACTIONS,
    CHECKS,
    P04_KEYS,
    HOSTS,
    LABELS,
    FIELDS,
    STORAGE,
    NETWORK,
    PROFILE,
    MAPPING,
    QUALIFICATION,
    ORIGINS,
    expected,
)
from storage_network_model import StorageNetworkSession, digest
from storage_network_records import (
    validate_payload,
    load_record,
    save_record,
    export_report,
    continue_deployment,
)
from storage_network_practice import start_practice, values as practice_values

FULL = w.Layout(width="98%")


def retained_evidence_html(session, key=None, now=None):
    """Read-only retained facts; safe to inspect while unrelated drafts exist."""
    now = now or utcnow()

    def esc(value):
        return escape(str(value), quote=True)

    def facts(value):
        return (
            "<pre style='white-space:pre-wrap;overflow-wrap:anywhere'>"
            + esc(report_json(value, indent=2))
            + "</pre>"
        )

    def table(headers, rows):
        return (
            "<table style='width:100%;table-layout:fixed;border-collapse:collapse'><tr>"
            + "".join(
                "<th style='text-align:left;padding:.4em'>" + esc(h) + "</th>"
                for h in headers
            )
            + "</tr>"
            + "".join(
                "<tr>"
                + "".join(
                    "<td style='vertical-align:top;border:1px solid #aaa;padding:.4em;overflow-wrap:anywhere'>"
                    + esc(v)
                    + "</td>"
                    for v in row
                )
                + "</tr>"
                for row in rows
            )
            + "</table>"
        )

    observations = [
        (k, o) for k, o in session.observations.items() if key is None or k == key
    ]
    rendered = "<h3>Retained evidence — read only</h3><p>Original collection times and IDs below never change when you edit a new recheck. Copy observation IDs for issue rechecks. Unsaved form values are not retained evidence.</p>"
    rendered += table(
        [
            "Check / observation ID",
            "Collected / supplied",
            "Origin / stored outcome",
            "Current assessment",
        ],
        [
            (
                k + " / " + o["id"],
                o["observed_at"] + " / " + o["at"],
                o["origin"] + " / " + o["outcome"],
                " — ".join(session.result(k, now)),
            )
            for k, o in observations
        ],
    )
    for k, o in observations:
        rendered += (
            "<details><summary>"
            + esc(k + " retained binding, expected and observed values")
            + "</summary>"
            + facts(o)
            + "</details>"
        )
    if key is not None:
        return rendered + (
            "<p>No retained observation for this check.</p>" if not observations else ""
        )
    rendered += "<h3>Actual native outcomes and qualification</h3>" + table(
        [
            "Action / host / ID",
            "Started / ended / reported",
            "Outcome / qualification / origin",
            "Observed effects",
        ],
        [
            (
                a["action"] + " / " + a["host"] + " / " + a["id"],
                a["start"] + " / " + a["end"] + " / " + a["at"],
                a["outcome"]
                + " / "
                + ("qualified" if session.qualified(a) else "unqualified")
                + " / "
                + a["origin"],
                json.dumps(a["effects"]),
            )
            for a in session.actions.values()
        ],
    )
    for title, value in (
        ("Actual action details and historical bindings", session.actions),
        (
            "Existing-state inspections — no native action invented",
            session.existing_attempts,
        ),
        ("Prerequisite reviews", session.receipts),
        ("Issues, corrections and resolutions", session.issues),
        ("Superseded observations — original times retained", session.history),
    ):
        rendered += (
            "<details><summary>"
            + esc(title)
            + "</summary>"
            + facts(value)
            + "</details>"
        )
    rendered += "<h3>Immutable event history and origins</h3>"
    for event in session._data["storage_networking"]["events"]:
        rendered += (
            "<details><summary style='overflow-wrap:anywhere'>"
            + esc(
                str(event["sequence"])
                + " · "
                + event["kind"]
                + " · "
                + event["id"]
                + " · "
                + event["at"]
                + " · "
                + event["origin"]
            )
            + "</summary>"
            + facts(event["payload"])
            + "</details>"
        )
    return rendered


class Fields:
    """Labeled scalar/list editors with explicit untagged VLAN representation."""

    def __init__(self, schema, initial, changed):
        self.schema = schema
        self.controls = {}
        rows = []
        for name, kind in schema.items():
            value = initial.get(name)
            if kind is bool:
                control = w.Dropdown(
                    options=[
                        ("Unknown / not entered", None),
                        ("Yes", True),
                        ("No", False),
                    ],
                    value=value,
                )
            elif kind is int:
                control = w.IntText(value=value if type(value) is int else 0)
            elif kind is list:
                control = w.Textarea(value="\n".join(value or []), layout=FULL)
            else:
                control = w.Text(
                    value=(
                        "untagged"
                        if kind == "vlan" and value is None
                        else str(value) if value is not None else ""
                    ),
                    layout=FULL,
                )
            control.observe(lambda change: changed(), names="value")
            self.controls[name] = control
            label = name.replace("_", " ")
            if kind is list:
                label += " (one per line)"
            if kind == "vlan":
                label += " (untagged or 1–4094)"
            rows.append(w.VBox([w.HTML("<b>" + escape(label) + "</b>"), control]))
        self.view = w.VBox(rows)

    def value(self):
        result = {}
        for k, kind in self.schema.items():
            value = self.controls[k].value
            if kind is list:
                value = [v.strip() for v in value.splitlines() if v.strip()]
            elif kind == "vlan":
                value = None if value.strip().lower() == "untagged" else int(value)
            result[k] = value
        return result


class StorageNetworkWorkbook:
    def __init__(self, directory, deployment):
        self.directory, self.d = directory, deployment
        self.session = None
        self.historical = None
        self._dirty = set()
        self._updating = False
        self._linked_digest = None
        self._watched = set()
        self.message, self.status = w.HTML(), w.HTML()
        self.forms = w.VBox()
        self.origin = w.Dropdown(
            options=ORIGINS,
            value="administrator-supplied",
            description="Evidence origin",
        )
        self.topology = w.Dropdown(
            options=[("Standalone practice", "standalone"), ("SHE practice", "she")]
        )
        self.path = w.Text(description="Record path", layout=FULL)
        self.path.observe(self.clear_preview, names="value")
        self.example_button = self.button(
            "Start synthetic practice", self.load_practice
        )
        self.example_controls = (self.topology, self.example_button)
        self.view = w.VBox(
            [
                w.HTML(
                    "<h2>Storage and networks</h2><p>Configure VM-data storage and host-side VM networks through native OLVM tools, then supply independent observations from each host. The notebook records and evaluates evidence; it does not connect to targets.</p>"
                ),
                w.HBox(
                    [
                        self.button("Continue current deployment", self.start),
                        self.topology,
                        self.example_button,
                    ]
                ),
                self.origin,
                self.status,
                self.message,
                self.forms,
                self.path,
                w.HBox(
                    [
                        self.button("Save new record", self.save_current),
                        self.button("Export HTML", self.export_current),
                        self.button("Open / preview record", self.load_current),
                    ]
                ),
                self.button("Continue historical deployment", self.continue_history),
            ]
        )
        for upstream in (self.d.b.a.view, self.d.b.view, self.d.view):
            self.watch(upstream)
        self.refresh()

    def button(self, label, callback):
        button = w.Button(description=label, layout=w.Layout(width="250px"))

        def run(_):
            try:
                callback()
            except (ValueError, OSError, KeyError, TypeError) as exc:
                self.message.value = "<p>" + escape(str(exc)) + "</p>"

        button.on_click(run)
        return button

    def mark(self, section):
        if not self._updating:
            already_dirty = section in self._dirty
            self._dirty.add(section)
            if not already_dirty:
                self.refresh()
            elif section in ("review", "action"):
                self.update_action_guidance(
                    self.linked_pending()
                    or bool(
                        self._linked_digest
                        and self.d.session
                        and digest(self.d.session._data) != self._linked_digest
                    )
                )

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
        if (
            self.session is None
            or self.d._updating
            or self.d.b._updating
            or self.d.b.a._updating
        ):
            return
        self.d.sync_link()
        self.refresh()

    def linked_pending(self):
        return bool(
            self.d._dirty
            or (self.d.session and self.d.session.pending)
            or self.d.b._dirty
            or (self.d.b.session and self.d.b.session.pending)
            or self.d.b.a._dirty
            or self.d.b.a._cycle_dirty
            or self.d.b.a._drafts
        )

    def settled(self, section=None):
        require(
            not (self._dirty - ({section} if section else set())),
            "Record or explicitly discard other unfinished edits first.",
        )
        require(
            not self.linked_pending(), "Settle upstream A/B/deployment drafts first."
        )
        if self.session and self._linked_digest and self.d.session:
            require(
                digest(self.d.session.to_dict()) == self._linked_digest,
                "Reconcile changed deployment before continuing.",
            )

    def install(self, candidate, linked=False):
        modes.check_record(self, candidate)
        self.session = candidate
        self._linked_digest = (
            digest(self.d.session.to_dict()) if linked and self.d.session else None
        )
        self._dirty.clear()
        self.render()
        self.refresh()
        self.historical = None

    def mutate(self, section, method, *args, **kwargs):
        self.settled(section)
        require(self.session is not None, "Continue deployment or open a saved record.")
        candidate = deepcopy(self.session)
        candidate.pending = False
        result = getattr(candidate, method)(*args, **kwargs)
        # A linked SHE session starts with a validated immutable seed. Each event
        # is applied to a detached candidate and checked against the same bounds.
        # Full replay remains mandatory when importing, saving and exporting.
        if not candidate.she_nfs_rules:
            validate_payload(candidate.to_dict(), kwargs.get("now") or utcnow())
        linked = self._linked_digest is not None
        self.install(candidate, linked)
        self.message.value = "<p>Recorded " + escape(str(result or method)) + ".</p>"
        return result

    def start(self):
        self.settled()
        require(
            self.d.session is not None,
            "Create or open the current deployment record first.",
        )
        self.install(StorageNetworkSession.from_deployment(self.d.session), True)

    def load_practice(self):
        modes.require_practice(self)
        self.settled()
        # Leave room for the fixture's explicitly ordered setup actions in the past.
        s, at = start_practice(self.topology.value, utcnow() - timedelta(minutes=2))
        self.install(s)
        self.origin.value = "synthetic"
        self.message.value = "<p>Entirely synthetic practice; no customer environment has been observed.</p>"

    def reconcile(self):
        require(
            not self._dirty and not self.linked_pending(),
            "Settle all drafts before reconciliation.",
        )
        require(
            self.session is not None and self.d.session is not None,
            "Current deployment required.",
        )
        candidate = deepcopy(self.session)
        candidate.pending = False
        try:
            candidate.reconcile(self.d.session, self.origin.value)
        except ValueError as exc:
            if candidate.she_nfs_rules and str(exc).startswith(
                "Aggregate observations limit exceeded"
            ):
                raise ValueError(
                    "Aggregate observations limit exceeded (1,000). Stop before template import. "
                    "Keep the original JSON and save the renewed upstream records separately. "
                    "Review the retained history with your SC before starting a separate PoC."
                ) from exc
            raise
        self.install(candidate, True)
        self.message.value = "<p>Reconciled the linked deployment. Review the storage and network checks that need new observations.</p>"

    def refresh(self):
        if self.session is None:
            self.status.value = "<p>Continue a reviewed deployment or open saved storage and network evidence.</p>"
            return
        stale_link = bool(
            self._linked_digest
            and self.d.session
            and digest(self.d.session.to_dict()) != self._linked_digest
        )
        # Pending is an ephemeral interpretation flag, never a journal mutation.
        linked_pending = stale_link or self.linked_pending()
        self.session.pending = bool(self._dirty or linked_pending)
        self.update_action_guidance(linked_pending)
        summary = self.session.summary()
        self.status.value = (
            "<p><b>"
            + escape(summary["state"])
            + "</b> · "
            + escape(summary["provenance"])
            + "</p><ul>"
            + "".join("<li>" + escape(x) + "</li>" for x in summary["blockers"])
            + "</ul><p>Later — not verified: "
            + escape("; ".join(summary["pending"]))
            + "</p>"
        )

        if hasattr(self, "retained_view"):
            self.retained_view.value = retained_evidence_html(self.session)
        if hasattr(self, "retained_selected"):
            self.retained_selected.value = retained_evidence_html(
                self.session, self.check.value
            )

    def discard(self):
        self._dirty.clear()
        self.render()
        self.refresh()

    def input(self, label, value="", section="evidence"):
        control = w.Text(
            description=label,
            value=value,
            layout=FULL,
            style={"description_width": "180px"},
        )
        control.observe(lambda change: self.mark(section), names="value")
        return control

    def plan_template(self):
        if self.session.plan:
            p = deepcopy(self.session.plan)
            d = self.session.base
            p.update(
                topology=d.plan["topology"],
                **{k: d.choices[k] for k in ("engine_id", "dc_id", "cluster_id")},
            )
            for host in HOSTS:
                p["hosts"][host] = dict(
                    id=d.choices[host + "_id"],
                    fqdn=next(t["fqdn"] for t in d.plan["targets"] if t["id"] == host),
                )
                p["mappings"][host]["host_id"] = p["hosts"][host]["id"]
            return p
        d = self.session.base
        c = d.choices

        def blank(schema):
            return {
                k: (
                    False
                    if t is bool
                    else (
                        0
                        if t is int
                        else [] if t is list else None if t == "vlan" else ""
                    )
                )
                for k, t in schema.items()
            }

        storage = blank(STORAGE)
        r = next(r for r in d.plan["resources"] if r["id"] == "vm-data")
        storage.update(
            plan_id="vm-data-plan",
            mode="new",
            resource_id=r["id"],
            protocol=r["protocol"],
            identity=r["identity"],
            dc_id=c["dc_id"],
            operation_host="host01",
        )
        network = blank(NETWORK)
        network.update(
            plan_id="vm-network-plan",
            mode="new",
            dc_id=c["dc_id"],
            cluster_id=c["cluster_id"],
            mtu=1500,
            vm_role=True,
        )
        profile = blank(PROFILE)
        profile.update(plan_id="vm-profile-plan", mode="new")
        hosts = {
            h: dict(
                id=c[h + "_id"],
                fqdn=next(t["fqdn"] for t in d.plan["targets"] if t["id"] == h),
            )
            for h in HOSTS
        }
        mappings = {h: blank(MAPPING) for h in HOSTS}
        for h in HOSTS:
            mappings[h].update(
                host_id=hosts[h]["id"], mtu=1500, maintenance_required=True
            )
        return dict(
            topology=d.plan["topology"],
            engine_id=c["engine_id"],
            dc_id=c["dc_id"],
            cluster_id=c["cluster_id"],
            hosts=hosts,
            storage=storage,
            network=network,
            profile=profile,
            mappings=mappings,
            qualification=blank(QUALIFICATION),
        )

    def nfs_walkthrough(self):
        return (
            (
                self.session.base.plan["topology"] == "standalone"
                or self.session.she_nfs_rules
            )
            and guide.applies(self.session.base.plan)
            and (
                not self.session.plan
                or self.session.she_host_walkthrough()
                or self.session.plan["storage"]["mode"] == "new"
            )
        )

    def render(self):
        if not self.session:
            return
        selected_check = self.check.value if hasattr(self, "check") else "SN01"
        selected_panel = (
            self.accordion.selected_index if hasattr(self, "accordion") else 0
        )
        self._updating = True
        try:
            s = self.session
            template = self.plan_template()
            self.plan_fields = {}
            plan_rows = [
                w.HTML(
                    "<p>Carry forward known identities. Choose new or existing objects. Leave observed IDs empty for new objects until returned, then bind them explicitly. Protocol ownership and recovery references must be qualified.</p>"
                )
            ]
            if self.nfs_walkthrough():
                plan_rows.append(
                    w.HTML(
                        (guide.SHE_HANDOFF if s.she_nfs_rules else "")
                        + guide.ROUTE
                        + guide.plan_card(s.base.plan["topology"])
                    )
                )
            plan_rows.append(
                w.HTML(
                    "<p>Current deployment identities for explicit plan adoption:</p><pre>"
                    + escape(
                        json.dumps(
                            {
                                k: template[k]
                                for k in (
                                    "topology",
                                    "engine_id",
                                    "dc_id",
                                    "cluster_id",
                                    "hosts",
                                )
                            },
                            indent=2,
                        )
                    )
                    + "</pre><p>Recording the plan adopts these displayed bindings. Earlier plans and observations remain in history.</p>"
                )
            )
            for name, schema in (
                ("storage", STORAGE),
                ("network", NETWORK),
                ("profile", PROFILE),
                ("qualification", QUALIFICATION),
            ):
                editor = Fields(schema, template[name], lambda: self.mark("plan"))
                self.plan_fields[name] = editor
                plan_rows += [w.HTML("<h3>" + escape(name) + "</h3>"), editor.view]
            for host in HOSTS:
                editor = Fields(
                    MAPPING, template["mappings"][host], lambda: self.mark("plan")
                )
                self.plan_fields[host] = editor
                plan_rows += [w.HTML("<h3>" + host + " mapping</h3>"), editor.view]

            def save_plan():
                p = deepcopy(template)
                for name in ("storage", "network", "profile", "qualification"):
                    p[name] = self.plan_fields[name].value()
                for host in HOSTS:
                    p["mappings"][host] = self.plan_fields[host].value()
                if guide.applies(s.base.plan) and p["storage"]["mode"] == "new":
                    require(
                        guide.assignment_matches(p["storage"]),
                        "The NFS server and export must identify the VM-data export assigned in Checkpoint A.",
                    )
                self.mutate("plan", "configure", p, self.origin.value)

            plan_rows.append(self.button("Record qualified plan", save_plan))
            self.check = w.Dropdown(
                options=[(k + " · " + LABELS[k], k) for k in CHECKS]
                + [(k, k) for k in P04_KEYS],
                value=selected_check,
            )
            self.evidence_box = w.VBox()
            self.check.observe(self.select_check, names="value")
            self.render_evidence()
            action_rows = self.render_action()
            issue_rows = self.render_issues()
            if self.nfs_walkthrough():
                issue_rows.insert(0, w.HTML(guide.RECOVERY))
            self.cycle_name = self.input("Cycle name", "", "cycle")
            self.cycle_expiry = self.input("Cycle expiry", s.horizon(), "cycle")
            cycle_rows = [
                self.cycle_name,
                self.cycle_expiry,
                *([w.HTML(guide.CYCLE_TIME)] if self.nfs_walkthrough() else []),
                self.button(
                    "Begin fresh cycle",
                    lambda: self.mutate(
                        "cycle",
                        "begin_cycle",
                        self.cycle_name.value,
                        utcnow(),
                        stamp(self.cycle_expiry.value),
                        self.origin.value,
                    ),
                ),
            ]
            self.recheck_keys = w.SelectMultiple(
                options=(*CHECKS, *P04_KEYS), description="Affected checks"
            )
            self.recheck_keys.observe(
                lambda change: self.mark("recheck"), names="value"
            )
            self.changed_at = self.input("Effective change time", "", "recheck")
            self.change_reason = self.input("Reason for recheck", "", "recheck")
            cycle_rows += [
                w.HTML(
                    "<h3>Invalidate affected evidence</h3><p>Leave effective time empty if unknown. New evidence must then be collected after this notice; peer timestamps remain unchanged.</p>"
                ),
                self.recheck_keys,
                self.changed_at,
                self.change_reason,
                self.button(
                    "Require bound rechecks",
                    lambda: self.mutate(
                        "recheck",
                        "invalidate",
                        list(self.recheck_keys.value),
                        self.changed_at.value or None,
                        self.change_reason.value,
                        self.origin.value,
                    ),
                ),
            ]
            self.retained_view = w.HTML(retained_evidence_html(s), layout=FULL)
            panels = [
                w.VBox(plan_rows),
                w.VBox([self.check, self.evidence_box]),
                w.VBox(action_rows),
                w.VBox(issue_rows),
                w.VBox(cycle_rows),
                self.retained_view,
            ]
            accordion = w.Accordion(children=panels, selected_index=selected_panel)
            self.accordion = accordion
            for i, title in enumerate(
                (
                    "Plan storage and networks",
                    "Verify independent observations",
                    "Review and record native action",
                    "Issues and rechecks",
                    "Verification cycle",
                    "Retained evidence and history",
                )
            ):
                accordion.set_title(i, title)
            self.forms.children = (
                w.HBox(
                    [
                        self.button("Refresh assessment", self.refresh),
                        self.button("Reconcile deployment", self.reconcile),
                        self.button("Discard unfinished edits", self.discard),
                    ]
                ),
                accordion,
            )
        finally:
            self._updating = False

    def select_check(self, change):
        if self._updating:
            return
        if "evidence" in self._dirty:
            self._updating = True
            self.check.value = change["old"]
            self._updating = False
            self.message.value = "<p>Record or discard the current evidence draft before selecting another check.</p>"
            return
        self.render_evidence()

    def render_evidence(self):
        key = self.check.value
        s = self.session
        if s.plan is None:
            self.evidence_box.children = (
                w.HTML("<p>Record the intended plan first.</p>"),
            )
            return
        old = s.observations.get(key)
        if key in CHECKS:
            schema = s.evidence_schema(key)
        else:
            _, host, part = key.split("|")
            bkey = f'host-storage-complete|P04|{host}|{s.plan["storage"]["resource_id"]}|{part}'
            schema = {
                f.name: {"bool": bool, "int": int, "lines": list}.get(f.kind, str)
                for f in specs(s.base.plan, "host-storage-complete", host)[bkey]
            }
        initial = old["values"] if old else {}
        self.evidence_fields = Fields(schema, initial, lambda: self.mark("evidence"))
        self.observed_at = self.input("New collection time", "")
        self.reviewer = self.input("Reviewer", old["reviewer"] if old else "")
        self.rationale = self.input("Rationale", old["rationale"] if old else "")
        self.method = self.input("Observation method", old["method"] if old else "")
        self.action_reference = self.input("Related action ID", "")
        self.outcome = w.Dropdown(
            options=["UNKNOWN", "PASS", "FAIL", "BLOCKED"],
            description="Observed result",
        )
        self.outcome.observe(lambda change: self.mark("evidence"), names="value")

        def record():
            self.mutate(
                "evidence",
                "submit",
                key,
                self.evidence_fields.value(),
                self.observed_at.value,
                self.origin.value,
                self.reviewer.value,
                self.rationale.value,
                self.method.value,
                action_id=self.action_reference.value,
                outcome=self.outcome.value,
            )

        def synthetic():
            modes.require_practice(self)
            require(
                s.origins() == {"synthetic"},
                "Synthetic values are available only for synthetic-only records.",
            )
            v = practice_values(s, key, utcnow())
            self.evidence_fields = Fields(schema, v, lambda: self.mark("evidence"))
            self.evidence_values_box.children = (self.evidence_fields.view,)
            self.observed_at.value = utcnow().isoformat()
            self.reviewer.value = "Synthetic reviewer"
            self.rationale.value = "Practice only"
            self.method.value = "Synthetic supplied observation"
            self.outcome.value = "PASS"

        self.evidence_values_box = w.VBox([self.evidence_fields.view])
        expected_text = (
            expected(s.plan, key)
            if key in CHECKS
            else {
                "host": key.split("|")[1],
                "resource": s.plan["storage"]["resource_id"],
            }
        )
        self.retained_selected = w.HTML(retained_evidence_html(s, key), layout=FULL)
        self.evidence_box.children = (
            self.retained_selected,
            w.HTML(
                "<h3>New observation / recheck</h3><p>Values may be copied from retained evidence for convenience. Enter the actual new collection time and confirm each value; this draft does not renew the observation above.</p>"
            ),
            w.HTML(
                "<p>Expected binding: " + escape(json.dumps(expected_text)) + "</p>"
            ),
            *(
                [w.HTML(guide.evidence(s.base.plan, key))]
                if self.nfs_walkthrough()
                else []
            ),
            self.evidence_values_box,
            self.observed_at,
            *(
                [
                    w.HTML(
                        guide.time_help("observed")
                        + "<p>Enter the reviewer, actual collection location/method, rationale and retained action ID (if applicable). Select the actual observed result, then Record observation.</p>"
                    )
                ]
                if self.nfs_walkthrough()
                else []
            ),
            self.reviewer,
            self.rationale,
            self.method,
            self.action_reference,
            self.outcome,
            w.HBox(
                [
                    self.button("Record observation", record),
                    *(
                        [self.button("Fill synthetic fields", synthetic)]
                        if modes.practice_allowed(self)
                        else []
                    ),
                ]
            ),
        )

    def render_action(self):
        action_name = self.action.value if hasattr(self, "action") else "domain-create"
        host_name = self.host.value if hasattr(self, "host") else "host01"
        self.action = w.Dropdown(
            options=list(ACTIONS), value=action_name, description="Native action"
        )
        self.host = w.Dropdown(
            options=HOSTS, value=host_name, description="Selected host"
        )
        action_help = w.HTML()

        self.review_name = self.input("Review owner", "", "review")
        self.review_reason = self.input("Review rationale", "", "review")
        self.recovery_issue = self.input("Recovery issue event ID", "", "review")
        self.receipt = self.input("Receipt ID", "", "action")
        self.receipt_summary = w.HTML()

        def update_guidance(linked_pending):
            # Review/outcome entry alone does not alter the underlying evidence.
            session = copy(self.session)
            session.pending = bool(linked_pending or self._dirty - {"review", "action"})
            walkthrough = self.nfs_walkthrough()
            action, host = self.action.value, self.host.value
            now = utcnow()
            if walkthrough:
                gaps = (
                    [
                        "Settle the edited plan or linked evidence and refresh before acting."
                    ]
                    if session.pending
                    else session.gate(action, host, now, self.recovery_issue.value)
                )
                action_help.value = guide.review_card(session, action, host, gaps)
            else:
                gaps = []
                action_help.value = (
                    "<p>"
                    + escape(ACTIONS[action])
                    + "</p><p>Qualify exact build/state and recovery access before performing this action outside the notebook.</p>"
                )
            receipt = self.session.receipts.get(self.receipt.value)
            if not receipt:
                self.receipt_summary.value = (
                    "<p>No matching stored prerequisite review selected.</p>"
                )
                return
            matches = (receipt["action"], receipt["host"]) == (
                self.action.value,
                self.host.value,
            )
            current = (
                not walkthrough
                or (
                    not gaps
                    and receipt["base_digest"] == session.base_digest
                    and receipt["recovery_issue"] == self.recovery_issue.value
                )
            ) and session.qualified(
                dict(
                    id="prospective",
                    sequence=-1,
                    receipt_id=receipt["id"],
                    action=self.action.value,
                    host=self.host.value,
                    revision=self.session.revision,
                    start=now.isoformat(),
                )
            )
            self.receipt_summary.value = (
                "<p><b>"
                + (
                    "Selected action and host match."
                    if matches
                    else "Selection differs: capture a new prerequisite review."
                )
                + "</b> Current timing/dependency qualification: "
                + str(current)
                + ". A review records supplied prerequisites; it does not execute or authorize a target action.</p><pre>"
                + escape(
                    json.dumps(
                        {
                            k: receipt[k]
                            for k in (
                                "id",
                                "action",
                                "host",
                                "at",
                                "expiry",
                                "revision",
                                "base_digest",
                                "procedure_ref",
                                "reviewer",
                                "rationale",
                                "origin",
                            )
                        },
                        indent=2,
                    )
                )
                + "</pre>"
            )

            if matches and current and self.nfs_walkthrough():
                self.receipt_summary.value += guide.action_card(
                    action,
                    host,
                    existing_profile=session.object_exists("profile"),
                    she=session.she_host_walkthrough(),
                )

        self.update_action_guidance = update_guidance
        for control in (self.action, self.host):
            control.observe(lambda change: self.refresh(), names="value")
        initial_time = "" if self.nfs_walkthrough() else utcnow().isoformat()
        self.start_time = self.input("Actual start", initial_time, "action")
        self.end_time = self.input("Actual end", initial_time, "action")
        self.action_outcome = w.Dropdown(
            options=["unknown", "completed", "partial", "failed"],
            description="Actual outcome",
        )
        self.operator = self.input("Operator", "", "action")
        self.details = self.input("Actual outcome details", "", "action")
        self.domain_id = self.input(
            "Returned domain ID",
            self.session.plan["storage"]["domain_id"] if self.session.plan else "",
            "action",
        )
        self.network_id = self.input(
            "Returned network ID",
            self.session.plan["network"]["network_id"] if self.session.plan else "",
            "action",
        )
        self.profile_id = self.input(
            "Returned profile ID",
            self.session.plan["profile"]["profile_id"] if self.session.plan else "",
            "action",
        )
        for control in (self.action_outcome,):
            control.observe(lambda change: self.mark("action"), names="value")
        self.effect_fields = {
            k: Fields(
                dict(state=str, at="optional", reference="optional"),
                dict(state="unknown", at="", reference=""),
                lambda: self.mark("action"),
            )
            for k in ("created", "attached", "active", "network")
        }

        def review():
            if (
                self.nfs_walkthrough()
                and self.session.plan
                and self.action.value.startswith("domain-")
            ):
                require(
                    self.host.value == self.session.plan["storage"]["operation_host"],
                    "Select the storage plan’s Host to Use.",
                )
            recovery_issue = self.recovery_issue.value
            receipt = self.mutate(
                "review",
                "capture_review",
                self.action.value,
                self.host.value,
                self.review_name.value,
                self.review_reason.value,
                self.origin.value,
                recovery_issue=self.recovery_issue.value,
            )
            self._updating = True
            self.receipt.value = receipt
            self.recovery_issue.value = recovery_issue
            self._updating = False
            self.refresh()

        def action():
            self.mutate(
                "action",
                "record_action",
                self.action.value,
                self.host.value,
                self.receipt.value,
                self.start_time.value,
                self.end_time.value,
                self.action_outcome.value,
                {k: f.value() for k, f in self.effect_fields.items()},
                self.operator.value,
                self.details.value,
                self.origin.value,
                domain_id=self.domain_id.value,
                network_id=self.network_id.value,
                profile_id=self.profile_id.value,
            )

        self.existing_ref = self.input("Existing-state qualification", "", "existing")
        self.existing_reason = self.input("Existing-state rationale", "", "existing")
        rows = [
            self.action,
            self.host,
            action_help,
            self.review_name,
            self.review_reason,
            self.recovery_issue,
            self.button("Capture prerequisite review", review),
            self.receipt,
            self.receipt_summary,
            self.start_time,
            self.end_time,
            *([w.HTML(guide.time_help("action"))] if self.nfs_walkthrough() else []),
            self.action_outcome,
            self.operator,
            self.details,
            self.domain_id,
            self.network_id,
            self.profile_id,
        ]
        for k, f in self.effect_fields.items():
            rows += [w.HTML("<h4>Observed " + k + " effect</h4>"), f.view]
        rows += [
            self.button("Record actual native outcome", action),
            w.HTML(
                "<h3>Existing-state continuation</h3><p>Collect fresh SN01 and both hosts’ P04 observations first. This route records verified existing state, without inventing an earlier native action.</p>"
            ),
            self.existing_ref,
            self.existing_reason,
            self.button(
                "Evaluate existing state",
                lambda: self.mutate(
                    "existing",
                    "existing_state",
                    self.existing_ref.value,
                    self.existing_reason.value,
                    self.origin.value,
                ),
            ),
        ]
        return rows

    def render_issues(self):
        self.issue_keys = w.SelectMultiple(
            options=(*CHECKS, *P04_KEYS), description="Affected checks"
        )
        self.issue_expected = self.input("Expected condition", "", "issue-create")
        self.issue_observed = self.input("Observed condition", "", "issue-create")
        self.issue_impact = self.input("Impact", "", "issue-create")
        self.issue_owner = self.input("Owner", "", "issue-create")
        self.issue_id = self.input("Correction issue ID", "", "issue-correct")
        correction_time = "" if self.nfs_walkthrough() else utcnow().isoformat()
        self.correction_start = self.input(
            "Correction start", correction_time, "issue-correct"
        )
        self.correction_end = self.input(
            "Correction end", correction_time, "issue-correct"
        )
        self.correction_outcome = w.Dropdown(
            options=["unknown", "completed", "partial", "failed"],
            description="Correction result",
        )
        self.correction_details = self.input("Correction details", "", "issue-correct")
        self.correction_action = self.input(
            "Recovery native action ID", "", "issue-correct"
        )
        self.issue_keys.observe(lambda change: self.mark("issue-create"), names="value")
        self.correction_outcome.observe(
            lambda change: self.mark("issue-correct"), names="value"
        )
        self.resolution_issue_id = self.input(
            "Resolution issue ID", "", "issue-resolve"
        )
        self.resolution_rationale = self.input(
            "Resolution rationale", "", "issue-resolve"
        )
        self.recheck_refs = self.input(
            "Recheck IDs (comma separated)", "", "issue-resolve"
        )
        return [
            w.HTML(
                "<pre>" + escape(json.dumps(self.session.issues, indent=2)) + "</pre>"
            ),
            self.issue_keys,
            self.issue_expected,
            self.issue_observed,
            self.issue_impact,
            self.issue_owner,
            self.button(
                "Open bound issue",
                lambda: self.mutate(
                    "issue-create",
                    "record_issue",
                    list(self.issue_keys.value),
                    self.issue_expected.value,
                    self.issue_observed.value,
                    self.issue_impact.value,
                    self.issue_owner.value,
                    self.origin.value,
                ),
            ),
            self.issue_id,
            self.correction_start,
            self.correction_end,
            *(
                [w.HTML(guide.time_help("correction"))]
                if self.nfs_walkthrough()
                else []
            ),
            self.correction_outcome,
            self.correction_details,
            self.correction_action,
            self.button(
                "Record correction attempt",
                lambda: self.mutate(
                    "issue-correct",
                    "correct",
                    self.issue_id.value,
                    self.correction_start.value,
                    self.correction_end.value,
                    self.correction_outcome.value,
                    self.correction_details.value,
                    self.origin.value,
                    action_id=self.correction_action.value,
                ),
            ),
            self.resolution_issue_id,
            self.resolution_rationale,
            self.recheck_refs,
            self.button(
                "Resolve with fresh rechecks",
                lambda: self.mutate(
                    "issue-resolve",
                    "resolve",
                    self.resolution_issue_id.value,
                    [
                        x.strip()
                        for x in self.recheck_refs.value.split(",")
                        if x.strip()
                    ],
                    self.resolution_rationale.value,
                    self.origin.value,
                ),
            ),
        ]

    def save_current(self):
        self.settled()
        require(self.session is not None, "No active record.")
        self.path.value = str(save_record(self.session, modes.destination(self)))
        self.message.value = "<p>Saved " + escape(self.path.value) + "</p>"

    def export_current(self):
        self.settled()
        require(self.session is not None, "No active record.")
        self.path.value = str(export_report(self.session, modes.destination(self)))
        self.message.value = "<p>Exported " + escape(self.path.value) + "</p>"

    def clear_preview(self, _=None):
        if self.historical is not None:
            self.historical = None
            self.message.value = "Open the JSON at the current path to preview it."

    def load_current(self):
        self.clear_preview()
        # Parse first, so malformed import never destroys a draft or active object.
        candidate = load_record(self.path.value, origin=self.origin.value)
        modes.check_record(self, candidate, self.path.value)
        if isinstance(candidate, dict):
            self.historical = candidate
            self.message.value = (
                "<p>" + escape(candidate["label"]) + "; active work preserved.</p>"
            )
            return
        self.settled()
        self.restore_linked(candidate)
        renewal = ""
        upstream = candidate.base
        now = utcnow()
        if self._linked_digest and any(
            not cycle["expiry"] or now >= stamp(cycle["expiry"])
            for cycle in (upstream.cycle, upstream.b.cycle)
        ):
            renewal = (
                "The saved upstream window needs renewal. In Checkpoint A, use "
                "<b>Apply verification cycle</b> and record current readiness readings. "
                "In Checkpoint B, use <b>Refresh current A dependencies</b>, "
                "<b>Apply new verification cycle</b>, and verify each host. "
                "In Deploy and verify, use <b>Reconcile preparation</b>, "
                "<b>Begin fresh observation cycle</b>, and record current deployment readings. "
                "Return here and click <b>Reconcile deployment</b>. "
            )
        self.message.value = (
            "<p>Reopened <code>"
            + escape(self.path.value)
            + "</code>. "
            + renewal
            + "Click <b>Begin fresh cycle</b> and collect current storage and network observations. "
            "Your original actions and evidence are preserved.</p>"
        )

    def restore_linked(self, candidate):
        modes.check_record(self, candidate)
        linked = candidate.she_nfs_rules or (
            candidate.base.plan["topology"] == "standalone"
            and guide.applies(candidate.base.plan)
        )
        if linked:
            self.d.guard_linked_drafts()
            self.d.commit(deepcopy(candidate.base), restore_links=True)
        self.install(candidate, linked=linked)

    def continue_history(self):
        self.settled()
        require(
            self.historical and self.historical["data"]["schema"] == 4,
            "Only an explicit schema4 deployment preview can seed this extension.",
        )
        self.restore_linked(continue_deployment(self.historical["data"]))
        self.message.value = "<p>Continued the saved deployment. Open Checkpoint B for VM-data preparation.</p>"


class PoCWorkbook(DeploymentWorkbook):
    def __init__(self, session_dir):
        super().__init__(session_dir)
        self.sn = StorageNetworkWorkbook(session_dir, self.d)
        self.tabs.children = (*self.tabs.children, self.sn.view)
        self.tabs.set_title(3, "Storage and networks")
