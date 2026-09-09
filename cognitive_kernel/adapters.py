"""Non-invasive adapters from legacy collection payloads to Observations."""
from __future__ import annotations

from .kernel import CognitiveKernel, KernelError


def import_legacy_article(kernel: CognitiveKernel, article: dict, *, created_by="legacy_adapter"):
    """Import one legacy article as Source plus Observation only.

    Missing provenance is retained as None. This adapter intentionally creates
    neither Claim, Evidence, Relation nor Decision.
    """
    locator = article.get("url") or article.get("id")
    content = " ".join(part for part in (article.get("title", ""), article.get("text", "")) if part).strip()
    if not locator or not content:
        raise KernelError("legacy article requires an id or url and content")
    source = kernel.register_source(
        locator, publisher=article.get("source"), origin=article.get("origin"),
        platform=article.get("platform"), created_by=created_by,
    )
    return kernel.register_observation(
        content, source["id"], provenance=article.get("provenance"),
        published_at=article.get("date"), created_by=created_by,
    )
