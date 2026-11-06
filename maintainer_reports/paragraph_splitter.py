"""Paragraph splitter for demand boundary classification.

The validated domain (holdout 4.4.5) was single sentences. Splitting issues
into paragraphs extends the domain but keeps the unit closer to validation
than sending entire multi-paragraph issues.
"""
from __future__ import annotations

import re
from typing import Any


# Split on: double newlines, markdown list markers, code fences
_PARAGRAPH_BOUNDARY = re.compile(r"\n\s*\n|(?:^|\n)(?:[-*+]\s|\d+\.\s|```)")


def split_into_paragraphs(text: str) -> list[str]:
    """Split text into paragraphs for classification.

    Splits on:
    - Double newlines (blank lines)
    - Markdown list items (-, *, +, numbered)
    - Code fence markers (```)

    Returns:
        List of non-empty paragraph strings, whitespace stripped
    """
    if not text:
        return []

    # Split and clean
    paragraphs = _PARAGRAPH_BOUNDARY.split(text)
    paragraphs = [p.strip() for p in paragraphs if p.strip()]

    return paragraphs


def collect_length_stats(paragraphs: list[str]) -> dict[str, Any]:
    """Collect paragraph length statistics for validation logging.

    Args:
        paragraphs: List of paragraph strings

    Returns:
        Dict with: count, min, max, median, p95, lengths
    """
    if not paragraphs:
        return {
            "count": 0,
            "min": 0,
            "max": 0,
            "median": 0,
            "p95": 0,
            "lengths": [],
        }

    lengths = sorted(len(p) for p in paragraphs)
    count = len(lengths)

    median_idx = count // 2
    p95_idx = int(count * 0.95)

    return {
        "count": count,
        "min": lengths[0],
        "max": lengths[-1],
        "median": lengths[median_idx],
        "p95": lengths[p95_idx],
        "lengths": lengths,
    }
