"""Sensor contracts: raw capture first, no opportunity conclusion."""
from __future__ import annotations

from dataclasses import dataclass, field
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


def ingest(sensor: Sensor, kernel: CognitiveKernel) -> SensorIngestResult:
    """Persist raw sensor output as Kernel Source/Observation records only."""
    result = SensorIngestResult()
    for capture in sensor.captures():
        if capture.family not in SENSOR_FAMILIES:
            raise ValueError("unknown sensor family")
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
        })
        if capture.observable_metric is not None:
            provenance["observable_metric"] = capture.observable_metric
        observation = kernel.register_observation(
            capture.content, source["id"], provenance=provenance,
            published_at=capture.published_at, created_by="opportunity_sensor",
        )
        result.source_ids.append(source["id"])
        result.observation_ids.append(observation["id"])
    return result
