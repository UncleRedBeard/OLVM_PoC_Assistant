"""One explicit session mode for all seven interactive stages."""

from html import escape
from pathlib import Path

from host_maintenance_ui import PoCWorkbook
from host_maintenance_records import read_payload
from preparation_model import require
from practice_runs import (
    PROFILES,
    SCENARIOS,
    STAGES,
    Profile,
    delivery_deadline,
    install_generated,
    prepare_delivery,
    repeat_profile,
    verify_same_profile,
)
from readiness_model import Session, utcnow
from session_mode import SessionMode, panels, widgets as w

# Keep long evidence inside the stage. Large jumps in the outer cell's
# height can put the active notebook cell outside JupyterLab's rendered window.
# Give each stage its own scroll position, so changing tabs at the foot of
# a report doesn't land at the foot of the next stage. Keep the tab bar visible.
TAB_STYLE = """
<style>
.olvm-workbook > .widget-tab > .widget-tab-contents > .widget-vbox {
    height: 100%;
    overflow: auto;
}
.olvm-workbook > .widget-tab > .widget-tab-contents > .widget-vbox > * {
    flex-shrink: 0;
}
.olvm-workbook .jupyter-widget-tab > .lm-TabBar {
    flex-shrink: 0;
}
.olvm-workbook .jupyter-widget-tab > .lm-TabBar .lm-TabBar-tab {
    flex: 1 1 auto;
    max-width: none;
    min-width: 0;
    padding: 3px 6px;
}
.olvm-workbook .jupyter-widget-tab > .lm-TabBar .lm-TabBar-tabLabel {
    white-space: normal;
    overflow-wrap: anywhere;
    line-height: 1.35;
}
</style>
"""


def picker(label, choices):
    return w.Dropdown(
        description=label,
        options=[(text, key) for key, text in choices.items()],
        style={"description_width": "initial"},
        layout=w.Layout(width="98%"),
    )


def button(label):
    return w.Button(description=label, layout=w.Layout(width="max-content"))


def reopen(book, path, mode):
    """Read once and use the normal historical readers with the session's origin."""
    import preparation_records, deployment_records, storage_network_records
    import template_vm_records, live_migration_records, host_maintenance_records

    data = read_payload(path)
    require(
        isinstance(data, dict)
        and type(data.get("schema")) is int
        and data["schema"] in STAGES,
        "Choose a Companion JSON from Checkpoint A or later. Use Checkpoint B to preview schema 1.",
    )
    mode.check(data, path)
    stage = data["schema"]
    panel = panels(book)[stage - 2]
    now = utcnow()
    if stage == 2:
        book.a.show_saved_session(Session.from_dict(data, now))
    elif stage == 3:
        book.b.commit_candidate(preparation_records.from_dict(data, now))
    else:
        reader = (
            deployment_records,
            storage_network_records,
            template_vm_records,
            live_migration_records,
            host_maintenance_records,
        )[stage - 4]
        candidate = reader.from_dict(data, now, panel.origin.value)
        if isinstance(candidate, dict):
            panel.show_preview(candidate, path)
        elif stage == 4:
            panel.commit(candidate, restore_links=True)
        elif stage == 5:
            panel.restore_linked(candidate)
        else:
            panel.install(candidate)
            if stage >= 7:
                panel.last_json = path
    book.tabs.selected_index = stage - 2
    return stage, bool(getattr(panel, "preview", None))


class Companion:
    """Keep the mode fixed for the kernel and prior practice runs available in memory."""

    def __init__(self, notebooks):
        self.notebooks = Path(notebooks).resolve(strict=True)
        self.book = self.mode = None
        self.runs = []
        self.message = w.HTML()
        self.practice = button("Practice")
        self.practice.button_style = "primary"
        self.customer = button("Customer deployment")
        self.folder = w.Text(
            description="Records folder",
            placeholder="Absolute path on the kernel computer",
            style={"description_width": "initial"},
            layout=w.Layout(width="98%"),
        )
        self.approved = w.Checkbox(
            description="I have approval to use this folder for customer records.",
            indent=False,
            layout=w.Layout(width="98%"),
        )
        self.folder.observe(
            lambda _: setattr(self.approved, "value", False), names="value"
        )
        self.view = w.VBox(
            [
                w.HTML(
                    "<h3>Choose how to work</h3><b>Practice</b> uses fictional readings. Use it for workshops and rehearsals."
                ),
                self.practice,
                w.HTML(
                    "<b>Customer deployment</b> requires your observations and reviews. Choose an existing approved folder outside this project before starting. Check access on the kernel computer, especially on a shared server. A path alone cannot verify authorization or isolation."
                ),
                self.folder,
                self.approved,
                self.customer,
                self.message,
            ]
        )
        self.practice.on_click(lambda _: self.perform(self.start, True))
        self.customer.on_click(lambda _: self.perform(self.start, False))

    def perform(self, action, *args):
        if action == self.start:
            self.message.value = (
                "<p>Opening the workbook. If the kernel is idle and this chooser "
                "is still here, click the same button again to show your session.</p>"
            )
        else:
            self.message.value = "<p>Checking the record and its dependencies. Later stages may take a few minutes.</p>"
        try:
            action(*args)
        except (
            ValueError,
            OSError,
            RuntimeError,
            KeyError,
            TypeError,
            AttributeError,
            IndexError,
            OverflowError,
        ) as exc:
            self.message.value = (
                "<p><b>Stopped.</b> " + escape(str(exc)) + " Current work kept.</p>"
            )

    def workbook(self, mode):
        book = PoCWorkbook(mode.directory)
        mode.bind(book)
        book.tabs.layout.height = "clamp(24rem, 72vh, 60rem)"
        for panel in panels(book):
            if not panel.origin.style.description_width:
                panel.origin.style.description_width = "initial"
        return book

    def start(self, practice):
        if self.mode is not None:
            require(
                self.mode.practice == practice,
                "Save your work and restart the kernel to change modes.",
            )
            # A second click can arrive while the client still shows the
            # chooser. Re-send the existing display without replacing any run.
            self.view.send_state("children")
            self.message.value = (
                "Your work is unchanged. If the chooser is still visible in JupyterLab, "
                "save any notebook edits, reload the page and rerun the startup cell "
                "in the same kernel. Keep the kernel running to preserve unsaved runs."
            )
            return
        mode = (
            SessionMode.rehearsal(self.notebooks)
            if practice
            else SessionMode.customer(
                self.notebooks, self.folder.value, self.approved.value
            )
        )
        chooser = self.view.children
        with w.attempt() as keep:
            try:
                self._launch(mode)
            except BaseException:
                # Trait observers can fail after applying a change. Discard
                # only this unpublished first run and leave the chooser usable.
                self.mode = self.book = None
                self.runs.clear()
                self.area = None
                self.view.children = chooser
                raise
            keep()

    def _launch(self, mode):
        practice = mode.practice
        label = (
            "Practice only · synthetic readings"
            if practice
            else "Customer deployment · administrator observations"
        )
        header = w.HTML(
            TAB_STYLE
            + f"<h3>{label}</h3>JSON and HTML go to <code>{escape(str(mode.directory))}</code>. "
            + "Save each record before restarting the kernel to switch modes. "
            + "Scroll inside each tab to reach all steps."
        )
        self.path = w.Text(
            description="Saved JSON",
            placeholder="Path on the kernel computer",
            style={"description_width": "initial"},
            layout=w.Layout(width="98%"),
        )
        self.resume = button(
            "Resume saved practice" if practice else "Open customer record"
        )
        self.resume.on_click(lambda _: self.perform(self.open_record))
        self.area = w.VBox().add_class("olvm-workbook")
        tools = self.practice_tools() if practice else []
        # Register the launcher's own controls before the much larger workbook.
        book = self.workbook(mode)
        self.mode = mode
        self.activate(book, "Blank plan")
        self.view.children = (
            header,
            *tools,
            self.path,
            self.resume,
            self.message,
            self.area,
        )
        self.message.value = (
            "Choose a topology in Checkpoint A to enter a plan by hand."
        )

    def practice_tools(self):
        self.topology = picker(
            "Deployment",
            {
                "": "Choose a deployment",
                "standalone": "Three-node standalone",
                "she": "Two-node SHE",
            },
        )
        self.profile = picker("Profile", PROFILES)
        self.stage = picker("Start with results through", STAGES)
        self.scenario = picker("Exercise", SCENARIOS)
        self.source = picker(
            "Guest starts on",
            {
                "default": "Workshop default · standalone host01, SHE host02",
                0: "host01",
                1: "host02",
            },
        )
        self.route = picker(
            "Maintenance",
            {
                "already-clear": "Already clear",
                "manual": "Manual evacuation",
                "automatic": "Automatic evacuation",
            },
        )
        self.engine = w.Checkbox(
            description="SHE Manager starts on the host entering maintenance",
            indent=False,
            layout=w.Layout(width="98%"),
        )

        def visibility(_):
            self.source.layout.display = "" if self.stage.value >= 6 else "none"
            self.route.layout.display = "" if self.stage.value == 8 else "none"
            self.engine.layout.display = (
                "" if self.stage.value == 8 and self.topology.value == "she" else "none"
            )
            self.scenario.layout.display = "" if self.stage.value == 2 else "none"

        self.stage.observe(visibility, names="value")
        self.topology.observe(visibility, names="value")
        visibility(None)
        self.generate = button("New practice")
        self.generate.button_style = "primary"
        self.repeat = button("Repeat this profile")
        self.blank = button("New blank plan")
        self.generate.on_click(lambda _: self.perform(self.fresh, False))
        self.repeat.on_click(lambda _: self.perform(self.fresh, True))
        self.blank.on_click(lambda _: self.perform(self.new_blank))
        self.previous = picker("Run in this kernel", {})
        self.previous.observe(self.restore, names="value")
        return [
            w.HTML(
                "<b>New practice</b> evaluates fresh synthetic readings through the selected stage. No commands run on a host. Missing and failed exercises and OL9 cover A only. FC and iSCSI cover A through deployment. Select NFS for the full route. Generated NFS examples use verified existing storage. For domain creation, follow the manual steps."
            ),
            self.topology,
            self.profile,
            self.stage,
            self.scenario,
            self.source,
            self.route,
            self.engine,
            w.HBox(
                [self.generate, self.blank, self.repeat],
                layout=w.Layout(flex_flow="row wrap"),
            ),
            w.HTML(
                "Repeat creates fresh readings through the furthest stage of a supported generated exercise. To revisit workshop or custom records, use Resume saved practice. Resume keeps the history and checks its age. Unsaved runs last only until kernel restart. "
                "<p>JupyterLab may hide <code>.poc-sessions</code>. In Host maintenance, "
                "scroll back to the top of the tab after each save or export and copy the full path. "
                "Use the JSON path below to resume. For local practice, open the HTML path in your browser on the kernel computer.</p>"
            ),
            self.previous,
        ]

    def activate(self, book, label):
        if not self.mode.practice:
            self.book = book
            self.area.children = (book.view,)
            return

        # Observers can fail after changing a trait. Publish the run only
        # once both the selector and the display accept the new workbook.
        index = len(self.runs)
        options, selected = self.previous.options, self.previous.value
        children = self.area.children
        self.previous.unobserve(self.restore, names="value")
        try:
            self.previous.options = (*options, (f"{index+1} · {label}", index))
            self.previous.value = index
            self.area.children = (book.view,)
        except Exception:
            self.previous.options = options
            self.previous.value = selected
            self.area.children = children
            raise
        finally:
            self.previous.observe(self.restore, names="value")
        self.runs.append(book)
        self.book = book

    def restore(self, change):
        index = change["new"]
        if index is not None and self.book is not self.runs[index]:
            self.book = self.runs[index]
            self.area.children = (self.book.view,)
            self.message.value = (
                "Back in the selected run. Its data and drafts are unchanged."
            )

    def settled(self):
        for panel in panels(self.book):
            require(
                not any(
                    getattr(panel, key, False)
                    for key in ("_dirty", "dirty", "_drafts", "_cycle_dirty")
                ),
                "Finish recording or discard pending edits in the active run first.",
            )

    def new_blank(self):
        require(self.mode.practice, "Choose Practice first.")
        self.settled()
        self.activate(self.workbook(self.mode), "Blank plan")
        self.message.value = "Choose the topology in Checkpoint A."

    def fresh(self, repeating):
        require(self.mode.practice, "Generation is available only in Practice.")
        self.settled()
        if repeating:
            profile, prior = repeat_profile(self.book)
        else:
            profile = Profile(
                self.topology.value,
                self.stage.value,
                self.profile.value,
                self.scenario.value if self.stage.value == 2 else "complete",
                None if self.source.value == "default" else self.source.value,
                self.route.value,
                self.topology.value == "she"
                and self.stage.value == 8
                and self.engine.value,
            )
        started = utcnow()
        generated = profile.build(started)
        if repeating:
            verify_same_profile(prior, profile, generated)

        # Replay and rendering still consume real evidence time. If a slow
        # render crosses expiry, retry once from the untouched new journal.
        for _ in range(2):
            if self._deliver_practice(profile, generated, started):
                return
        raise ValueError(
            "Practice readings expired while opening the tabs. "
            "Retry when the kernel is less busy or choose an earlier stage."
        )

    def _deliver_practice(self, profile, generated, started):
        """Keep a candidate only if it reaches the display before expiry."""
        with w.attempt() as keep:
            book = self.workbook(self.mode)
            session = prepare_delivery(generated, started, utcnow())
            install_generated(book, profile.stage, session)
            summary = session.summary(utcnow())
            if utcnow() >= delivery_deadline(book, profile.stage):
                return False
            description = profile.description()
            state = escape(summary["state"])
            self.activate(book, description)
            keep()
        self.message.value = f"<b>Fresh practice only.</b> {escape(description)}. {state}. Review the selected tab for individual results."
        return True

    def open_record(self):
        self.settled()
        if not self.mode.practice:
            require(
                not self.book.a.session.plan["topology"]
                and all(panel.session is None for panel in panels(self.book)[1:]),
                "Keep your active customer record. Use its own tab or save and restart to open a different record.",
            )
        require(self.path.value.strip(), "Enter the saved JSON path first.")
        path = Path(self.path.value).absolute()
        book = self.workbook(self.mode)
        stage, preview = reopen(book, path, self.mode)
        self.activate(book, "Reopened · " + STAGES[stage] + " · " + path.name)
        if preview:
            self.message.value = "This JSON is at its limit. Keep the original and read the preview in the selected tab."
            return
        self.message.value = f"Reopened {escape(STAGES[stage])}. Treat the saved results as history. Review current blockers and begin a new cycle where required."
