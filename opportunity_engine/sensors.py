"""Sensor contracts: raw capture first, no opportunity conclusion."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from typing import Iterable, Protocol

from cognitive_kernel import CognitiveKernel


SENSOR_FAMILIES = {"SEARCH_TREND", "MARKETPLACE_COMMERCE", "COMMUNITY_CONVERSATION"}


@dataclass(frozen=True)
class SensorCapture:
    locator: str
    content: str
    family: str
    captured_at: str
    published_at: str | None = None
    publisher: str | None = None
    origin: str | None = None
    platform: str | None = None
    primary_authenticated: bool = False
    provenance: dict | None = None
    observable_metric: dict | None = None
    data_classification: str = "IMPORTED_REAL"


@dataclass
class SensorIngestResult:
    source_ids: list[str] = field(default_factory=list)
    observation_ids: list[str] = field(default_factory=list)
    created_source_ids: list[str] = field(default_factory=list)
    created_observation_ids: list[str] = field(default_factory=list)
    reused_source_ids: list[str] = field(default_factory=list)
    reused_observation_ids: list[str] = field(default_factory=list)


class Sensor(Protocol):
    family: str

    def captures(self) -> Iterable[SensorCapture]:
        """Return raw captures only; no Evidence, Decision or opportunity."""


class ImportedSensor:
    """A bounded, testable sensor for public/manual exports already obtained.

    It does not fetch or circumvent a third-party service. A caller can feed
    it an authorized API response, a manual export or a public snapshot.
    """

    def __init__(self, family: str, captures: Iterable[SensorCapture]):
        if family not in SENSOR_FAMILIES:
            raise ValueError("unknown sensor family")
        self.family = family
        self._captures = list(captures)
        for capture in self._captures:
            if capture.family != family:
                raise ValueError("capture family does not match sensor")

    def captures(self):
        return list(self._captures)


def _stable_json_hash(value) -> str:
    return hashlib.sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
    ).encode("utf-8")).hexdigest()


def _capture_fingerprint(capture: SensorCapture) -> str:
    """Stable identity for one exact imported capture, never a truth score."""
    provenance = dict(capture.provenance or {})
    source_record_id = provenance.get("source_record_id")
    base = {
        "sensor_family": capture.family,
        "captured_at": capture.captured_at,
        "data_classification": capture.data_classification,
        "content_hash": hashlib.sha256(capture.content.encode("utf-8")).hexdigest(),
    }
    if isinstance(source_record_id, str) and source_record_id:
        base["source_record_id"] = source_record_id
    else:
        # Fixtures and generic authorised imports may not have a source record
        # id, so bind their identity to the complete capture metadata.
        base.update({
            "locator": capture.locator,
            "published_at": capture.published_at,
            "publisher": capture.publisher,
            "origin": capture.origin,
            "platform": capture.platform or capture.family,
            "primary_authenticated": bool(capture.primary_authenticated),
            "provenance": provenance,
            "observable_metric": capture.observable_metric,
        })
    return _stable_json_hash(base)


def _existing_fingerprints(kernel: CognitiveKernel) -> dict[str, tuple[str, str]]:
    """Index prior sensor observations once so reruns are O(n), not O(n²)."""
    data = kernel.data
    index: dict[str, tuple[str, str]] = {}
    for observation in data["observations"].values():
        provenance = observation.get("provenance")
        if not isinstance(provenance, dict):
            continue
        fingerprint = provenance.get("ingest_fingerprint")
        if not isinstance(fingerprint, str) or not fingerprint:
            source_record_id = provenance.get("source_record_id")
            family = provenance.get("sensor_family")
            captured_at = provenance.get("captured_at")
            classification = provenance.get("data_classification")
            if not all(isinstance(value, str) and value for value in (source_record_id, family, captured_at, classification)):
                continue
            fingerprint = _stable_json_hash({
                "sensor_family": family,
                "captured_at": captured_at,
                "data_classification": classification,
                "content_hash": observation.get("content_hash"),
                "source_record_id": source_record_id,
            })
        index[fingerprint] = (observation["source_id"], observation["id"])
    return index


def _bounded_metric(capture: SensorCapture):
    metric = capture.observable_metric
    if metric is None:
        return None
    metric = dict(metric)
    provenance = capture.provenance or {}
    if (
        capture.family == "MARKETPLACE_COMMERCE"
        and provenance.get("record_type") == "created_listing_count"
    ):
        # These are age buckets over listings surviving/ranking in one present-
        # day Browse API sample. They are descriptive cross-sectional counts,
        # not historical marketplace observations and must never yield velocity.
        metric["time_series_eligible"] = False
        metric["temporal_role"] = "CROSS_SECTIONAL_LISTING_AGE_BUCKET"
    return metric


def ingest(sensor: Sensor, kernel: CognitiveKernel) -> SensorIngestResult:
    """Persist raw sensor output as Kernel Source/Observation records only.

    Exact reruns are idempotent: an already imported capture reuses the prior
    Source/Observation identifiers and appends no duplicate journal events.
    New captures are persisted as one atomic batch for bounded I/O cost.
    """
    result = SensorIngestResult()
    existing = _existing_fingerprints(kernel)
    captures = sensor.captures()
    with kernel.batch():
        for capture in captures:
            if capture.family not in SENSOR_FAMILIES:
                raise ValueError("unknown sensor family")
            fingerprint = _capture_fingerprint(capture)
            prior = existing.get(fingerprint)
            if prior is not None:
                source_id, observation_id = prior
                result.source_ids.append(source_id)
                result.observation_ids.append(observation_id)
                result.reused_source_ids.append(source_id)
                result.reused_observation_ids.append(observation_id)
                continue

            source = kernel.register_source(
                capture.locator, publisher=capture.publisher, origin=capture.origin,
                platform=capture.platform or capture.family,
                primary_authenticated=capture.primary_authenticated, created_by="opportunity_sensor",
            )
            provenance = dict(capture.provenance or {})
            provenance.update({
                "sensor_family": capture.family,
                "captured_at": capture.captured_at,
                "data_classification": capture.data_classification,
                "ingest_fingerprint": fingerprint,
            })
            metric = _bounded_metric(capture)
            if metric is not None:
                provenance["observable_metric"] = metric
            observation = kernel.register_observation(
                capture.content, source["id"], provenance=provenance,
                published_at=capture.published_at, created_by="opportunity_sensor",
            )
            result.source_ids.append(source["id"])
            result.observation_ids.append(observation["id"])
            result.created_source_ids.append(source["id"])
            result.created_observation_ids.append(observation["id"])
            existing[fingerprint] = (source["id"], observation["id"])
    return result
