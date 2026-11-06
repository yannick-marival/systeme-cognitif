"""Capability labeling for PROPOSAL paragraphs.

This is a SEPARATE, NON-VALIDATED model call used only for grouping
proposals in the maintainer report. It is distinct from the validated
demand boundary classification.
"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Mapping

import httpx


class CapabilityLabelingError(RuntimeError):
    """Capability labeling failed."""


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def label_requested_capability(
    paragraph: str,
    api_key: str,
    model: str = "gpt-4o-mini-2024-07-18",
    timeout: float = 30.0,
) -> tuple[str, dict[str, Any]]:
    """Label the requested capability from a PROPOSAL paragraph.

    This is a non-validated auxiliary call for grouping only.

    Args:
        paragraph: Text already classified as PROPOSAL
        api_key: OpenAI API key
        model: Model to use for labeling
        timeout: Request timeout

    Returns:
        Tuple of (requested_capability, usage_dict)

    Raises:
        CapabilityLabelingError: If labeling fails
    """
    instruction = (
        "Extract a short, normalized label (max 80 chars) describing the "
        "specific capability or feature being requested in this text. "
        "Use lowercase, simple English, and focus on the core functionality. "
        "Examples: 'rerun only failed tests', 'bulk reassign tickets', "
        "'export to csv format'."
    )

    schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "requested_capability": {
                "type": "string",
                "minLength": 1,
                "maxLength": 80,
            }
        },
        "required": ["requested_capability"],
    }

    payload = {
        "model": model,
        "instructions": instruction,
        "input": json.dumps({"paragraph": paragraph}, ensure_ascii=False),
        "store": False,
        "truncation": "disabled",
        "max_output_tokens": 100,
        "reasoning": {"effort": "none"},
        "text": {
            "format": {
                "type": "json_schema",
                "name": "capability_label",
                "strict": True,
                "schema": schema,
            }
        },
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    started = time.monotonic()

    try:
        response = httpx.post(
            "https://api.openai.com/v1/responses",
            headers=headers,
            json=payload,
            timeout=timeout,
        )
    except Exception as exc:
        raise CapabilityLabelingError(f"Network error: {exc}") from exc

    latency_ms = int((time.monotonic() - started) * 1000)

    if response.status_code != 200:
        raise CapabilityLabelingError(
            f"HTTP {response.status_code}: {response.text[:200]}"
        )

    try:
        body = response.json()
    except json.JSONDecodeError as exc:
        raise CapabilityLabelingError("Response not valid JSON") from exc

    if not isinstance(body, dict):
        raise CapabilityLabelingError("Response not a JSON object")

    # Extract usage
    usage_raw = body.get("usage", {})
    usage = {
        "input_tokens": usage_raw.get("input_tokens"),
        "output_tokens": usage_raw.get("output_tokens"),
        "latency_ms": latency_ms,
    }

    # Extract output text
    output_text = None
    output = body.get("output", [])
    if isinstance(output, list):
        for item in output:
            if not isinstance(item, Mapping):
                continue
            content = item.get("content", [])
            if not isinstance(content, list):
                continue
            for part in content:
                if isinstance(part, Mapping) and part.get("type") == "output_text":
                    output_text = part.get("text")
                    break
            if output_text:
                break

    if not isinstance(output_text, str):
        raise CapabilityLabelingError("No output_text found in response")

    try:
        parsed = json.loads(output_text)
    except json.JSONDecodeError as exc:
        raise CapabilityLabelingError("Output text not valid JSON") from exc

    if not isinstance(parsed, dict) or "requested_capability" not in parsed:
        raise CapabilityLabelingError("Missing requested_capability in output")

    capability = str(parsed["requested_capability"]).strip()
    if not capability:
        raise CapabilityLabelingError("Empty requested_capability")

    return capability, usage
