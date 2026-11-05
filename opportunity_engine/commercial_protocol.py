"""Commercial interest-test protocol validation.

This module validates a *plan*. It never publishes, spends money, collects
payments, opens a network connection, or changes Cognitive Kernel state.
A valid plan is still not permission to execute: external authorization is a
separate gate in :mod:`opportunity_engine.commercial_test`.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any


class CommercialProtocolError(ValueError):
    """Raised when a protocol definition cannot be loaded or is malformed."""


DEFAULT_PROTOCOL_ID = "LOW_COST_INTEREST_TEST_V2"


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def protocol_path(protocol_id: str = DEFAULT_PROTOCOL_ID, *, project_root: Path | None = None) -> Path:
    root = Path(project_root).resolve() if project_root else _project_root()
    filename = protocol_id.lower() + ".json"
    return root / "commercial_test_protocols" / filename


def load_protocol(protocol_id: str = DEFAULT_PROTOCOL_ID, *, project_root: Path | None = None) -> dict[str, Any]:
    path = protocol_path(protocol_id, project_root=project_root)
    if not path.exists():
        raise CommercialProtocolError(f"unknown commercial protocol: {protocol_id}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    errors = validate_protocol_definition(payload)
    if errors:
        raise CommercialProtocolError("invalid protocol definition: " + "; ".join(errors))
    return payload


def validate_protocol_definition(protocol: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if protocol.get("schema_version") != 2:
        errors.append("schema_version must be 2")
    if protocol.get("protocol_id") != DEFAULT_PROTOCOL_ID:
        errors.append(f"protocol_id must be {DEFAULT_PROTOCOL_ID}")
    if protocol.get("execution_authority") != "EXTERNAL_EXPLICIT_ONLY":
        errors.append("execution_authority must be EXTERNAL_EXPLICIT_ONLY")
    if protocol.get("purpose") != "BEHAVIORAL_INTEREST_ONLY":
        errors.append("purpose must be BEHAVIORAL_INTEREST_ONLY")
    required = protocol.get("required_fields")
    if not isinstance(required, list) or not required:
        errors.append("required_fields must be a non-empty list")
    channels = protocol.get("allowed_channels")
    if not isinstance(channels, list) or not channels:
        errors.append("allowed_channels must be a non-empty list")
    metrics = protocol.get("allowed_behavioral_metrics")
    if not isinstance(metrics, list) or not metrics:
        errors.append("allowed_behavioral_metrics must be a non-empty list")
    limits = protocol.get("hard_limits")
    if not isinstance(limits, dict):
        errors.append("hard_limits must be an object")
    else:
        if not isinstance(limits.get("max_duration_days"), int) or limits.get("max_duration_days", 0) < 1:
            errors.append("hard_limits.max_duration_days must be a positive integer")
        max_cost = limits.get("max_cost")
        if not isinstance(max_cost, (int, float)) or isinstance(max_cost, bool) or max_cost < 0:
            errors.append("hard_limits.max_cost must be a non-negative number")
        currencies = limits.get("allowed_currencies")
        if not isinstance(currencies, list) or not currencies:
            errors.append("hard_limits.allowed_currencies must be a non-empty list")
        for forbidden_true in ("payment_collection", "preorder_collection", "automatic_publication", "automatic_spend"):
            if limits.get(forbidden_true) is not False:
                errors.append(f"hard_limits.{forbidden_true} must be false")
    return errors


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_experiment_spec(spec: dict[str, Any] | None, *, protocol: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate one pre-registered low-cost interest-test specification.

    The result is purely descriptive. ``VALID`` means the plan satisfies this
    protocol's structural/safety contract; it does *not* mean the candidate is
    commercially validated or that execution has been authorized.
    """
    protocol = copy.deepcopy(protocol or load_protocol())
    spec = copy.deepcopy(spec or {})
    errors: list[str] = []
    warnings: list[str] = []

    for field in protocol["required_fields"]:
        if field not in spec or spec[field] in (None, "", [], {}):
            errors.append(f"missing required field: {field}")

    if spec.get("protocol_id") not in (None, protocol["protocol_id"]):
        errors.append("protocol_id does not match loaded protocol")
    if spec.get("protocol_id") is None:
        spec["protocol_id"] = protocol["protocol_id"]

    if not _nonempty_string(spec.get("candidate_id")):
        errors.append("candidate_id must be a non-empty string")
    if not _nonempty_string(spec.get("hypothesis")):
        errors.append("hypothesis must be a non-empty falsifiable statement")

    metric = spec.get("behavioral_metric")
    if metric not in protocol["allowed_behavioral_metrics"]:
        errors.append("behavioral_metric is not allowed by protocol")

    channel = spec.get("channel")
    if channel not in protocol["allowed_channels"]:
        errors.append("channel is not allowed by protocol")

    limits = protocol["hard_limits"]
    duration = spec.get("duration_days")
    if not isinstance(duration, int) or isinstance(duration, bool) or duration < 1:
        errors.append("duration_days must be a positive integer")
    elif duration > limits["max_duration_days"]:
        errors.append(f"duration_days exceeds protocol cap of {limits['max_duration_days']}")

    max_cost = spec.get("max_cost")
    if not _number(max_cost) or max_cost < 0:
        errors.append("max_cost must be a non-negative number")
    elif max_cost > limits["max_cost"]:
        errors.append(f"max_cost exceeds protocol cap of {limits['max_cost']}")

    if spec.get("currency") not in limits["allowed_currencies"]:
        errors.append("currency is not allowed by protocol")

    if not _nonempty_string(spec.get("asset")):
        errors.append("asset must describe the proposed test asset")

    stop = spec.get("stop_condition")
    if not isinstance(stop, dict):
        errors.append("stop_condition must be an object")
    else:
        stop_cost = stop.get("max_cost")
        if not _number(stop_cost) or stop_cost < 0:
            errors.append("stop_condition.max_cost must be a non-negative number")
        elif _number(max_cost) and stop_cost > max_cost:
            errors.append("stop_condition.max_cost may not exceed experiment max_cost")
        stop_days = stop.get("max_duration_days")
        if not isinstance(stop_days, int) or isinstance(stop_days, bool) or stop_days < 1:
            errors.append("stop_condition.max_duration_days must be a positive integer")
        elif isinstance(duration, int) and stop_days > duration:
            errors.append("stop_condition.max_duration_days may not exceed duration_days")
        if stop.get("on_safety_issue") is not True:
            errors.append("stop_condition.on_safety_issue must be true")

    success = spec.get("success_condition")
    if not isinstance(success, dict):
        errors.append("success_condition must be an object")
    else:
        if success.get("metric") != metric:
            errors.append("success_condition.metric must equal behavioral_metric")
        if success.get("operator") not in {">=", ">"}:
            errors.append("success_condition.operator must be >= or >")
        if not _number(success.get("value")) or success.get("value", 0) <= 0:
            errors.append("success_condition.value must be positive")
        min_sessions = success.get("minimum_eligible_sessions")
        if not isinstance(min_sessions, int) or isinstance(min_sessions, bool) or min_sessions < 1:
            errors.append("success_condition.minimum_eligible_sessions must be a positive integer")

    observation = spec.get("observation_plan")
    if not isinstance(observation, dict):
        errors.append("observation_plan must be an object")
    else:
        metrics = observation.get("metrics")
        if not isinstance(metrics, list) or "ELIGIBLE_SESSIONS" not in metrics or metric not in metrics:
            errors.append("observation_plan.metrics must include ELIGIBLE_SESSIONS and behavioral_metric")
        if observation.get("data_classification") != "LIVE":
            errors.append("observation_plan.data_classification must be LIVE")
        if observation.get("result_enters_kernel_as") != "OBSERVATION":
            errors.append("experiment result must enter Kernel as OBSERVATION first")

    risks = spec.get("risks")
    if not isinstance(risks, list) or not risks or not all(_nonempty_string(x) for x in risks):
        errors.append("risks must be a non-empty list of strings")

    truth = spec.get("truthfulness")
    truth_required = (
        "no_false_stock", "no_false_scarcity", "no_unverified_delivery_promise",
        "no_unverified_certification", "no_unverified_performance_claim",
    )
    if not isinstance(truth, dict):
        errors.append("truthfulness must be an object")
    else:
        for key in truth_required:
            if truth.get(key) is not True:
                errors.append(f"truthfulness.{key} must be true")

    privacy = spec.get("privacy")
    if not isinstance(privacy, dict):
        errors.append("privacy must be an object")
    else:
        contact = privacy.get("contact_collection")
        if contact not in {"NONE", "OPTIONAL_EMAIL_ONLY"}:
            errors.append("privacy.contact_collection must be NONE or OPTIONAL_EMAIL_ONLY")
        if privacy.get("collects_payment_data") is not False:
            errors.append("privacy.collects_payment_data must be false")
        if privacy.get("collects_unnecessary_sensitive_data") is not False:
            errors.append("privacy.collects_unnecessary_sensitive_data must be false")
        if contact != "NONE" and privacy.get("privacy_notice_present") is not True:
            errors.append("privacy notice is required when contact data is collected")
        retention = privacy.get("retention_days")
        if contact != "NONE" and (not isinstance(retention, int) or isinstance(retention, bool) or retention < 1):
            errors.append("privacy.retention_days must be a positive integer when contact data is collected")

    for field in ("payment_collection", "preorder_collection", "automatic_publication", "automatic_spend"):
        if spec.get(field) is not False:
            errors.append(f"{field} must be false under {protocol['protocol_id']}")

    if _number(max_cost) and max_cost == 0:
        warnings.append("zero-cost test: traffic/source quality must still be documented")

    normalized = copy.deepcopy(spec)
    return {
        "protocol_id": protocol["protocol_id"],
        "status": "VALID" if not errors else "INVALID",
        "errors": errors,
        "warnings": warnings,
        "normalized_spec": normalized,
        "execution_authorized": False,
        "execution_performed": False,
    }
