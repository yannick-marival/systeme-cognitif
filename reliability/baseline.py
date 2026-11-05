"""Read-only baseline manifests and protected-file integrity checks."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


class BaselineError(RuntimeError):
    pass


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_baseline_manifest(project_root: Path, baseline: str) -> dict[str, Any]:
    path = project_root / "reliability" / "baselines" / baseline / "manifest.json"
    if not path.exists():
        raise BaselineError(f"baseline manifest not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("baseline_id") != baseline:
        raise BaselineError("baseline_id does not match requested baseline")
    if payload.get("schema_version") != 1:
        raise BaselineError("unsupported baseline manifest schema")
    files = payload.get("protected_files")
    if not isinstance(files, list) or not files:
        raise BaselineError("baseline has no protected_files")
    return payload


def protected_hashes(project_root: Path, manifest: dict[str, Any]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for item in manifest["protected_files"]:
        relative = item["path"]
        path = project_root / relative
        if not path.exists():
            hashes[relative] = "<MISSING>"
        else:
            hashes[relative] = file_sha256(path)
    return hashes


def verify_source_integrity(project_root: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    actual = protected_hashes(project_root, manifest)
    mismatches = []
    for item in manifest["protected_files"]:
        relative = item["path"]
        expected = item["sha256"]
        observed = actual[relative]
        if observed != expected:
            mismatches.append({"path": relative, "expected": expected, "observed": observed})
    return {
        "status": "PASS" if not mismatches else "FAIL",
        "protected_files_count": len(manifest["protected_files"]),
        "mismatches": mismatches,
        "hashes": actual,
    }
