"""Whole serialized budgets and transactional strict-reader boundaries."""

from copy import deepcopy
from pathlib import Path
import json
import os
import tempfile
import unittest
import test_template_vm_records as records_fixture
from template_vm_records import (
    CAPS,
    check_bounds,
    counts,
    read_payload,
    validate_payload,
    continue_storage,
    from_dict,
)
from preparation_records import MAX_BYTES


class BoundsTests(unittest.TestCase):
    setUpClass = classmethod(records_fixture.RecordTests.setUpClass.__func__)
    session = records_fixture.RecordTests.session

    def test_each_aggregate_exact_cap_and_one_over(self):
        forms = {
            "events": lambda n: {"events": [{"kind": "cycle"}] * n},
            "actions": lambda n: {"actions": [{}] * n},
            "observations": lambda n: {"history": [{}] * n},
            "snapshots": lambda n: {"snapshots": [{}] * n},
            "issues": lambda n: {"issues": [{}] * n},
            "transitions": lambda n: {"transitions": [{}] * n},
        }
        for name, build in forms.items():
            with self.subTest(name=name):
                self.assertEqual(check_bounds(build(CAPS[name]))[name], CAPS[name])
                with self.assertRaisesRegex(ValueError, name):
                    check_bounds(build(CAPS[name] + 1))

    def test_progress_and_repeated_nested_snapshots_count_each_occurrence(self):
        source = self.session().to_dict()
        baseline = counts(source)
        repeated = {
            "events": [
                {
                    "kind": "upstream-reconcile",
                    "payload": {"record": deepcopy(source["base"])},
                },
                {"kind": "action-progress"},
            ]
        }
        actual = counts({"base": source, "template_vm": repeated})
        for key in CAPS:
            extra = (
                2 if key == "events" else 1 if key in ("actions", "snapshots") else 0
            )
            self.assertEqual(actual[key], baseline[key] * 2 + extra)

    def test_canonical_bytes_boundary_and_compact_expansion(self):
        unit = ["x" * 2000] * 1000
        small = json.dumps(unit, separators=(",", ":")).encode()
        self.assertLess(len(small), MAX_BYTES)
        # One-character indentation of a deep list makes canonical output much larger.
        value = ["x" * 2000] * 2070
        for _ in range(25):
            value = [value]
        compact = json.dumps(value, separators=(",", ":")).encode()
        self.assertLess(len(compact), MAX_BYTES)
        with self.assertRaisesRegex(ValueError, "MiB"):
            check_bounds(value)

    def test_reader_duplicate_nonfinite_utf8_symlink_regular_and_raw_size(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = root / "input.json"
            for data in (
                b'{"schema":6,"schema":6}',
                b'{"value":NaN}',
                b'{"value":1e999}',
                b"\xff",
                b" " * (MAX_BYTES + 1),
            ):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    read_payload(path)
            path.write_text("{}")
            link = root / "link.json"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                read_payload(link)
            with self.assertRaises(ValueError):
                read_payload(root)

    def test_empty_reopen_has_explicit_origin_and_no_cycle(self):
        original = self.session().to_dict()
        opened = from_dict(original, self.at, "synthetic")
        e = opened.to_dict()["template_vm"]["events"][-1]
        self.assertEqual(e["kind"], "reopen")
        self.assertEqual(e["origin"], "synthetic")
        self.assertIsNone(e["payload"]["previous_cycle_ref"])
        self.assertFalse(opened.summary(self.at)["satisfied"])
        self.assertEqual(opened.to_dict()["base"], original["base"])

    def test_forward_reference_and_immutable_upstream_prefix_reject(self):
        s = self.session()
        old = s.to_dict()
        foreign = {"owner": s.owner, "id": "future"}
        with self.assertRaises(ValueError):
            s.append(
                "reopen",
                {"reason": "reopen", "previous_cycle_ref": foreign},
                "synthetic",
                self.at,
            )
        self.assertEqual(s.to_dict(), old)
        raw = self.storage.to_dict()
        raw["storage_networking"]["events"][0]["payload"]["reason"] = "changed history"
        with self.assertRaises(ValueError):
            s.append(
                "upstream-reconcile",
                {"record": raw, "previous_ref": None},
                "synthetic",
                self.at,
            )
        self.assertEqual(s.to_dict(), old)

    def test_old_subtree_validation_is_not_weakened(self):
        raw = self.session().to_dict()
        raw["base"]["storage_networking"]["events"][0]["origin"] = "invented"
        with self.assertRaises(ValueError):
            validate_payload(raw, self.at)
        raw = self.session().to_dict()
        raw["base"]["schema"] = 6
        with self.assertRaises(ValueError):
            validate_payload(raw, self.at)

    def test_synthetic_nonobservation_event_taints_provenance(self):
        s = self.session()
        s.reopen("administrator-supplied", self.at)
        self.assertEqual(s.origins(), {"synthetic", "administrator-supplied"})
        self.assertIn("Practice only", s.summary(self.at)["provenance"])

    def test_exact_raw_and_canonical_byte_limits(self):
        value = ["x" * 2000] * ((MAX_BYTES // 2006) - 1)
        value.append("")
        remaining = MAX_BYTES - len(
            json.dumps(value, indent=2, ensure_ascii=False).encode()
        )
        while remaining > 2000:
            value[-1] = "x" * 2000
            value.append("")
            remaining = MAX_BYTES - len(
                json.dumps(value, indent=2, ensure_ascii=False).encode()
            )
        self.assertGreaterEqual(remaining, 0)
        value[-1] = "x" * remaining
        self.assertEqual(
            len(json.dumps(value, indent=2, ensure_ascii=False).encode()), MAX_BYTES
        )
        check_bounds(value)
        # Add one byte while keeping every string individually within its limit.
        value[-1] += "x"
        with self.assertRaisesRegex(ValueError, "MiB"):
            check_bounds(value)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root).resolve() / "record.json"
            path.write_bytes(b"{}" + b" " * (MAX_BYTES - 2))
            self.assertEqual(read_payload(path), {})
            path.write_bytes(b"{}" + b" " * (MAX_BYTES - 1))
            with self.assertRaises(ValueError):
                read_payload(path)

    def test_depth_limits_remain_independent(self):
        from template_vm_catalog import limits as limits6
        from preparation_records import limits as old_limits

        old = "x"
        for _ in range(24):
            old = [old]
        old_limits(old)
        with self.assertRaises(ValueError):
            old_limits([old])
        outer = old
        for _ in range(5):
            outer = [outer]
        limits6(outer)
        with self.assertRaises(ValueError):
            limits6([outer])
        with self.assertRaises(ValueError):
            old_limits(outer)

    def test_public_constructor_append_save_and_import_preflight_transactionally(self):
        from unittest.mock import patch
        from template_vm_model import TemplateVMSession
        from template_vm_records import save_record

        s = self.session()
        raw = s.to_dict()
        size = len(json.dumps(raw, indent=2, ensure_ascii=False).encode())
        with patch("template_vm_records.MAX_BYTES", size - 1):
            with self.assertRaisesRegex(ValueError, "MiB"):
                TemplateVMSession.from_storage(self.storage, self.at)
            with self.assertRaisesRegex(ValueError, "MiB"):
                validate_payload(raw, self.at)
            with tempfile.TemporaryDirectory() as directory:
                with self.assertRaisesRegex(ValueError, "MiB"):
                    save_record(s, directory, self.at)
                self.assertEqual(list(Path(directory).iterdir()), [])
        with patch("template_vm_records.MAX_BYTES", size):
            with self.assertRaisesRegex(ValueError, "MiB"):
                s.reopen("synthetic", self.at)
        self.assertEqual(s.to_dict(), raw)
