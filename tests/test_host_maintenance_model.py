"""Schema8 continuation and transactional journal contracts."""

import sys
import unittest
from pathlib import Path
from copy import deepcopy
from datetime import datetime, timezone, timedelta

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from live_migration_practice import complete_practice
from host_maintenance_model import HostMaintenanceSession


class MaintenanceModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed, cls.at = complete_practice(
            "standalone", datetime(2026, 1, 1, tzinfo=timezone.utc)
        )

    def test_empty_continuation_preserves_seed_and_does_not_invent_plan(self):
        before = self.seed.to_dict()
        s = HostMaintenanceSession.from_migration(self.seed, self.at)
        self.assertEqual(s.to_dict()["base"], before)
        self.assertEqual(s.to_dict()["schema"], 8)
        self.assertEqual(s.to_dict()["host_maintenance"]["events"], [])
        self.assertIsNone(s.plan)
        self.assertEqual(s.binding()["host_id"], self.seed.placement)
        self.assertEqual(self.seed.to_dict(), before)

    def test_rejected_event_keeps_entire_active_record(self):
        s = HostMaintenanceSession.from_migration(self.seed, self.at)
        before = s.to_dict()
        with self.assertRaises(ValueError):
            s.append("reopen", {"reason": "bad", "extra": 1}, "synthetic", self.at)
        self.assertEqual(s.to_dict(), before)

    def test_reopen_does_not_rewrite_seed_or_create_an_action(self):
        s = HostMaintenanceSession.from_migration(self.seed, self.at)
        s.reopen("synthetic", self.at + timedelta(seconds=1))
        self.assertTrue(s.needs_cycle)
        self.assertFalse(s.actions)
        self.assertEqual(s.to_dict()["base"], self.seed.to_dict())

    def test_local_late_change_to_inherited_start_remains_a_history_blocker(self):
        s = HostMaintenanceSession.from_migration(self.seed, self.at)
        migration = self.seed.migration()
        s.append(
            "change",
            dict(
                targets=[self.seed.ref(migration["id"])],
                effective_at=migration["started_at"],
                reason="Late original migration prerequisite discovery",
                evidence_refs=["Synthetic retained evidence"],
            ),
            "synthetic",
            self.at + timedelta(seconds=1),
        )
        self.assertTrue(s.history_blockers(self.at + timedelta(seconds=1)))
        s.reopen("synthetic", self.at + timedelta(seconds=2))
        self.assertTrue(s.history_blockers(self.at + timedelta(seconds=2)))

    def test_stale_seed_cannot_be_certified_as_current(self):
        with self.assertRaises(ValueError):
            HostMaintenanceSession.from_migration(
                self.seed, self.at + timedelta(days=1)
            )


if __name__ == "__main__":
    unittest.main()
