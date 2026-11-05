"""Persistent operational candidate-investigation ledger.

This is intentionally separate from the Cognitive Kernel. Investigation status
is workflow state, never epistemic truth.
"""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class CandidateInvestigationError(ValueError):
    pass


OPERATIONAL_STATUSES = {
    "DETECTED", "TRIAGED", "INVESTIGATING", "WATCHING", "HOLD",
    "DOWNRANKED", "STOPPED", "READY_FOR_FURTHER_RESEARCH",
}
WATCH_STATUSES = {"ACTIVE", "PAUSED", "CLOSED"}
OBSERVATION_RELATIONS = {
    "DEMAND_RECURRENCE", "SUPPLY_COVERAGE", "SUPPLY_COUNTEREXAMPLE",
    "WORKAROUND", "PURCHASE_INTENT", "CONTEXT", "OTHER",
}
ACTORS = {"SYSTEM_RULE", "MODEL_REVIEW", "AUTOMATED_INVESTIGATION", "HUMAN_REVIEW"}
ALLOWED_TRANSITIONS = {
    "DETECTED": {"TRIAGED"},
    "TRIAGED": {"INVESTIGATING", "HOLD", "DOWNRANKED", "STOPPED"},
    "INVESTIGATING": {"WATCHING", "HOLD", "DOWNRANKED", "STOPPED", "READY_FOR_FURTHER_RESEARCH"},
    "WATCHING": {"INVESTIGATING", "HOLD", "DOWNRANKED", "STOPPED", "READY_FOR_FURTHER_RESEARCH"},
    "HOLD": {"INVESTIGATING", "STOPPED"},
    "DOWNRANKED": {"INVESTIGATING", "STOPPED"},
    "STOPPED": set(),
    "READY_FOR_FURTHER_RESEARCH": {"INVESTIGATING", "WATCHING", "HOLD", "DOWNRANKED", "STOPPED"},
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _stable_id(prefix: str, *parts: Any) -> str:
    raw = json.dumps(parts, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return prefix + "_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def make_investigation_record(*, candidate_id: str, triage_tier: str | None,
                              canonical_configuration: dict[str, Any], source_candidate_ids: list[str],
                              demand_source_record_ids: list[str], observation_ids: list[str],
                              question_ids: list[str] | None = None, claim_ids: list[str] | None = None,
                              known: list[str] | None = None, unknown: list[str] | None = None,
                              questions_to_investigate: list[str] | None = None,
                              next_observation_required: str | None = None,
                              limitations: list[str] | None = None) -> dict[str, Any]:
    created = _now()
    record = {
        "candidate_id": candidate_id,
        "investigation_id": _stable_id("cinv", candidate_id),
        "created_at": created,
        "updated_at": created,
        "operational_status": "DETECTED",
        "triage_tier": triage_tier,
        "canonical_configuration": copy.deepcopy(canonical_configuration),
        "source_candidate_ids": list(source_candidate_ids),
        "demand_source_record_ids": list(demand_source_record_ids),
        "observation_ids": list(observation_ids),
        "question_ids": list(question_ids or []),
        "claim_ids": list(claim_ids or []),
        "known": list(known or []),
        "unknown": list(unknown or []),
        "questions_to_investigate": list(questions_to_investigate or []),
        "next_observation_required": next_observation_required,
        "investigation_events": [],
        "investigation_observations": [],
        "watch": None,
        "limitations": list(limitations or []),
    }
    return record


def validate_record(record: dict[str, Any]) -> dict[str, Any]:
    if record.get("operational_status") not in OPERATIONAL_STATUSES:
        raise CandidateInvestigationError("unknown operational status")
    forbidden = {"knowledge_state", "evidence_id", "decision_id", "opportunity_candidate_id"}
    if forbidden & set(record):
        raise CandidateInvestigationError("investigation record cannot carry Kernel/business authority fields")
    for obs in record.get("investigation_observations", []):
        if obs.get("relation_to_candidate") not in OBSERVATION_RELATIONS:
            raise CandidateInvestigationError("unknown investigation observation relation")
        if obs.get("is_evidence") is True:
            raise CandidateInvestigationError("InvestigationObservation cannot be Evidence")
    watch = record.get("watch")
    if watch is not None and watch.get("watch_status") not in WATCH_STATUSES:
        raise CandidateInvestigationError("unknown watch status")
    return copy.deepcopy(record)


class CandidateInvestigationLedger:
    def __init__(self, journal_path: str | Path | None = None):
        self.path = Path(journal_path) if journal_path else None
        self._records: dict[str, dict[str, Any]] = {}
        self._events: list[dict[str, Any]] = []
        if self.path and self.path.exists():
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if payload.get("schema_version") != 1:
                raise CandidateInvestigationError("unsupported investigation journal schema")
            for event in payload.get("events", []):
                self._apply_replay_event(event)

    def _persist(self) -> None:
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps({"schema_version": 1, "events": self._events}, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(self.path)

    def _apply_replay_event(self, event: dict[str, Any]) -> None:
        candidate_id = event.get("candidate_id")
        if not candidate_id:
            raise CandidateInvestigationError("event candidate_id required")
        self._events.append(copy.deepcopy(event))
        snapshot = event.get("record_snapshot")
        if not isinstance(snapshot, dict):
            raise CandidateInvestigationError("event record_snapshot required")
        self._records[candidate_id] = validate_record(snapshot)

    def _append(self, *, candidate_id: str, event_type: str, previous_status: str | None,
                new_status: str, reason: str, provenance: dict[str, Any], actor: str) -> dict[str, Any]:
        if actor not in ACTORS:
            raise CandidateInvestigationError("unknown actor")
        record = validate_record(self._records[candidate_id])
        event_basis = [candidate_id, event_type, previous_status, new_status, reason, provenance, len(self._events)]
        event_id = _stable_id("ciev", *event_basis)
        self._records[candidate_id].setdefault("investigation_events", []).append(event_id)
        record = validate_record(self._records[candidate_id])
        event = {
            "event_id": event_id,
            "timestamp": _now(),
            "candidate_id": candidate_id,
            "previous_status": previous_status,
            "new_status": new_status,
            "event_type": event_type,
            "reason": reason,
            "provenance": copy.deepcopy(provenance),
            "actor": actor,
            "record_snapshot": copy.deepcopy(record),
        }
        self._events.append(event)
        self._persist()
        return copy.deepcopy(event)

    def register(self, record: dict[str, Any], *, provenance: dict[str, Any], actor: str = "SYSTEM_RULE") -> dict[str, Any]:
        validate_record(record)
        candidate_id = record["candidate_id"]
        if candidate_id in self._records:
            raise CandidateInvestigationError("candidate already registered")
        self._records[candidate_id] = copy.deepcopy(record)
        self._append(candidate_id=candidate_id, event_type="CANDIDATE_REGISTERED", previous_status=None,
                     new_status="DETECTED", reason="candidate registered in operational investigation layer",
                     provenance=provenance, actor=actor)
        return self.get(candidate_id)

    def transition(self, candidate_id: str, new_status: str, *, reason: str,
                   provenance: dict[str, Any], actor: str = "SYSTEM_RULE", event_type: str | None = None) -> dict[str, Any]:
        if candidate_id not in self._records:
            raise CandidateInvestigationError("unknown candidate")
        if new_status not in OPERATIONAL_STATUSES:
            raise CandidateInvestigationError("unknown operational status")
        current = self._records[candidate_id]["operational_status"]
        if new_status not in ALLOWED_TRANSITIONS[current]:
            raise CandidateInvestigationError(f"forbidden transition {current} -> {new_status}")
        self._records[candidate_id]["operational_status"] = new_status
        self._records[candidate_id]["updated_at"] = _now()
        names = {
            "TRIAGED": "TRIAGE_COMPLETED", "INVESTIGATING": "INVESTIGATION_STARTED",
            "WATCHING": "WATCH_STARTED", "HOLD": "HELD", "DOWNRANKED": "DOWNRANKED",
            "STOPPED": "STOPPED", "READY_FOR_FURTHER_RESEARCH": "READY_FOR_FURTHER_RESEARCH",
        }
        self._append(candidate_id=candidate_id, event_type=event_type or names[new_status], previous_status=current,
                     new_status=new_status, reason=reason, provenance=provenance, actor=actor)
        return self.get(candidate_id)

    def attach_observation(self, candidate_id: str, *, source_locator: str, captured_at: str,
                           content_summary: str, observed_fact: str, source_type: str,
                           relation_to_candidate: str, provenance: dict[str, Any], limitations: list[str] | None = None,
                           actor: str = "AUTOMATED_INVESTIGATION") -> dict[str, Any]:
        if relation_to_candidate not in OBSERVATION_RELATIONS:
            raise CandidateInvestigationError("unknown relation_to_candidate")
        if candidate_id not in self._records:
            raise CandidateInvestigationError("unknown candidate")
        obs_basis = [candidate_id, source_locator, captured_at, observed_fact, relation_to_candidate]
        observation = {
            "observation_id": _stable_id("iobs", *obs_basis),
            "candidate_id": candidate_id,
            "source_locator": source_locator,
            "captured_at": captured_at,
            "content_summary": content_summary,
            "observed_fact": observed_fact,
            "source_type": source_type,
            "relation_to_candidate": relation_to_candidate,
            "provenance": copy.deepcopy(provenance),
            "limitations": list(limitations or []),
            "is_evidence": False,
        }
        self._records[candidate_id]["investigation_observations"].append(observation)
        self._records[candidate_id]["updated_at"] = _now()
        status = self._records[candidate_id]["operational_status"]
        self._append(candidate_id=candidate_id, event_type="OBSERVATION_ATTACHED", previous_status=status,
                     new_status=status, reason="investigation observation attached without epistemic promotion",
                     provenance={"observation_id": observation["observation_id"], **copy.deepcopy(provenance)}, actor=actor)
        return copy.deepcopy(observation)

    def start_watch(self, candidate_id: str, *, configuration_signature: dict[str, Any],
                    demand_conditions: list[str], supply_conditions: list[str], provenance: dict[str, Any],
                    actor: str = "SYSTEM_RULE") -> dict[str, Any]:
        if candidate_id not in self._records:
            raise CandidateInvestigationError("unknown candidate")
        record = self._records[candidate_id]
        record["watch"] = {
            "watch_id": _stable_id("watch", candidate_id, configuration_signature),
            "candidate_id": candidate_id,
            "configuration_signature": copy.deepcopy(configuration_signature),
            "watch_status": "ACTIVE",
            "demand_conditions": list(demand_conditions),
            "supply_conditions": list(supply_conditions),
            "last_checked_at": None,
            "last_material_change_at": None,
            "observations": [],
        }
        if record["operational_status"] != "WATCHING":
            return self.transition(candidate_id, "WATCHING", reason="passive watch opened", provenance=provenance, actor=actor)
        self._append(candidate_id=candidate_id, event_type="WATCH_STARTED", previous_status="WATCHING",
                     new_status="WATCHING", reason="passive watch updated", provenance=provenance, actor=actor)
        return self.get(candidate_id)

    def get(self, candidate_id: str) -> dict[str, Any]:
        try:
            return copy.deepcopy(self._records[candidate_id])
        except KeyError as exc:
            raise CandidateInvestigationError("unknown candidate") from exc

    def records(self) -> list[dict[str, Any]]:
        return copy.deepcopy(list(self._records.values()))

    def journal(self) -> list[dict[str, Any]]:
        return copy.deepcopy(self._events)


def record_from_triage(candidate: dict[str, Any], card: dict[str, Any] | None = None) -> dict[str, Any]:
    trace = candidate.get("traceability", {})
    card = card or {}
    return make_investigation_record(
        candidate_id=candidate["candidate_id"],
        triage_tier=candidate.get("tier"),
        canonical_configuration=candidate.get("canonical_configuration", {}),
        source_candidate_ids=candidate.get("raw_candidate_member_ids", [candidate["candidate_id"]]),
        demand_source_record_ids=trace.get("demand_source_record_ids", []),
        observation_ids=trace.get("demand_observation_ids", []),
        known=list(card.get("known", [])),
        unknown=list(card.get("unknown", [])),
        questions_to_investigate=list(card.get("questions_to_investigate", [])),
        next_observation_required=card.get("next_observation_required"),
        limitations=list(candidate.get("limitations", [])),
    )
