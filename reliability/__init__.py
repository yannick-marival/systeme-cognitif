"""Offline reliability and regression-safety utilities.

This package observes the cognitive system.  It must not mutate business,
Kernel, discovery, compositional, triage, investigation, or real-data inputs.
"""

from .baseline import BaselineError, load_baseline_manifest, verify_source_integrity
from .fingerprint import semantic_fingerprints
from .gate import run_reliability_gate

__all__ = [
    "BaselineError",
    "load_baseline_manifest",
    "verify_source_integrity",
    "semantic_fingerprints",
    "run_reliability_gate",
]
