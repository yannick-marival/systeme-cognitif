"""Validated manual/API export ingestion; no unauthorised collection."""
from __future__ import annotations

import json
from pathlib import Path

from .sensors import ImportedSensor, SensorCapture


class ImportError(ValueError):
    pass


REQUIRED = {"locator", "content", "captured_at", "data_classification"}


def load_json_export(path, *, family):
    """Load an explicit export contract into a sensor without interpreting it.

    The source export must label each row `LIVE`, `IMPORTED_REAL`, `FIXTURE` or
    `SYNTHETIC_TEST`. Consumers can therefore refuse fixtures for a real report.
    """
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ImportError("export must be a JSON list")
    captures = []
    for index, row in enumerate(payload):
        if not isinstance(row, dict) or REQUIRED - set(row):
            raise ImportError("row {} does not satisfy the import contract".format(index))
        captures.append(SensorCapture(
            locator=row["locator"], content=row["content"], family=family,
            captured_at=row["captured_at"], published_at=row.get("published_at"),
            publisher=row.get("publisher"), origin=row.get("origin"), platform=row.get("platform"),
            primary_authenticated=bool(row.get("primary_authenticated")),
            provenance=row.get("provenance"), observable_metric=row.get("observable_metric"),
            data_classification=row["data_classification"],
        ))
    return ImportedSensor(family, captures)
