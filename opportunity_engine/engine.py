"""Append-only application records for the demand/supply opportunity layer."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from cognitive_kernel import CognitiveKernel, KernelError


class OpportunityError(ValueError):
    pass


DATA_CLASSES = {"LIVE", "IMPORTED_REAL", "FIXTURE", "SYNTHETIC_TEST"}
DEMAND_SIGNAL_TYPES = {
    "SEARCH_ACCELERATION", "PURCHASE_INTENT", "UNMET_REQUEST",
    "RECURRING_COMPLAINT", "ALTERNATIVE_REQUEST", "OUT_OF_STOCK_DEMAND",
    "NEW_USE_CASE", "PRICE_FRUSTRATION", "FEATURE_REQUEST",
}
SUPPLY_SIGNAL_TYPES = {
    "OFFER_COUNT", "OFFER_GROWTH", "SELLER_COUNT", "PRICE_DISTRIBUTION",
    "AVAILABILITY", "DELIVERY_DELAY", "REVIEW_QUALITY_GAP", "FEATURE_GAP",
    "SUPPLIER_AVAILABILITY", "COMMERCIAL_SATURATION_PROXY",
}
GAP_TYPES = {"DEMAND_GAP", "QUALITY_GAP", "POSITIONING_GAP", "TIMING_GAP"}
FULFILLMENT_TYPES = {
    "EXISTING_PRODUCT_DISTRIBUTION", "IMPROVED_VARIANT", "ALTERNATIVE_SUPPLIER",
    "BUNDLE", "ACCESSORY", "COMPLEMENT", "DROPSHIPPING", "AFFILIATION",
    "MARKETPLACE", "PRIVATE_LABEL_LATER", "DIGITAL_PRODUCT",
    "DIRECT_PRODUCT", "IMPROVED_VERSION", "PROTECTION", "STORAGE", "TRANSPORT",
    "CLEANING", "MAINTENANCE", "CONSUMABLE", "PERSONALISATION",
    "BUDGET_ALTERNATIVE", "PREMIUM_ALTERNATIVE", "SECOND_ORDER_PRODUCT",
}
BUSINESS_STATES = {"CANDIDATE", "INVESTIGATE", "TEST_READY", "DROP", "TESTED", "PROMISING"}
KINDS = {
    "demand_signals", "supply_signals", "trend_candidates", "gap_candidates",
    "fulfillment_hypotheses", "opportunities", "investigations", "feasibilities",
    "unit_economics", "business_evaluations", "experiment_plans", "research_directives",
}


def _now():
    return datetime.now(timezone.utc).isoformat()


def _copy(value):
    return copy.deepcopy(value)


class OpportunityEngine:
    """Stores business-layer candidates without assigning epistemic truth.

    Each record points back to Kernel identifiers. Its append-only journal is
    intentionally small: it is an application ledger, not a second evidence
    engine or a replacement for the Kernel journal.
    """

    def __init__(self, kernel: CognitiveKernel, journal_path=None):
        self.kernel = kernel
        self.path = Path(journal_path) if journal_path else None
        self._data = {kind: {} for kind in KINDS}
        self._events = []
        if self.path and self.path.exists():
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if payload.get("schema_version") != 1:
                raise OpportunityError("unsupported opportunity journal schema")
            for event in payload.get("events", []):
                kind, record = event.get("kind"), event.get("record")
                if kind not in KINDS or not isinstance(record, dict) or not record.get("id"):
                    raise OpportunityError("invalid opportunity journal event")
                self._events.append(_copy(event))
                self._data[kind][record["id"]] = _copy(record)

    @staticmethod
    def _id(prefix):
        return prefix + "_" + uuid4().hex

    @staticmethod
    def _need(value, label):
        if value is None or value == "" or value == []:
            raise OpportunityError(label + " is required")

    def _append(self, kind, record):
        if kind not in KINDS:
            raise OpportunityError("unknown opportunity record kind")
        event = {"id": self._id("oevt"), "kind": kind, "record": _copy(record)}
        self._events.append(event)
        self._data[kind][record["id"]] = _copy(record)
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(self.path.suffix + ".tmp")
            temporary.write_text(json.dumps(
                {"schema_version": 1, "events": self._events}, ensure_ascii=False, indent=2
            ), encoding="utf-8")
            temporary.replace(self.path)
        return _copy(record)

    def get(self, kind, object_id):
        try:
            return _copy(self._data[kind][object_id])
        except (KeyError, TypeError) as error:
            raise OpportunityError("unknown " + str(kind) + ": " + str(object_id)) from error

    def list(self, kind):
        if kind not in KINDS:
            raise OpportunityError("unknown opportunity record kind")
        return _copy(list(self._data[kind].values()))

    def journal(self):
        return _copy(self._events)

    def _observation(self, observation_id):
        try:
            return self.kernel.get("observations", observation_id)
        except KernelError as error:
            raise OpportunityError("signal requires a Kernel Observation") from error

    @staticmethod
    def _metric(metric):
        if metric is None:
            return None
        if not isinstance(metric, dict):
            raise OpportunityError("metric must be an object")
        required = {"value", "unit", "period", "method", "directness"}
        missing = required - set(metric)
        if missing:
            raise OpportunityError("metric missing: " + ", ".join(sorted(missing)))
        if metric["directness"] not in {"DIRECT", "DEMAND_PROXY", "SUPPLY_PROXY"}:
            raise OpportunityError("metric directness must be DIRECT, DEMAND_PROXY or SUPPLY_PROXY")
        return _copy(metric)

    def add_demand_signal(self, observation_id, signal_type, excerpt, context, *, timestamp,
                          proxy_type, metric=None, time_window=None, proposed_by="rule",
                          data_classification="IMPORTED_REAL", rationale=None):
        if signal_type not in DEMAND_SIGNAL_TYPES:
            raise OpportunityError("unknown demand signal type")
        observation = self._observation(observation_id)
        self._need(excerpt, "excerpt")
        self._need(context, "context")
        self._need(timestamp, "timestamp")
        self._need(proxy_type, "proxy_type")
        if excerpt not in observation["captured_content"] or excerpt not in context:
            raise OpportunityError("demand signal excerpt must be verbatim in its Observation and context")
        if data_classification not in DATA_CLASSES:
            raise OpportunityError("unknown data classification")
        return self._append("demand_signals", {
            "id": self._id("dms"), "observation_id": observation_id,
            "source_id": observation["source_id"], "signal_type": signal_type,
            "excerpt": excerpt, "context": context, "timestamp": timestamp,
            "proxy_type": proxy_type, "metric": self._metric(metric),
            "time_window": _copy(time_window), "proposal_status": "PROPOSED",
            "proposed_by": proposed_by, "rationale": rationale,
            "data_classification": data_classification,
            "independence_status": "INDEPENDENCE_UNKNOWN", "created_at": _now(),
        })

    def add_supply_signal(self, observation_id, signal_type, excerpt, context, *, timestamp,
                          observed_as, metric=None, time_window=None, proposed_by="rule",
                          data_classification="IMPORTED_REAL", rationale=None):
        if signal_type not in SUPPLY_SIGNAL_TYPES:
            raise OpportunityError("unknown supply signal type")
        observation = self._observation(observation_id)
        self._need(excerpt, "excerpt")
        self._need(context, "context")
        self._need(timestamp, "timestamp")
        self._need(observed_as, "observed_as")
        if excerpt not in observation["captured_content"] or excerpt not in context:
            raise OpportunityError("supply signal excerpt must be verbatim in its Observation and context")
        if data_classification not in DATA_CLASSES:
            raise OpportunityError("unknown data classification")
        return self._append("supply_signals", {
            "id": self._id("sps"), "observation_id": observation_id,
            "source_id": observation["source_id"], "signal_type": signal_type,
            "excerpt": excerpt, "context": context, "timestamp": timestamp,
            "observed_as": observed_as, "metric": self._metric(metric),
            "time_window": _copy(time_window), "proposal_status": "PROPOSED",
            "proposed_by": proposed_by, "rationale": rationale,
            "data_classification": data_classification,
            "created_at": _now(),
        })

    def create_trend_candidate(self, label, demand_signal_ids, *, scope, limitations=None,
                               data_classification="IMPORTED_REAL"):
        self._need(label, "trend label")
        self._need(demand_signal_ids, "demand signals")
        if data_classification not in DATA_CLASSES:
            raise OpportunityError("unknown data classification")
        for signal_id in demand_signal_ids:
            self.get("demand_signals", signal_id)
        return self._append("trend_candidates", {
            "id": self._id("trd"), "label": label,
            "demand_signal_ids": list(demand_signal_ids), "scope": _copy(scope),
            "limitations": list(limitations or []), "data_classification": data_classification,
            "status": "CANDIDATE", "created_at": _now(),
        })

    def create_gap_candidate(self, gap_type, demand_signal_ids, supply_signal_ids, *, period,
                             trigger_reasons, comparison_basis=None, metric_records=None,
                             assumptions=None, limitations=None):
        if gap_type not in GAP_TYPES:
            raise OpportunityError("unknown gap type")
        self._need(period, "period")
        self._need(trigger_reasons, "trigger reasons")
        for signal_id in demand_signal_ids:
            self.get("demand_signals", signal_id)
        for signal_id in supply_signal_ids:
            self.get("supply_signals", signal_id)
        if gap_type in {"DEMAND_GAP", "TIMING_GAP"} and not comparison_basis:
            raise OpportunityError("a level or timing gap requires an explicit comparison basis")
        return self._append("gap_candidates", {
            "id": self._id("gap"), "gap_type": gap_type,
            "demand_signal_ids": list(demand_signal_ids),
            "supply_signal_ids": list(supply_signal_ids), "period": _copy(period),
            "trigger_reasons": list(trigger_reasons), "comparison_basis": comparison_basis,
            "metric_records": _copy(metric_records or []),
            "assumptions": list(assumptions or []), "limitations": list(limitations or []),
            "status": "CANDIDATE", "created_at": _now(),
        })

    def create_fulfillment_hypothesis(self, gap_id, fulfillment_type, description, *,
                                      proposed_by="human", supporting_observation_ids=None,
                                      limitations=None):
        self.get("gap_candidates", gap_id)
        if fulfillment_type not in FULFILLMENT_TYPES:
            raise OpportunityError("unknown fulfillment type")
        self._need(description, "fulfillment description")
        for observation_id in supporting_observation_ids or []:
            self._observation(observation_id)
        return self._append("fulfillment_hypotheses", {
            "id": self._id("ful"), "gap_id": gap_id,
            "fulfillment_type": fulfillment_type, "description": description,
            "status": "HYPOTHESIS", "proposed_by": proposed_by,
            "supporting_observation_ids": list(supporting_observation_ids or []),
            "limitations": list(limitations or []), "created_at": _now(),
        })

    def create_opportunity_candidate(self, label, gap_ids, *, trend_id=None,
                                     fulfillment_hypothesis_ids=None, limitations=None):
        self._need(label, "opportunity label")
        self._need(gap_ids, "gap ids")
        if trend_id:
            self.get("trend_candidates", trend_id)
        for gap_id in gap_ids:
            self.get("gap_candidates", gap_id)
        for hypothesis_id in fulfillment_hypothesis_ids or []:
            self.get("fulfillment_hypotheses", hypothesis_id)
        return self._append("opportunities", {
            "id": self._id("opp"), "label": label, "gap_ids": list(gap_ids),
            "trend_id": trend_id, "fulfillment_hypothesis_ids": list(fulfillment_hypothesis_ids or []),
            "limitations": list(limitations or []), "business_state": "CANDIDATE",
            "created_at": _now(),
        })

    def create_investigation(self, gap_id, question_ids, claim_ids, *, claim_roles):
        self.get("gap_candidates", gap_id)
        self._need(question_ids, "question ids")
        self._need(claim_ids, "claim ids")
        for question_id in question_ids:
            self.kernel.get("questions", question_id)
        for claim_id in claim_ids:
            self.kernel.get("claims", claim_id)
        if set(claim_roles.values()) - set(claim_ids):
            raise OpportunityError("claim roles must reference investigation claims")
        return self._append("investigations", {
            "id": self._id("inv"), "gap_id": gap_id, "question_ids": list(question_ids),
            "claim_ids": list(claim_ids), "claim_roles": _copy(claim_roles),
            "created_at": _now(),
        })

    def add_feasibility(self, fulfillment_hypothesis_id, *, fields, status="UNKNOWN",
                        limitations=None):
        self.get("fulfillment_hypotheses", fulfillment_hypothesis_id)
        if status not in {"FEASIBLE", "UNKNOWN", "INFEASIBLE"}:
            raise OpportunityError("unknown feasibility status")
        return self._append("feasibilities", {
            "id": self._id("fea"), "fulfillment_hypothesis_id": fulfillment_hypothesis_id,
            "fields": _copy(fields), "status": status, "limitations": list(limitations or []),
            "created_at": _now(),
        })

    def add_unit_economics(self, fulfillment_hypothesis_id, *, scenarios, status,
                           assumptions, limitations=None):
        self.get("fulfillment_hypotheses", fulfillment_hypothesis_id)
        if status not in {"CALCULATED", "MARGIN_UNKNOWN", "NEGATIVE"}:
            raise OpportunityError("unknown economics status")
        if status == "CALCULATED" and not scenarios:
            raise OpportunityError("calculated economics require explicit scenarios")
        return self._append("unit_economics", {
            "id": self._id("eco"), "fulfillment_hypothesis_id": fulfillment_hypothesis_id,
            "status": status, "scenarios": _copy(scenarios), "assumptions": list(assumptions),
            "limitations": list(limitations or []), "created_at": _now(),
        })

    def add_business_evaluation(self, opportunity_id, state, *, reasons, claim_states,
                                blocking_uncertainties=None, feasibility_id=None,
                                economics_id=None):
        self.get("opportunities", opportunity_id)
        if state not in BUSINESS_STATES:
            raise OpportunityError("unknown business state")
        self._need(reasons, "business reasons")
        if feasibility_id:
            self.get("feasibilities", feasibility_id)
        if economics_id:
            self.get("unit_economics", economics_id)
        return self._append("business_evaluations", {
            "id": self._id("bev"), "opportunity_id": opportunity_id, "state": state,
            "reasons": list(reasons), "claim_states": _copy(claim_states),
            "blocking_uncertainties": list(blocking_uncertainties or []),
            "feasibility_id": feasibility_id, "economics_id": economics_id,
            "created_at": _now(),
        })

    def add_research_directive(self, question_id, claim_id, *, diagnostic_codes, budget,
                               action, stopped_because=None):
        self.kernel.get("questions", question_id)
        self.kernel.get("claims", claim_id)
        if not isinstance(budget, dict):
            raise OpportunityError("research budget must be an object")
        return self._append("research_directives", {
            "id": self._id("rdir"), "question_id": question_id, "claim_id": claim_id,
            "diagnostic_codes": list(diagnostic_codes), "budget": _copy(budget),
            "action": action, "stopped_because": stopped_because, "created_at": _now(),
        })

    def add_experiment_plan(self, opportunity_id, business_evaluation_id, *, hypothesis,
                            behavioral_metric, duration, max_cost, channel, asset,
                            stop_condition, success_condition, risks, observation_plan):
        self.get("opportunities", opportunity_id)
        evaluation = self.get("business_evaluations", business_evaluation_id)
        if evaluation["opportunity_id"] != opportunity_id:
            raise OpportunityError("experiment evaluation belongs to another opportunity")
        if evaluation["state"] != "TEST_READY":
            raise OpportunityError("only TEST_READY opportunities can receive an experiment plan")
        for label, value in {
            "hypothesis": hypothesis, "behavioral metric": behavioral_metric,
            "duration": duration, "max cost": max_cost, "channel": channel,
            "asset": asset, "stop condition": stop_condition,
            "success condition": success_condition, "observation plan": observation_plan,
        }.items():
            self._need(value, label)
        return self._append("experiment_plans", {
            "id": self._id("exp"), "opportunity_id": opportunity_id,
            "business_evaluation_id": business_evaluation_id, "hypothesis": hypothesis,
            "behavioral_metric": behavioral_metric, "duration": duration,
            "max_cost": max_cost, "channel": channel, "asset": asset,
            "stop_condition": stop_condition, "success_condition": success_condition,
            "risks": list(risks or []), "observation_plan": list(observation_plan),
            "execution_status": "DRAFT_ONLY", "created_at": _now(),
        })
