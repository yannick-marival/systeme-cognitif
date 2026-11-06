"""Group proposals by requested capability and count distinct authors."""
from __future__ import annotations

from collections import defaultdict
from typing import Any


def normalize_capability(capability: str) -> str:
    """Normalize capability label: lowercase, collapse whitespace."""
    return " ".join(capability.lower().split())


def group_by_capability(
    proposals: list[dict[str, Any]]
) -> dict[str, list[dict[str, Any]]]:
    """Group proposals by normalized requested_capability.

    Args:
        proposals: List of dicts with keys: capability, author, issue_number,
                   issue_url, exact_source_span

    Returns:
        Dict mapping normalized_capability -> list of proposal dicts
    """
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for proposal in proposals:
        capability = proposal.get("capability", "")
        normalized = normalize_capability(capability)
        groups[normalized].append(proposal)

    return dict(groups)


def count_distinct_authors(groups: dict[str, list[dict[str, Any]]]) -> dict[str, int]:
    """Count distinct authors per capability group.

    Args:
        groups: Dict from group_by_capability()

    Returns:
        Dict mapping capability -> count of distinct authors
    """
    counts = {}
    for capability, proposals in groups.items():
        authors = {p["author"] for p in proposals if p.get("author")}
        counts[capability] = len(authors)
    return counts


def sort_groups(
    groups: dict[str, list[dict[str, Any]]],
    counts: dict[str, int],
) -> list[tuple[str, list[dict[str, Any]], int]]:
    """Sort groups by author count (desc), then capability (asc).

    Args:
        groups: Dict from group_by_capability()
        counts: Dict from count_distinct_authors()

    Returns:
        List of (capability, proposals, author_count) tuples, sorted
    """
    items = [(cap, proposals, counts[cap]) for cap, proposals in groups.items()]

    # Sort by: author count descending, then capability ascending
    items.sort(key=lambda x: (-x[2], x[0]))

    return items
