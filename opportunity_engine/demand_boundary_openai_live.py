"""Phase 4.4.4-C OpenAI Responses adapter for ontology-free Stage A.

This module is parallel to the legacy semantic provider. It performs only
explicit-demand boundary evaluation and has no access to market/domain ontology.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import time
from typing import Any, Callable, Mapping

import httpx

from .demand_boundary import (
    DemandBoundaryError,
    DemandBoundaryProposal,
    DemandBoundaryRequest,
    DemandBoundaryResult,
)
from .demand_boundary_openai import (
    DemandBoundaryOpenAIConfig,
    build_demand_boundary_openai_payload,
)

OPENAI_RESPONSES_ENDPOINT = "https://api.openai.com/v1/responses"
OPENAI_DEMAND_BOUNDARY_PROVIDER = "OPENAI_RESPONSES_DEMAND_BOUNDARY"
DEMAND_BOUNDARY_LIVE_ADAPTER_VERSION = "PHASE4_4_4_C_STAGE_A_LIVE_ADAPTER_V1"


class DemandBoundaryProviderConfigurationError(ValueError):
    pass


class DemandBoundaryProviderExecutionError(RuntimeError):
    pass


@dataclass(frozen=True)
class DemandBoundaryLiveConfig:
    model: str
    api_key: str
    timeout_seconds: float = 60.0
    max_output_tokens: int = 900
    reasoning_effort: str = "none"
    input_cost_per_million: float | None = None
    output_cost_per_million: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.model, str) or not self.model.strip():
            raise DemandBoundaryProviderConfigurationError("model must be non-empty")
        if not isinstance(self.api_key, str) or not self.api_key.strip():
            raise DemandBoundaryProviderConfigurationError("api_key must be supplied explicitly")
        if (
            not isinstance(self.timeout_seconds, (int, float))
            or isinstance(self.timeout_seconds, bool)
            or self.timeout_seconds <= 0
        ):
            raise DemandBoundaryProviderConfigurationError("timeout_seconds must be positive")
        if (
            not isinstance(self.max_output_tokens, int)
            or isinstance(self.max_output_tokens, bool)
            or self.max_output_tokens <= 0
        ):
            raise DemandBoundaryProviderConfigurationError("max_output_tokens must be positive")
        if self.reasoning_effort not in {"none", "low", "medium", "high", "xhigh", "max"}:
            raise DemandBoundaryProviderConfigurationError("unsupported reasoning_effort")
        for name in ("input_cost_per_million", "output_cost_per_million"):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or value < 0
            ):
                raise DemandBoundaryProviderConfigurationError(
                    f"{name} must be non-negative when supplied"
                )


@dataclass(frozen=True)
class HttpJsonResponse:
    status_code: int
    text: str
    json_payload: Mapping[str, Any] | None


HttpPost = Callable[
    [str, Mapping[str, str], Mapping[str, Any], float],
    HttpJsonResponse,
]


@dataclass(frozen=True)
class DemandBoundaryUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost: float | None = None
    currency: str = "USD"

    def as_dict(self) -> dict[str, Any]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "estimated_cost": self.estimated_cost,
            "currency": self.currency,
        }


@dataclass(frozen=True)
class DemandBoundaryExecution:
    request_id: str
    provider_name: str
    model_name: str
    model_version: str
    boundary_result: DemandBoundaryResult | None
    raw_response_sha256: str | None
    usage: DemandBoundaryUsage
    latency_ms: int
    error_code: str | None = None
    error_detail: str | None = None

    @property
    def status(self) -> str:
        if self.error_code is not None:
            return "ERROR"
        if self.boundary_result is None:
            return "ERROR"
        return self.boundary_result.decision

    def as_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "provider_name": self.provider_name,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "status": self.status,
            "boundary_result": (
                self.boundary_result.as_dict()
                if self.boundary_result is not None
                else None
            ),
            "raw_response_sha256": self.raw_response_sha256,
            "usage": self.usage.as_dict(),
            "latency_ms": self.latency_ms,
            "error_code": self.error_code,
            "error_detail": self.error_detail,
        }


def _default_http_post(
    url: str,
    headers: Mapping[str, str],
    payload: Mapping[str, Any],
    timeout: float,
) -> HttpJsonResponse:
    response = httpx.post(
        url,
        headers=dict(headers),
        json=dict(payload),
        timeout=timeout,
    )
    parsed: Mapping[str, Any] | None = None
    try:
        value = response.json()
        if isinstance(value, Mapping):
            parsed = value
    except ValueError:
        parsed = None
    return HttpJsonResponse(
        status_code=response.status_code,
        text=response.text,
        json_payload=parsed,
    )


def _raw_sha(raw: str | bytes) -> str:
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _extract_output_text(payload: Mapping[str, Any]) -> str | None:
    top = payload.get("output_text")
    if isinstance(top, str) and top.strip():
        return top
    output = payload.get("output")
    if not isinstance(output, list):
        return None
    for item in output:
        if not isinstance(item, Mapping):
            continue
        content = item.get("content")
        if not isinstance(content, list):
            continue
        for part in content:
            if not isinstance(part, Mapping):
                continue
            if part.get("type") == "output_text" and isinstance(part.get("text"), str):
                return str(part["text"])
    return None


def _has_refusal(payload: Mapping[str, Any]) -> bool:
    output = payload.get("output")
    if not isinstance(output, list):
        return False
    for item in output:
        if not isinstance(item, Mapping):
            continue
        content = item.get("content")
        if not isinstance(content, list):
            continue
        for part in content:
            if isinstance(part, Mapping) and part.get("type") == "refusal":
                return True
    return False


def _usage(
    payload: Mapping[str, Any],
    config: DemandBoundaryLiveConfig,
) -> DemandBoundaryUsage:
    raw = payload.get("usage")
    if not isinstance(raw, Mapping):
        return DemandBoundaryUsage()
    input_tokens = raw.get("input_tokens")
    output_tokens = raw.get("output_tokens")
    total_tokens = raw.get("total_tokens")
    input_tokens = input_tokens if isinstance(input_tokens, int) else None
    output_tokens = output_tokens if isinstance(output_tokens, int) else None
    total_tokens = total_tokens if isinstance(total_tokens, int) else None
    estimated_cost = None
    if (
        input_tokens is not None
        and output_tokens is not None
        and config.input_cost_per_million is not None
        and config.output_cost_per_million is not None
    ):
        estimated_cost = (
            input_tokens / 1_000_000 * config.input_cost_per_million
            + output_tokens / 1_000_000 * config.output_cost_per_million
        )
    return DemandBoundaryUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
        estimated_cost=estimated_cost,
    )


def _parse_boundary(raw_text: str) -> DemandBoundaryResult:
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise DemandBoundaryError("provider output is not valid JSON") from exc
    if not isinstance(payload, Mapping):
        raise DemandBoundaryError("provider output must be an object")
    required = {
        "decision",
        "proposal",
        "abstention_reason",
        "abstention_rationale",
    }
    if set(payload) != required:
        raise DemandBoundaryError("provider output fields mismatch")

    decision = payload["decision"]
    if decision == "PROPOSAL":
        proposal = DemandBoundaryProposal.from_mapping(payload["proposal"])
        return DemandBoundaryResult.proposal_result(proposal)
    if decision == "NO_PROPOSAL":
        return DemandBoundaryResult.no_proposal(
            payload["abstention_reason"],
            payload["abstention_rationale"],
        )
    raise DemandBoundaryError("unsupported provider decision")


class OpenAIResponsesDemandBoundaryClient:
    provider_name = OPENAI_DEMAND_BOUNDARY_PROVIDER

    def __init__(
        self,
        config: DemandBoundaryLiveConfig,
        *,
        http_post: HttpPost | None = None,
    ) -> None:
        self.config = config
        self.model_name = config.model
        self.model_version = "API_RESPONSE_MODEL"
        self._http_post = http_post or _default_http_post

    def execute(self, request: DemandBoundaryRequest) -> DemandBoundaryExecution:
        payload = build_demand_boundary_openai_payload(
            request,
            DemandBoundaryOpenAIConfig(
                model=self.config.model,
                max_output_tokens=self.config.max_output_tokens,
                reasoning_effort=self.config.reasoning_effort,
            ),
        )
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }
        started = time.monotonic()

        try:
            response = self._http_post(
                OPENAI_RESPONSES_ENDPOINT,
                headers,
                payload,
                float(self.config.timeout_seconds),
            )
        except Exception as exc:
            return DemandBoundaryExecution(
                request_id=request.request_id,
                provider_name=self.provider_name,
                model_name=self.config.model,
                model_version=self.model_version,
                boundary_result=None,
                raw_response_sha256=None,
                usage=DemandBoundaryUsage(),
                latency_ms=max(0, int((time.monotonic() - started) * 1000)),
                error_code="NETWORK_ERROR",
                error_detail=type(exc).__name__,
            )

        latency = max(0, int((time.monotonic() - started) * 1000))
        raw_hash = _raw_sha(response.text)
        body = response.json_payload
        if response.status_code < 200 or response.status_code >= 300 or body is None:
            return DemandBoundaryExecution(
                request_id=request.request_id,
                provider_name=self.provider_name,
                model_name=self.config.model,
                model_version=self.model_version,
                boundary_result=None,
                raw_response_sha256=raw_hash,
                usage=DemandBoundaryUsage(),
                latency_ms=latency,
                error_code=f"HTTP_{response.status_code}",
                error_detail="provider returned non-success or non-JSON response",
            )

        usage = _usage(body, self.config)
        response_model = (
            body.get("model")
            if isinstance(body.get("model"), str)
            else self.config.model
        )

        if _has_refusal(body):
            return DemandBoundaryExecution(
                request_id=request.request_id,
                provider_name=self.provider_name,
                model_name=response_model,
                model_version=self.model_version,
                boundary_result=None,
                raw_response_sha256=raw_hash,
                usage=usage,
                latency_ms=latency,
                error_code="PROVIDER_REFUSAL",
                error_detail="provider returned refusal",
            )

        output_text = _extract_output_text(body)
        if output_text is None:
            return DemandBoundaryExecution(
                request_id=request.request_id,
                provider_name=self.provider_name,
                model_name=response_model,
                model_version=self.model_version,
                boundary_result=None,
                raw_response_sha256=raw_hash,
                usage=usage,
                latency_ms=latency,
                error_code="MISSING_OUTPUT_TEXT",
                error_detail="provider response did not contain output text",
            )

        try:
            boundary = _parse_boundary(output_text)
        except (DemandBoundaryError, TypeError, ValueError) as exc:
            return DemandBoundaryExecution(
                request_id=request.request_id,
                provider_name=self.provider_name,
                model_name=response_model,
                model_version=self.model_version,
                boundary_result=None,
                raw_response_sha256=raw_hash,
                usage=usage,
                latency_ms=latency,
                error_code="INVALID_BOUNDARY_OUTPUT",
                error_detail=type(exc).__name__,
            )

        return DemandBoundaryExecution(
            request_id=request.request_id,
            provider_name=self.provider_name,
            model_name=response_model,
            model_version=self.model_version,
            boundary_result=boundary,
            raw_response_sha256=raw_hash,
            usage=usage,
            latency_ms=latency,
        )

    def evaluate(self, request: DemandBoundaryRequest) -> DemandBoundaryResult:
        execution = self.execute(request)
        if execution.error_code is not None or execution.boundary_result is None:
            raise DemandBoundaryProviderExecutionError(
                f"{execution.error_code}: {execution.error_detail}"
            )
        return execution.boundary_result
