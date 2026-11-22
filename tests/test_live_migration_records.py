"""Strict schema7 import and every-occurrence accounting."""

from copy import deepcopy
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import tempfile
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from live_migration_records import (
    counts,
    check_bounds,
    read_payload,
    validate_payload,
    from_dict,
    report_html,
)
from template_vm_records import CAPS

NOW = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)


class BoundTests(unittest.TestCase):
    def test_every_sample_occurrence_and_refresh_counts(self):
        sample = dict(
            index=1,
            scheduled_at=NOW.isoformat(),
            observed_at=NOW.isoformat(),
            result="success",
            latency_ms=1,
        )
        data = dict(
            events=[
                dict(
                    kind="observe",
                    payload=dict(first_sample=sample, samples=[sample] * 5),
                ),
                dict(
                    kind="upstream-refresh",
                    payload=dict(record=dict(events=[dict(kind="observe")])),
                ),
                dict(kind="action-progress"),
                dict(kind="review"),
            ]
        )
        totals = counts(data)
        self.assertEqual(totals["events"], 5)
        self.assertEqual(totals["observations"], 8)
        self.assertEqual(totals["snapshots"], 2)
        self.assertEqual(totals["actions"], 2)

    def test_exact_aggregate_caps(self):
        for budget, key in (
            ("events", "events"),
            ("actions", "actions"),
            ("observations", "history"),
            ("snapshots", "snapshots"),
            ("issues", "issues"),
            ("transitions", "corrections"),
        ):
            values = (
                [dict(kind="cycle")] * CAPS[budget]
                if key == "events"
                else [{}] * CAPS[budget]
            )
            self.assertEqual(check_bounds({key: values})[budget], CAPS[budget])
            with self.assertRaisesRegex(ValueError, budget):
                check_bounds({key: values + [values[0]]})

    def test_reader_duplicate_nonfinite_utf8_symlink_directory(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "record.json"
            for raw in (
                b'{"schema":7,"schema":7}',
                b'{"x":NaN}',
                b'{"x":1e999}',
                b"\xff",
            ):
                p.write_bytes(raw)
                with self.assertRaises(ValueError):
                    read_payload(p)
            p.write_text("{}")
            link = Path(root) / "link.json"
            link.symlink_to(p)
            with self.assertRaises(ValueError):
                read_payload(link)
            with self.assertRaises(ValueError):
                read_payload(Path(root))

    def test_depth30_and31(self):
        value = "x"
        for _ in range(30):
            value = [value]
        check_bounds(value)
        with self.assertRaisesRegex(ValueError, "30"):
            check_bounds([value])


class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from live_migration_practice import complete_practice

        cls.fixture, cls.at = complete_practice("standalone", NOW)

    def test_exact_round_trip_and_reopen_retains_historical_coverage(self):
        old = self.fixture.to_dict()
        replayed = validate_payload(old, self.at)
        self.assertEqual(replayed.to_dict(), old)
        self.assertTrue(replayed.summary(self.at)["satisfied"])
        reopened = from_dict(old, self.at, "synthetic")
        self.assertEqual(reopened.result("LM11", now=self.at)[0], "PASS")
        self.assertEqual(reopened.result("LM06", now=self.at)[0], "STALE")
        self.assertEqual(reopened.to_dict()["base"], old["base"])

    def test_unknown_shape_kind_forward_ref_and_owner_collision(self):
        for mutate in (
            lambda d: d.update(extra=True),
            lambda d: d["live_migration"]["events"][0].update(kind="unknown"),
            lambda d: d.update(record_id=d["base"]["record_id"]),
            lambda d: d["live_migration"]["events"][1]["payload"].update(
                plan_ref=dict(owner=d["record_id"], id="future")
            ),
            lambda d: d.update(created_at=(self.at + timedelta(days=1)).isoformat()),
        ):
            data = self.fixture.to_dict()
            mutate(data)
            with self.assertRaises(ValueError):
                validate_payload(data, self.at)

    def test_html_escapes_text_and_preserves_original_event_times(self):
        s = deepcopy(self.fixture)
        s.append(
            "issue",
            dict(
                subject_refs=[s.ref(s.owner)],
                blocking=False,
                summary="<script>" + ("long" * 200),
                evidence_refs=["Synthetic only"],
            ),
            "synthetic",
            self.at,
        )
        html = report_html(s, self.at)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("Practice only", html)
        self.assertIn("overflow-wrap:anywhere", html)
        self.assertIn(s.to_dict()["created_at"], html)

    def test_actual_lm11_end_cannot_exceed_fixed_validation_instant(self):
        data = self.fixture.to_dict()
        row = next(
            e
            for e in data["live_migration"]["events"]
            if e["kind"] == "observe" and e["payload"]["check"] == "LM11"
        )
        row["payload"]["values"]["ended_at"] = (self.at + timedelta(days=1)).isoformat()
        with self.assertRaises(ValueError):
            validate_payload(data, self.at)

    def test_migration_diagram_distinguishes_engine_and_observed_placement(self):
        from live_migration_records import architecture_html

        markup = architecture_html(self.fixture)
        self.assertIn("<svg", markup)
        self.assertIn("Dedicated Engine", markup)
        self.assertIn("Intended move", markup)
        self.assertIn(self.fixture.plan["destination_host_id"], markup)
        self.assertIn("Observed test VM", markup)
