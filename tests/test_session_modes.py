"""Exercise the same startup path, mode boundaries and synthetic profiles as the notebook."""

from datetime import timedelta
import gc
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from weakref import ref

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "notebooks"))

from readiness_model import synthetic_session, utcnow


def launch(folder):
    from companion_ui import Companion

    return Companion(folder)


class ModeTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.project = self.base / "project"
        self.notebooks = self.project / "notebooks"
        self.notebooks.mkdir(parents=True)
        self.external = self.base / "approved"
        self.external.mkdir()
        self.app = launch(self.notebooks)

    def customer(self):
        self.app.folder.value = str(self.external)
        self.app.approved.value = True
        self.app.customer.click()
        self.assertIsNotNone(self.app.book, self.app.message.value)
        return self.app.book

    def test_retry_practice_redisplays_the_same_run_and_preserves_drafts(self):
        app = self.app
        app.practice.click()
        book = app.book
        book.a.cycle_name.value = "Pending work"
        with patch.object(app.view, "send_state", wraps=app.view.send_state) as send:
            app.practice.click()
            send.assert_any_call("children")
        self.assertNotIn("Stopped", app.message.value)
        self.assertNotIn("Checking", app.message.value)
        self.assertIn("reload the page", app.message.value)
        self.assertIn("same kernel", app.message.value)
        self.assertEqual(app.runs, [book])
        self.assertIs(app.book, book)
        self.assertEqual(book.a.cycle_name.value, "Pending work")
        self.assertTrue(book.a._cycle_dirty)
        app.customer.click()
        self.assertIn("restart the kernel to change modes", app.message.value)
        self.assertIs(app.book, book)

    def test_interrupted_first_display_leaves_a_retryable_chooser(self):
        app = self.app
        chooser = app.view.children
        abandoned = []

        def reject(change):
            if change["new"] != chooser:
                abandoned.append(ref(app.book))
                raise RuntimeError("Interrupted launch")

        app.view.observe(reject, names="children")
        app.practice.click()
        self.assertIn("Interrupted launch", app.message.value)
        self.assertEqual(app.view.children, chooser)
        self.assertIsNone(app.mode)
        self.assertIsNone(app.book)
        self.assertEqual(app.runs, [])
        app.view.unobserve(reject, names="children")
        gc.collect()
        self.assertIsNone(abandoned[0]())
        app.practice.click()
        self.assertIsNotNone(app.book)
        self.assertEqual(app.runs, [app.book])
        self.assertIn(app.area, app.view.children)

    def test_early_failure_before_display_can_retry_without_mode_switch(self):
        app = self.app
        chooser = app.view.children
        activate = app.activate

        def stop(book, label):
            activate(book, label)
            raise RuntimeError("Interrupted before display")

        with patch.object(app, "activate", side_effect=stop):
            app.practice.click()
        self.assertIn("Interrupted before display", app.message.value)
        self.assertIsNone(app.mode)
        self.assertEqual(app.view.children, chooser)
        self.assertEqual(app.runs, [])
        app.practice.click()
        self.assertIn(app.area, app.view.children)
        self.assertEqual(app.runs, [app.book])

    def test_tabs_are_bounded_on_new_runs_and_customer_workbooks(self):
        app = launch(self.notebooks)
        app.practice.click()
        app.blank.click()
        self.assertEqual(len(app.runs), 2)
        customer = self.customer()
        self.assertFalse(self.app.mode.practice)
        for book in [*app.runs, customer]:
            self.assertTrue(book.tabs.layout.height)
            self.assertEqual(len(book.tabs.children), 7)
            for panel in (book.d, book.sn, book.lm, book.hm):
                self.assertEqual(panel.origin.style.description_width, "initial")
            self.assertEqual(book.tv.origin.style.description_width, "220px")

    def test_unchanged_styles_are_shared_only_within_one_attempt(self):
        from session_mode import widgets as w

        with w.attempt():
            first = w.HTML()
            second = w.HTML()
            button = w.Button()
            other = w.Button()
            styled = w.Button(style={"font_weight": "bold"})
            self.assertIs(first.style, second.style)
            self.assertIs(button.style, other.style)
            self.assertIsNot(first.layout, second.layout)
            self.assertIsNot(button.style, styled.style)
            self.assertEqual(styled.style.font_weight, "bold")
            with w.attempt():
                nested = w.HTML()
                self.assertIsNot(nested.style, first.style)
            self.assertIsNone(nested.style.comm)
            self.assertIsNotNone(first.style.comm)
        self.assertIsNone(first.style.comm)
        self.assertIsNone(button.style.comm)

    def test_workshop_default_has_a_selected_option_on_direct_entry(self):
        from practice_runs import Profile

        app = self.app
        app.practice.click()
        for topology, expected in (("standalone", 0), ("she", 1)):
            app.topology.value = topology
            app.stage.value = 8
            self.assertIsNotNone(app.source.value)
            self.assertEqual(app.source.index, 0)
            self.assertIn("Workshop default", app.source.label)
            with patch.object(
                Profile, "build", autospec=True, side_effect=ValueError
            ) as build:
                for selection, host in ((0, expected), (1, 0), (2, 1)):
                    app.source.index = selection
                    app.generate.click()
                    self.assertEqual(build.call_args.args[0].source_index, host)
            app.source.index = 0

    def test_customer_requires_external_directory(self):
        self.assertIsNone(self.app.book)
        self.app.customer.click()
        self.assertIsNone(self.app.book)
        link = self.base / "alias"
        link.symlink_to(self.project, target_is_directory=True)
        for path in (self.project, self.notebooks, link, Path("relative")):
            self.app.folder.value = str(path)
            self.app.approved.value = True
            self.app.customer.click()
            self.assertIsNone(self.app.book, path)
        self.app.folder.value = str(self.external)
        self.assertFalse(self.app.approved.value)
        self.app.customer.click()
        self.assertIsNone(self.app.book)

    def test_customer_checks_ancestor_identity_on_selection_and_each_output(self):
        from types import SimpleNamespace

        app = self.app
        # Exercise a real alternate-case path where the volume supports it.
        alias = self.project.with_name(self.project.name.upper()) / "notebooks"
        if alias.exists() and alias.samefile(self.notebooks):
            app.folder.value = str(alias)
            app.approved.value = True
            app.customer.click()
            self.assertIsNone(app.mode)
            self.assertIn("outside", app.message.value)

        # A differently spelled ancestor can still refer to the project. Simulate
        # that filesystem answer on case-sensitive machines as well.
        samefile = Path.samefile

        def alias_identity(path, other):
            if path == self.external.parent and other == self.project:
                return True
            return samefile(path, other)

        app.folder.value = str(self.external)
        app.approved.value = True
        with patch.object(Path, "samefile", alias_identity):
            app.customer.click()
            self.assertIsNone(app.mode)
            self.assertIn("outside", app.message.value)

        book = self.customer()
        book.a.topology.value = "standalone"
        book.lm.session = SimpleNamespace(
            upstream=object(), to_dict=lambda: {"origin": "administrator"}
        )
        with patch.object(Path, "samefile", alias_identity):
            for button in (book.a.save_button, book.a.export_button):
                button.click()
                self.assertIn("folder changed", book.a.message.value)
            for writer in (
                book.lm.save_current,
                book.lm.export_current,
                book.lm.save_retained_storage,
            ):
                with self.assertRaisesRegex(ValueError, "folder changed"):
                    writer()
        self.assertEqual(list(self.external.iterdir()), [])
        self.assertEqual(list(self.notebooks.iterdir()), [])
        for button in (book.a.save_button, book.a.export_button):
            button.click()
        self.assertEqual(
            {p.suffix for p in self.external.iterdir()}, {".json", ".html"}
        )

    def test_non_object_checkpoint_a_reload_protects_active_history_and_drafts(self):
        from readiness_catalog import CHECKS

        for practice in (True, False):
            self.app = launch(self.notebooks)
            if practice:
                self.app.practice.click()
            else:
                self.customer()
            a = self.app.book.a
            a.topology.value = "standalone"
            a.group.value = CHECKS["R01"]["group"]
            a.check.value = "R01|plan|"
            for value in ("no", "yes"):
                a.fields["inventory_confirmed"].value = value
                a.observed_at.value = utcnow().isoformat()
                a.outcome.value = "PASS"
                a.reviewer.value = "Operator"
                a.rationale.value = "Test observation"
                a.submit.click()
            self.assertEqual(len(a.session.history), 1, a.message.value)
            session = a.session
            a.session_dir.mkdir(exist_ok=True)
            for value in ([], None, 17):
                before = session.to_dict()  # Discard advances the revision.
                f = a.session_dir / "poc-000000000001.json"
                f.write_text(json.dumps(value))
                a.refresh_files(f.name)
                # Invoke the callback directly too. A widget swallows exceptions.
                a._reload(None)
                self.assertIn("JSON must contain an object", a.message.value)
                self.assertIs(a.session, session)
                self.assertEqual(a.session.to_dict(), before)
                a.reviewer.value = "Draft reviewer"
                a.reload_button.click()
                self.assertIn("unrecorded", a.message.value)
                self.assertEqual(a.reviewer.value, "Draft reviewer")
                self.assertTrue(a._drafts)
                self.assertEqual(a.session.to_dict(), before)
                a.discard.click()
                self.assertEqual(json.loads(f.read_bytes()), value)

    def test_repeat_cannot_replace_failed_measurements_behind_pass(self):
        import preparation_records, deployment_records, storage_network_records
        from practice_runs import Profile

        app = self.app
        app.practice.click()
        for stage, section, key, field, reader in (
            (
                3,
                None,
                "engine-deploy|P02|engine||dependencies",
                "role_separation",
                preparation_records,
            ),
            (4, "deployment", "E03|host02", "management_verified", deployment_records),
            (5, "storage_networking", "SN10", "management", storage_network_records),
        ):
            with self.subTest(stage=stage):
                raw = Profile("standalone", stage, "NFS").build().to_dict()
                if stage == 3:
                    row = raw["observations"][key]
                else:
                    row = next(
                        event["payload"]
                        for event in raw[section]["events"]
                        if event["payload"].get("key") == key
                        and event["kind"] in ("observation", "observe")
                    )
                self.assertEqual(row["outcome"], "PASS")
                self.assertIs(row["values"][field], True)
                row["values"][field] = False
                record = reader.validate_payload(raw)
                self.assertEqual(record.result(key)[0], "FAIL")
                path = self.base / f"changed-{stage}.json"
                original = json.dumps(raw)
                path.write_text(original)
                app.path.value = str(path)
                app.resume.click()
                self.assertIn("Reopened", app.message.value)
                previous = app.book
                panel = (previous.b, previous.d, previous.sn)[stage - 3]
                history = panel.session.to_dict()
                count = len(app.runs)
                app.repeat.click()
                self.assertIn("custom exercise", app.message.value)
                self.assertIs(app.book, previous)
                self.assertEqual(panel.session.to_dict(), history)
                self.assertEqual(len(app.runs), count)
                self.assertEqual(path.read_text(), original)

    def test_repeat_compares_nested_facts_and_relative_timing(self):
        from copy import deepcopy
        from types import SimpleNamespace
        from practice_runs import Profile, verify_same_profile

        profile = Profile("standalone", 4, "NFS")
        prior = profile.build()
        candidate = profile.build()
        verify_same_profile({4: prior}, profile, candidate)
        raw = prior.to_dict()
        key = "engine-deploy|P02|engine||dependencies"
        for field in ("role_separation", "observed_at"):
            changed = deepcopy(raw)
            observation = changed["preparation"]["observations"][key]
            if field == "observed_at":
                observation[field] = utcnow().isoformat()
            else:
                observation["values"][field] = False
            with self.assertRaisesRegex(ValueError, "custom exercise"):
                verify_same_profile(
                    {4: SimpleNamespace(to_dict=lambda: changed)}, profile, candidate
                )

    def test_customer_rows_locked_and_cannot_load_practice(self):
        b = self.customer()
        for topology in ("standalone", "she"):
            b.a.topology.value = topology
            for key in b.a.check.options[:2]:
                b.a.check.value = key[1] if isinstance(key, tuple) else key
                self.assertEqual(b.a.origin.value, "administrator-supplied")
            self.assertFalse(b.a.session.observations)
            b.a.sample.click()
            self.assertFalse(b.a.session.observations)
            for panel in (b.a, b.b, b.d, b.sn, b.tv, b.lm, b.hm):
                self.assertTrue(panel.origin.disabled)
                self.assertNotIn("synthetic", panel.origin.options)
            for origin in (b.b.issue_origin, b.b.action_origin):
                self.assertEqual(origin.value, "administrator-supplied")
            for method in (
                b.b.load_sample,
                b.b.fill_practice,
                b.d.load_practice,
                b.sn.load_practice,
                b.tv.load_practice,
                b.tv.fill_synthetic,
            ):
                with self.assertRaisesRegex(ValueError, "[Pp]ractice"):
                    method()
            for panel in (b.lm, b.hm):
                with self.assertRaisesRegex(ValueError, "[Pp]ractice"):
                    panel.practice(topology)
        self.app.practice.click()
        self.assertIs(self.app.book, b)

    def test_repeat_preserves_failures_and_prior_runs(self):
        app = self.app
        app.practice.click()
        app.topology.value = "she"
        app.profile.value = "ol9"
        app.stage.value = 2
        for scenario, expected in (("missing", 45), ("failure", 45), ("complete", 46)):
            app.scenario.value = scenario
            app.generate.click()
            first = app.book.a.session
            self.assertEqual(first.summary()["passed"], expected, app.message.value)
            saved = first.to_dict()
            app.repeat.click()
            other = app.book.a.session
            self.assertEqual(first.to_dict(), saved)
            self.assertNotEqual(first.cycle["id"], other.cycle["id"])
            self.assertEqual(other.plan, first.plan)
            self.assertEqual(other.summary()["passed"], expected)
            self.assertFalse(other.history)

    def test_manual_customer_evidence_storage_and_reopen(self):
        from readiness_catalog import CHECKS
        from session_mode import origins

        for topology in ("standalone", "she"):
            self.app = launch(self.notebooks)
            book = self.customer()
            a = book.a
            a.topology.value = topology
            self.assertNotEqual(a.topology.layout.display, "none")
            self.assertNotIn("Practice by hand", str(a.plan_controls.children))
            now = utcnow()
            a.cycle_name.value = "Dummy operator check"
            a.cycle_start.value = (now - timedelta(minutes=1)).isoformat()
            a.cycle_expiry.value = (now + timedelta(hours=1)).isoformat()
            a.start_cycle.click()
            a.group.value = CHECKS["R01"]["group"]
            a.check.value = "R01|plan|"
            self.assertNotEqual(a.outcome.value, "PASS")
            self.assertFalse(a.session.observations)
            a.fields["inventory_confirmed"].value = "no"
            a.observed_at.value = utcnow().isoformat()
            a.outcome.value = "PASS"
            a.reviewer.value = "Test reviewer"
            a.rationale.value = "Dummy negative case"
            a.submit.click()
            self.assertEqual(
                origins(a.session), {"administrator-supplied"}, a.message.value
            )
            self.assertNotEqual(a.session.result(a.check.value)[0], "PASS")
            before = set(self.external.iterdir())
            a.save_button.click()
            a.export_button.click()
            new = set(self.external.iterdir()) - before
            self.assertEqual(
                {f.suffix for f in new}, {".json", ".html"}, a.message.value
            )
            saved = next(f for f in new if f.suffix == ".json")
            other = launch(self.notebooks)
            other.practice.click()
            original = other.book
            other.path.value = str(saved)
            other.resume.click()
            self.assertIs(other.book, original)
            self.assertIn("mode differ", other.message.value)
            other = launch(self.notebooks)
            other.folder.value = str(self.external)
            other.approved.value = True
            other.customer.click()
            other.path.value = str(saved)
            other.resume.click()
            self.assertEqual(
                other.book.a.session.observations,
                a.session.observations,
                other.message.value,
            )
            self.assertTrue(other.book.a.session.needs_new_cycle)
            a.session_dir = self.notebooks / ".poc-sessions"
            a.save_button.click()
            a.export_button.click()
            self.assertFalse(a.session_dir.exists())
            self.assertIn("destination changed", a.message.value)

    def test_archived_origins_linked_imports_and_mixed_history(self):
        from copy import deepcopy
        from preparation_model import synthetic_preparation
        from session_mode import origins

        book = self.customer()
        a = synthetic_session("standalone")
        saved = self.base / "synthetic.json"
        saved.write_text(json.dumps(a.to_dict()))
        self.app.path.value = str(saved)
        self.app.resume.click()
        self.assertIs(self.app.book, book)
        self.assertIn("mode differ", self.app.message.value)
        with self.assertRaisesRegex(ValueError, "mode differ"):
            book.b.commit_candidate(synthetic_preparation("standalone"))
        self.assertIsNone(book.b.session)
        before = book.a.session.to_dict()
        hist = deepcopy(next(iter(a.observations.values())))
        hist["origin"] = "administrator-supplied"
        a.history.append(hist)
        self.assertEqual(origins(a), {"synthetic", "administrator-supplied"})
        with self.assertRaisesRegex(ValueError, "mixed history"):
            book.a.session_mode.check(a)
        with self.assertRaisesRegex(ValueError, "mode differ"):
            book.a.show_saved_session(a)
        self.assertEqual(book.a.session.to_dict(), before)
        practice = launch(self.notebooks)
        practice.practice.click()
        with self.assertRaisesRegex(ValueError, "mixed history"):
            practice.mode.check(a)
        for origin in ("administrator", "administrator-supplied"):
            with self.assertRaisesRegex(ValueError, "mixed history"):
                practice.mode.check({"base": {"retained": [{"origin": origin}]}})
        self.assertFalse(list(self.external.iterdir()))

    def test_drafts_custom_exercises_and_unsupported_stages_keep_record(self):
        app = self.app
        app.practice.click()
        app.topology.value = "she"
        app.profile.value = "FC"
        app.stage.value = 2
        app.generate.click()
        first = app.book
        self.assertEqual(first.a.session.summary()["passed"], 46)
        first.a.reviewer.value = "Unrecorded reviewer"
        for control in (app.generate, app.repeat, app.resume, app.blank):
            control.click()
            self.assertIs(app.book, first)
            self.assertIn("pending edits", app.message.value)
        first.a.discard.click()
        app.stage.value = 7
        app.generate.click()
        self.assertIn("require NFS", app.message.value)
        self.assertIs(app.book, first)
        first.a.session.observations["R05|host01|"]["values"]["os_version"] = "8.1"
        app.repeat.click()
        self.assertIn("custom exercise", app.message.value)
        self.assertIs(app.book, first)
        app.blank.click()
        self.assertIsNot(app.book, first)
        app.previous.value = 1
        self.assertIs(app.book, first)

    def test_slow_new_and_repeat_keep_relative_time_and_expire_normally(self):
        from practice_runs import exercise_signature
        from readiness_model import stamp

        app = self.app
        app.practice.click()
        app.topology.value = "she"
        app.profile.value = "FC"
        app.stage.value = 4
        first = None
        for button in (app.generate, app.repeat):
            # The generation request was yesterday. The UI receives the run today.
            start = utcnow() - timedelta(days=1)
            with patch("practice_runs.utcnow", return_value=start), patch(
                "companion_ui.utcnow", side_effect=[start] + [utcnow()] * 16
            ):
                button.click()
            book = app.book
            record = book.d.session
            self.assertIsNotNone(record, app.message.value)
            summary = record.summary()
            self.assertTrue(summary["verified"], app.message.value)
            self.assertIn(summary["state"], app.message.value)
            self.assertIn(summary["state"], book.d.status.value)
            self.assertEqual(len(summary["results"]), 8)
            self.assertEqual(book.b.session.to_dict(), record.b.to_dict())
            self.assertFalse(record.summary(stamp(record.cycle["expiry"]))["verified"])
            if first is not None:
                self.assertEqual(first.to_dict(), original)
                self.assertEqual(exercise_signature(first), exercise_signature(record))
                self.assertNotEqual(
                    original["record_id"], record.to_dict()["record_id"]
                )
            first, original = record, record.to_dict()

    def test_delayed_maintenance_preserves_the_full_linked_record(self):
        from practice_runs import Profile, exercise_signature, prepare_delivery
        from readiness_model import stamp

        for topology in ("standalone", "she"):
            with self.subTest(topology=topology):
                started = utcnow() - timedelta(days=1)
                generated = Profile(topology, 8, "NFS").build(started)
                original = generated.to_dict()
                delivered = utcnow()
                result = prepare_delivery(generated, started, delivered)
                self.assertEqual(original, generated.to_dict())
                self.assertEqual(
                    exercise_signature(generated), exercise_signature(result)
                )
                self.assertEqual(
                    stamp(result.horizon()) - delivered,
                    stamp(generated.horizon()) - started,
                )
                self.assertFalse(generated.summary(delivered)["satisfied"])
                summary = result.summary(delivered)
                self.assertTrue(summary["satisfied"])
                self.assertEqual([row[1] for row in summary["results"]], ["PASS"] * 13)
                self.assertFalse(result.summary(stamp(result.horizon()))["satisfied"])

    def test_slow_install_retries_once_and_preserves_the_active_run_on_timeout(self):
        import companion_ui

        app = self.app
        app.practice.click()
        initial = app.book
        app.topology.value = "standalone"
        app.stage.value = 2
        app.scenario.value = "missing"
        install = companion_ui.install_generated
        for persistent in (True, False):
            clock = [utcnow() - timedelta(days=2 if persistent else 1)]
            calls = []

            def delayed_install(*args):
                install(*args)
                calls.append(args[0])
                if persistent or len(calls) == 1:
                    clock[0] += timedelta(days=1)

            with patch("companion_ui.utcnow", side_effect=lambda: clock[0]), patch(
                "practice_runs.utcnow", side_effect=lambda: clock[0]
            ), patch("companion_ui.install_generated", side_effect=delayed_install):
                app.generate.click()
            self.assertEqual(len(calls), 2, app.message.value)
            self.assertIsNone(calls[0].view.comm)
            if persistent:
                self.assertIsNone(calls[1].view.comm)
                self.assertIs(app.book, initial)
                self.assertEqual(len(app.runs), 1)
                self.assertIn("expired", app.message.value)
                self.assertNotIn("Fresh practice", app.message.value)
            else:
                self.assertIs(app.book, calls[-1])
                self.assertIsNotNone(app.book.view.comm)
                self.assertEqual(len(app.runs), 2)
                self.assertEqual(app.book.a.session.summary(clock[0])["passed"], 46)

    def test_repeated_expiry_releases_only_abandoned_practice(self):
        import companion_ui
        from ipywidgets.widgets.widget import _instances

        install = companion_ui.install_generated
        app = self.app
        app.practice.click()
        app.stage.value = 2
        app.scenario.value = "missing"
        for topology in ("standalone", "she"):
            with self.subTest(topology=topology):
                app.topology.value = topology
                app.generate.click()
                original = app.book
                self.assertEqual(original.a.session.plan["topology"], topology)
                saved = original.a.session.to_dict()
                index = app.previous.value
                runs = list(app.runs)
                before = set(_instances)
                abandoned = []

                def expire(book, stage, session):
                    install(book, stage, session)
                    abandoned.append((ref(book.view), ref(session)))
                    clock[0] += timedelta(days=1)

                for click in range(1, 4):
                    clock = [utcnow() - timedelta(days=2)]
                    with patch("companion_ui.utcnow", lambda: clock[0]), patch(
                        "companion_ui.install_generated", expire
                    ):
                        app.repeat.click()
                    self.assertIn("expired", app.message.value)
                    self.assertEqual(len(abandoned), click * 2)
                    gc.collect()
                    for view, session in abandoned:
                        self.assertIsNone(view())
                        self.assertIsNone(session())
                    self.assertEqual(set(_instances), before)
                    self.assertIs(app.book, original)
                    self.assertEqual(app.area.children, (original.view,))
                    self.assertEqual(app.runs, runs)
                    self.assertEqual(app.previous.value, index)
                    self.assertEqual(original.a.session.to_dict(), saved)

                app.repeat.click()
                self.assertIsNot(app.book, original, app.message.value)
                self.assertNotIn("R17|host02|vm-data", app.book.a.session.observations)
                self.assertIsNotNone(app.book.a.reviewer.layout.comm)
                app.previous.value = index
                self.assertIs(app.book, original)
                self.assertEqual(original.a.session.to_dict(), saved)
                original.a.reviewer.value = "Unrecorded after timeout"
                app.repeat.click()
                self.assertIn("pending edits", app.message.value)
                self.assertEqual(original.a.reviewer.value, "Unrecorded after timeout")
                original.a.discard.click()

    def test_failed_assembly_preserves_shared_and_unrelated_controls(self):
        import companion_ui
        import ipywidgets
        from ipywidgets.widgets.widget import _instances

        app = self.app
        app.practice.click()
        original = app.book
        app.topology.value = "she"
        app.stage.value = 2
        shared = original.a.reviewer.layout
        before = set(_instances)
        unrelated = []
        abandoned = []
        install = companion_ui.install_generated

        def fail_binding(mode, book):
            abandoned.append(ref(book.view))
            raise ValueError("Interrupted workbook")

        def fail_install(book, stage, session):
            install(book, stage, session)
            abandoned.extend((ref(book.view), ref(session)))
            # A separate notebook callback can create a control in the same kernel.
            unrelated.append(ipywidgets.Button(layout=shared))
            raise ValueError("Interrupted installation")

        with patch("session_mode.SessionMode.bind", fail_binding):
            app.generate.click()
        self.assertIn("Interrupted workbook", app.message.value)
        self.assertEqual(set(_instances), before)
        with patch("companion_ui.install_generated", fail_install):
            app.generate.click()
        self.assertIn("Interrupted installation", app.message.value)
        gc.collect()
        for candidate in abandoned:
            self.assertIsNone(candidate())
        self.assertIs(app.book, original)
        self.assertEqual(app.runs, [original])
        button = unrelated[0]
        self.assertIsNotNone(shared.comm)
        self.assertEqual(
            set(_instances), before | {button.model_id, button.style.model_id}
        )
        button.on_click(lambda _: setattr(button, "description", "Still working"))
        button.click()
        self.assertEqual(button.description, "Still working")

    def test_failed_practice_display_restores_run_picker_and_view(self):
        from ipywidgets.widgets.widget import _instances

        app = self.app
        app.practice.click()
        app.topology.value = "standalone"
        app.generate.click()
        original = app.book
        runs = list(app.runs)
        options = app.previous.options
        before = set(_instances)

        def fail_display(change):
            if change["new"] != (original.view,):
                raise ValueError("Interrupted display")

        app.area.observe(fail_display, names="children")
        try:
            app.repeat.click()
        finally:
            app.area.unobserve(fail_display, names="children")
        self.assertIn("Interrupted display", app.message.value)
        self.assertEqual(set(_instances), before)
        self.assertIs(app.book, original)
        self.assertEqual(app.area.children, (original.view,))
        self.assertEqual(app.runs, runs)
        self.assertEqual(app.previous.options, options)
        self.assertEqual(app.previous.value, 1)
        app.previous.value = 0
        self.assertIs(app.book, runs[0])

    def test_fc_repeat_preserves_profile_saved_bytes_and_new_ids(self):
        from session_mode import origins

        app = self.app
        app.practice.click()
        app.topology.value = "she"
        app.profile.value = "FC"
        app.stage.value = 4
        ids = set()
        prior = None
        for button in (app.generate, app.repeat, app.repeat):
            button.click()
            book = app.book
            record = book.d.session
            self.assertIsNotNone(record, app.message.value)
            data = record.to_dict()
            self.assertNotIn(data["record_id"], ids, app.message.value)
            ids.add(data["record_id"])
            self.assertEqual(origins(data), {"synthetic"})
            summary = record.summary()
            self.assertTrue(summary["verified"], summary["state"])
            self.assertEqual(
                [state for _, state, _ in summary["results"]], ["PASS"] * 8
            )
            self.assertEqual(
                [r["protocol"] for r in record.plan["resources"]], ["FC", "FC"]
            )
            self.assertEqual(book.a.session.plan, record.plan)
            self.assertEqual(book.b.session.to_dict(), record.b.to_dict())
            if prior is None:
                book.d.save_current()
                book.d.export_current()
                prior = {
                    path: path.read_bytes() for path in app.mode.directory.iterdir()
                }
                self.assertEqual({f.suffix for f in prior}, {".json", ".html"})
            else:
                self.assertEqual({f: f.read_bytes() for f in prior}, prior)
            app.topology.value = "standalone"
            app.stage.value = 2
            app.profile.value = "NFS"
        app.path.value = str(next(path for path in prior if path.suffix == ".json"))
        app.resume.click()
        reopened = app.book.d.session
        self.assertEqual(
            reopened.to_dict()["record_id"],
            json.loads(prior[Path(app.path.value)])["record_id"],
        )
        self.assertFalse(reopened.summary()["verified"])
        self.assertEqual(origins(reopened), {"synthetic"})
        app.repeat.click()
        self.assertTrue(app.book.d.session.summary()["verified"], app.message.value)
        self.assertNotIn(app.book.d.session.to_dict()["record_id"], ids)
        self.assertFalse(reopened.summary()["verified"])

    def test_record_folder_substitution_is_rejected_on_every_tab(self):
        from session_mode import panels, destination

        book = self.customer()
        for panel in panels(book):
            attr = "session_dir" if hasattr(panel, "session_dir") else "directory"
            setattr(panel, attr, self.notebooks / ".poc-sessions")
            with self.assertRaisesRegex(ValueError, "destination changed"):
                destination(panel)
            setattr(panel, attr, self.external)
        self.external.rename(self.base / "original")
        self.external.mkdir()
        with self.assertRaisesRegex(ValueError, "folder changed"):
            destination(book.a)
        self.assertEqual(list(self.external.iterdir()), [])

    def test_every_workshop_record_is_rejected_in_customer_mode(self):
        book = self.customer()
        original = book.a.session.to_dict()
        for folder in ("3-node standalone", "2-node SHE"):
            records = sorted((ROOT / "Practice records" / folder).glob("*.json"))
            self.assertEqual(len(records), 5)
            for path in records:
                self.app.path.value = str(path)
                self.app.resume.click()
                self.assertIn("mode differ", self.app.message.value, path)
                self.assertIs(book, self.app.book)
                self.assertEqual(book.a.session.to_dict(), original)
            book.d.path.value = str(records[0])
            with self.assertRaisesRegex(ValueError, "mode differ"):
                book.d.load_current()
            self.assertIsNone(book.d.session)
            self.assertIsNone(book.b.session)
        self.assertFalse(list(self.external.iterdir()))

    def test_retained_storage_and_migration_exports_check_location_and_provenance(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        panel = self.customer().lm
        panel.session = SimpleNamespace(
            upstream=object(), to_dict=Mock(return_value={"origin": "administrator"})
        )
        panel.directory = self.notebooks / ".poc-sessions"
        for writer in (
            panel.save_current,
            panel.export_current,
            panel.save_retained_storage,
        ):
            with self.assertRaisesRegex(ValueError, "destination changed"):
                writer()
        panel.directory = self.external
        panel.session.to_dict.return_value = {
            "origin": "administrator",
            "base": {"origin": "synthetic"},
        }
        for writer in (
            panel.save_current,
            panel.export_current,
            panel.save_retained_storage,
        ):
            with self.assertRaisesRegex(ValueError, "mixed history"):
                writer()
        self.assertFalse((self.notebooks / ".poc-sessions").exists())
        self.assertFalse(list(self.external.iterdir()))

    def test_restart_cell_preserves_existing_draft_and_mode(self):
        from shutil import copyfile

        copyfile(ROOT / "notebooks/poc_workbook.py", self.notebooks / "poc_workbook.py")
        cell = next(
            c
            for c in json.loads(
                (ROOT / "notebooks/olvm_poc_assistant.ipynb").read_text()
            )["cells"]
            if c["cell_type"] == "code"
        )
        namespace = {}
        with patch.object(Path, "cwd", return_value=self.project), patch.object(
            sys, "path", sys.path.copy()
        ), patch("IPython.display.display") as display:
            exec("".join(cell["source"]), namespace)
            app = namespace["companion"]
            app.practice.click()
            app.book.a.topology.value = "she"
            app.book.a.cycle_name.value = "Unapplied cycle"
            exec("".join(cell["source"]), namespace)
            self.assertIs(namespace["companion"], app)
            self.assertTrue(app.mode.practice)
            self.assertEqual(app.book.a.cycle_name.value, "Unapplied cycle")
            self.assertTrue(app.book.a._cycle_dirty)
            display.assert_called_with(app.view)

    def test_nfs_guest_directions_and_maintenance_alternatives(self):
        from practice_runs import Profile

        for topology, index in (("standalone", 0), ("she", 1)):
            default = Profile(topology, 8, "NFS")
            self.assertEqual(default.source_index, index)
            self.assertEqual(default.route, "already-clear")
            self.assertFalse(default.engine_selected)
            secondary = Profile(
                topology,
                8,
                "NFS",
                source=1 - index,
                route="manual",
                engine_selected=topology == "she",
            )
            self.assertIn("manual", secondary.description())
            self.assertNotEqual(default.source_index, secondary.source_index)
            with self.assertRaisesRegex(ValueError, "require NFS"):
                Profile(topology, 5, "iSCSI").build()
