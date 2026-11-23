"""Synthetic maintenance examples exercise the real event model."""

from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))


class PracticeTests(unittest.TestCase):
    def test_partial_manual_move_preserves_unknown_terminal_host(self):
        from host_maintenance_practice import (
            start_practice,
            perform,
            observe,
            status,
            effect,
            cmp,
            refresh_phase,
        )
        from readiness_model import stamp

        now = datetime(2026, 11, 22, 12, tzinfo=timezone.utc)
        for topology in ("standalone", "she"):
            with self.subTest(topology=topology):
                session, at = start_practice(topology, now, route="manual")
                for target in ("test", "manager"):
                    perform(session, "monitor", at, target=target, outcome="partial")
                observe(session, "HM06", at)
                at += timedelta(seconds=1)
                for target in ("test", "manager"):
                    status(session, target, at)
                started = at + timedelta(seconds=1)
                ref = perform(session, "migrate-test", started, outcome="partial")
                operation = session.action_state(ref)
                original = deepcopy(operation["action"])
                self.assertEqual(operation["outcome"], "partial")
                self.assertIsNone(operation["report"]["ended_at"])
                self.assertIsNone(operation["report"]["returned"]["host_id"])
                self.assertEqual(
                    original["scope"]["source_host_id"],
                    session.plan["selected_host_id"],
                )
                self.assertEqual(
                    session.binding()["host_id"], session.plan["selected_host_id"]
                )

                ended = started + timedelta(seconds=2)
                reported = ended + timedelta(seconds=1)
                returned = deepcopy(original["returned"])
                returned.update(
                    host_id=session.plan["peer_host_id"], terminal_state="Up"
                )
                progress = session.append(
                    "action-progress",
                    dict(
                        action_ref=ref,
                        previous_report_ref=ref,
                        reported_at=reported.isoformat(),
                        ended_at=ended.isoformat(),
                        outcome="succeeded",
                        returned=returned,
                        effects=[
                            effect(
                                "placement",
                                original["scope"]["vm_id"],
                                session.plan["peer_host_id"],
                                ended,
                            )
                        ],
                        operation_match=cmp(),
                        details="Synthetic same-execution terminal migration report",
                        evidence_refs=["Synthetic final native operation correlation"],
                    ),
                    "synthetic",
                    reported,
                )
                completed = session.action_state(ref)
                self.assertEqual(completed["action"], original)
                self.assertEqual(completed["latest"]["id"], progress["id"])
                self.assertEqual(len(completed["reports"]), 2)
                self.assertEqual(completed["outcome"], "succeeded")
                self.assertFalse(completed["conflicts"])
                self.assertTrue(session.qualified(ref))
                self.assertEqual(
                    completed["report"]["returned"]["host_id"],
                    session.plan["peer_host_id"],
                )
                self.assertEqual(
                    completed["report"]["returned"]["boot_id"],
                    original["scope"]["boot_id"],
                )
                self.assertEqual(
                    session.binding()["host_id"], session.plan["peer_host_id"]
                )
                self.assertEqual(
                    session.binding()["boot_id"], original["scope"]["boot_id"]
                )
                self.assertTrue(
                    session.gate("enter", session.scope_for("enter"), reported)
                )

                ready = refresh_phase(
                    session, "evacuated", reported + timedelta(seconds=1), guest=True
                )
                for target in ("test", "manager"):
                    status(session, target, ready)
                for check in ("HM09", "HM10", "HM11", "HM12", "HM05"):
                    row = session.current(check)
                    self.assertGreater(stamp(row["observed_at"]), ended)
                    self.assertEqual(session.assess(row, ready)["status"], "PASS")
                for endpoint in session.template.plan["guest"]["endpoints"]:
                    row = session.current("HM13", endpoint["id"])
                    self.assertGreater(stamp(row["observed_at"]), ended)
                    self.assertEqual(session.assess(row, ready)["status"], "PASS")
                baseline = session.current("HM05")["values"]
                self.assertTrue(
                    all(
                        r["owner"] == session.owner
                        for r in [baseline["identity_ref"], *baseline["guest_refs"]]
                    )
                )
                scope = session.scope_for("enter")
                self.assertEqual(session.gate("enter", scope, ready), [])
                receipt = session.review("enter", scope, ready, "synthetic")
                self.assertEqual(session.resolve_ref(receipt)["action"], "enter")
                self.assertEqual(session.action_refs("migrate-test"), [ref])
                self.assertEqual(session.action_state(ref)["action"], original)

    def test_routes_preserve_original_migration_and_never_fake_engine_move(self):
        from host_maintenance_practice import complete_practice

        now = datetime(2026, 11, 22, 12, tzinfo=timezone.utc)
        cases = (
            (topology, route, source_index, engine_selected)
            for topology in ("standalone", "she")
            for route in ("automatic", "manual", "already-clear")
            for source_index in (0, 1)
            for engine_selected in ((False, True) if topology == "she" else (False,))
        )
        for topology, route, source_index, engine_selected in cases:
            with self.subTest(
                topology=topology,
                route=route,
                source_index=source_index,
                engine_selected=engine_selected,
            ):
                session, at = complete_practice(
                    topology,
                    now,
                    route=route,
                    engine_selected=engine_selected,
                    source_index=source_index,
                )
                summary = session.summary(at)
                self.assertTrue(summary["satisfied"], summary)
                self.assertTrue(summary["practice_only"])
                self.assertFalse(summary["complete"])
                self.assertEqual(session.seed.to_dict()["schema"], 7)
                hosts = session.plan["context"]["host_ids"]
                selected_index = (
                    source_index if route == "already-clear" else 1 - source_index
                )
                self.assertEqual(
                    session.plan["selected_host_id"], hosts[selected_index]
                )
                actions = [row["action"] for row in session.actions.values()]
                self.assertEqual(actions.count("enter"), 1)
                self.assertEqual(actions.count("activate"), 1)
                self.assertEqual(actions.count("migrate-test"), int(route == "manual"))
                engine = session.plan["engine"]
                engine_children = [
                    row
                    for rows in session.children.values()
                    for row in rows
                    if engine and row["vm_id"] == engine["vm_id"]
                ]
                self.assertEqual(
                    len(engine_children), int(topology == "she" and engine_selected)
                )

    def test_known_postentry_monitor_loss_returns_without_new_probes(self):
        from host_maintenance_practice import complete_practice

        now = datetime(2026, 11, 22, 12, tzinfo=timezone.utc)
        for topology in ("standalone", "she"):
            for target in ("test", "manager"):
                with self.subTest(topology=topology, target=target):
                    session, at = complete_practice(topology, now, monitor_loss=target)
                    result = session.summary(at)
                    self.assertFalse(result["satisfied"])
                    self.assertIn(
                        "Returned; continuity evidence incomplete", result["label"]
                    )
                    actions = list(session.actions.values())
                    self.assertEqual(sum(a["action"] == "activate" for a in actions), 1)
                    self.assertFalse(
                        any(
                            a["action"] in ("file-probe", "endpoint-probe")
                            for a in actions
                        )
                    )
                    monitor = next(
                        a
                        for a in actions
                        if a["action"] == "monitor" and a["scope"]["target"] == target
                    )
                    self.assertEqual(
                        session.action_state(session.ref(monitor["id"]))["outcome"],
                        "failed",
                    )
                    self.assertTrue(result["practice_only"])


if __name__ == "__main__":
    unittest.main()
