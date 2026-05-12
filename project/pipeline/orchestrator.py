from __future__ import annotations

import signal
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from generator.simulator import IoTSensorSimulator

from .config import PipelineConfig
from .detection import HybridAnomalyDetector
from .queue_io import FileQueueReader
from .reporting import generate_report
from .schema import SchemaRegistry
from .storage import StorageManager
from .utils import append_jsonl, atomic_write_json, ensure_directory, now_utc, to_iso8601


@dataclass(slots=True)
class RunSummary:
    run_id: str
    started_at: str
    completed_at: str
    total_messages_processed: int
    total_detected_anomalies: int
    throughput_msgs_per_sec: float
    average_latency_ms: float
    max_queue_depth: int
    schema_events: int
    backpressure_events: int
    generated_messages: int
    generated_anomalies: int
    stopped_early: bool


class GracefulStop:
    def __init__(self) -> None:
        self.requested = False

    def install(self) -> None:
        signal.signal(signal.SIGINT, self._handler)
        signal.signal(signal.SIGTERM, self._handler)

    def _handler(self, signum, frame) -> None:
        self.requested = True


class PipelineRunner:
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.storage = StorageManager(config)
        self.stopper = GracefulStop()
        self.stopper.install()

    def close(self) -> None:
        self.storage.close()

    def run(
        self,
        *,
        reset: bool = True,
        generate: bool = True,
        resume: bool = False,
        stop_after_batches: int | None = None,
    ) -> RunSummary:
        if reset:
            self.storage.reset_runtime_data()
        ensure_directory(self.config.paths.analysis_dir)

        generated_messages = 0
        generated_anomalies = 0
        if generate:
            simulator = IoTSensorSimulator(self.config)
            generation_result, ground_truth = simulator.generate()
            generated_messages = generation_result.total_messages
            generated_anomalies = generation_result.total_anomalies
            self.storage.write_ground_truth(ground_truth)

        detector = HybridAnomalyDetector(self.config)
        if resume:
            detector.load_state(self.config.paths.processor_state_path)

        queue_reader = FileQueueReader(
            queue_dir=self.config.paths.queue_dir,
            checkpoint_path=self.config.paths.offsets_checkpoint,
            partitions=self.config.generator.partitions,
            batch_size=self.config.queue.batch_size,
        )
        schema_registry = SchemaRegistry(
            self.config.paths.schema_registry_path,
            self.config.paths.schema_events_log,
        )

        run_id = now_utc().strftime("run-%Y%m%d%H%M%S")
        started_at = now_utc()
        total_messages_processed = 0
        total_detected_anomalies = 0
        total_latency = 0.0
        batch_metrics: list[dict[str, Any]] = []
        backpressure_events: list[dict[str, Any]] = []
        schema_event_count = 0
        batch_counter = 0
        max_queue_depth = queue_reader.queue_depth()

        while queue_reader.has_pending():
            queue_depth_before = queue_reader.queue_depth()
            max_queue_depth = max(max_queue_depth, queue_depth_before)
            batches = queue_reader.next_batches()
            if not batches:
                break
            for batch in batches:
                if queue_depth_before > self.config.queue.backpressure_high_watermark:
                    sleep_seconds = min(
                        self.config.queue.backpressure_sleep_seconds * (queue_depth_before / self.config.queue.backpressure_high_watermark),
                        self.config.queue.backpressure_sleep_seconds * 4,
                    )
                    time.sleep(sleep_seconds)
                    event = {
                        "logged_at": to_iso8601(now_utc()),
                        "batch_id": batch.batch_id,
                        "queue_depth": queue_depth_before,
                        "sleep_seconds": round(sleep_seconds, 4),
                        "reason": "queue depth exceeded high watermark",
                    }
                    backpressure_events.append(event)
                    append_jsonl(self.config.paths.backpressure_log, [event])

                records = []
                for record in batch.records:
                    enriched = dict(record)
                    enriched["hour"] = record["timestamp"][:13].replace("-", "").replace(":", "")
                    records.append(enriched)
                schema_events = schema_registry.register_records(records)
                schema_event_count += len(schema_events)
                self.storage.record_schema_events([asdict(event) for event in schema_events])
                raw_write = self.storage.write_partitioned_records(
                    dataset="raw",
                    base_dir=self.config.paths.raw_dir,
                    records=records,
                    batch_id=batch.batch_id,
                    partition_columns=["device_type", "hour"],
                )

                processing_result = detector.process_records(records)
                self.storage.write_partitioned_records(
                    dataset="features",
                    base_dir=self.config.paths.features_dir,
                    records=processing_result.features,
                    batch_id=batch.batch_id,
                    partition_columns=["device_type", "hour"],
                )
                self.storage.write_partitioned_records(
                    dataset="anomalies",
                    base_dir=self.config.paths.anomalies_dir,
                    records=processing_result.anomalies,
                    batch_id=batch.batch_id,
                    partition_columns=["device_type", "hour"],
                )
                queue_reader.commit(batch)
                detector.save_state(self.config.paths.processor_state_path)

                total_messages_processed += len(records)
                total_detected_anomalies += len(processing_result.anomalies)
                total_latency += processing_result.average_latency_ms * len(records)
                queue_depth_after = queue_reader.queue_depth()
                batch_counter += 1
                batch_metric = {
                    "run_id": run_id,
                    "batch_id": batch.batch_id,
                    "partition_id": batch.partition_id,
                    "messages": len(records),
                    "queue_depth_before": queue_depth_before,
                    "queue_depth_after": queue_depth_after,
                    "processing_seconds": round(processing_result.batch_processing_seconds, 6),
                    "average_latency_ms": round(processing_result.average_latency_ms, 4),
                    "raw_files": [str(path) for path in raw_write.file_paths],
                    "features_rows": len(processing_result.features),
                    "anomaly_rows": len(processing_result.anomalies),
                    "committed_at": to_iso8601(now_utc()),
                }
                batch_metrics.append(batch_metric)
                append_jsonl(self.config.paths.metrics_timeseries_path, [batch_metric])

                if stop_after_batches is not None and batch_counter >= stop_after_batches:
                    break
                if self.stopper.requested:
                    break
            if (stop_after_batches is not None and batch_counter >= stop_after_batches) or self.stopper.requested:
                break

        self.storage.refresh_views()
        latest_raw = self.storage.query_dataframe("SELECT max(timestamp) AS max_ts FROM raw_data")
        max_timestamp = None
        if not latest_raw.empty and latest_raw.iloc[0]["max_ts"] is not None:
            max_ts_value = latest_raw.iloc[0]["max_ts"]
            max_timestamp = max_ts_value.isoformat() if hasattr(max_ts_value, "isoformat") else str(max_ts_value)
        self.storage.apply_retention(max_timestamp)

        completed_at = now_utc()
        elapsed = max((completed_at - started_at).total_seconds(), 1e-6)
        average_latency = total_latency / total_messages_processed if total_messages_processed else 0.0
        throughput = total_messages_processed / elapsed
        stopped_early = queue_reader.has_pending()
        summary = RunSummary(
            run_id=run_id,
            started_at=to_iso8601(started_at),
            completed_at=to_iso8601(completed_at),
            total_messages_processed=total_messages_processed,
            total_detected_anomalies=total_detected_anomalies,
            throughput_msgs_per_sec=round(throughput, 4),
            average_latency_ms=round(average_latency, 4),
            max_queue_depth=max_queue_depth,
            schema_events=schema_event_count,
            backpressure_events=len(backpressure_events),
            generated_messages=generated_messages,
            generated_anomalies=generated_anomalies,
            stopped_early=stopped_early,
        )
        atomic_write_json(self.config.paths.metrics_summary_path, asdict(summary))
        self.storage.connection.execute(
            """
            INSERT INTO pipeline_runs VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                summary.run_id,
                summary.started_at,
                summary.completed_at,
                summary.total_messages_processed,
                summary.throughput_msgs_per_sec,
                summary.average_latency_ms,
                summary.max_queue_depth,
            ],
        )
        generate_report(self.config, self.storage, summary)
        return summary
