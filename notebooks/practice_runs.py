"""Regenerate supported synthetic profiles with the existing evidence builders."""

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timedelta
import re

from preparation_model import identifier, require, restore_a, synthetic_preparation
from readiness_model import stamp, synthetic_session, utcnow
from session_mode import origins, panels

STAGES = {
    2: "Checkpoint A · readiness",
    3: "Checkpoint B · preparation",
    4: "Deploy and verify",
    5: "Storage and networks",
    6: "Template and test VM",
    7: "Live migration",
    8: "Host maintenance",
}
PROFILES = {
    "NFS": "OL8 · UEK R7 · NFS",
    "FC": "OL8 · UEK R7 · Fibre Channel",
    "iSCSI": "OL8 · UEK R7 · iSCSI",
    "ol9": "OL9 · UEK R8 · NFS",
}
SCENARIOS = {
    "complete": "Complete example",
    "missing": "Missing host02 storage",
    "failure": "Wrong host OS",
}
CUSTOM = (
    "This is a custom exercise. Continue manually or choose a supported "
    "profile under New practice. No readings have been replaced."
)


@dataclass(frozen=True)
class Profile:
    topology: str
    stage: int
    protocol: str
    scenario: str = "complete"
    source: int | None = None
    route: str = "already-clear"
    engine_selected: bool = False

    @property
    def source_index(self):
        return int(self.topology == "she") if self.source is None else self.source

    def description(self):
        topology = "Two-node SHE" if self.topology == "she" else "Three-node standalone"
        label = f"{topology} · {PROFILES[self.protocol]} · {STAGES[self.stage]}"
        if self.scenario != "complete":
            label += " · " + SCENARIOS[self.scenario]
        if self.stage == 6:
            label += f" · guest on host0{1+self.source_index}"
        if self.stage >= 7:
            label += f" · host0{1+self.source_index} → host0{2-self.source_index}"
        if self.stage == 8:
            label += " · " + self.route
            if self.topology == "she":
                label += " · Manager on " + (
                    "selected host" if self.engine_selected else "peer"
                )
        return label

    def validate(self):
        require(self.topology in ("standalone", "she"), "Choose the deployment first.")
        require(
            self.stage in STAGES
            and self.protocol in PROFILES
            and self.scenario in SCENARIOS,
            CUSTOM,
        )
        require(
            self.stage == 2 or self.scenario == "complete",
            "Choose Checkpoint A for a missing or failed reading.",
        )
        require(
            self.protocol != "ol9" or self.stage == 2,
            "OL9 practice covers readiness only. Choose Checkpoint A.",
        )
        require(
            self.stage <= 4 or self.protocol == "NFS",
            "These later guided stages require NFS. Keep the block-storage deployment or start a separate NFS exercise.",
        )
        require(
            self.source_index in (0, 1)
            and self.route in ("manual", "automatic", "already-clear"),
            CUSTOM,
        )

    def build(self, now=None):
        """Every branch constructs a new synthetic journal. No previous row is an input."""
        self.validate()
        now = now or utcnow()
        # Leave room for the builders' ordered action starts, effects and probes.
        at = now - timedelta(seconds=60)
        topology = self.topology
        if self.stage == 2:
            if self.protocol == "ol9":
                result = synthetic_session(topology, now)
            else:
                result = restore_a(
                    synthetic_preparation(topology, now, self.protocol).to_dict()[
                        "current_a"
                    ]
                )
            if self.scenario == "missing":
                result.observations.pop("R17|host02|vm-data")
            elif self.scenario == "failure":
                result.observations["R05|host01|"]["values"]["os_version"] = "9.4"
        elif self.stage == 3:
            result = synthetic_preparation(topology, now, self.protocol)
        elif self.stage == 4:
            from deployment_practice import complete_practice

            result, _ = complete_practice(topology, at, self.protocol)
        elif self.stage == 5:
            from storage_network_practice import complete_storage_practice

            result, _ = complete_storage_practice(topology, at)
        elif self.stage == 6:
            from live_migration_practice import seed_practice

            result, _ = deepcopy(
                seed_practice(topology, at, self.source_index, identifier())
            )
        elif self.stage == 7:
            from live_migration_practice import complete_practice

            result, _ = complete_practice(
                topology, at, self.source_index, lineage_id=identifier()
            )
        else:
            from host_maintenance_practice import complete_practice

            result, _ = complete_practice(
                topology,
                at,
                self.route,
                self.engine_selected,
                self.source_index,
                identifier(),
            )
        require(
            origins(result) == {"synthetic"},
            "Practice requires entirely synthetic evidence.",
        )
        return result


def stages(stage, session):
    """Return the exact upstream sessions, without constructing unrelated examples."""
    result = {stage: session}
    if 8 in result:
        result[7] = result[8].seed
    if 7 in result:
        result[6] = result[7].seed
    if 6 in result:
        result[5] = result[6].base
    if 5 in result:
        result[4] = result[5].base
    if 4 in result:
        result[3] = result[4].b
    if 3 in result:
        result[2] = restore_a(result[3].to_dict()["current_a"])
    return result


def install_generated(book, stage, session):
    chain = stages(stage, session)
    if stage >= 5:
        book.sn.restore_linked(deepcopy(chain[5]))
    elif stage == 4:
        book.d.commit(session, restore_links=True)
    else:
        book.a.show_saved_session(chain[2])
        if stage == 3:
            book.b.commit_candidate(session)
            book.b.link_a()
    for schema, panel in ((6, book.tv), (7, book.lm), (8, book.hm)):
        if schema in chain:
            panel.install(deepcopy(chain[schema]), linked=True)
    book.tabs.selected_index = stage - 2


def repeat_profile(book):
    """Identify the deepest active exercise from the record, never from the setup pickers."""
    active = [
        (schema, p.session)
        for schema, p in enumerate(panels(book), 2)
        if p.session is not None
    ]
    stage, session = active[-1]
    require(
        origins(session) == {"synthetic"},
        "First generate or resume an entirely synthetic practice record.",
    )
    chain = stages(stage, session)
    a = chain[2]
    plan = a.plan
    topology = plan["topology"]
    protocols = {r["protocol"] for r in plan["resources"]}
    require(len(protocols) == 1, CUSTOM)
    protocol = next(iter(protocols))
    targets = {(t["os_major"], t["kernel"]) for t in plan["targets"]}
    if targets == {("9", "UEK R8")} and protocol == "NFS":
        protocol = "ol9"
    else:
        require(targets == {("8", "UEK R7")}, CUSTOM)
    scenario = "complete"
    if stage == 2:
        missing = set(a.bindings()) - set(a.observations)
        require(not missing or missing == {"R17|host02|vm-data"}, CUSTOM)
        if missing:
            scenario = "missing"
        elif a.observations["R05|host01|"]["values"]["os_version"] == "9.4":
            scenario = "failure"
    source = None
    route = "already-clear"
    engine_selected = False
    if stage >= 6:
        tv = chain[6]
        require(tv.plan and tv.binding, CUSTOM)
        hosts = tv.plan["context"]["host_ids"]
        require(tv.binding.get("host_id") in hosts, CUSTOM)
        source = hosts.index(tv.binding["host_id"])
    if stage >= 8:
        require(session.plan, CUSTOM)
        route = session.plan["route"]
        if session.plan["engine"]:
            engine_selected = (
                session.plan["engine"]["host_id"] == session.plan["selected_host_id"]
            )
    profile = Profile(
        topology, stage, protocol, scenario, source, route, engine_selected
    )
    profile.validate()
    # Refuse an unrelated or changed upstream plan even when a later panel
    # still holds the earlier record. Preserve both for explicit reconciliation.
    for schema, visible in active[:-1]:
        if schema == 2 and not visible.plan["topology"]:
            continue
        require(visible.to_dict() == chain[schema].to_dict(), CUSTOM)
    return profile, chain


# Generated references change on each run. Only these fields can contain a
# generated identity. A disk UUID, checksum or IP address remains a fact.
_ID_FIELDS = {
    "id",
    "owner",
    "record_id",
    "snapshot_id",
    "receipt_id",
    "action_id",
    "p04_prepare",
    "p04_access",
    "access_ref",
    "prepare_ref",
    "references",
    "receipt",
}
_TIME_FIELDS = {
    "at",
    "start",
    "end",
    "expiry",
    "cycle_start",
    "cycle_expiry",
    "run_start",
    "run_end",
    "host01_ha_time",
    "host02_ha_time",
}


def _time_field(key):
    return key.endswith("_at") or key in _TIME_FIELDS


def _move_generated(data, elapsed):
    """Translate one newly built journal, including the snapshots its events sign."""
    from deployment_model import (
        preparation_digest,
        preparation_updates,
        updated_preparation,
    )
    from storage_network_model import digest

    def move(value, key=""):
        if isinstance(value, dict):
            return {k: move(v, k) for k, v in value.items()}
        if isinstance(value, list):
            return [move(v, key) for v in value]
        if isinstance(value, str) and value and _time_field(key):
            return (datetime.fromisoformat(value) + elapsed).isoformat()
        return value

    shifted = move(data)
    if data["schema"] < 4:
        return shifted

    # A deployment can embed compact updates to its preparation record. Replay
    # the original deltas before computing their new time-dependent digests.
    original, deployment = data, shifted
    storage = None
    while deployment["schema"] > 4:
        if deployment["schema"] == 5:
            storage = deployment
        original, deployment = original["base"], deployment["base"]
    before = original["preparation"]
    for old, new in zip(
        original["deployment"]["events"], deployment["deployment"]["events"]
    ):
        if old["kind"] != "preparation":
            continue
        payload = old["payload"]
        if "record" in payload:
            before = payload["record"]
            continue
        after = updated_preparation(before, payload)
        left, right = move(before), move(after)
        new["payload"] = dict(
            previous=preparation_digest(left),
            result=preparation_digest(right),
            updates=preparation_updates(left, right),
        )
        before = after

    if storage is not None:
        base_digest = digest(deployment)
        for event in storage["storage_networking"]["events"]:
            if "base_digest" in event["payload"]:
                event["payload"]["base_digest"] = base_digest
    return shifted


def prepare_delivery(generated, started, now):
    """Exclude builder latency only for an unpublished, synthetic exercise.

    Keep every interval and outcome. Replay the translated record under its
    normal rules before showing it. No reopen event or saved input is involved.
    """
    from preparation_records import validate_payload as preparation
    from deployment_records import validate_payload as deployment
    from storage_network_records import validate_payload as storage
    from template_vm_records import validate_payload as guest
    from live_migration_records import validate_payload as migration
    from host_maintenance_records import validate_payload as maintenance

    require(now >= started, "The clock moved backwards. Check the time and retry.")
    require(
        origins(generated) == {"synthetic"},
        "Practice requires entirely synthetic evidence.",
    )
    data = _move_generated(generated.to_dict(), now - started)
    stage = data["schema"]
    if stage == 2:
        result = restore_a(data)
    elif stage == 3:
        result = preparation(data)
    else:
        reader = (deployment, storage, guest, migration, maintenance)[stage - 4]
        result = reader(data, now)
    require(exercise_signature(generated) == exercise_signature(result), CUSTOM)
    return result


def delivery_deadline(book, stage):
    """The earliest expiry across the actual installed tabs."""
    return min(
        stamp(panel.session.horizon() if schema >= 5 else panel.session.cycle["expiry"])
        for schema, panel in enumerate(panels(book)[: stage - 1], 2)
    )


def exercise_signature(record):
    """Compare all facts and linked history relative to the generated run.

    The model serializes a detached copy. A reopen changes the outer record's
    freshness metadata only. Keep all earlier events, including corrections.
    """
    data = record.to_dict()
    schema = data["schema"]
    if schema <= 3:
        for key in ("imported_at", "revision", "invalidated_at", "needs_new_cycle"):
            data.pop(key, None)
    else:
        section = {
            4: "deployment",
            5: "storage_networking",
            6: "template_vm",
            7: "live_migration",
            8: "host_maintenance",
        }[schema]
        events = data[section]["events"]
        while events and events[-1]["kind"] == "reopen":
            events.pop()

    # Number references by first occurrence in a deterministic traversal. This
    # preserves their relationships and detects a reference to the wrong row.
    identities = {}
    anchor = data["cycle"]["start"] if schema == 2 else data["created_at"]
    require(anchor, CUSTOM)
    start = datetime.fromisoformat(anchor)

    def normalize(value, key=""):
        if isinstance(value, dict):
            return {k: normalize(value[k], k) for k in sorted(value)}
        if isinstance(value, list):
            return [normalize(item, key) for item in value]
        if not isinstance(value, str):
            return type(value), value
        if value and _time_field(key):
            try:
                return datetime.fromisoformat(value) - start
            except (TypeError, ValueError):
                return value
        if key in ("id", "cycle_id") and re.fullmatch(
            r"Synthetic practice(?: [0-9a-f]{12})?", value
        ):
            # Older saved profiles used the same name without a random suffix.
            kind = "cycle"
        elif key in _ID_FIELDS and re.fullmatch("[0-9a-f]{32}", value):
            kind = "id"
        elif key in ("vm_id", "resource_id", "object_ids") and re.fullmatch(
            "synthetic-vm-[0-9a-f]{32}", value
        ):
            kind = "vm"
        elif key in ("base_digest", "previous", "result") and re.fullmatch(
            "[0-9a-f]{64}", value
        ):
            # Validated snapshot digests include the run IDs and timestamps.
            kind = "digest"
        else:
            return value
        return kind, identities.setdefault(value, len(identities))

    return normalize(data)


def verify_same_profile(prior, profile, candidate):
    """The furthest record includes its own upstream evidence and actions."""
    require(
        exercise_signature(prior[profile.stage]) == exercise_signature(candidate),
        CUSTOM,
    )
