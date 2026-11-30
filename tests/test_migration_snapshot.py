"""Single-snapshot transport stays lossless, bounded and independent of site names."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from live_migration_catalog import SHE_RULESET
from live_migration_records import check_bounds, counts, storage_form, stored_input
from migration_snapshot import compact, expand, pretty, snapshot_chain


def example():
    # Distinct names and a different presentation order than either training save.
    old = {
        "target": "site-a",
        "context": {"rationale": "retain" * 150},
        "observations": {"zulu": {"time": 2}, "alfa": {"time": 1}},
    }
    current = deepcopy(old)
    current.update(
        target="west wing",
        observations={
            "new kind|node-blue|service": {"time": 3},
            "alfa": {"time": 1},
            "zulu": {"time": 4},
        },
    )
    dep = {
        "schema": 4,
        "deployment": {
            "events": [
                {"kind": "note", "payload": {}},
                *[
                    {"kind": "preparation", "payload": {"record": record}}
                    for record in (old, current)
                ],
            ]
        },
    }
    return {
        "schema": 7,
        "base": {"schema": 6, "base": {"schema": 5, "base": dep}},
        "live_migration": {
            "ruleset": SHE_RULESET,
            "events": [
                {
                    "kind": "upstream-refresh",
                    "payload": {
                        "previous_digest": "a",
                        "new_digest": "b",
                        "events": [],
                    },
                },
            ],
        },
    }


class SnapshotEncodingTests(unittest.TestCase):
    cap = 4

    def test_replacement_rows_always_count_and_unchanged_rows_recover_in_order(self):
        baseline = example()
        folded = compact(baseline, counts, self.cap)
        self.assertEqual(counts(baseline)["observations"], 5)
        self.assertEqual(counts(folded)["observations"], 4)
        self.assertEqual(pretty(expand(folded, counts, self.cap)), pretty(baseline))
        self.assertIs(compact(baseline, counts, 5), baseline)

    def test_unsupported_snapshot_uses_ordinary_representation(self):
        record = example()
        snapshot_chain(record)[1]["payload"]["record"]["context"][
            "rationale"
        ] = "distinct"
        self.assertIs(compact(record, counts, self.cap), record)

    def test_stored_occurrences_keep_the_1000_limit(self):
        logical = example()
        events = logical["live_migration"]["events"]
        events.extend({"kind": "observe"} for _ in range(996))
        wire = storage_form(logical)
        self.assertEqual(counts(logical)["observations"], 1001)
        self.assertEqual(check_bounds(wire)["observations"], 1000)
        self.assertEqual(stored_input(wire), logical)
        with self.assertRaisesRegex(ValueError, "Aggregate observations"):
            stored_input(logical)
        events.append({"kind": "observe"})
        with self.assertRaisesRegex(ValueError, "Aggregate observations"):
            check_bounds(logical)

    def test_never_encodes_a_second_historical_snapshot(self):
        logical = example()
        snap = snapshot_chain(logical)[0]
        journal = logical["base"]["base"]["base"]["deployment"]["events"]
        journal.insert(0, deepcopy(snap))
        folded = compact(logical, counts, self.cap)
        self.assertIsNot(folded, logical)
        self.assertIs(compact(folded, counts, self.cap), folded)

    def test_malformed_encodings_leave_the_input_unchanged(self):
        folded = compact(example(), counts, self.cap)

        def item(record):
            return snapshot_chain(record)[1]["payload"]

        for case, mutate in (
            ("reordered", lambda v: item(v)["observation_order"].reverse()),
            (
                "duplicate",
                lambda v: item(v)["observation_order"].__setitem__(0, "alfa"),
            ),
            (
                "unknown",
                lambda v: item(v)["observation_order"].__setitem__(0, "missing"),
            ),
            ("digest", lambda v: item(v).update(original_pretty_sha256="0" * 64)),
            ("wrong previous", lambda v: item(v).update(previous="0" * 64)),
            ("bad result", lambda v: item(v).update(result="0" * 64)),
            (
                "arbitrary field",
                lambda v: item(v)["updates"][0].update(path=["context", "value"]),
            ),
            (
                "history reference",
                lambda v: item(v)["updates"][0].update(path=["history"], append=[]),
            ),
            (
                "wrong position",
                lambda v: snapshot_chain(v)[0]["payload"].update(observation_order=[]),
            ),
        ):
            with self.subTest(case=case):
                malformed = deepcopy(folded)
                mutate(malformed)
                before = pretty(malformed)
                with self.assertRaises(ValueError):
                    expand(malformed, counts, self.cap)
                self.assertEqual(pretty(malformed), before)
