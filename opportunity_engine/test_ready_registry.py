"""Market-scoped preparation/admission for the TEST_READY experiment registry.

The manifest is declarative and may be versioned. Runtime JSONL events remain
append-only operational data and must not be committed. Preparing a registry
never creates a candidate, experiment, publication, spend, Evidence, Decision,
or OpportunityCandidate.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .commercial_protocol import load_protocol
from .experiment_registry import ExperimentRegistry
from .market_profile import MarketProfile


class RegistryPreparationError(ValueError):
    pass


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _stable_id(prefix: str, value: Any) -> str:
    return prefix + "_" + hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()[:24]


def build_registry_manifest(*, profile: MarketProfile, runtime_registry_path: str,
                            protocol_id: str | None = None) -> dict[str, Any]:
    protocol = load_protocol(protocol_id or "LOW_COST_INTEREST_TEST_V2")
    core = {
        "schema_version": 1,
        "market_id": profile.market_id,
        "market_profile_id": profile.profile_id,
        "market_profile_version": profile.profile_version,
        "market_profile_sha256": profile.fingerprint,
        "commercial_protocol_id": protocol["protocol_id"],
        "runtime_registry_path": runtime_registry_path,
        "admission_rule": "TEST_READY_DOSSIER_COMPLETE_ONLY",
        "required_reliability_status": "PASS",
        "execution_authority": "EXTERNAL_EXPLICIT_ONLY",
        "state": "READY_EMPTY",
        "candidate_count": 0,
        "experiment_count": 0,
        "creates_candidate": False,
        "creates_experiment": False,
        "execution_authorized": False,
        "commercial_action_performed": False,
    }
    core["registry_id"] = _stable_id("trreg", core)
    return core


def validate_registry_manifest(manifest: dict[str, Any], *, profile: MarketProfile | None = None) -> None:
    required = {
        "schema_version", "registry_id", "market_id", "market_profile_id", "market_profile_version",
        "market_profile_sha256", "commercial_protocol_id", "runtime_registry_path", "admission_rule",
        "required_reliability_status", "execution_authority", "state", "candidate_count", "experiment_count",
        "creates_candidate", "creates_experiment", "execution_authorized", "commercial_action_performed",
    }
    missing = required - set(manifest)
    if missing:
        raise RegistryPreparationError("registry manifest missing: " + ", ".join(sorted(missing)))
    if manifest["schema_version"] != 1:
        raise RegistryPreparationError("registry manifest schema_version must be 1")
    if manifest["admission_rule"] != "TEST_READY_DOSSIER_COMPLETE_ONLY":
        raise RegistryPreparationError("unsafe admission rule")
    if manifest["required_reliability_status"] != "PASS":
        raise RegistryPreparationError("registry must require Reliability PASS")
    if manifest["execution_authority"] != "EXTERNAL_EXPLICIT_ONLY":
        raise RegistryPreparationError("registry must not auto-authorize execution")
    if manifest["state"] != "READY_EMPTY" or manifest["candidate_count"] != 0 or manifest["experiment_count"] != 0:
        raise RegistryPreparationError("prepared registry manifest must be empty")
    for field in ("creates_candidate", "creates_experiment", "execution_authorized", "commercial_action_performed"):
        if manifest[field] is not False:
            raise RegistryPreparationError(f"{field} must be false")
    if profile is not None:
        expected = {
            "market_id": profile.market_id,
            "market_profile_id": profile.profile_id,
            "market_profile_version": profile.profile_version,
            "market_profile_sha256": profile.fingerprint,
        }
        for key, value in expected.items():
            if manifest.get(key) != value:
                raise RegistryPreparationError(f"registry/profile mismatch: {key}")


def prepare_registry(*, profile: MarketProfile, manifest_path: str | Path,
                     runtime_registry_path: str | Path, runtime_registry_ref: str | None = None) -> dict[str, Any]:
    manifest_path = Path(manifest_path)
    runtime_registry_path = Path(runtime_registry_path)
    manifest = build_registry_manifest(
        profile=profile,
        runtime_registry_path=runtime_registry_ref or str(runtime_registry_path),
    )
    validate_registry_manifest(manifest, profile=profile)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    runtime_registry_path.parent.mkdir(parents=True, exist_ok=True)
    if not runtime_registry_path.exists():
        runtime_registry_path.write_text("", encoding="utf-8")
    ExperimentRegistry(runtime_registry_path).read()
    return manifest


def register_test_ready_dossier(*, registry: ExperimentRegistry, manifest: dict[str, Any],
                                dossier: dict[str, Any], experiment_id: str,
                                recorded_at: str, actor: str = "SYSTEM_RULE") -> dict[str, Any]:
    if dossier.get("status") != "TEST_READY_DOSSIER_COMPLETE":
        raise RegistryPreparationError("only complete TEST_READY dossiers may be registered")
    if dossier.get("execution_authorized") is not False or dossier.get("execution_performed") is not False:
        raise RegistryPreparationError("TEST_READY dossier must not already authorize or perform execution")
    if dossier.get("reliability_status") != manifest.get("required_reliability_status"):
        raise RegistryPreparationError("dossier does not satisfy registry reliability requirement")
    validation = dossier.get("protocol_validation") or {}
    if validation.get("status") != "VALID":
        raise RegistryPreparationError("commercial protocol must be VALID")
    spec = dossier.get("experiment_spec") or {}
    candidate_id = dossier.get("candidate_id") or dossier.get("readiness", {}).get("candidate_id")
    if not isinstance(candidate_id, str) or not candidate_id:
        raise RegistryPreparationError("dossier candidate_id is required")
    if spec.get("candidate_id") != candidate_id:
        raise RegistryPreparationError("experiment spec candidate does not match dossier")
    provenance = dossier.get("provenance") or {}
    for key in ("market_id", "market_profile_sha256"):
        if provenance.get(key) != manifest.get(key):
            raise RegistryPreparationError(f"dossier provenance does not match registry manifest: {key}")
    return registry.append(
        experiment_id=experiment_id,
        candidate_id=candidate_id,
        event_type="EXPERIMENT_REGISTERED",
        recorded_at=recorded_at,
        actor=actor,
        payload={"test_ready_dossier_id": dossier.get("dossier_id"), "experiment_spec": spec, "protocol_validation": validation},
    )
