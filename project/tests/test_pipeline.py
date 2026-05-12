from __future__ import annotations

import json

from pipeline.orchestrator import PipelineRunner
from pipeline.storage import StorageManager

from .conftest import make_config


def _run_pipeline(config, *, reset=True, generate=True, resume=False, stop_after_batches=None):
    runner = PipelineRunner(config)
    try:
        return runner.run(
            reset=reset,
            generate=generate,
            resume=resume,
            stop_after_batches=stop_after_batches,
        )
    finally:
        runner.close()


def _storage(config):
    storage = StorageManager(config)
    storage.refresh_views()
    return storage


def test_full_pipeline_integration_10_minute_window(base_config, tmp_path):
    config = make_config(
        base_config,
        tmp_path / "data",
        **{
            "generator.device_count": 12,
            "generator.duration_minutes": 10,
            "generator.frequencies.minimum_hz": 1,
            "generator.frequencies.maximum_hz": 2,
            "generator.schema_evolution_after_messages": 120,
            "queue.batch_size": 80,
            "queue.backpressure_high_watermark": 600,
            "processing.model_min_samples": 20,
            "processing.model_retrain_interval": 40,
        },
    )
    summary = _run_pipeline(config)
    storage = _storage(config)
    try:
        raw_count = int(storage.query_dataframe("SELECT count(*) AS count FROM raw_data").iloc[0]["count"])
        features_count = int(storage.query_dataframe("SELECT count(*) AS count FROM processed_features").iloc[0]["count"])
        anomaly_count = int(storage.query_dataframe("SELECT count(*) AS count FROM anomalies").iloc[0]["count"])
    finally:
        storage.close()

    assert summary.total_messages_processed > 0
    assert raw_count > 0
    assert features_count == raw_count
    assert anomaly_count > 0
    assert config.paths.report_path.exists()
    assert any(config.paths.raw_dir.rglob("*.parquet"))
    assert config.paths.duckdb_path.exists()


def test_schema_evolution_preserves_new_fields(base_config, tmp_path):
    config = make_config(
        base_config,
        tmp_path / "data",
        **{
            "generator.device_count": 18,
            "generator.duration_minutes": 4,
            "generator.schema_evolution_after_messages": 40,
            "generator.schema_evolution_fraction": 0.5,
            "queue.batch_size": 100,
            "processing.model_min_samples": 15,
            "processing.model_retrain_interval": 35,
        },
    )
    _run_pipeline(config)
    storage = _storage(config)
    try:
        evolved_count = int(
            storage.query_dataframe(
                "SELECT count(*) AS count FROM raw_data WHERE firmware_version IS NOT NULL"
            ).iloc[0]["count"]
        )
        schema_versions = int(
            storage.query_dataframe(
                "SELECT count(*) AS count FROM device_registry WHERE schema_version > 1"
            ).iloc[0]["count"]
        )
    finally:
        storage.close()

    assert evolved_count > 0
    assert schema_versions > 0


def test_backpressure_engages_when_processing_slows(base_config, tmp_path):
    config = make_config(
        base_config,
        tmp_path / "data",
        **{
            "generator.device_count": 12,
            "generator.duration_minutes": 3,
            "generator.frequencies.minimum_hz": 2,
            "generator.frequencies.maximum_hz": 2,
            "queue.batch_size": 30,
            "queue.backpressure_high_watermark": 100,
            "queue.backpressure_sleep_seconds": 0.01,
            "processing.processing_delay_ms": 12,
            "processing.model_min_samples": 12,
            "processing.model_retrain_interval": 30,
        },
    )
    _run_pipeline(config)
    with config.paths.backpressure_log.open("r", encoding="utf-8") as handle:
        events = [json.loads(line) for line in handle if line.strip()]
    assert events, "Expected backpressure events to be logged."


def test_exactly_once_resume_no_duplicates(base_config, tmp_path):
    config = make_config(
        base_config,
        tmp_path / "data",
        **{
            "generator.device_count": 15,
            "generator.duration_minutes": 5,
            "generator.frequencies.minimum_hz": 1,
            "generator.frequencies.maximum_hz": 2,
            "queue.batch_size": 50,
            "processing.model_min_samples": 15,
            "processing.model_retrain_interval": 30,
        },
    )
    first_summary = _run_pipeline(config, stop_after_batches=3)
    assert first_summary.stopped_early is True
    _run_pipeline(config, reset=False, generate=False, resume=True)

    storage = _storage(config)
    try:
        raw_counts = storage.query_dataframe(
            """
            SELECT
              count(*) AS total_rows,
              count(DISTINCT message_id) AS distinct_rows
            FROM raw_data
            """
        ).iloc[0]
        feature_counts = storage.query_dataframe(
            """
            SELECT
              count(*) AS total_rows,
              count(DISTINCT message_id) AS distinct_rows
            FROM processed_features
            """
        ).iloc[0]
    finally:
        storage.close()

    assert int(raw_counts["total_rows"]) == int(raw_counts["distinct_rows"])
    assert int(feature_counts["total_rows"]) == int(feature_counts["distinct_rows"])
    assert int(raw_counts["total_rows"]) == first_summary.generated_messages
