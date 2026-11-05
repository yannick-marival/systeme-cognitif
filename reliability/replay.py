"""Isolated, offline replay of the frozen real-data discovery baseline."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
from typing import Any

from run_first_real_discovery import run_first_real_discovery

from .fingerprint import semantic_fingerprints, semantic_views
from .guards import credential_access_guard, network_kill_switch


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_run_artifacts(run_dir: Path) -> dict[str, Any]:
    return {
        "analysis": _load_json(run_dir / "analysis.json"),
        "kernel_journal": _load_json(run_dir / "kernel-journal.json"),
        "opportunity_journal": _load_json(run_dir / "opportunity-journal.json"),
    }


def replay_once(project_root: Path) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="cognitive-reliability-") as tmp:
        run_dir = Path(tmp) / "run"
        with network_kill_switch() as network_guard, credential_access_guard() as credential_guard:
            run_first_real_discovery(
                search_path=project_root / "opportunity_imports" / "search.json",
                marketplace_path=project_root / "opportunity_imports" / "marketplace.json",
                community_path=project_root / "opportunity_imports" / "community.json",
                pilot_config=project_root / "pilot_5_seeds.json",
                run_dir=run_dir,
            )
        artifacts = load_run_artifacts(run_dir)
        return {
            "artifacts": artifacts,
            "views": semantic_views(**artifacts),
            "fingerprints": semantic_fingerprints(**artifacts),
            "network_attempts": list(network_guard["attempts"]),
            "credential_attempts": list(credential_guard["attempts"]),
        }
