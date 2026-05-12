from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any, Iterable

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .config import PipelineConfig
from .utils import ensure_directory, from_iso8601, now_utc


@dataclass(slots=True)
class BatchWriteResult:
    dataset: str
    batch_id: str
    file_paths: list[Path]


class StorageManager:
    def __init__(self, config: PipelineConfig):
        self.config = config
        for directory in [
            config.paths.base_dir,
            config.paths.queue_dir,
            config.paths.raw_dir,
            config.paths.features_dir,
            config.paths.anomalies_dir,
            config.paths.duckdb_path.parent,
            config.paths.checkpoints_dir,
            config.paths.schema_events_log.parent,
            config.paths.metrics_summary_path.parent,
            config.paths.ground_truth_path.parent,
            config.paths.analysis_dir,
        ]:
            ensure_directory(directory)
        self.connection = duckdb.connect(str(config.paths.duckdb_path))
        self._initialize_tables()

    def close(self) -> None:
        self.connection.close()

    def reset_runtime_data(self) -> None:
        for path in [
            self.config.paths.queue_dir,
            self.config.paths.raw_dir,
            self.config.paths.features_dir,
            self.config.paths.anomalies_dir,
            self.config.paths.checkpoints_dir,
            self.config.paths.schema_events_log.parent,
            self.config.paths.metrics_summary_path.parent,
            self.config.paths.ground_truth_path.parent,
        ]:
            if path.exists():
                shutil.rmtree(path)
            ensure_directory(path)
        if self.config.paths.duckdb_path.exists():
            self.connection.close()
            self.config.paths.duckdb_path.unlink()
            self.connection = duckdb.connect(str(self.config.paths.duckdb_path))
        self._initialize_tables()

    def _initialize_tables(self) -> None:
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS device_registry (
                device_id VARCHAR,
                device_type VARCHAR,
                schema_version INTEGER,
                fields_json VARCHAR,
                new_fields_json VARCHAR,
                first_seen_event_ts TIMESTAMP,
                logged_at TIMESTAMP
            )
            """
        )
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS pipeline_runs (
                run_id VARCHAR,
                started_at TIMESTAMP,
                completed_at TIMESTAMP,
                total_messages BIGINT,
                throughput DOUBLE,
                average_latency_ms DOUBLE,
                queue_depth_max BIGINT
            )
            """
        )
        self.refresh_views()

    def refresh_views(self) -> None:
        self._create_parquet_view(
            "raw_data",
            self.config.paths.raw_dir,
            """
            SELECT
                CAST(NULL AS VARCHAR) AS message_id,
                CAST(NULL AS VARCHAR) AS device_id,
                CAST(NULL AS VARCHAR) AS device_type,
                CAST(NULL AS TIMESTAMP) AS timestamp,
                CAST(NULL AS DOUBLE) AS reading
            WHERE FALSE
            """,
        )
        self._create_parquet_view(
            "processed_features",
            self.config.paths.features_dir,
            """
            SELECT
                CAST(NULL AS VARCHAR) AS message_id,
                CAST(NULL AS VARCHAR) AS device_id,
                CAST(NULL AS TIMESTAMP) AS timestamp,
                CAST(NULL AS DOUBLE) AS combined_score
            WHERE FALSE
            """,
        )
        self._create_parquet_view(
            "anomalies",
            self.config.paths.anomalies_dir,
            """
            SELECT
                CAST(NULL AS VARCHAR) AS message_id,
                CAST(NULL AS VARCHAR) AS device_id,
                CAST(NULL AS TIMESTAMP) AS timestamp,
                CAST(NULL AS VARCHAR) AS anomaly_type,
                CAST(NULL AS DOUBLE) AS score
            WHERE FALSE
            """,
        )

    def _create_parquet_view(self, view_name: str, base_dir: Path, empty_sql: str) -> None:
        parquet_files = list(base_dir.rglob("*.parquet"))
        if parquet_files:
            pattern = str(base_dir / "**" / "*.parquet")
            self.connection.execute(
                f"""
                CREATE OR REPLACE VIEW {view_name} AS
                SELECT * FROM read_parquet('{pattern}', union_by_name=true, hive_partitioning=true)
                """
            )
        else:
            self.connection.execute(f"CREATE OR REPLACE VIEW {view_name} AS {empty_sql}")

    def write_partitioned_records(
        self,
        dataset: str,
        base_dir: Path,
        records: list[dict[str, Any]],
        batch_id: str,
        partition_columns: list[str],
    ) -> BatchWriteResult:
        if not records:
            return BatchWriteResult(dataset=dataset, batch_id=batch_id, file_paths=[])
        dataframe = pd.DataFrame(records)
        for column in ["timestamp", "enqueued_at", "first_seen_event_ts", "logged_at"]:
            if column in dataframe.columns:
                dataframe[column] = pd.to_datetime(dataframe[column], utc=True)
        file_paths: list[Path] = []
        if partition_columns:
            grouped = dataframe.groupby(partition_columns, dropna=False, sort=True)
            iterator: Iterable[tuple[Any, pd.DataFrame]] = grouped
        else:
            iterator = [("root", dataframe)]
        for key, group in iterator:
            values = key if isinstance(key, tuple) else (key,)
            partition_path = base_dir
            if partition_columns:
                for column, value in zip(partition_columns, values):
                    partition_value = str(value).replace("/", "_")
                    partition_path = partition_path / f"{column}={partition_value}"
            ensure_directory(partition_path)
            file_path = partition_path / f"{batch_id}.parquet"
            table = pa.Table.from_pandas(group.reset_index(drop=True), preserve_index=False)
            pq.write_table(table, file_path)
            file_paths.append(file_path)
        return BatchWriteResult(dataset=dataset, batch_id=batch_id, file_paths=file_paths)

    def write_ground_truth(self, records: list[dict[str, Any]]) -> None:
        if not records:
            return
        dataframe = pd.DataFrame(records)
        table = pa.Table.from_pandas(dataframe, preserve_index=False)
        pq.write_table(table, self.config.paths.ground_truth_path)

    def record_schema_events(self, events: list[dict[str, Any]]) -> None:
        if not events:
            return
        for event in events:
            self.connection.execute(
                """
                INSERT INTO device_registry VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    event["device_id"],
                    event["device_type"],
                    event["schema_version"],
                    json.dumps(event["fields"]),
                    json.dumps(event["new_fields"]),
                    event["first_seen_event_ts"],
                    event["logged_at"],
                ],
            )

    def apply_retention(self, reference_ts: str | None = None) -> list[str]:
        if reference_ts is None:
            reference_point = now_utc()
        else:
            reference_point = from_iso8601(reference_ts)
        cutoff = reference_point - timedelta(hours=self.config.storage.retention_hours)
        removed_paths: list[str] = []
        for hour_dir in self.config.paths.raw_dir.rglob("hour=*"):
            try:
                hour_value = hour_dir.name.split("=", 1)[1]
                directory_ts = from_iso8601(f"{hour_value[:4]}-{hour_value[4:6]}-{hour_value[6:8]}T{hour_value[8:10]}:00:00+00:00")
            except (IndexError, ValueError):
                continue
            if directory_ts < cutoff:
                shutil.rmtree(hour_dir)
                removed_paths.append(str(hour_dir))
        if removed_paths:
            self.refresh_views()
        return removed_paths

    def query_dataframe(self, sql: str) -> pd.DataFrame:
        return self.connection.execute(sql).df()
