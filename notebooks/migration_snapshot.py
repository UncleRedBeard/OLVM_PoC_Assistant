"""Lossless storage of one repeated preparation snapshot on a renewed migration."""

from copy import deepcopy
from hashlib import sha256
import json

from deployment_model import preparation_digest
from live_migration_catalog import SHE_RULESET, STANDALONE_RULESET
from preparation_model import require
from preparation_records import MAX_BYTES


def pretty(value):
    return json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False).encode()


def snapshot_chain(migration):
    """Return the deployment preparation events of this migration's immutable seed."""
    data = migration
    for schema in (7, 6, 5):
        if not isinstance(data, dict) or data.get("schema") != schema:
            return []
        data = data.get("base")
    if not isinstance(data, dict) or data.get("schema") != 4:
        return []
    events = data.get("deployment", {}).get("events", [])
    return [event for event in events if event.get("kind") == "preparation"]


def applicable(migration):
    if not isinstance(migration, dict) or migration.get("schema") != 7:
        return False
    ext = migration.get("live_migration", {})
    return ext.get("ruleset") in (STANDALONE_RULESET, SHE_RULESET) and any(
        event.get("kind") == "upstream-refresh"
        and set(event.get("payload", {})) == {"previous_digest", "new_digest", "events"}
        for event in ext.get("events", [])
    )


def digest_bytes(value):
    return sha256(pretty(value)).hexdigest()


def updates_for(previous, current):
    """Recognize a bounded change of observations, with an optional new target."""
    if list(previous) != list(current):
        return None
    if not all(
        pretty(previous[key]) == pretty(current[key])
        for key in previous
        if key not in ("observations", "target")
    ):
        return None
    before, after = previous.get("observations"), current.get("observations")
    if (
        not isinstance(before, dict)
        or not isinstance(after, dict)
        or not before.keys() <= after.keys()
    ):
        return None
    changes = []
    for name in sorted(after):
        row = after[name]
        if not isinstance(row, dict):
            return None
        if name not in before or pretty(before[name]) != pretty(row):
            changes.append(dict(path=["observations", name], value=row))
    if previous.get("target") != current.get("target"):
        if not isinstance(current.get("target"), str):
            return None
        changes.append(dict(path=["target"], value=current["target"]))
    return changes


def compact(migration, counts, observation_cap):
    if (
        not applicable(migration)
        or counts(migration)["observations"] <= observation_cap
        or has_encoding(migration)
    ):
        return migration
    chain = snapshot_chain(migration)
    # Only consecutive full snapshots designate an immediately preceding source.
    for i in range(len(chain) - 1, 0, -1):
        left, right = (event["payload"] for event in chain[i - 1 : i + 1])
        if set(left) != {"record"} or set(right) != {"record"}:
            continue
        previous, current = left["record"], right["record"]
        updates = updates_for(previous, current)
        if (
            updates is None
            or len(current["observations"]) > observation_cap
            or len(updates) > observation_cap
            or len(pretty(current)) > MAX_BYTES
        ):
            continue
        encoded = dict(
            previous=preparation_digest(previous),
            result=preparation_digest(current),
            updates=updates,
            observation_order=list(current["observations"]),
            original_pretty_sha256=digest_bytes(current),
        )
        if len(pretty(encoded)) >= len(pretty(right)):
            continue
        folded = deepcopy(migration)
        snapshot_chain(folded)[i]["payload"] = deepcopy(encoded)
        return folded
    return migration


def has_encoding(migration):
    return any(
        {"observation_order", "original_pretty_sha256"} & event["payload"].keys()
        for event in snapshot_chain(migration)
    )


def expand(migration, counts, observation_cap):
    chain = snapshot_chain(migration)
    marked = [
        i
        for i, event in enumerate(chain)
        if {"observation_order", "original_pretty_sha256"} & event["payload"].keys()
    ]
    if not marked:
        return migration
    require(
        applicable(migration) and len(marked) == 1 and marked[0] > 0,
        "Invalid historical snapshot position.",
    )
    i = marked[0]
    prior, delta = (event["payload"] for event in chain[i - 1 : i + 1])
    require(
        set(prior) == {"record"}
        and set(delta)
        == {
            "previous",
            "result",
            "updates",
            "observation_order",
            "original_pretty_sha256",
        },
        "Invalid historical snapshot fields.",
    )
    original = prior["record"]
    require(
        isinstance(original, dict)
        and isinstance(original.get("observations"), dict)
        and preparation_digest(original) == delta["previous"],
        "Wrong prior snapshot.",
    )
    keys, updates = delta["observation_order"], delta["updates"]
    require(
        isinstance(keys, list)
        and len(keys) <= observation_cap
        and all(isinstance(key, str) for key in keys)
        and len(set(keys)) == len(keys)
        and isinstance(updates, list)
        and len(updates) <= observation_cap,
        "Invalid snapshot order or updates.",
    )

    # Only assignment of wire-resident rows or a scalar is supported. No row
    # copying by reference, arbitrary path, nested expansion or list append.
    current = dict(original)
    rows = dict(original["observations"])
    for item in updates:
        require(
            isinstance(item, dict) and set(item) == {"path", "value"},
            "Invalid snapshot change.",
        )
        path, value = item["path"], item["value"]
        if path == ["target"]:
            require(isinstance(value, str), "Invalid snapshot target.")
            current["target"] = value
        else:
            require(
                isinstance(path, list)
                and len(path) == 2
                and path[0] == "observations"
                and isinstance(path[1], str)
                and isinstance(value, dict),
                "Invalid snapshot row.",
            )
            rows[path[1]] = value
    require(set(keys) == rows.keys(), "Invalid snapshot observation order.")
    current["observations"] = {key: rows[key] for key in keys}
    require(
        len(pretty(current)) <= MAX_BYTES, "Expanded historical snapshot exceeds 4 MiB."
    )
    require(
        updates_for(original, current) == updates
        and preparation_digest(current) == delta["result"]
        and digest_bytes(current) == delta["original_pretty_sha256"],
        "Historical snapshot content or order changed.",
    )
    logical = deepcopy(migration)
    snapshot_chain(logical)[i]["payload"] = {"record": deepcopy(current)}
    # Reject alternate carrier positions and noncanonical representations.
    require(
        pretty(compact(logical, counts, observation_cap)) == pretty(migration),
        "Noncanonical historical snapshot encoding.",
    )
    return logical
