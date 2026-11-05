"""Global offline reliability gate."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from .baseline import file_sha256, load_baseline_manifest, protected_hashes, verify_source_integrity
from .contracts import (
    ContractViolation,
    validate_compositional_contract,
    validate_discovery_contract,
    validate_kernel_contract,
    validate_triage_contract,
    validate_candidate_investigation_artifact,
)
from .fingerprint import diff_values, semantic_fingerprints, semantic_views
from .replay import load_run_artifacts, replay_once


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _status(callable_, *args: Any) -> dict[str, Any]:
    try:
        result = callable_(*args)
        return result if isinstance(result, dict) else {"status": "PASS"}
    except ContractViolation as exc:
        return {"status": "FAIL", "code": exc.code, "message": exc.message}


def _baseline_dir(project_root: Path, baseline: str) -> Path:
    return project_root / "reliability" / "baselines" / baseline


def _render_report(result: dict[str, Any]) -> str:
    components = result["components"]
    lines = [
        "# Global Reliability & Regression Safety Report",
        "",
        f"Baseline: `{result['baseline']}`",
        f"Global gate: **{result['status']}**",
        "",
        "## Gate summary",
        "",
        f"- SOURCE_INTEGRITY: {result['source_integrity']['status']}",
        f"- KERNEL_CONTRACT: {components['kernel_contract']['status']}",
        f"- DISCOVERY_CONTRACT: {components['discovery_contract']['status']}",
        f"- DISCOVERY_REGRESSION: {components['discovery_regression']}",
        f"- COMPOSITIONAL_CONTRACT: {components['compositional_contract']['status']}",
        f"- COMPOSITIONAL_REGRESSION: {components['compositional_regression']}",
        f"- TRIAGE_CONTRACT: {components['triage_contract']['status']}",
        f"- TRIAGE_REGRESSION: {components['triage_regression']}",
        f"- INVESTIGATION_CONTRACT: {components['investigation_contract']['status'] if isinstance(components['investigation_contract'], dict) else components['investigation_contract']}",
        f"- DETERMINISTIC_REPLAY: {result['determinism']['status']}",
        f"- NETWORK_GUARD: {'PASS' if not result['network_used'] else 'FAIL'}",
        f"- CREDENTIAL_GUARD: {'PASS' if not result['credential_access'] else 'FAIL'}",
        f"- PROTECTED_FILES_CHANGED: {len(result['protected_files_changed'])}",
        "",
        "## Semantic fingerprints",
        "",
        "```json",
        json.dumps({"baseline": result["baseline_fingerprints"], "replay": result["replay_fingerprints"]}, indent=2, sort_keys=True),
        "```",
        "",
        "## Regression differences",
        "",
    ]
    if result["unexpected_differences"]:
        lines.append("```json")
        lines.append(json.dumps(result["unexpected_differences"], ensure_ascii=False, indent=2, sort_keys=True))
        lines.append("```")
    else:
        lines.append("No unexpected semantic difference.")
    lines.extend([
        "",
        "## Baseline-update safety",
        "",
        "The reliability gate is read-only with respect to baselines. It contains no automatic baseline-update path. "
        "Any future intentional change requires a separate reviewed manifest and a new baseline version; the old baseline must remain intact.",
        "",
        "## Investigation layer",
        "",
        "When a Candidate Investigation Layer artifact exists for the selected baseline ID, the gate validates its operational/epistemic separation. "
        "The historical discovery baseline remains unchanged and the investigation artifact is treated as an additive protected workflow layer, not as Kernel truth.",
        "",
        "## Limitations",
        "",
        "- Candidate triage is currently a historical deterministic artifact, not a reusable source-code runner; the gate protects its integrity and contract but does not regenerate it.",
        "- Investigation is additive to the historical discovery baseline; there is no historical pre-layer investigation replay for direct semantic regression comparison.",
        "- Runtime UUIDs and local creation/retrieval timestamps are excluded from semantic fingerprints; stable source identifiers, source times, hashes, provenance, counts and semantics remain protected.",
        "- Exact semantic fingerprints remain forensic hashes. Cross-platform replay regression uses a bounded 2-ULP float comparison so machine-level IEEE-754 noise does not become a false semantic regression.",
        "",
    ])
    return "\n".join(lines)


def run_reliability_gate(
    *, project_root: Path, baseline: str = "20260911T172216Z", output_dir: Path | None = None
) -> dict[str, Any]:
    project_root = Path(project_root).resolve()
    manifest = load_baseline_manifest(project_root, baseline)
    before_hashes = protected_hashes(project_root, manifest)
    no_write_before = {
        relative: (file_sha256(project_root / relative) if (project_root / relative).exists() else "<MISSING>")
        for relative in manifest.get("no_write_files", [])
    }
    integrity = verify_source_integrity(project_root, manifest)

    baseline_run = project_root / manifest["reference_run"]
    baseline_artifacts = load_run_artifacts(baseline_run)
    triage_path = project_root / manifest["triage_artifact"]
    triage = _read_json(triage_path) if triage_path.exists() else None
    baseline_views = semantic_views(**baseline_artifacts, triage=triage)
    baseline_fps = semantic_fingerprints(**baseline_artifacts, triage=triage)

    baseline_expected = _read_json(_baseline_dir(project_root, baseline) / "semantic_fingerprints.json")
    baseline_manifest_match = all(
        baseline_expected.get(key) == value
        for key, value in baseline_fps.items()
        if key in baseline_expected
    )

    kernel_contract = _status(validate_kernel_contract, baseline_artifacts["kernel_journal"])
    discovery_contract = _status(validate_discovery_contract, baseline_artifacts["analysis"])
    compositional_contract = _status(validate_compositional_contract, baseline_artifacts["analysis"])
    triage_contract = (
        _status(validate_triage_contract, baseline_artifacts["analysis"], triage)
        if triage is not None else {"status": "FAIL", "code": "TRIAGE_ARTIFACT_MISSING"}
    )

    replay_a = replay_once(project_root)
    replay_b = replay_once(project_root)
    # Triage is not regenerated in this snapshot; include the protected static
    # triage artifact in the aggregate replay fingerprint so the aggregate is
    # comparable while still reporting triage as PASS_STATIC_BASELINE.
    replay_fps = semantic_fingerprints(**replay_a["artifacts"], triage=triage)

    determinism_diffs: list[dict[str, Any]] = []
    for component in ("discovery", "compositional", "kernel", "opportunity_engine"):
        determinism_diffs.extend(
            {"component": component, **item}
            for item in diff_values(replay_a["views"][component], replay_b["views"][component])
        )
    determinism = {"status": "PASS" if not determinism_diffs else "FAIL", "differences": determinism_diffs}

    unexpected: list[dict[str, Any]] = []
    regression_differences: dict[str, list[dict[str, Any]]] = {}
    for component in ("discovery", "compositional", "kernel", "opportunity_engine"):
        component_diffs = diff_values(baseline_views[component], replay_a["views"][component])
        regression_differences[component] = component_diffs
        unexpected.extend(
            {"component": component, "severity": "REGRESSION", "allowed": False, **item}
            for item in component_diffs
        )

    # Exact fingerprints remain forensic outputs and the historical baseline
    # fingerprint remains frozen. Cross-platform regression status is based on
    # the bounded semantic diff, which tolerates only the documented ULP-level
    # IEEE-754 noise in float-to-float comparisons.
    discovery_regression = "PASS" if not regression_differences["discovery"] else "FAIL"
    compositional_regression = "PASS" if not regression_differences["compositional"] else "FAIL"
    kernel_regression = "PASS" if not regression_differences["kernel"] else "FAIL"
    opportunity_regression = "PASS" if not regression_differences["opportunity_engine"] else "FAIL"
    triage_regression = "PASS_STATIC_BASELINE" if triage is not None and baseline_fps["triage"] == baseline_expected.get("triage") else "FAIL"
    investigation_artifact_path = project_root / "candidate_investigation_runs" / baseline / "candidate_investigation_records.json"
    if investigation_artifact_path.exists():
        investigation_payload = _read_json(investigation_artifact_path)
        investigation_contract = _status(validate_candidate_investigation_artifact, investigation_payload)
    else:
        investigation_contract = {"status": "NOT_APPLICABLE", "reason": "candidate investigation artifact not present"}

    after_hashes = protected_hashes(project_root, manifest)
    no_write_after = {
        relative: (file_sha256(project_root / relative) if (project_root / relative).exists() else "<MISSING>")
        for relative in manifest.get("no_write_files", [])
    }
    protected_changed = [path for path in before_hashes if before_hashes[path] != after_hashes[path]]
    protected_changed.extend(path for path in no_write_before if no_write_before[path] != no_write_after[path])
    protected_changed = sorted(set(protected_changed))
    network_attempts = replay_a["network_attempts"] + replay_b["network_attempts"]
    credential_attempts = replay_a["credential_attempts"] + replay_b["credential_attempts"]

    component_statuses = [
        kernel_contract["status"], discovery_contract["status"], compositional_contract["status"], triage_contract["status"],
        investigation_contract.get("status"), discovery_regression, compositional_regression, kernel_regression, opportunity_regression,
    ]
    pass_gate = (
        integrity["status"] == "PASS"
        and baseline_manifest_match
        and all(status == "PASS" for status in component_statuses)
        and triage_regression == "PASS_STATIC_BASELINE"
        and determinism["status"] == "PASS"
        and not unexpected
        and not protected_changed
        and not network_attempts
        and not credential_attempts
    )

    result = {
        "schema_version": 1,
        "baseline": baseline,
        "status": "PASS" if pass_gate else "FAIL",
        "source_integrity": integrity,
        "protected_files_changed": protected_changed,
        "baseline_manifest_fingerprint_match": baseline_manifest_match,
        "components": {
            "kernel_contract": kernel_contract,
            "kernel_regression": kernel_regression,
            "discovery_contract": discovery_contract,
            "discovery_regression": discovery_regression,
            "compositional_contract": compositional_contract,
            "compositional_regression": compositional_regression,
            "triage_contract": triage_contract,
            "triage_regression": triage_regression,
            "investigation_contract": investigation_contract,
            "opportunity_engine_regression": opportunity_regression,
        },
        "determinism": determinism,
        "baseline_fingerprints": baseline_fps,
        "replay_fingerprints": replay_fps,
        "unexpected_differences": unexpected,
        "critical_violations": [
            {"component": name, "detail": value}
            for name, value in {
                "kernel_contract": kernel_contract,
                "discovery_contract": discovery_contract,
                "compositional_contract": compositional_contract,
                "triage_contract": triage_contract,
            }.items()
            if value.get("status") == "FAIL"
        ],
        "network_used": bool(network_attempts),
        "network_attempts": network_attempts,
        "credential_access": bool(credential_attempts),
        "credential_attempts": credential_attempts,
    }

    if output_dir is None:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        output_dir = project_root / "reliability_runs" / timestamp
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / "reliability_result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (output_dir / "RELIABILITY_REPORT.md").write_text(_render_report(result), encoding="utf-8")
    return result
