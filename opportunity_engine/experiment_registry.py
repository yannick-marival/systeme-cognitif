"""Append-only experiment registry for commercial-interest tests.

The registry is operational bookkeeping only. It never publishes, spends,
collects payments, changes Kernel state, or authorizes an experiment by itself.
Each JSONL event participates in a SHA-256 hash chain so silent mutation is
observable.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable


class ExperimentRegistryError(ValueError):
    pass


EVENT_TYPES = {
    "EXPERIMENT_REGISTERED",
    "EXECUTION_AUTHORIZED",
    "EXECUTION_STARTED",
    "OBSERVATION_RECORDED",
    "EXECUTION_STOPPED",
    "EXECUTION_COMPLETED",
    "RESULT_CLASSIFIED",
    "EXPERIMENT_INVALIDATED",
}

ACTORS = {"SYSTEM_RULE", "HUMAN_OPERATOR", "AUTHORIZED_EXECUTOR"}

_STATE_BY_EVENT = {
    "EXPERIMENT_REGISTERED": "REGISTERED",
    "EXECUTION_AUTHORIZED": "AUTHORIZED",
    "EXECUTION_STARTED": "RUNNING",
    "OBSERVATION_RECORDED": None,
    "EXECUTION_STOPPED": "STOPPED",
    "EXECUTION_COMPLETED": "COMPLETED",
    "RESULT_CLASSIFIED": "COMPLETED",
    "EXPERIMENT_INVALIDATED": "INVALIDATED",
}

_ALLOWED_TRANSITIONS = {
    None: {"EXPERIMENT_REGISTERED"},
    "REGISTERED": {"EXECUTION_AUTHORIZED", "EXPERIMENT_INVALIDATED"},
    "AUTHORIZED": {"EXECUTION_STARTED", "EXPERIMENT_INVALIDATED"},
    "RUNNING": {"OBSERVATION_RECORDED", "EXECUTION_STOPPED", "EXECUTION_COMPLETED"},
    "STOPPED": {"RESULT_CLASSIFIED"},
    "COMPLETED": {"RESULT_CLASSIFIED"},
    "INVALIDATED": set(),
}


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _validate_common(event: dict[str, Any]) -> None:
    required = {
        "sequence", "event_id", "prev_event_hash", "event_hash", "recorded_at",
        "experiment_id", "candidate_id", "event_type", "actor", "payload",
    }
    missing = required - set(event)
    if missing:
        raise ExperimentRegistryError("registry event missing: " + ", ".join(sorted(missing)))
    if event["event_type"] not in EVENT_TYPES:
        raise ExperimentRegistryError("unknown experiment registry event type")
    if event["actor"] not in ACTORS:
        raise ExperimentRegistryError("unknown experiment registry actor")
    if not isinstance(event["sequence"], int) or event["sequence"] < 1:
        raise ExperimentRegistryError("sequence must be a positive integer")
    if not all(isinstance(event.get(k), str) and event[k] for k in ("event_id", "recorded_at", "experiment_id", "candidate_id")):
        raise ExperimentRegistryError("registry identity/timestamp fields must be non-empty strings")
    if event["prev_event_hash"] is not None and not isinstance(event["prev_event_hash"], str):
        raise ExperimentRegistryError("prev_event_hash must be null or string")
    if not isinstance(event["payload"], dict):
        raise ExperimentRegistryError("payload must be an object")


def make_event(*, sequence: int, experiment_id: str, candidate_id: str, event_type: str,
               recorded_at: str, actor: str, payload: dict[str, Any], prev_event_hash: str | None) -> dict[str, Any]:
    if event_type not in EVENT_TYPES:
        raise ExperimentRegistryError("unknown experiment registry event type")
    if actor not in ACTORS:
        raise ExperimentRegistryError("unknown experiment registry actor")
    core = {
        "sequence": sequence,
        "recorded_at": recorded_at,
        "experiment_id": experiment_id,
        "candidate_id": candidate_id,
        "event_type": event_type,
        "actor": actor,
        "payload": copy.deepcopy(payload),
        "prev_event_hash": prev_event_hash,
    }
    event_id = "xev_" + _sha256(core)[:24]
    event = {**core, "event_id": event_id}
    event["event_hash"] = _sha256(event)
    return event


def validate_events(events: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    validated: list[dict[str, Any]] = []
    state_by_experiment: dict[str, str | None] = {}
    candidate_by_experiment: dict[str, str] = {}
    prev_hash: str | None = None
    for expected_sequence, raw in enumerate(events, 1):
        event = copy.deepcopy(raw)
        _validate_common(event)
        if event["sequence"] != expected_sequence:
            raise ExperimentRegistryError("registry sequence is not contiguous")
        if event["prev_event_hash"] != prev_hash:
            raise ExperimentRegistryError("registry hash chain is broken")
        supplied_hash = event["event_hash"]
        without_hash = dict(event)
        without_hash.pop("event_hash")
        if _sha256(without_hash) != supplied_hash:
            raise ExperimentRegistryError("registry event hash mismatch")
        exp = event["experiment_id"]
        candidate = event["candidate_id"]
        if exp in candidate_by_experiment and candidate_by_experiment[exp] != candidate:
            raise ExperimentRegistryError("experiment_id cannot change candidate_id")
        candidate_by_experiment.setdefault(exp, candidate)
        state = state_by_experiment.get(exp)
        if event["event_type"] not in _ALLOWED_TRANSITIONS.get(state, set()):
            raise ExperimentRegistryError(f"invalid experiment transition from {state} via {event['event_type']}")
        new_state = _STATE_BY_EVENT[event["event_type"]]
        if new_state is not None:
            state_by_experiment[exp] = new_state
        validated.append(event)
        prev_hash = supplied_hash
    return validated


def derive_experiments(events: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    validated = validate_events(events)
    result: dict[str, dict[str, Any]] = {}
    for event in validated:
        exp = result.setdefault(event["experiment_id"], {
            "experiment_id": event["experiment_id"],
            "candidate_id": event["candidate_id"],
            "status": None,
            "events": [],
        })
        exp["events"].append(event["event_id"])
        state = _STATE_BY_EVENT[event["event_type"]]
        if state is not None:
            exp["status"] = state
        if event["event_type"] == "EXPERIMENT_REGISTERED":
            exp["spec"] = copy.deepcopy(event["payload"].get("experiment_spec"))
            exp["protocol_validation"] = copy.deepcopy(event["payload"].get("protocol_validation"))
        if event["event_type"] == "RESULT_CLASSIFIED":
            exp["result"] = copy.deepcopy(event["payload"])
    return result


class ExperimentRegistry:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def read(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        events = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                events.append(json.loads(line))
        return validate_events(events)

    def append(self, *, experiment_id: str, candidate_id: str, event_type: str,
               recorded_at: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        events = self.read()
        prev_hash = events[-1]["event_hash"] if events else None
        event = make_event(
            sequence=len(events) + 1,
            experiment_id=experiment_id,
            candidate_id=candidate_id,
            event_type=event_type,
            recorded_at=recorded_at,
            actor=actor,
            payload=payload,
            prev_event_hash=prev_hash,
        )
        validate_events([*events, event])
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(_canonical_json(event) + "\n")
        return event
