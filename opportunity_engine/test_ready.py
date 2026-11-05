"""Build auditable TEST_READY dossiers without authorizing execution."""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

from .commercial_protocol import validate_experiment_spec


def _stable_id(prefix: str, payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"{prefix}_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:24]}"


def build_test_ready_dossier(*, readiness: dict[str, Any], experiment_spec: dict[str, Any] | None,
                             reliability_status: str, provenance: dict[str, Any] | None = None) -> dict[str, Any]:
    protocol_validation = validate_experiment_spec(experiment_spec or {})
    blockers = list(readiness.get("blocking_reasons", []))
    if readiness.get("status") != "TEST_READY":
        blockers.append("business readiness is not TEST_READY")
    if reliability_status != "PASS":
        blockers.append("Global Reliability Gate is not PASS")
    if protocol_validation["status"] != "VALID":
        blockers.extend("commercial protocol invalid: " + error for error in protocol_validation["errors"])
    core = {
        "candidate_id": readiness.get("candidate_id"),
        "readiness": copy.deepcopy(readiness),
        "protocol_validation": protocol_validation,
        "experiment_spec": copy.deepcopy(experiment_spec or {}),
        "reliability_status": reliability_status,
        "provenance": copy.deepcopy(provenance or {}),
        "blocking_reasons": blockers,
        "execution_authorized": False,
        "execution_performed": False,
        "creates_kernel_evidence": False,
        "creates_kernel_decision": False,
        "creates_opportunity_candidate": False,
    }
    core["status"] = "TEST_READY_DOSSIER_COMPLETE" if not blockers else "BLOCKED"
    core["dossier_id"] = _stable_id("trd", core)
    return core
