"""Small, deterministic and append-only cognitive kernel.

The package deliberately knows nothing about a business domain. It records
observations, evidence admission, and why a versioned policy produced one of
three knowledge states.
"""
from __future__ import annotations

import copy
import hashlib
import json
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class KernelError(ValueError):
    """Raised when an operation would violate a kernel contract."""


STANCES = {"SUPPORTS", "REFUTES"}
CLAIM_TYPES = {"PRIMARY_FACT", "GENERALIZED_CLAIM", "SPECIALIZED_CLAIM"}
RELATION_TYPES = {
    "DUPLICATE_OF", "SYNDICATED_FROM", "SAME_PUBLISHER",
    "SAME_PRIMARY_SOURCE", "UNKNOWN_DEPENDENCY",
    "INDEPENDENT_CONFIRMED", "POTENTIAL_CONTRADICTION",
}
DEPENDENT_RELATIONS = {
    "DUPLICATE_OF", "SYNDICATED_FROM", "SAME_PUBLISHER", "SAME_PRIMARY_SOURCE",
}
DIAGNOSTICS = {
    "INSUFFICIENT_EVIDENCE", "INDEPENDENCE_UNKNOWN",
    "CONTRADICTION_UNRESOLVED", "CLAIM_SCOPE_AMBIGUOUS",
    "RESEARCH_NOT_EXECUTED", "EVIDENCE_NOT_VERIFIABLE",
    "POTENTIAL_SEMANTIC_MISMATCH", "STALE_EVIDENCE",
    "REQUIRES_FUTURE_RESEARCH",
}
KINDS = (
    "sources", "observations", "questions", "claims", "evidences",
    "relations", "diagnostics", "policies", "decisions",
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clone(value):
    return copy.deepcopy(value)


def _stable_hash(value) -> str:
    return hashlib.sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
    ).encode("utf-8")).hexdigest()


class CognitiveKernel:
    """Append-only journal with deterministic evidence admission and decisions.

    Public readers return defensive copies. New revisions are appended as new
    events; they never rewrite the historical event that preceded them.
    """

    def __init__(self, journal_path=None):
        self.path = Path(journal_path) if journal_path else None
        self._events = []
        self._data = {kind: {} for kind in KINDS}
        self._batch_depth = 0
        self._dirty = False
        if self.path and self.path.exists():
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if payload.get("schema_version") != 1:
                raise KernelError("unsupported journal schema")
            for event in payload.get("events", []):
                self._restore(event)

    @property
    def data(self):
        """Compatibility inspection view; callers cannot mutate kernel state."""
        return _clone(self._data)

    @property
    def events(self):
        """Compatibility journal view; callers cannot mutate kernel history."""
        return _clone(self._events)

    @staticmethod
    def _id(prefix):
        return prefix + "_" + uuid4().hex

    @staticmethod
    def _need(value, label):
        if value is None or value == "":
            raise KernelError(label + " is required")

    def _restore(self, event):
        kind = event.get("kind")
        record = _clone(event.get("record"))
        if kind not in KINDS or not isinstance(record, dict) or not record.get("id"):
            raise KernelError("invalid journal event")
        self._events.append(_clone(event))
        self._data[kind][record["id"]] = record

    def _persist(self):
        """Atomically persist the current append-only event list once."""
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(self.path.suffix + ".tmp")
        temp.write_text(json.dumps(
            {"schema_version": 1, "events": self._events}, ensure_ascii=False, indent=2
        ), encoding="utf-8")
        temp.replace(self.path)

    def _reindex(self):
        """Rebuild latest-record indexes from the append-only event history."""
        self._data = {kind: {} for kind in KINDS}
        for event in self._events:
            kind = event["kind"]
            record = event["record"]
            self._data[kind][record["id"]] = _clone(record)

    @contextmanager
    def batch(self):
        """Defer disk persistence so a validated append batch is written once.

        The journal remains append-only.  If a batched operation raises, only
        events appended by that batch are rolled back in memory and no partial
        batch is persisted.  Nested batches are supported.
        """
        start_len = len(self._events)
        dirty_before = self._dirty
        self._batch_depth += 1
        try:
            yield self
        except Exception:
            self._batch_depth -= 1
            if len(self._events) > start_len:
                self._events = self._events[:start_len]
                self._reindex()
            self._dirty = dirty_before
            raise
        else:
            self._batch_depth -= 1
            if self._batch_depth == 0 and self._dirty:
                self._persist()
                self._dirty = False

    def _append(self, kind, record):
        if kind not in KINDS:
            raise KernelError("unknown journal kind")
        event = {"id": self._id("evt"), "kind": kind, "record": _clone(record)}
        self._restore(event)
        if self.path:
            self._dirty = True
            if self._batch_depth == 0:
                self._persist()
                self._dirty = False
        return _clone(record)

    def _get(self, kind, object_id):
        try:
            return self._data[kind][object_id]
        except KeyError as error:
            raise KernelError("unknown " + kind + ": " + str(object_id)) from error

    def get(self, kind, object_id):
        if kind not in KINDS:
            raise KernelError("unknown journal kind")
        return _clone(self._get(kind, object_id))

    def history(self, kind, object_id):
        """Return every append-only record version for one logical object."""
        if kind not in KINDS:
            raise KernelError("unknown journal kind")
        return _clone([
            event["record"] for event in self._events
            if event["kind"] == kind and event["record"]["id"] == object_id
        ])

    def journal(self):
        return _clone(self._events)

    def register_source(self, locator, *, publisher=None, origin=None, platform=None,
                        primary_authenticated=False, created_by="collector"):
        self._need(locator, "locator")
        return self._append("sources", {
            "id": self._id("src"), "canonical_locator": locator,
            "publisher": publisher, "origin": origin, "platform": platform,
            "primary_authenticated": bool(primary_authenticated),
            "created_at": _now(), "created_by": created_by,
            "schema_version": 1, "record_status": "ACTIVE",
        })

    def register_observation(self, content, source_id, *, provenance=None,
                             published_at=None, created_by="collector"):
        self._need(content, "captured_content")
        self._get("sources", source_id)
        return self._append("observations", {
            "id": self._id("obs"), "source_id": source_id,
            "captured_content": content,
            "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
            "retrieved_at": _now(), "published_at": published_at,
            "provenance": _clone(provenance), "created_at": _now(),
            "created_by": created_by, "schema_version": 1, "record_status": "ACTIVE",
        })

    def open_question(self, objective, *, reason, claim_ids=None, plan=None,
                      created_by="human"):
        self._need(objective, "objective")
        self._need(reason, "reason")
        for claim_id in claim_ids or []:
            self._get("claims", claim_id)
        return self._append("questions", {
            "id": self._id("q"), "objective": objective, "reason": reason,
            "claim_ids": list(claim_ids or []), "plan": _clone(plan),
            "lifecycle_state": "OPEN", "created_at": _now(), "created_by": created_by,
            "schema_version": 1, "record_status": "ACTIVE",
        })

    def register_policy(self, policy_id, version, claim_type, *, rationale,
                        required_support_ids=None, required_refute_ids=None,
                        required_independent_units=None):
        if claim_type not in CLAIM_TYPES:
            raise KernelError("unknown claim type")
        self._need(policy_id, "policy_id")
        self._need(version, "policy version")
        self._need(rationale, "rationale")
        if required_independent_units is not None and (
            not isinstance(required_independent_units, int) or required_independent_units < 1
        ):
            raise KernelError("required_independent_units must be a positive integer")
        record_id = policy_id + ":" + version
        if record_id in self._data["policies"]:
            raise KernelError("policy version exists")
        return self._append("policies", {
            "id": record_id, "policy_id": policy_id, "version": version,
            "claim_type": claim_type, "rationale": rationale,
            "required_support_ids": list(required_support_ids or []),
            "required_refute_ids": list(required_refute_ids or []),
            "required_independent_units": required_independent_units,
            "created_at": _now(), "schema_version": 1, "record_status": "ACTIVE",
        })

    def create_claim(self, proposition, scope, claim_type, policy_id, policy_version,
                     *, question_id=None, created_by="human", parent_claim_id=None):
        if created_by == "llm":
            raise KernelError("LLM cannot create a persistent claim")
        self._need(proposition, "proposition")
        if not isinstance(scope, dict) or not scope:
            raise KernelError("scope is required")
        if claim_type not in CLAIM_TYPES:
            raise KernelError("unknown claim type")
        policy = self._get("policies", policy_id + ":" + policy_version)
        if policy["claim_type"] != claim_type:
            raise KernelError("claim type must match policy claim type")
        if question_id:
            self._get("questions", question_id)
        if parent_claim_id:
            self._get("claims", parent_claim_id)
        return self._append("claims", {
            "id": self._id("clm"), "version": 1, "proposition": proposition,
            "scope": _clone(scope), "claim_type": claim_type,
            "lifecycle_state": "ACTIVE", "knowledge_state": "UNKNOWN",
            "policy_id": policy_id, "policy_version": policy_version,
            "question_id": question_id, "parent_claim_id": parent_claim_id,
            "created_at": _now(), "created_by": created_by,
            "schema_version": 1, "record_status": "ACTIVE",
        })

    def revise_claim_policy(self, claim_id, policy_id, policy_version, reason,
                            *, created_by="human"):
        """Append a new Claim version when its explicit policy changes."""
        if created_by == "llm":
            raise KernelError("LLM cannot revise a persistent claim")
        claim = self._get("claims", claim_id)
        if claim["lifecycle_state"] != "ACTIVE":
            raise KernelError("only an active claim can be revised")
        policy = self._get("policies", policy_id + ":" + policy_version)
        if policy["claim_type"] != claim["claim_type"]:
            raise KernelError("policy claim type must match claim")
        self._need(reason, "revision reason")
        revision = _clone(claim)
        revision.update({
            "version": claim["version"] + 1, "policy_id": policy_id,
            "policy_version": policy_version, "policy_revision_reason": reason,
            "supersedes_version": claim["version"], "created_at": _now(),
            "created_by": created_by,
        })
        return self._append("claims", revision)

    def split_claim(self, claim_id, children, reason, *, created_by="human"):
        """Historize a scope failure and create atomic child claims."""
        if created_by == "llm":
            raise KernelError("LLM cannot split a persistent claim")
        parent = self._get("claims", claim_id)
        if parent["lifecycle_state"] != "ACTIVE":
            raise KernelError("only an active claim can be split")
        self._need(reason, "split reason")
        if not children:
            raise KernelError("at least one child claim is required")
        revision = _clone(parent)
        revision.update({
            "version": parent["version"] + 1, "lifecycle_state": "SPLIT",
            "split_reason": reason, "supersedes_version": parent["version"],
            "created_at": _now(), "created_by": created_by,
        })
        self._append("claims", revision)
        return [self.create_claim(
            child["proposition"], child["scope"],
            child.get("claim_type", parent["claim_type"]),
            parent["policy_id"], parent["policy_version"],
            question_id=parent.get("question_id"), created_by=created_by,
            parent_claim_id=claim_id,
        ) for child in children]

    def claim_knowledge_state(self, claim_id):
        """Return the latest Decision for the active Claim version, or UNKNOWN."""
        claim = self._get("claims", claim_id)
        decisions = [decision for decision in self.decisions_for_claim(claim_id)
                     if decision["claim_version"] == claim["version"]]
        return decisions[-1]["result"] if decisions else "UNKNOWN"

    def candidate_evidence(self, claim_id, observation_id, excerpt, context, stance,
                           *, proposed_by="llm"):
        claim = self._get("claims", claim_id)
        observation = self._get("observations", observation_id)
        if stance not in STANCES:
            raise KernelError("invalid stance")
        return self._append("evidences", {
            "id": self._id("ev"), "claim_id": claim_id,
            "claim_version": claim["version"], "observation_id": observation_id,
            "source_id": observation["source_id"], "excerpt": excerpt, "context": context,
            "stance": stance, "status": "CANDIDATE",
            "policy_eligibility": "NOT_EVALUATED",
            "dependency_status": "INDEPENDENCE_UNKNOWN",
            "provenance_snapshot": _clone(observation["provenance"]),
            "admission_reasons": [], "created_at": _now(), "proposed_by": proposed_by,
            "schema_version": 1, "record_status": "ACTIVE",
        })

    def admit_evidence(self, evidence_id):
        candidate = self._get("evidences", evidence_id)
        if candidate["status"] != "CANDIDATE":
            raise KernelError("evidence is not a candidate")
        observation = self._get("observations", candidate["observation_id"])
        invalid = (
            not candidate["excerpt"] or candidate["excerpt"] not in observation["captured_content"]
            or not candidate["context"] or candidate["excerpt"] not in candidate["context"]
        )
        revision = _clone(candidate)
        revision.update({
            "id": self._id("evv"), "status": "REJECTED" if invalid else "ADMITTED",
            "candidate_evidence_id": evidence_id, "supersedes": evidence_id,
            "admission_reasons": ["EVIDENCE_NOT_VERIFIABLE"] if invalid
            else ["VERBATIM_AND_REFERENCES_VALID"],
            "evaluated_at": _now(),
        })
        return self._append("evidences", revision)

    def propose_relation(self, from_id, to_id, relation_type, rationale, *, proposed_by="rule"):
        if relation_type not in RELATION_TYPES:
            raise KernelError("unknown relation type")
        self._get("evidences", from_id)
        self._get("evidences", to_id)
        if from_id == to_id:
            raise KernelError("a relation requires two distinct evidences")
        self._need(rationale, "rationale")
        return self._append("relations", {
            "id": self._id("rel"), "from_id": from_id, "to_id": to_id,
            "relation_type": relation_type, "status": "PROPOSED",
            "rationale": rationale, "created_at": _now(), "proposed_by": proposed_by,
            "schema_version": 1, "record_status": "ACTIVE",
        })

    def confirm_relation(self, relation_id, justification, *, confirmed_by="human",
                         positive_independence=False):
        relation = self._get("relations", relation_id)
        if relation["status"] != "PROPOSED":
            raise KernelError("relation is not proposed")
        self._need(justification, "confirmation justification")
        if relation["relation_type"] == "INDEPENDENT_CONFIRMED" and not positive_independence:
            raise KernelError("positive independence justification is required")
        revision = _clone(relation)
        revision.update({
            "id": self._id("relv"), "status": "CONFIRMED", "supersedes": relation_id,
            "confirmation_justification": justification, "confirmed_by": confirmed_by,
            "confirmed_at": _now(), "positive_independence": bool(positive_independence),
        })
        return self._append("relations", revision)

    @staticmethod
    def _relations_for(evidence_ids, relations):
        identifiers = set(evidence_ids)
        return sorted([
            relation for relation in relations
            if relation["from_id"] in identifiers or relation["to_id"] in identifiers
        ], key=lambda item: item["id"])

    @staticmethod
    def _status(evidence, all_evidence, relations):
        evidence_id = evidence["id"]
        for other in all_evidence:
            if other["id"] != evidence_id and other["source_id"] == evidence["source_id"]:
                return "DEPENDENT"
        for relation in relations:
            if relation["status"] != "CONFIRMED":
                continue
            if evidence_id not in {relation["from_id"], relation["to_id"]}:
                continue
            if relation["relation_type"] in DEPENDENT_RELATIONS:
                return "DEPENDENT"
            if relation["relation_type"] == "INDEPENDENT_CONFIRMED":
                return "INDEPENDENT_CONFIRMED"
        return "INDEPENDENCE_UNKNOWN"

    def _diagnostic(self, code, claim_id):
        if code not in DIAGNOSTICS:
            raise KernelError("unknown diagnostic")
        return self._append("diagnostics", {
            "id": self._id("diag"), "code": code, "subject_type": "claim",
            "subject_id": claim_id, "rationale": code, "created_at": _now(),
            "schema_version": 1, "record_status": "ACTIVE",
        })["id"]

    def _contradiction_relations(self, supports, refutes, claim_id):
        """Persist each scope-local support/refute conflict once."""
        result = []
        for support in supports:
            for refute in refutes:
                pair = {support["id"], refute["id"]}
                existing = next((relation for relation in self._data["relations"].values()
                                 if relation["status"] == "CONFIRMED"
                                 and relation["relation_type"] == "POTENTIAL_CONTRADICTION"
                                 and {relation["from_id"], relation["to_id"]} == pair), None)
                if existing:
                    result.append(existing["id"])
                    continue
                relation = {
                    "id": self._id("rel"), "from_id": support["id"],
                    "to_id": refute["id"], "relation_type": "POTENTIAL_CONTRADICTION",
                    "status": "CONFIRMED", "rationale": "opposed stances for same claim",
                    "claim_id": claim_id, "created_at": _now(),
                    "created_by": "deterministic_contradiction_detector",
                    "schema_version": 1, "record_status": "ACTIVE",
                }
                result.append(self._append("relations", relation)["id"])
        return result

    def _evaluate(self, claim, policy, admitted, relations):
        """Pure sufficiency calculation used for normal evaluation and replay."""
        eligible = []
        for evidence in admitted:
            item = _clone(evidence)
            item["dependency_status"] = self._status(item, admitted, relations)
            eligible.append(item)
        supports = [item for item in eligible if item["stance"] == "SUPPORTS"]
        refutes = [item for item in eligible if item["stance"] == "REFUTES"]
        used, satisfied, failed, result, codes = [], [], [], "UNKNOWN", []
        if not admitted:
            failed.append("ADMITTED_EVIDENCE")
            codes.append("RESEARCH_NOT_EXECUTED")
        else:
            satisfied.append("ADMITTED_EVIDENCE")
        if supports and refutes:
            failed.append("NO_UNRESOLVED_CONTRADICTION")
            codes.append("CONTRADICTION_UNRESOLVED")
        elif claim["claim_type"] == "PRIMARY_FACT":
            direct = [item for item in supports + refutes
                      if self._get("sources", item["source_id"])["primary_authenticated"]]
            if direct:
                result = "SUPPORTED" if direct[0]["stance"] == "SUPPORTS" else "REFUTED"
                used = [direct[0]["id"]]
                satisfied.append("PRIMARY_DIRECT_AUTHENTICATED")
            else:
                failed.append("PRIMARY_DIRECT_AUTHENTICATED")
                codes.append("INSUFFICIENT_EVIDENCE")
        elif claim["claim_type"] == "GENERALIZED_CLAIM":
            support_ids = {item["id"] for item in supports
                           if item["dependency_status"] == "INDEPENDENT_CONFIRMED"}
            refute_ids = {item["id"] for item in refutes
                          if item["dependency_status"] == "INDEPENDENT_CONFIRMED"}
            required_support = set(policy["required_support_ids"])
            required_refute = set(policy["required_refute_ids"])
            required_units = policy["required_independent_units"]
            if required_units is not None and len(support_ids) >= required_units:
                result, used = "SUPPORTED", sorted(support_ids)
                satisfied.append("POLICY_INDEPENDENT_UNIT_REQUIREMENT")
            elif required_units is not None and len(refute_ids) >= required_units:
                result, used = "REFUTED", sorted(refute_ids)
                satisfied.append("POLICY_INDEPENDENT_UNIT_REQUIREMENT")
            elif required_support and required_support <= support_ids:
                result, used = "SUPPORTED", sorted(required_support)
                satisfied.append("POLICY_SUPPORT_REQUIREMENTS")
            elif required_refute and required_refute <= refute_ids:
                result, used = "REFUTED", sorted(required_refute)
                satisfied.append("POLICY_REFUTE_REQUIREMENTS")
            else:
                failed.append("POLICY_REQUIREMENTS")
                codes.append("INDEPENDENCE_UNKNOWN" if eligible else "INSUFFICIENT_EVIDENCE")
        else:
            failed.append("SPECIALIZED_POLICY_REQUIRED")
            codes.append("REQUIRES_FUTURE_RESEARCH")
        return {
            "eligible": eligible, "supports": supports, "refutes": refutes,
            "used": used, "satisfied": satisfied, "failed": failed,
            "result": result, "diagnostic_codes": sorted(set(codes)),
        }

    def evaluate_claim(self, claim_id, *, evaluation_time=None):
        """Append a deterministic Decision for the Claim's current version."""
        claim = self._get("claims", claim_id)
        if claim["lifecycle_state"] != "ACTIVE":
            raise KernelError("only an active claim can be evaluated")
        policy = self._get("policies", claim["policy_id"] + ":" + claim["policy_version"])
        admitted = sorted([
            item for item in self._data["evidences"].values()
            if item["claim_id"] == claim_id and item["claim_version"] == claim["version"]
            and item["status"] == "ADMITTED"
        ], key=lambda item: item["id"])
        relations = self._relations_for(
            [item["id"] for item in admitted],
            [item for item in self._data["relations"].values() if item["status"] == "CONFIRMED"],
        )
        evaluation_time = evaluation_time or _now()
        calculation = self._evaluate(claim, policy, admitted, relations)
        contradiction_relations = self._contradiction_relations(
            calculation["supports"], calculation["refutes"], claim_id
        )
        diagnostics = [self._diagnostic(code, claim_id)
                       for code in calculation["diagnostic_codes"]]
        prior = [item for item in self._data["decisions"].values()
                 if item["claim_id"] == claim_id]
        reproducibility_input = {
            "claim": claim, "policy": policy, "evidence": admitted,
            "relations": relations, "evaluation_time": evaluation_time,
        }
        record = {
            "id": self._id("dec"), "claim_id": claim_id, "claim_version": claim["version"],
            "policy_id": policy["policy_id"], "policy_version": policy["version"],
            "result": calculation["result"], "conditions_evaluated": [
                "ADMITTED_EVIDENCE", "NO_UNRESOLVED_CONTRADICTION"
            ], "conditions_satisfied": calculation["satisfied"],
            "conditions_failed": calculation["failed"],
            "eligible_evidence_ids": [item["id"] for item in calculation["eligible"]],
            "evidence_dependency_statuses": {
                item["id"]: item["dependency_status"] for item in calculation["eligible"]
            },
            "used_evidence_ids": calculation["used"], "excluded_evidence_ids": [],
            "input_evidence_ids": [item["id"] for item in admitted],
            "confirmed_relation_ids": [item["id"] for item in relations],
            "diagnostic_ids": diagnostics, "diagnostic_codes": calculation["diagnostic_codes"],
            "evaluation_time": evaluation_time, "created_at": _now(),
            "contradiction_relation_ids": contradiction_relations,
            "created_by": "deterministic_sufficiency_evaluator",
            "supersedes": prior[-1]["id"] if prior else None,
            "schema_version": 1, "record_status": "ACTIVE",
            "reproducibility_input_hash": _stable_hash(reproducibility_input),
        }
        return self._append("decisions", record)

    def replay_decision(self, decision_id):
        """Reconstruct a stored Decision without creating a new event."""
        decision = self._get("decisions", decision_id)
        claim_versions = [record for record in self.history("claims", decision["claim_id"])
                          if record["version"] == decision["claim_version"]]
        if not claim_versions:
            raise KernelError("claim version required by decision is unavailable")
        claim = claim_versions[-1]
        policy = self._get("policies", decision["policy_id"] + ":" + decision["policy_version"])
        admitted = sorted([self._get("evidences", evidence_id)
                           for evidence_id in decision["input_evidence_ids"]],
                          key=lambda item: item["id"])
        relations = [self._get("relations", relation_id)
                     for relation_id in decision["confirmed_relation_ids"]]
        calculation = self._evaluate(claim, policy, admitted, relations)
        input_hash = _stable_hash({
            "claim": claim, "policy": policy, "evidence": admitted,
            "relations": relations, "evaluation_time": decision["evaluation_time"],
        })
        compared = {
            "result": calculation["result"],
            "conditions_satisfied": calculation["satisfied"],
            "conditions_failed": calculation["failed"],
            "eligible_evidence_ids": [item["id"] for item in calculation["eligible"]],
            "evidence_dependency_statuses": {
                item["id"]: item["dependency_status"] for item in calculation["eligible"]
            },
            "used_evidence_ids": calculation["used"],
            "diagnostic_codes": calculation["diagnostic_codes"],
            "reproducibility_input_hash": input_hash,
        }
        stored = {key: decision[key] for key in compared}
        return {
            "decision_id": decision_id, "matches": compared == stored,
            "stored": _clone(stored), "replayed": _clone(compared),
        }

    def decisions_for_claim(self, claim_id):
        self._get("claims", claim_id)
        return _clone([item for item in self._data["decisions"].values()
                       if item["claim_id"] == claim_id])
