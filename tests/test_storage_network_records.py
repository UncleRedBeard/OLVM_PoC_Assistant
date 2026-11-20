"""Schema5 chronology/provenance protects immutable supplied history."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from deployment_practice import complete_practice

NOW = datetime(2026, 11, 19, 13, tzinfo=timezone.utc)


class StorageNetworkRecordTests(unittest.TestCase):
    def test_extension_id_cannot_reuse_seed_event_identity(self):
        from storage_network_practice import start_practice
        from storage_network_records import validate_payload

        s, at = start_practice("standalone", NOW)
        data = s.to_dict()
        data["storage_networking"]["events"][0]["id"] = data["base"]["deployment"][
            "events"
        ][-1]["id"]
        with self.assertRaises(ValueError):
            validate_payload(data, at)

    def test_boolean_revision_and_generation_are_not_integers(self):
        from storage_network_practice import start_practice, observe
        from storage_network_records import validate_payload

        s, at = start_practice("standalone", NOW)
        observe(s, "SN01", at)
        for field in ("revision", "generation"):
            data = s.to_dict()
            data["storage_networking"]["events"][-1]["payload"][field] = True
            with self.assertRaises(ValueError):
                validate_payload(data, at)

    def seed(self):
        from storage_network_model import StorageNetworkSession

        d, at = complete_practice("standalone", NOW)
        return StorageNetworkSession.from_deployment(d, at), at

    def test_empty_future_envelope_rejected(self):
        from storage_network_records import validate_payload

        s, at = self.seed()
        data = s.to_dict()
        data["created_at"] = (at + timedelta(seconds=1)).isoformat()
        with self.assertRaises(ValueError):
            validate_payload(data, at)
        self.assertEqual(validate_payload(s.to_dict(), at).to_dict(), s.to_dict())

    def test_lifecycle_origins_cannot_be_erased(self):
        from storage_network_records import validate_payload

        s, at = self.seed()
        s.begin_cycle(
            "Reviewed cycle",
            at,
            at + timedelta(minutes=10),
            "administrator-supplied",
            at,
        )
        self.assertEqual(s.origins(), {"synthetic", "administrator-supplied"})
        reopened = validate_payload(s.to_dict(), at)
        self.assertEqual(reopened.origins(), s.origins())
        self.assertIn("Mixed", reopened.summary(at)["provenance"])

    def test_missing_or_redundant_origin_rejected(self):
        from storage_network_records import validate_payload

        s, at = self.seed()
        s.begin_cycle("Practice", at, at + timedelta(minutes=10), "synthetic", at)
        for mutation in ("missing", "redundant"):
            data = s.to_dict()
            event = data["storage_networking"]["events"][0]
            if mutation == "missing":
                del event["origin"]
            else:
                event["payload"]["origin"] = "synthetic"
            with self.assertRaises(ValueError):
                validate_payload(data, at)


if __name__ == "__main__":
    unittest.main()


class Schema5ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from storage_network_practice import start_practice

        cls.fixture, cls.at = start_practice("standalone", NOW)

    def sample(self):
        return deepcopy(self.fixture), self.at

    def test_seed_nested_chronology_and_empty_envelope_neighbors(self):
        from storage_network_records import validate_payload

        s, at = self.sample()
        original = s.to_dict()
        self.assertEqual(validate_payload(original, at).to_dict(), original)
        for path in ("created_at", "cycle"):
            data = deepcopy(original)
            if path == "created_at":
                data["base"]["created_at"] = (at + timedelta(seconds=1)).isoformat()
            else:
                data["base"]["preparation"]["cycle"]["start"] = (
                    at + timedelta(seconds=1)
                ).isoformat()
            with self.assertRaises(ValueError):
                validate_payload(data, at)
        s.begin_cycle(
            "future expiry is allowed", at, at + timedelta(minutes=2), "synthetic", at
        )
        self.assertEqual(
            validate_payload(s.to_dict(), at).cycle["expiry"], s.cycle["expiry"]
        )

    def test_every_retained_event_requires_one_common_origin(self):
        from storage_network_practice import observe, effects
        from storage_network_records import validate_payload

        s, at = self.sample()
        r = s.capture_review(
            "domain-create", "host01", "Reviewer", "Review", "synthetic", at
        )
        s.record_action(
            "domain-create",
            "host01",
            r,
            at.isoformat(),
            at.isoformat(),
            "completed",
            effects(at, attached=True),
            "Operator",
            "Simulated action",
            "synthetic",
            at,
        )
        observe(s, "SN07", at)
        iid = s.record_issue(
            ["SN07"], "Match", "Mismatch", "Blocked", "SC", "synthetic", at
        )
        s.correct(
            iid,
            at.isoformat(),
            at.isoformat(),
            "completed",
            "Simulated correction",
            "synthetic",
            at,
        )
        observe(s, "SN07", at)
        s.resolve(iid, [s.observations["SN07"]["id"]], "Fresh recheck", "synthetic", at)
        s.invalidate(["SN08"], at.isoformat(), "Review changed facts", "synthetic", at)
        s.begin_cycle("Next cycle", at, at + timedelta(minutes=2), "synthetic", at)
        s.reopen("synthetic", at)
        data = s.to_dict()
        for index, event in enumerate(data["storage_networking"]["events"]):
            for mutation in (
                "missing",
                "unsupported",
                "origin",
                "provenance",
                "aggregate",
            ):
                with self.subTest(kind=event["kind"], mutation=mutation):
                    bad = deepcopy(data)
                    e = bad["storage_networking"]["events"][index]
                    if mutation == "missing":
                        del e["origin"]
                    elif mutation == "unsupported":
                        e["origin"] = "inferred"
                    else:
                        e["payload"][mutation] = "synthetic"
                    with self.assertRaises(ValueError):
                        validate_payload(bad, at)

    def test_synthetic_issue_on_simulated_admin_seed_is_permanently_mixed(self):
        from deployment_records import validate_payload as validate_deployment
        from storage_network_model import StorageNetworkSession
        from storage_network_practice import practice_plan
        from storage_network_records import validate_payload, report_html

        d, at = complete_practice("standalone", NOW)
        raw = d.to_dict()

        def relabel(v):
            if isinstance(v, dict):
                for k, x in v.items():
                    if k == "origin":
                        v[k] = "administrator-supplied"
                    else:
                        relabel(x)
            elif isinstance(v, list):
                for x in v:
                    relabel(x)

        relabel(raw)
        d = validate_deployment(raw, at)
        for issue_origin, correction_origin in (
            ("synthetic", "administrator-supplied"),
            ("administrator-supplied", "synthetic"),
        ):
            s = StorageNetworkSession.from_deployment(d, at)
            s.configure(practice_plan(d), "administrator-supplied", at)
            self.assertEqual(s.origins(), {"administrator-supplied"})
            iid = s.record_issue(
                ["SN07"],
                "SIMULATED administrator fixture",
                "SIMULATED mismatch",
                "Test only",
                "Synthetic reviewer",
                issue_origin,
                at,
            )
            s.correct(
                iid,
                at.isoformat(),
                at.isoformat(),
                "completed",
                "SIMULATED correction",
                correction_origin,
                at,
            )
            s.submit(
                "SN07",
                __import__("storage_network_catalog").expected(s.plan, "SN07"),
                at.isoformat(),
                "administrator-supplied",
                "SIMULATED reviewer",
                "Test only",
                "Simulated observation",
                at,
            )
            s.resolve(
                iid,
                [s.observations["SN07"]["id"]],
                "SIMULATED resolution",
                "administrator-supplied",
                at,
            )
            s.reopen("administrator-supplied", at)
            checked = validate_payload(s.to_dict(), at)
            self.assertEqual(checked.origins(), {"synthetic", "administrator-supplied"})
            self.assertIn("Mixed", checked.summary(at)["provenance"])
            self.assertFalse(checked.summary(at)["complete"])
            self.assertIn("Mixed", report_html(checked, at))

    def test_aggregate_receipts_include_seed_and_exact_boundary(self):
        from storage_network_records import validate_payload
        from uuid import uuid4

        s, at = self.sample()
        s.capture_review(
            "domain-create", "host01", "Reviewer", "Review", "synthetic", at
        )
        raw = s.to_dict()

        def budget(v):
            total = 0
            if isinstance(v, dict):
                for k, x in v.items():
                    if k == "snapshots":
                        total += len(x)
                    if k == "events":
                        total += sum(
                            e["kind"] in ("review", "base-reconcile") for e in x
                        )
                    total += budget(x)
            elif isinstance(v, list):
                total += sum(budget(x) for x in v)
            return total

        events = raw["storage_networking"]["events"]
        template = deepcopy(events[-1])
        while budget(raw) < 100:
            e = deepcopy(template)
            e.update(id=str(uuid4()), sequence=len(events) + 1)
            events.append(e)
        self.assertEqual(budget(raw), 100)
        validate_payload(raw, at)
        e = deepcopy(template)
        e.update(id=str(uuid4()), sequence=len(events) + 1)
        events.append(e)
        with self.assertRaisesRegex(ValueError, "snapshots"):
            validate_payload(raw, at)

    def test_unknown_fields_types_limits_and_hashes_reject(self):
        from storage_network_records import validate_payload

        s, at = self.sample()
        mutations = [
            lambda d: d.update(extra=True),
            lambda d: d.update(schema=True),
            lambda d: d["storage_networking"].update(ruleset="future"),
            lambda d: d["storage_networking"]["sources"].update(id="future"),
            lambda d: d["storage_networking"]["events"][0].update(sequence=True),
            lambda d: d["storage_networking"]["events"][0]["payload"].update(
                reason="x" * 2001
            ),
            lambda d: d["storage_networking"]["events"][0]["payload"]["plan"][
                "network"
            ].update(mtu=float("nan")),
        ]
        for mutation in mutations:
            data = s.to_dict()
            mutation(data)
            with self.assertRaises(ValueError):
                validate_payload(data, at)
        s.reopen("synthetic", at)
        data = s.to_dict()
        data["storage_networking"]["events"][-1]["payload"]["previous_digest"] = (
            "0" * 64
        )
        with self.assertRaises(ValueError):
            validate_payload(data, at)

    def test_reopen_preserves_history_and_historical_preview(self):
        from storage_network_records import (
            from_dict,
            historical_record,
            continue_deployment,
        )
        from storage_network_practice import observe

        s, at = self.sample()
        observe(s, "SN07", at)
        raw = s.to_dict()
        reopened = from_dict(raw, at, origin="synthetic")
        self.assertEqual(
            reopened.to_dict()["storage_networking"]["events"][:-1],
            raw["storage_networking"]["events"],
        )
        self.assertEqual(reopened.observations["SN07"], s.observations["SN07"])
        self.assertEqual(reopened.result("SN07", at)[0], "STALE")
        preview = historical_record(raw["base"], at)
        fresh = continue_deployment(preview["data"], at)
        self.assertEqual(fresh.to_dict()["base"], raw["base"])
        self.assertEqual(fresh.to_dict()["storage_networking"]["events"], [])

    def test_escaped_html_retains_long_ids_issues_and_origins(self):
        from storage_network_records import report_html

        s, at = self.sample()
        s.record_issue(
            ["SN07"],
            "<script>alert(1)</script>",
            "<img src=x onerror=alert(1)>",
            "Practice only",
            "Reviewer " + "x" * 95,
            "synthetic",
            at,
        )
        html = report_html(s, at)
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("<img src=x", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("overflow-wrap:anywhere", html)
        for word in (
            "SN02",
            "SN03",
            "SN07",
            "SN08",
            "synthetic",
            "Later",
            "Guest connectivity",
        ):
            self.assertIn(word, html)

    def test_plan_object_ids_cannot_collide_with_events(self):
        from storage_network_records import validate_payload

        s, at = self.sample()
        raw = s.to_dict()
        e = raw["storage_networking"]["events"][0]
        e["payload"]["plan"]["storage"]["plan_id"] = e["id"]
        with self.assertRaises(ValueError):
            validate_payload(raw, at)


class Schema5CorrectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from storage_network_practice import complete_storage_practice

        cls.complete, cls.at = complete_storage_practice("standalone", NOW)

    def test_p04_references_must_precede_both_host_checks(self):
        from storage_network_records import validate_payload

        valid = self.complete.to_dict()
        self.assertTrue(validate_payload(valid, self.at).summary(self.at)["satisfied"])
        for key in ("SN02", "SN03"):
            with self.subTest(key=key):
                data = deepcopy(valid)
                events = data["storage_networking"]["events"]
                row = next(
                    e
                    for e in events
                    if e["kind"] == "observe" and e["payload"]["key"] == key
                )
                first_ref = next(
                    e
                    for e in events
                    if e["id"] == row["payload"]["values"]["prepare_ref"]
                )
                events.remove(row)
                events.insert(events.index(first_ref), row)
                for n, e in enumerate(events, 1):
                    e["sequence"] = n
                with self.assertRaises(ValueError):
                    validate_payload(data, self.at)

    def test_prior_p04_reference_requires_correct_host_part_and_resource(self):
        from storage_network_records import validate_payload

        for key, other in (("SN02", "SN03"), ("SN03", "SN02")):
            for mutation in ("host", "part", "event", "resource"):
                with self.subTest(key=key, mutation=mutation):
                    data = self.complete.to_dict()
                    events = data["storage_networking"]["events"]
                    row = next(
                        e
                        for e in events
                        if e["kind"] == "observe" and e["payload"]["key"] == key
                    )
                    peer = next(
                        e
                        for e in events
                        if e["kind"] == "observe" and e["payload"]["key"] == other
                    )
                    v = row["payload"]["values"]
                    if mutation == "host":
                        v["prepare_ref"] = peer["payload"]["values"]["prepare_ref"]
                    elif mutation == "part":
                        v["prepare_ref"] = v["access_ref"]
                    elif mutation == "event":
                        v["prepare_ref"] = events[0]["id"]
                    else:
                        v["resource_id"] = "another-resource"
                    with self.assertRaises(ValueError):
                        validate_payload(data, self.at)

    def test_record_owner_collision_rejected_only_by_schema5(self):
        from storage_network_records import validate_payload
        from deployment_records import validate_payload as legacy_validate
        from storage_network_model import StorageNetworkSession

        d, at = complete_practice("standalone", NOW)
        s = StorageNetworkSession.from_deployment(d, at)
        data = s.to_dict()
        data["base"]["record_id"] = data["base"]["preparation"]["record_id"]
        legacy = legacy_validate(data["base"], at)
        with self.assertRaises(ValueError):
            validate_payload(data, at)
        with self.assertRaises(ValueError):
            StorageNetworkSession.from_deployment(legacy, at)
        data = s.to_dict()
        data["record_id"] = data["base"]["record_id"]
        with self.assertRaises(ValueError):
            validate_payload(data, at)

    def test_repeated_record_snapshots_remain_valid(self):
        from storage_network_model import StorageNetworkSession
        from storage_network_records import validate_payload

        d, at = complete_practice("standalone", NOW)
        s = StorageNetworkSession.from_deployment(d, at)
        s.reconcile(d, "synthetic", at)
        self.assertEqual(validate_payload(s.to_dict(), at).to_dict(), s.to_dict())
