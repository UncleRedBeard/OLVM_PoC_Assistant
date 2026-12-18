"""Workbook-wide evidence and file policy for the interactive Companion.

The model readers keep their original formats. A session boundary protects normal
notebook operations, not arbitrary Python execution or a shared OS account.
"""

from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path

import ipywidgets

from preparation_model import require
from preparation_records import safe_path
from storage_network_model import all_origins

ADMIN = ("administrator", "administrator-supplied")
SYNTHETIC = "synthetic"


class _WorkbookWidgets:
    """Own only the controls built by the Companion for a pending attempt.

    Rebuilding forms can detach controls before the workbook is ready. Capture
    them at construction, without changing ipywidgets' kernel-wide hooks.
    """

    def __init__(self):
        self._pending = ContextVar("pending_workbook", default=None)

    @contextmanager
    def attempt(self):
        with ExitStack() as cleanup:
            token = self._pending.set((cleanup, {}))
            try:
                yield cleanup.pop_all
            finally:
                self._pending.reset(token)

    def __getattr__(self, name):
        constructor = getattr(ipywidgets, name)
        pending = self._pending.get()
        if pending is None:
            return constructor
        cleanup, styles = pending

        def create(*args, **kwargs):
            # Every implicit style opens a separate widget channel. During
            # launch a burst of hundreds can leave the browser missing models.
            # Only reuse defaults we never mutate, within this attempt. Layouts
            # (visibility), custom styles and controls remain independent.
            share = name in ("HTML", "Button") and "style" not in kwargs
            if share and name in styles:
                kwargs["style"] = styles[name]
            control = constructor(*args, **kwargs)
            if share:
                styles[name] = control.style
            # Implicit styles and layouts have their own comms. Explicit
            # instances are shared, or registered by their own constructor.
            for key in ("layout", "style"):
                part = getattr(control, key, None)
                if isinstance(part, ipywidgets.Widget) and part is not kwargs.get(key):
                    cleanup.callback(part.close)
            cleanup.callback(control.close)
            return control

        return create


widgets = _WorkbookWidgets()


def origins(record):
    """Include archived observations, nested upstream snapshots and both admin spellings."""
    if isinstance(record, dict):
        data = record
    else:
        data = record.to_dict()
    return all_origins(data, (*ADMIN, SYNTHETIC))


def panels(book):
    return book.a, book.b, book.d, book.sn, book.tv, book.lm, book.hm


def outside_project(folder, root):
    # resolve() can retain alternate spelling on a case-insensitive volume.
    # Check ancestry by filesystem identity, including the selected folder itself.
    return not folder.is_relative_to(root) and not any(
        ancestor.samefile(root) for ancestor in (folder, *folder.parents)
    )


@dataclass(frozen=True)
class SessionMode:
    root: Path
    directory: Path
    practice: bool
    identity: tuple | None = None

    @classmethod
    def rehearsal(cls, notebooks):
        return cls(notebooks.parent, safe_path(notebooks / ".poc-sessions"), True)

    @classmethod
    def customer(cls, notebooks, location, approved):
        require(
            approved, "Confirm that this location is approved for customer records."
        )
        path = Path(location)
        require(
            path.is_absolute(), "Enter an absolute path to an existing approved folder."
        )
        folder = path.resolve(strict=True)
        root = notebooks.parent
        require(
            folder.is_dir() and outside_project(folder, root),
            "Choose an existing approved folder outside the Companion project.",
        )
        info = folder.stat()
        return cls(root, folder, False, (info.st_dev, info.st_ino))

    def check_folder(self, path):
        require(
            safe_path(path) == self.directory,
            "The record destination changed. Keep the current session and restore the original folder.",
        )
        if not self.practice:
            folder = self.directory.resolve(strict=True)
            info = folder.stat()
            require(
                folder == self.directory
                and outside_project(folder, self.root)
                and folder.is_dir()
                and (info.st_dev, info.st_ino) == self.identity,
                "The approved folder changed. Restore it before saving.",
            )
        return self.directory

    def check(self, record, path=None):
        evidence = origins(record)
        if path is not None and not evidence:
            require(
                safe_path(path).parent == self.directory,
                "This plan has no evidence origin. Open it in its original records folder or start a blank plan.",
            )
        expected = {SYNTHETIC} if self.practice else set(ADMIN)
        require(
            evidence <= expected,
            "Record and session mode differ. Open the original in its matching mode. "
            "Keep mixed history for separate review. Evidence cannot be converted.",
        )

    def bind(self, book):
        for panel in panels(book):
            panel.session_mode = self
            old = getattr(panel, "_updating", False)
            panel._updating = True
            try:
                for name in ("origin", "action_origin", "issue_origin"):
                    control = getattr(panel, name, None)
                    if control is not None:
                        selected = (
                            SYNTHETIC
                            if self.practice
                            else next(key for key in ADMIN if key in control.options)
                        )
                        control.options = (selected,)
                        control.value = selected
                        control.disabled = True
            finally:
                panel._updating = old
            # Use one new/repeat selector. The legacy per-stage generators load
            # unrelated profiles and are kept for standalone component consumers.
            for widget in getattr(panel, "example_controls", ()):
                widget.layout = widgets.Layout(display="none")
                if hasattr(widget, "disabled"):
                    widget.disabled = True
        if not self.practice:
            for widget in (book.b.practice_fill, book.hm.timeline_button):
                widget.layout = widgets.Layout(display="none")
                widget.disabled = True


def practice_allowed(panel):
    mode = getattr(panel, "session_mode", None)
    return mode is None or mode.practice


def require_practice(panel):
    require(practice_allowed(panel), "Synthetic controls require Practice mode.")


def check_record(panel, record, path=None):
    mode = getattr(panel, "session_mode", None)
    if mode:
        mode.check(record, path)


def destination(panel):
    directory = panel.session_dir if hasattr(panel, "session_dir") else panel.directory
    mode = getattr(panel, "session_mode", None)
    if mode:
        mode.check_folder(directory)
        mode.check(panel.session)
    return directory
