"""Draft-only experiment planning and observation feedback contracts."""
from __future__ import annotations

from cognitive_kernel import CognitiveKernel


EXPERIMENT_DATA_CLASSES = {"LIVE", "IMPORTED_REAL", "FIXTURE", "SYNTHETIC_TEST"}


def record_experiment_observation(kernel: CognitiveKernel, *, locator, content, captured_at,
                                  metric, data_classification, provenance=None):
    """Record a returned experiment datum as an Observation, not a sale claim.

    No code here launches an experiment, publishes content, charges money, or
    changes a business state. `SYNTHETIC_TEST` is deliberately retainable for
    tests but must never be presented as a real commercial outcome.
    """
    if data_classification not in EXPERIMENT_DATA_CLASSES:
        raise ValueError("unknown experiment data classification")
    source = kernel.register_source(locator, platform="experiment", created_by="experiment_import")
    captured_provenance = dict(provenance or {})
    captured_provenance.update({
        "captured_at": captured_at, "metric": metric,
        "data_classification": data_classification,
    })
    return kernel.register_observation(
        content, source["id"], provenance=captured_provenance,
        created_by="experiment_import",
    )
