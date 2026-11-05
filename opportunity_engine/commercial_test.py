"""Final commercial-test safety gate.

The module plans/authorizes nothing by itself. It produces a deterministic
GO/NO_GO from business-readiness inputs and requires explicit external
execution by a separately authorized channel. ``GO`` is an authorization
state only; this module never publishes, spends, charges, or places orders.
"""
from __future__ import annotations

from typing import Any

from .commercial_protocol import DEFAULT_PROTOCOL_ID, validate_experiment_spec


class CommercialTestError(ValueError):
    pass


LEGACY_REQUIRED_FIELDS = {
    "hypothesis", "behavioral_metric", "duration", "max_cost", "channel",
    "asset", "stop_condition", "success_condition",
}


def commercial_test_gate(readiness: dict[str, Any], *, experiment_spec: dict[str, Any] | None = None,
                         external_execution_authorized: bool = False) -> dict[str, Any]:
    spec = dict(experiment_spec or {})
    blockers = list(readiness.get("blocking_reasons", []))
    if readiness.get("status") != "TEST_READY":
        blockers.append("business readiness is not TEST_READY")

    protocol_validation: dict[str, Any] | None = None
    if spec.get("protocol_id") == DEFAULT_PROTOCOL_ID:
        protocol_validation = validate_experiment_spec(spec)
        if protocol_validation["status"] != "VALID":
            blockers.extend("experiment protocol invalid: " + error for error in protocol_validation["errors"])
    else:
        # Backward-compatible structural gate for historical/unversioned draft specs.
        missing = sorted(field for field in LEGACY_REQUIRED_FIELDS if not spec.get(field))
        if missing:
            blockers.append("experiment specification missing: " + ", ".join(missing))

    if not external_execution_authorized:
        blockers.append("external commercial execution is not authorized in this run")

    return {
        "candidate_id": readiness.get("candidate_id"),
        "status": "GO" if not blockers else "NO_GO",
        "blocking_reasons": blockers,
        "experiment_spec": spec,
        "protocol_validation": protocol_validation,
        "execution_authorized": bool(external_execution_authorized),
        "execution_performed": False,
        "spend": 0,
        "publication": "NONE",
        "orders": "NOT_OBSERVED",
    }
