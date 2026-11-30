"""Standalone NFS next-day reconciliation keeps the existing journal once."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))

from deployment_practice import complete_practice
from storage_network_model import StorageNetworkSession
from storage_network_practice import practice_plan, start_practice
from storage_network_records import validate_payload


class NextDayStorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed, _ = start_practice(
            "standalone", datetime(2024, 11, 29, 10, tzinfo=timezone.utc)
        )

    def test_new_day_uses_bound_suffixes_and_rejects_rewritten_history(self):
        storage = deepcopy(self.seed)
        original = storage.to_dict()
        deployment = deepcopy(storage.base)
        target = datetime.fromisoformat(storage.horizon()) + timedelta(days=1)
        prep = deepcopy(deployment.b)
        prep.begin_cycle("Next day", target, target + timedelta(hours=1))
        deployment.sync_b(prep, "synthetic", target)
        update = deployment.to_dict()["deployment"]["events"][-1]["payload"]
        self.assertIn("updates", update)
        storage.reconcile(deployment, "synthetic", target)
        raw = storage.to_dict()
        new = raw["storage_networking"]["events"][-1]["payload"]
        self.assertEqual(
            new["events"], deployment.to_dict()["deployment"]["events"][-1:]
        )
        self.assertEqual(raw["base"], original["base"])
        self.assertEqual(
            raw["storage_networking"]["events"][:-1],
            original["storage_networking"]["events"],
        )
        self.assertEqual(validate_payload(raw, target).base.b.to_dict(), prep.to_dict())
        broken = deepcopy(raw)
        broken["storage_networking"]["events"][-1]["payload"]["events"] = []
        with self.assertRaisesRegex(ValueError, "digest"):
            validate_payload(broken, target)

    def test_previous_full_standalone_reconciliation_replays(self):
        deployment, at = complete_practice(
            "standalone", datetime(2026, 11, 29, 10, tzinfo=timezone.utc)
        )
        storage = StorageNetworkSession.from_deployment(deployment, at)
        storage.configure(practice_plan(deployment), "synthetic", at)
        deployment = deepcopy(deployment)
        t = at + timedelta(seconds=1)
        deployment.invalidate("synthetic", t)
        storage.reconcile(deployment, "synthetic", t)
        raw = storage.to_dict()
        payload = raw["storage_networking"]["events"][-1]["payload"]
        self.assertEqual(payload["record"], deployment.to_dict())
        self.assertEqual(validate_payload(raw, t).to_dict(), raw)

    def test_opening_standalone_storage_restores_three_earlier_form_sessions(self):
        from storage_network_ui import PoCWorkbook

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = root / "source.json"
            path.write_text(json.dumps(self.seed.to_dict()))
            book = PoCWorkbook(root)
            book.sn.path.value = str(path)
            book.sn.load_current()
            for label in (
                "Apply verification cycle",
                "Refresh current A dependencies",
                "Reconcile preparation",
                "Reconcile deployment",
                "Begin fresh cycle",
            ):
                self.assertIn(label, book.sn.message.value)
            self.assertEqual(book.d.session.to_dict(), self.seed.base.to_dict())
            self.assertEqual(book.b.session.to_dict(), self.seed.base.b.to_dict())
            self.assertEqual(
                book.a.session.to_dict(), self.seed.base.b._data["current_a"]
            )
            self.assertTrue(book.sn._linked_digest)

    def test_opening_standalone_deployment_restores_the_readiness_form(self):
        from storage_network_ui import PoCWorkbook

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = root / "source.json"
            path.write_text(json.dumps(self.seed.base.to_dict()))
            book = PoCWorkbook(root)
            book.d.path.value = str(path)
            book.d.load_current()
            self.assertEqual(
                book.a.session.to_dict(), self.seed.base.b._data["current_a"]
            )

    def test_editing_readiness_while_preparation_expired_keeps_draft_guard(self):
        from storage_network_ui import PoCWorkbook

        with tempfile.TemporaryDirectory() as directory:
            w = PoCWorkbook(Path(directory).resolve())
            w.sn.restore_linked(deepcopy(self.seed))
            b = w.b
            rev = b.session.revision
            w.a.cycle_name.value = "Next day"
            b.sync_a()
            self.assertTrue(b.session.pending)
            self.assertEqual(b.session.revision, rev)
            self.assertTrue(b._a_changed)

    def test_renewing_a_previous_cycle_row_preserves_new_peer_evidence(self):
        from storage_network_ui import PoCWorkbook

        with tempfile.TemporaryDirectory() as directory:
            w = PoCWorkbook(Path(directory).resolve())
            w.sn.restore_linked(deepcopy(self.seed))
            b = w.b
            b.stage.value = ("storage-attach", "host01", "vm-data")
            b.check.value = "storage-attach|P01|host01||software"
            now = datetime.now(timezone.utc)
            b.cycle_fields["id"].control.value = "Fresh B"
            b.cycle_fields["start"].control.value = now.isoformat()
            b.cycle_fields["expiry"].control.value = (
                now + timedelta(hours=2)
            ).isoformat()
            b.cycle_apply.click()
            self.assertEqual(b.session.cycle["id"], "Fresh B", b.message.value)
            rev = b.session.revision
            b.metadata["reviewer"].control.value = "Fresh observer"
            self.assertIn("evidence", b._dirty)
            self.assertEqual(b.session.revision, rev)

    def test_migration_exports_exact_storage_without_replacing_last_migration_save(
        self,
    ):
        from live_migration_practice import complete_practice
        from live_migration_ui import LiveMigrationWorkbook

        start = datetime(2024, 11, 29, 10, tzinfo=timezone.utc)
        migration, at = complete_practice("standalone", start)
        now = at + timedelta(days=1)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            panel = LiveMigrationWorkbook(root, None, clock=lambda: now)
            panel.install(migration)
            saved = panel.save_current()
            original = saved.read_bytes()
            path = panel.save_retained_storage()
            self.assertNotEqual(path, saved)
            self.assertEqual(panel.last_json, saved)
            self.assertEqual(saved.read_bytes(), original)
            self.assertEqual(
                json.loads(path.read_bytes()), migration.upstream.to_dict()
            )
            self.assertIn(str(path), panel.message.value)
            panel.import_path.value = str(path)
            with self.assertRaisesRegex(ValueError, "pending drafts"):
                panel.save_retained_storage()
            self.assertEqual(set(root.glob("*.json")), {path, saved})
