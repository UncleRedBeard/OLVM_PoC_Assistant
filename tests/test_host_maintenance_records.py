"""Schema8 persistence caps count each serialized occurrence, without reopen."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))


class BoundaryTests(unittest.TestCase):
    def test_reader_preserves_utf8_text_and_numeric_types(self):
        from host_maintenance_records import read_payload

        value = dict(evidence="Synthetic • supplied observation", seq=1, blocking=False)
        with tempfile.TemporaryDirectory(
            dir=Path(tempfile.gettempdir()).resolve()
        ) as root:
            path = Path(root) / "record.json"
            path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
            parsed = read_payload(path)
            self.assertEqual(parsed, value)
            self.assertIs(type(parsed["seq"]), int)
            self.assertIs(type(parsed["blocking"]), bool)

    def test_depth31_passes_and32_rejects_without_relaxing_old_reader(self):
        from host_maintenance_records import check_bounds
        from live_migration_records import limits as old_limits

        value = "leaf"
        for _ in range(31):
            value = [value]
        check_bounds(value)
        with self.assertRaisesRegex(ValueError, "31"):
            check_bounds([value])
        with self.assertRaisesRegex(ValueError, "30"):
            old_limits(value)

    def test_status_sample_inventory_and_child_reports_count_by_occurrence(self):
        from host_maintenance_records import counts

        snapshot = dict(
            events=[
                dict(
                    kind="observe",
                    payload=dict(
                        values=dict(
                            hosts=[dict(workloads=[{}, {}]), dict(workloads=[])],
                            host_checks=[{}, {}],
                            ha=[{}, {}],
                            samples=[{}] * 3,
                            first_sample={},
                        )
                    ),
                )
            ]
        )
        value = dict(
            base=snapshot,
            events=[
                dict(kind="upstream-refresh", payload=dict(record=snapshot)),
                dict(kind="monitor-status", payload=dict(latest_sample={})),
                dict(kind="evacuation-report"),
                dict(kind="review"),
            ],
        )
        total = counts(value)
        self.assertEqual(total["events"], 6)
        self.assertEqual(total["observations"], 28)
        self.assertEqual(total["actions"], 2)
        self.assertEqual(total["snapshots"], 2)

    def test_exact_aggregate_caps(self):
        from host_maintenance_records import check_bounds, CAPS

        for budget, key in (
            ("events", "events"),
            ("actions", "actions"),
            ("observations", "history"),
            ("snapshots", "snapshots"),
            ("issues", "issues"),
            ("transitions", "corrections"),
        ):
            rows = ([dict(kind="cycle")] if key == "events" else [{}]) * CAPS[budget]
            with self.subTest(budget=budget):
                self.assertEqual(check_bounds({key: rows})[budget], CAPS[budget])
                with self.assertRaisesRegex(ValueError, budget):
                    check_bounds({key: rows + [rows[0]]})

    def test_raw_and_canonical_size_caps_are_independent(self):
        from host_maintenance_records import read_payload, check_bounds, MAX_BYTES

        with tempfile.TemporaryDirectory(
            dir=Path(tempfile.gettempdir()).resolve()
        ) as root:
            path = Path(root) / "record.json"
            path.write_bytes(b" " * MAX_BYTES + b"{}")
            with self.assertRaises(ValueError):
                read_payload(path)
            value = [["x" * 1990] * 100] * 21
            raw = json.dumps(value, separators=(",", ":")).encode()
            self.assertLess(len(raw), MAX_BYTES)
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "Canonical"):
                read_payload(path)
            with self.assertRaisesRegex(ValueError, "Canonical"):
                check_bounds(value)

    def test_reader_leaves_schema_specific_budgets_to_the_routed_validator(self):
        from host_maintenance_records import read_payload, check_bounds

        # Parsing alone must not apply schema8's extra row accounting to an old
        # record. The selected original validator decides historical eligibility.
        value = dict(events=[dict(kind="observe")] * 1001)
        with tempfile.TemporaryDirectory(
            dir=Path(tempfile.gettempdir()).resolve()
        ) as root:
            path = Path(root) / "record.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            self.assertEqual(read_payload(path), value)
        with self.assertRaisesRegex(ValueError, "observations"):
            check_bounds(value)

    def test_strict_reader_duplicate_nonfinite_utf8_symlink_directory(self):
        from host_maintenance_records import read_payload

        with tempfile.TemporaryDirectory(
            dir=Path(tempfile.gettempdir()).resolve()
        ) as root:
            path = Path(root) / "record.json"
            for raw in (
                b'{"schema":8,"schema":8}',
                b'{"x":NaN}',
                b'{"x":1e999}',
                b"\xff",
            ):
                path.write_bytes(raw)
                with self.subTest(raw=raw), self.assertRaises(ValueError):
                    read_payload(path)
            path.write_text("{}", encoding="utf-8")
            link = Path(root) / "link.json"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                read_payload(link)
            with self.assertRaises(ValueError):
                read_payload(Path(root))

    def test_owner_repetition_requires_exact_metadata_and_append_only_events(self):
        from host_maintenance_records import owner_inventory

        older = dict(
            schema=5,
            record_id="storage",
            created_at="2026-11-22T10:00:00+00:00",
            base={},
            storage_networking=dict(
                ruleset="storage",
                sources="revision",
                events=[dict(id="s1", kind="cycle")],
            ),
        )
        newer = deepcopy(older)
        newer["storage_networking"]["events"].append(dict(id="s2", kind="cycle"))
        seed = dict(
            schema=7,
            record_id="migration",
            created_at="2026-11-22T11:00:00+00:00",
            base=older,
            live_migration=dict(ruleset="migration", sources=["S55"], events=[]),
        )
        record = dict(
            schema=8,
            record_id="maintenance",
            created_at="2026-11-22T12:00:00+00:00",
            base=seed,
            host_maintenance=dict(
                ruleset="maintenance",
                sources=["S55"],
                events=[
                    dict(
                        id="refresh",
                        kind="upstream-refresh",
                        payload=dict(record=newer),
                    )
                ],
            ),
        )
        self.assertEqual(
            set(owner_inventory(record)), {"storage", "migration", "maintenance"}
        )
        for mutate in (
            lambda d: d["host_maintenance"]["events"][0]["payload"]["record"][
                "storage_networking"
            ].update(sources="changed"),
            lambda d: d["host_maintenance"]["events"][0]["payload"]["record"][
                "storage_networking"
            ]["events"].reverse(),
            lambda d: d["host_maintenance"]["events"][0]["payload"]["record"][
                "storage_networking"
            ]["events"][0].update(kind="changed"),
            lambda d: d["host_maintenance"]["events"][0].update(id="migration"),
            lambda d: d.update(record_id="s1"),
        ):
            invalid = deepcopy(record)
            mutate(invalid)
            with self.assertRaises(ValueError):
                owner_inventory(invalid)


class ReplayTests(unittest.TestCase):
    topology = "standalone"

    @classmethod
    def setUpClass(cls):
        from live_migration_practice import complete_practice
        from host_maintenance_model import HostMaintenanceSession

        cls.seed, cls.at = complete_practice(
            cls.topology, datetime(2026, 11, 22, 12, tzinfo=timezone.utc)
        )
        cls.fixture = HostMaintenanceSession.from_migration(cls.seed, cls.at)

    def test_empty_continuation_preserves_original_seed_without_reopen_or_fake_pass(
        self,
    ):
        from host_maintenance_records import validate_payload

        data = self.fixture.to_dict()
        replayed = validate_payload(data, self.at)
        self.assertEqual(replayed.to_dict(), data)
        self.assertEqual(data["base"], self.seed.to_dict())
        self.assertEqual(data["host_maintenance"]["events"], [])
        self.assertEqual(replayed.certificate["evaluated_at"], data["created_at"])
        self.assertEqual(replayed.certificate["cutoff_seq"], len(self.seed.events))
        self.assertTrue(replayed.needs_cycle)

    def test_schema7_preview_is_detached_and_does_not_append_reopen(self):
        from host_maintenance_records import historical_record

        data = self.seed.to_dict()
        preview = historical_record(data, self.at)
        self.assertIn("Continue qualified schema7", preview["label"])
        self.assertEqual(preview["data"], data)
        preview["data"]["live_migration"]["events"].clear()
        self.assertEqual(data, self.seed.to_dict())

    def test_reopen_appends_only_reopen_and_retains_seed_and_certificate(self):
        from host_maintenance_records import from_dict

        original = self.fixture.to_dict()
        reopened = from_dict(original, self.at, "synthetic")
        self.assertEqual(reopened.to_dict()["base"], original["base"])
        self.assertEqual(reopened.certificate, self.fixture.certificate)
        events = reopened.to_dict()["host_maintenance"]["events"]
        self.assertEqual([row["kind"] for row in events], ["reopen"])
        self.assertEqual(original, self.fixture.to_dict())

    def test_empty_envelope_future_creation_or_pre_seed_creation_is_rejected(self):
        from host_maintenance_records import validate_payload

        for at in (self.at + timedelta(seconds=1), self.at - timedelta(days=1)):
            data = self.fixture.to_dict()
            data["created_at"] = at.isoformat()
            with self.subTest(at=at), self.assertRaises(ValueError):
                validate_payload(data, self.at)

    def test_strict_envelope_and_nested_seed_errors_do_not_mutate_active_record(self):
        from host_maintenance_records import validate_payload

        before = self.fixture.to_dict()
        for mutate in (
            lambda data: data.update(schema=True),
            lambda data: data.update(extra="unknown"),
            lambda data: data.update(record_id=data["base"]["record_id"]),
            lambda data: data["host_maintenance"].update(sources=["S55", "S55"]),
            lambda data: data["base"]["live_migration"].update(ruleset="unknown"),
            lambda data: data["base"]["base"]["template_vm"].update(ruleset="unknown"),
            lambda data: data["base"]["base"]["base"]["storage_networking"].update(
                ruleset="unknown"
            ),
        ):
            candidate = deepcopy(before)
            mutate(candidate)
            with self.assertRaises(ValueError):
                validate_payload(candidate, self.at)
            self.assertEqual(self.fixture.to_dict(), before)

    def test_full_event_budget_returns_immutable_preview_instead_of_losing_history(
        self,
    ):
        from host_maintenance_records import counts, from_dict, CAPS

        data = self.fixture.to_dict()
        remaining = CAPS["events"] - counts(data)["events"]
        data["host_maintenance"]["events"] = [
            dict(
                id=f"reopen-{index}",
                seq=index,
                kind="reopen",
                at=self.at.isoformat(),
                origin="synthetic",
                payload=dict(reason="Retained synthetic reopen"),
            )
            for index in range(1, remaining + 1)
        ]
        self.assertEqual(counts(data)["events"], CAPS["events"])
        preview = from_dict(data, self.at, "synthetic")
        self.assertIn("no room for reopen", preview["label"])
        self.assertEqual(preview["data"], data)

    def test_save_reload_and_pending_draft_boundary(self):
        from host_maintenance_records import save_record, load_record, export_html

        session = deepcopy(self.fixture)
        before = session.to_dict()
        with tempfile.TemporaryDirectory(
            dir=Path(tempfile.gettempdir()).resolve()
        ) as root:
            path = save_record(session, root, self.at)
            loaded = load_record(path, self.at, "synthetic")
            self.assertEqual(loaded.to_dict()["base"], before["base"])
            self.assertEqual(
                loaded.to_dict()["host_maintenance"]["events"][-1]["kind"], "reopen"
            )
            session.pending = True
            for operation in (save_record, export_html):
                with self.assertRaisesRegex(ValueError, "draft"):
                    operation(session, root, self.at)
            self.assertEqual(session.to_dict(), before)

    def test_html_escapes_evidence_and_labels_synthetic_incomplete_record(self):
        from host_maintenance_records import report_html

        session = deepcopy(self.fixture)
        session.append(
            "reopen", dict(reason="<script>" + "long" * 200), "synthetic", self.at
        )
        markup = report_html(session, self.at)
        self.assertFalse("<script>" in markup, "Raw script text was not escaped")
        for required in (
            "&lt;script&gt;",
            "Practice only",
            "overflow-wrap:anywhere",
            session.to_dict()["created_at"],
            "original creation/start history",
            "Actual versus qualified actions",
            "planned architecture",
        ):
            self.assertTrue(required in markup, "Missing HTML evidence: " + required)
        from poc_workbook import architecture

        self.assertIn(architecture(self.topology), markup)

    def test_synthetic_issue_taints_an_administrator_labeled_history(self):
        from deployment_model import (
            preparation_digest,
            preparation_updates,
            updated_preparation,
        )
        from host_maintenance_model import HostMaintenanceSession
        from host_maintenance_records import validate_payload
        from live_migration_records import validate_payload as validate_seed
        from storage_network_model import digest

        data = self.seed.to_dict()

        def relabel(value):
            if isinstance(value, dict):
                if value.get("schema") == 4:
                    # Updating fixture origins also changes the digests on its
                    # compact SHE preparation history. Replay the original
                    # deltas before changing labels, then rebuild each binding.
                    previous = value["preparation"]
                    for event in value["deployment"]["events"]:
                        if event["kind"] != "preparation":
                            continue
                        payload = event["payload"]
                        if "record" in payload:
                            previous = payload["record"]
                            continue
                        current = updated_preparation(previous, payload)
                        before, after = deepcopy(previous), deepcopy(current)
                        relabel(before)
                        relabel(after)
                        event["payload"] = dict(
                            previous=preparation_digest(before),
                            result=preparation_digest(after),
                            updates=preparation_updates(before, after),
                        )
                        previous = current
                if "origin" in value:
                    value["origin"] = "administrator-supplied"
                for child in value.values():
                    relabel(child)
                if "live_migration" in value:
                    for event in value["live_migration"]["events"]:
                        event["origin"] = "administrator"
                if value.get("schema") == 5:
                    # The older contract binds observations to exact base bytes.
                    # Recompute those bindings for this deliberately relabeled
                    # fixture; its unmodified validator must still accept it.
                    base_digest = digest(value["base"])
                    prefix = deepcopy(value)
                    prefix["storage_networking"]["events"] = []
                    for event in value["storage_networking"]["events"]:
                        payload = event["payload"]
                        if "base_digest" in payload:
                            payload["base_digest"] = base_digest
                        if "new_digest" in payload:
                            payload["previous_digest"] = base_digest
                            base_digest = digest(payload["record"])
                            payload["new_digest"] = base_digest
                        elif event["kind"] == "reopen":
                            payload["previous_digest"] = digest(prefix)
                        prefix["storage_networking"]["events"].append(deepcopy(event))
            elif isinstance(value, list):
                for child in value:
                    relabel(child)

        # Labels alone never prove a real deployment. This controlled input checks
        # that a synthetic issue cannot disappear inside administrator labels.
        relabel(data)
        session = HostMaintenanceSession.from_migration(
            validate_seed(data, self.at), self.at
        )
        self.assertFalse(session.summary(self.at)["practice_only"])
        if self.topology == "she":
            from host_maintenance_ui import HostMaintenanceWorkbook

            # A real-clock Open record is separate from the prior practice
            # timeline. It must preserve the new record's administrator origin.
            with tempfile.TemporaryDirectory() as root:
                directory = Path(root).resolve()
                path = directory / "admin.json"
                path.write_text(json.dumps(session.to_dict()))
                ui = HostMaintenanceWorkbook(directory, None, lambda: self.at)
                ui.install(
                    HostMaintenanceSession.from_migration(self.seed, self.at),
                    practice_at=self.at,
                )
                ui.import_path.value = str(path)
                ui.load_current()
                self.assertIsNone(ui.practice_at)
                self.assertEqual(ui.session.owner, session.owner)
                reopened = next(reversed(ui.session.events.values()))
                self.assertEqual(
                    (reopened["kind"], reopened["origin"]), ("reopen", "administrator")
                )
                self.assertFalse(ui.session.summary(self.at)["practice_only"])

        session.append(
            "issue",
            dict(
                subject_refs=[session.ref(session.owner)],
                blocking=False,
                summary="Synthetic issue in administrator-labeled input",
                evidence_refs=["Synthetic test evidence"],
            ),
            "synthetic",
            self.at,
        )
        restored = validate_payload(session.to_dict(), self.at)
        self.assertTrue(restored.summary(self.at)["practice_only"])
        self.assertFalse(restored.summary(self.at)["complete"])


class SHEReplayTests(ReplayTests):
    topology = "she"


if __name__ == "__main__":
    unittest.main()
