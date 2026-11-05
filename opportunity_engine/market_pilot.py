"""Declared observation territory for the first authorised real-data run.

This module deliberately describes a market *territory*, not a product thesis.
It is shared by the import exporters and the pre-import gate so that a file
cannot silently be collected for one market and assessed as another one.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
import json


class PilotConfigError(ValueError):
    """The declared pilot configuration is incomplete or internally invalid."""


@dataclass(frozen=True)
class DateWindow:
    """An inclusive UTC-date window used for observation compatibility."""

    name: str
    start: date
    end: date

    def as_dict(self) -> dict[str, str]:
        return {"start": self.start.isoformat(), "end": self.end.isoformat()}


@dataclass(frozen=True)
class MarketPilot:
    market_id: str
    territory: str
    geo: str
    domain: str
    seed_topics: tuple[str, ...]
    total: DateWindow
    baseline: DateWindow
    medium: DateWindow
    short: DateWindow

    def __post_init__(self):
        if not self.market_id or not self.territory or not self.geo:
            raise PilotConfigError("market_id, territory and geo are required")
        if not self.seed_topics or any(not topic.strip() for topic in self.seed_topics):
            raise PilotConfigError("at least one non-empty seed topic is required")
        if self.total.start > self.total.end:
            raise PilotConfigError("the total period must be ordered")
        windows = (self.baseline, self.medium, self.short)
        for window in windows:
            if window.start > window.end:
                raise PilotConfigError("window {} must be ordered".format(window.name))
            if window.start < self.total.start or window.end > self.total.end:
                raise PilotConfigError("window {} must stay inside the total period".format(window.name))

    @property
    def windows(self) -> tuple[DateWindow, DateWindow, DateWindow]:
        return (self.baseline, self.medium, self.short)

    def as_provenance(self) -> dict[str, str]:
        return {
            "market_id": self.market_id,
            "territory": self.territory,
            "geo": self.geo,
        }


def _date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise PilotConfigError("invalid ISO date: {!r}".format(value)) from exc


def _window(name: str, value: dict) -> DateWindow:
    if not isinstance(value, dict):
        raise PilotConfigError("window {} must be an object".format(name))
    return DateWindow(name, _date(value.get("start")), _date(value.get("end")))


def pilot_from_mapping(value: dict) -> MarketPilot:
    """Create a configurable pilot from a small JSON-compatible mapping.

    The optional CLI ``--pilot-config`` accepts exactly this shape.  Keeping
    dates in data rather than scattered constants makes a later pilot change
    explicit and auditable.
    """
    if not isinstance(value, dict):
        raise PilotConfigError("pilot configuration must be an object")
    seeds = value.get("seed_topics")
    if not isinstance(seeds, list):
        raise PilotConfigError("seed_topics must be a list")
    windows = value.get("windows")
    if not isinstance(windows, dict):
        raise PilotConfigError("windows must be an object")
    return MarketPilot(
        market_id=value.get("market_id", ""),
        territory=value.get("territory", ""),
        geo=value.get("geo", ""),
        domain=value.get("domain", ""),
        seed_topics=tuple(str(topic) for topic in seeds),
        total=_window("TOTAL", windows.get("TOTAL")),
        baseline=_window("BASELINE", windows.get("BASELINE")),
        medium=_window("MEDIUM", windows.get("MEDIUM")),
        short=_window("SHORT", windows.get("SHORT")),
    )


def load_pilot(path: str | Path | None = None) -> MarketPilot:
    """Return the declared pilot, optionally overridden by an explicit JSON file."""
    if path is None:
        return DEFAULT_MARKET_PILOT
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PilotConfigError("unable to read pilot configuration") from exc
    return pilot_from_mapping(payload)


DEFAULT_MARKET_PILOT = MarketPilot(
    market_id="FR_HOME_ORGANIZATION_SMALL_SPACES",
    territory="France",
    geo="FR",
    domain="Maison / organisation / rangement pour petits espaces",
    seed_topics=(
        "rangement petit espace",
        "rangement cuisine",
        "rangement sous évier",
        "organisateur tiroir",
        "rangement salle de bain",
        "rangement chaussures",
        "rangement sous lit",
        "organisateur câbles",
        "rangement bureau",
        "rangement placard",
    ),
    total=DateWindow("TOTAL", date(2025, 9, 9), date(2026, 9, 9)),
    baseline=DateWindow("BASELINE", date(2025, 9, 9), date(2026, 6, 9)),
    medium=DateWindow("MEDIUM", date(2026, 6, 10), date(2026, 8, 12)),
    short=DateWindow("SHORT", date(2026, 8, 13), date(2026, 9, 9)),
)
