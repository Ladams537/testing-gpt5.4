from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(slots=True)
class DeviceFrequencyConfig:
    minimum_hz: int
    maximum_hz: int


@dataclass(slots=True)
class GeneratorConfig:
    device_count: int
    partitions: int
    duration_minutes: int
    start_time_utc: str
    random_seed: int
    frequencies: DeviceFrequencyConfig
    schema_evolution_after_messages: int
    schema_evolution_fraction: float
    anomaly_rate: float
    warmup_messages: int
    collective_device_fraction: float
    point_share: float
    contextual_share: float
    collective_share: float


@dataclass(slots=True)
class QueueConfig:
    batch_size: int
    backpressure_high_watermark: int
    backpressure_sleep_seconds: float
    queue_depth_sample_interval: int


@dataclass(slots=True)
class ProcessingConfig:
    window_size: int
    baseline_window_size: int
    min_history: int
    zscore_threshold: float
    modified_zscore_threshold: float
    anomaly_threshold: float
    statistical_weight: float
    ml_weight: float
    model_retrain_interval: int
    model_training_window: int
    model_min_samples: int
    contamination: float
    processing_delay_ms: int = 0


@dataclass(slots=True)
class StorageConfig:
    retention_hours: int


@dataclass(slots=True)
class PathsConfig:
    base_dir: Path
    queue_dir: Path
    raw_dir: Path
    features_dir: Path
    anomalies_dir: Path
    duckdb_path: Path
    checkpoints_dir: Path
    offsets_checkpoint: Path
    schema_registry_path: Path
    processor_state_path: Path
    schema_events_log: Path
    backpressure_log: Path
    metrics_summary_path: Path
    metrics_timeseries_path: Path
    ground_truth_path: Path
    analysis_dir: Path
    report_path: Path


@dataclass(slots=True)
class PipelineConfig:
    generator: GeneratorConfig
    queue: QueueConfig
    processing: ProcessingConfig
    storage: StorageConfig
    paths: PathsConfig

    def with_overrides(self, **overrides: Any) -> "PipelineConfig":
        payload = self.to_dict()
        for path, value in overrides.items():
            cursor = payload
            parts = path.split(".")
            for part in parts[:-1]:
                cursor = cursor[part]
            cursor[parts[-1]] = value
        return pipeline_config_from_dict(payload)

    def to_dict(self) -> dict[str, Any]:
        return {
            "generator": {
                "device_count": self.generator.device_count,
                "partitions": self.generator.partitions,
                "duration_minutes": self.generator.duration_minutes,
                "start_time_utc": self.generator.start_time_utc,
                "random_seed": self.generator.random_seed,
                "frequencies": {
                    "minimum_hz": self.generator.frequencies.minimum_hz,
                    "maximum_hz": self.generator.frequencies.maximum_hz,
                },
                "schema_evolution_after_messages": self.generator.schema_evolution_after_messages,
                "schema_evolution_fraction": self.generator.schema_evolution_fraction,
                "anomaly_rate": self.generator.anomaly_rate,
                "warmup_messages": self.generator.warmup_messages,
                "collective_device_fraction": self.generator.collective_device_fraction,
                "point_share": self.generator.point_share,
                "contextual_share": self.generator.contextual_share,
                "collective_share": self.generator.collective_share,
            },
            "queue": {
                "batch_size": self.queue.batch_size,
                "backpressure_high_watermark": self.queue.backpressure_high_watermark,
                "backpressure_sleep_seconds": self.queue.backpressure_sleep_seconds,
                "queue_depth_sample_interval": self.queue.queue_depth_sample_interval,
            },
            "processing": {
                "window_size": self.processing.window_size,
                "baseline_window_size": self.processing.baseline_window_size,
                "min_history": self.processing.min_history,
                "zscore_threshold": self.processing.zscore_threshold,
                "modified_zscore_threshold": self.processing.modified_zscore_threshold,
                "anomaly_threshold": self.processing.anomaly_threshold,
                "statistical_weight": self.processing.statistical_weight,
                "ml_weight": self.processing.ml_weight,
                "model_retrain_interval": self.processing.model_retrain_interval,
                "model_training_window": self.processing.model_training_window,
                "model_min_samples": self.processing.model_min_samples,
                "contamination": self.processing.contamination,
                "processing_delay_ms": self.processing.processing_delay_ms,
            },
            "storage": {
                "retention_hours": self.storage.retention_hours,
            },
            "paths": {
                "base_dir": str(self.paths.base_dir),
                "queue_dir": str(self.paths.queue_dir),
                "raw_dir": str(self.paths.raw_dir),
                "features_dir": str(self.paths.features_dir),
                "anomalies_dir": str(self.paths.anomalies_dir),
                "duckdb_path": str(self.paths.duckdb_path),
                "checkpoints_dir": str(self.paths.checkpoints_dir),
                "offsets_checkpoint": str(self.paths.offsets_checkpoint),
                "schema_registry_path": str(self.paths.schema_registry_path),
                "processor_state_path": str(self.paths.processor_state_path),
                "schema_events_log": str(self.paths.schema_events_log),
                "backpressure_log": str(self.paths.backpressure_log),
                "metrics_summary_path": str(self.paths.metrics_summary_path),
                "metrics_timeseries_path": str(self.paths.metrics_timeseries_path),
                "ground_truth_path": str(self.paths.ground_truth_path),
                "analysis_dir": str(self.paths.analysis_dir),
                "report_path": str(self.paths.report_path),
            },
        }


def load_config(path: str | Path) -> PipelineConfig:
    config_path = Path(path).resolve()
    with config_path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle)
    return pipeline_config_from_dict(payload, config_path=config_path)


def pipeline_config_from_dict(payload: dict[str, Any], config_path: Path | None = None) -> PipelineConfig:
    base_path = Path(payload["paths"]["base_dir"])
    if not base_path.is_absolute():
        if config_path is None:
            raise ValueError("Relative base_dir requires config_path resolution.")
        base_path = (config_path.parent.parent / base_path).resolve()
    analysis_dir = base_path.parent / "analysis"
    return PipelineConfig(
        generator=GeneratorConfig(
            device_count=int(payload["generator"]["device_count"]),
            partitions=int(payload["generator"]["partitions"]),
            duration_minutes=int(payload["generator"]["duration_minutes"]),
            start_time_utc=str(payload["generator"]["start_time_utc"]),
            random_seed=int(payload["generator"]["random_seed"]),
            frequencies=DeviceFrequencyConfig(
                minimum_hz=int(payload["generator"]["frequencies"]["minimum_hz"]),
                maximum_hz=int(payload["generator"]["frequencies"]["maximum_hz"]),
            ),
            schema_evolution_after_messages=int(payload["generator"]["schema_evolution_after_messages"]),
            schema_evolution_fraction=float(payload["generator"]["schema_evolution_fraction"]),
            anomaly_rate=float(payload["generator"]["anomaly_rate"]),
            warmup_messages=int(payload["generator"]["warmup_messages"]),
            collective_device_fraction=float(payload["generator"]["collective_device_fraction"]),
            point_share=float(payload["generator"]["point_share"]),
            contextual_share=float(payload["generator"]["contextual_share"]),
            collective_share=float(payload["generator"]["collective_share"]),
        ),
        queue=QueueConfig(
            batch_size=int(payload["queue"]["batch_size"]),
            backpressure_high_watermark=int(payload["queue"]["backpressure_high_watermark"]),
            backpressure_sleep_seconds=float(payload["queue"]["backpressure_sleep_seconds"]),
            queue_depth_sample_interval=int(payload["queue"]["queue_depth_sample_interval"]),
        ),
        processing=ProcessingConfig(
            window_size=int(payload["processing"]["window_size"]),
            baseline_window_size=int(payload["processing"]["baseline_window_size"]),
            min_history=int(payload["processing"]["min_history"]),
            zscore_threshold=float(payload["processing"]["zscore_threshold"]),
            modified_zscore_threshold=float(payload["processing"]["modified_zscore_threshold"]),
            anomaly_threshold=float(payload["processing"]["anomaly_threshold"]),
            statistical_weight=float(payload["processing"]["statistical_weight"]),
            ml_weight=float(payload["processing"]["ml_weight"]),
            model_retrain_interval=int(payload["processing"]["model_retrain_interval"]),
            model_training_window=int(payload["processing"]["model_training_window"]),
            model_min_samples=int(payload["processing"]["model_min_samples"]),
            contamination=float(payload["processing"]["contamination"]),
            processing_delay_ms=int(payload["processing"].get("processing_delay_ms", 0)),
        ),
        storage=StorageConfig(
            retention_hours=int(payload["storage"]["retention_hours"]),
        ),
        paths=PathsConfig(
            base_dir=base_path,
            queue_dir=base_path / "queue",
            raw_dir=base_path / "staging" / "raw",
            features_dir=base_path / "staging" / "features",
            anomalies_dir=base_path / "staging" / "anomalies",
            duckdb_path=base_path / "duckdb" / "pipeline.duckdb",
            checkpoints_dir=base_path / "checkpoints",
            offsets_checkpoint=base_path / "checkpoints" / "offsets.json",
            schema_registry_path=base_path / "checkpoints" / "schema_registry.json",
            processor_state_path=base_path / "checkpoints" / "processor_state.json",
            schema_events_log=base_path / "logs" / "schema_evolution_events.jsonl",
            backpressure_log=base_path / "logs" / "backpressure_events.jsonl",
            metrics_summary_path=base_path / "metrics" / "pipeline_metrics.json",
            metrics_timeseries_path=base_path / "metrics" / "batch_metrics.jsonl",
            ground_truth_path=base_path / "ground_truth" / "injected_anomalies.parquet",
            analysis_dir=analysis_dir,
            report_path=analysis_dir / "report.md",
        ),
    )
