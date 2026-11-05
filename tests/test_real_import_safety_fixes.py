import json

import pytest

from cognitive_kernel import CognitiveKernel
from opportunity_engine.asymmetry import AsymmetryError, detect_timing_gap
from opportunity_engine.engine import OpportunityEngine
from opportunity_engine.sensors import ImportedSensor, SensorCapture, ingest
from opportunity_engine.temporal import TemporalError, WindowConfig, summarize


def _capture(*, family="SEARCH_TREND", record_id="row-1", content="real row"):
    return SensorCapture(
        locator="https://example.test/data",
        content=content,
        family=family,
        captured_at="2026-09-10T23:39:49+00:00",
        published_at="2026-09-09T00:00:00+00:00",
        publisher="Example",
        origin="example",
        platform="example",
        provenance={"source_record_id": record_id},
        observable_metric={
            "name": "observed_value",
            "value": 1,
            "unit": "count",
            "period": {"start": "2026-09-09", "end": "2026-09-09"},
            "method": "authorised export",
            "directness": "DEMAND_PROXY",
        },
        data_classification="IMPORTED_REAL",
    )


def test_ingest_exact_rerun_is_idempotent_in_same_kernel(tmp_path):
    journal = tmp_path / "kernel.json"
    kernel = CognitiveKernel(journal)
    sensor = ImportedSensor("SEARCH_TREND", [_capture()])

    first = ingest(sensor, kernel)
    before = kernel.journal()
    second = ingest(sensor, kernel)

    assert len(first.created_observation_ids) == 1
    assert len(second.created_observation_ids) == 0
    assert second.reused_observation_ids == first.observation_ids
    assert kernel.journal() == before
    assert len(before) == 2


def test_ingest_reuses_legacy_real_observation_without_stored_fingerprint(tmp_path):
    journal = tmp_path / "kernel.json"
    kernel = CognitiveKernel(journal)
    capture = _capture()
    source = kernel.register_source(
        capture.locator, publisher=capture.publisher, origin=capture.origin,
        platform=capture.platform, primary_authenticated=capture.primary_authenticated,
        created_by="opportunity_sensor",
    )
    provenance = dict(capture.provenance or {})
    provenance.update({
        "sensor_family": capture.family,
        "captured_at": capture.captured_at,
        "data_classification": capture.data_classification,
        "observable_metric": capture.observable_metric,
    })
    observation = kernel.register_observation(
        capture.content, source["id"], provenance=provenance,
        published_at=capture.published_at, created_by="opportunity_sensor",
    )
    before = kernel.journal()

    result = ingest(ImportedSensor("SEARCH_TREND", [capture]), CognitiveKernel(journal))

    assert result.observation_ids == [observation["id"]]
    assert result.reused_observation_ids == [observation["id"]]
    assert CognitiveKernel(journal).journal() == before


def test_ingest_exact_rerun_is_idempotent_after_reload(tmp_path):
    journal = tmp_path / "kernel.json"
    first_kernel = CognitiveKernel(journal)
    sensor = ImportedSensor("SEARCH_TREND", [_capture()])
    first = ingest(sensor, first_kernel)

    restored = CognitiveKernel(journal)
    second = ingest(sensor, restored)

    assert second.observation_ids == first.observation_ids
    assert len(second.reused_observation_ids) == 1
    assert len(restored.journal()) == 2


def test_ingest_batch_persists_once_for_many_new_captures(tmp_path, monkeypatch):
    journal = tmp_path / "kernel.json"
    kernel = CognitiveKernel(journal)
    calls = []
    original = kernel._persist

    def counted_persist():
        calls.append(1)
        return original()

    monkeypatch.setattr(kernel, "_persist", counted_persist)
    sensor = ImportedSensor("SEARCH_TREND", [
        _capture(record_id="row-1", content="one"),
        _capture(record_id="row-2", content="two"),
        _capture(record_id="row-3", content="three"),
    ])

    result = ingest(sensor, kernel)

    assert len(result.created_observation_ids) == 3
    assert len(calls) == 1
    assert len(json.loads(journal.read_text(encoding="utf-8"))["events"]) == 6


def test_kernel_batch_rolls_back_unpersisted_partial_append(tmp_path):
    journal = tmp_path / "kernel.json"
    kernel = CognitiveKernel(journal)

    with pytest.raises(RuntimeError):
        with kernel.batch():
            kernel.register_source("https://example.test/a")
            raise RuntimeError("stop")

    assert kernel.journal() == []
    assert not journal.exists()


def test_temporal_summary_rejects_cross_sectional_ebay_age_buckets():
    measurements = [
        {
            "timestamp": "2026-01-01T00:00:00+00:00", "value": 48,
            "unit": "deduplicated_listings_observed", "method": "one present-day sample",
            "source": "ebay", "directness": "SUPPLY_PROXY",
            "time_series_eligible": False,
            "temporal_role": "CROSS_SECTIONAL_LISTING_AGE_BUCKET",
        },
        {
            "timestamp": "2026-06-10T00:00:00+00:00", "value": 44,
            "unit": "deduplicated_listings_observed", "method": "one present-day sample",
            "source": "ebay", "directness": "SUPPLY_PROXY",
            "time_series_eligible": False,
            "temporal_role": "CROSS_SECTIONAL_LISTING_AGE_BUCKET",
        },
    ]

    with pytest.raises(TemporalError, match="cross-sectional"):
        summarize(
            measurements,
            metric_name="listings_created_in_window",
            window=WindowConfig("short", "medium", "baseline"),
        )


def test_timing_gap_rejects_cross_sectional_supply_velocity():
    kernel = CognitiveKernel()
    engine = OpportunityEngine(kernel)

    with pytest.raises(AsymmetryError, match="cross-sectional"):
        detect_timing_gap(
            engine, [], [],
            demand_velocity={"value": 0.8, "unit": "normalized", "period": "T", "method": "m", "source": "d", "directness": "DEMAND_PROXY"},
            supply_velocity={
                "value": 0.2, "unit": "normalized", "period": "T", "method": "m", "source": "eBay", "directness": "SUPPLY_PROXY",
                "time_series_eligible": False,
                "temporal_role": "CROSS_SECTIONAL_LISTING_AGE_BUCKET",
            },
            period="T",
            normalization_method="declared normalization",
        )
