from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .config import PipelineConfig
from .utils import ensure_directory, load_json


def write_analysis_queries(analysis_dir: Path) -> None:
    ensure_directory(analysis_dir)
    queries = {
        "top_10_anomalous_devices.sql": """
SELECT
  device_id,
  device_type,
  count(*) AS anomaly_count,
  round(avg(score), 4) AS average_score,
  round(max(score), 4) AS peak_score
FROM anomalies
GROUP BY 1, 2
ORDER BY anomaly_count DESC, average_score DESC
LIMIT 10;
""".strip(),
        "anomaly_frequency_by_hour_of_day.sql": """
SELECT
  EXTRACT(hour FROM timestamp) AS hour_of_day,
  anomaly_type,
  count(*) AS anomaly_count
FROM anomalies
GROUP BY 1, 2
ORDER BY 1, 2;
""".strip(),
        "device_type_anomaly_correlation.sql": """
WITH minute_counts AS (
  SELECT
    date_trunc('minute', timestamp) AS minute_bucket,
    device_type,
    count(*) AS anomaly_count
  FROM anomalies
  GROUP BY 1, 2
),
pairs AS (
  SELECT
    left_counts.device_type AS left_type,
    right_counts.device_type AS right_type,
    left_counts.minute_bucket,
    left_counts.anomaly_count AS left_count,
    right_counts.anomaly_count AS right_count
  FROM minute_counts AS left_counts
  JOIN minute_counts AS right_counts
    ON left_counts.minute_bucket = right_counts.minute_bucket
   AND left_counts.device_type < right_counts.device_type
)
SELECT
  left_type,
  right_type,
  round(corr(left_count, right_count), 4) AS anomaly_count_correlation
FROM pairs
GROUP BY 1, 2
ORDER BY anomaly_count_correlation DESC;
""".strip(),
        "schema_evolution_timeline.sql": """
SELECT
  device_id,
  device_type,
  schema_version,
  first_seen_event_ts,
  new_fields_json
FROM device_registry
ORDER BY first_seen_event_ts, device_id, schema_version;
""".strip(),
    }
    for filename, sql in queries.items():
        (analysis_dir / filename).write_text(sql + "\n", encoding="utf-8")


def generate_report(config: PipelineConfig, storage, summary) -> str:
    write_analysis_queries(config.paths.analysis_dir)
    throughput_df = storage.query_dataframe(
        """
        SELECT
          device_type,
          anomaly_type,
          count(*) AS detected_anomalies
        FROM anomalies
        GROUP BY 1, 2
        ORDER BY 1, 2
        """
    )
    truth_comparison = storage.query_dataframe(
        """
        WITH truth AS (
          SELECT message_id, is_injected_anomaly, injected_anomaly_type
          FROM raw_data
        ),
        predicted AS (
          SELECT DISTINCT message_id FROM anomalies
        )
        SELECT
          sum(CASE WHEN truth.is_injected_anomaly AND predicted.message_id IS NOT NULL THEN 1 ELSE 0 END) AS true_positives,
          sum(CASE WHEN COALESCE(truth.is_injected_anomaly, FALSE) = FALSE AND predicted.message_id IS NOT NULL THEN 1 ELSE 0 END) AS false_positives,
          sum(CASE WHEN truth.is_injected_anomaly AND predicted.message_id IS NULL THEN 1 ELSE 0 END) AS false_negatives,
          sum(CASE WHEN truth.is_injected_anomaly THEN 1 ELSE 0 END) AS total_truth_anomalies
        FROM truth
        LEFT JOIN predicted USING (message_id)
        """
    )
    schema_events = storage.query_dataframe(
        """
        SELECT
          device_id,
          device_type,
          schema_version,
          first_seen_event_ts,
          new_fields_json
        FROM device_registry
        WHERE schema_version > 1
        ORDER BY first_seen_event_ts, device_id, schema_version
        LIMIT 20
        """
    )
    schema_event_count = int(
        storage.query_dataframe(
            "SELECT count(*) AS count FROM device_registry WHERE schema_version > 1"
        ).iloc[0]["count"]
    )
    hourly_anomalies = storage.query_dataframe(
        """
        SELECT
          EXTRACT(hour FROM timestamp) AS hour_of_day,
          anomaly_type,
          count(*) AS anomaly_count
        FROM anomalies
        GROUP BY 1, 2
        ORDER BY 1, 2
        """
    )
    backpressure_events = _read_jsonl(config.paths.backpressure_log)
    metrics_summary = load_json(config.paths.metrics_summary_path, default={})

    tp = int(truth_comparison.iloc[0]["true_positives"]) if not truth_comparison.empty else 0
    fp = int(truth_comparison.iloc[0]["false_positives"]) if not truth_comparison.empty else 0
    fn = int(truth_comparison.iloc[0]["false_negatives"]) if not truth_comparison.empty else 0
    total_truth = int(truth_comparison.iloc[0]["total_truth_anomalies"]) if not truth_comparison.empty else 0
    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    false_positive_rate = fp / max(tp + fp, 1)

    report = "\n".join(
        [
            "# Pipeline Run Report",
            "",
            "## Run Summary",
            "",
            f"- Total messages processed: {summary.total_messages_processed}",
            f"- Generated messages: {summary.generated_messages}",
            f"- Throughput: {summary.throughput_msgs_per_sec:.2f} msg/sec",
            f"- Average end-to-end latency: {summary.average_latency_ms:.2f} ms",
            f"- Max queue depth observed: {summary.max_queue_depth}",
            f"- Detected anomalies: {summary.total_detected_anomalies}",
            "",
            "## Detection Quality",
            "",
            f"- True positives: {tp}",
            f"- False positives: {fp}",
            f"- False negatives: {fn}",
            f"- Precision estimate: {precision:.2%}",
            f"- Recall estimate: {recall:.2%}",
            f"- False positive estimate: {false_positive_rate:.2%}",
            f"- Injected ground-truth anomalies: {total_truth}",
            "",
            "## Anomaly Detection Rate by Device Type and Anomaly Type",
            "",
            _dataframe_to_markdown(throughput_df),
            "",
            "## Anomaly Frequency by Hour of Day",
            "",
            _dataframe_to_markdown(hourly_anomalies),
            "",
            "## Schema Evolution Events",
            "",
            f"- Total schema evolution events logged: {schema_event_count}",
            _dataframe_to_markdown(schema_events),
            "",
            "## Backpressure Events",
            "",
            _backpressure_section(backpressure_events),
            "",
            "## Metrics Snapshot",
            "",
            "```json",
            json.dumps(metrics_summary, indent=2, sort_keys=True),
            "```",
            "",
        ]
    )
    config.paths.report_path.write_text(report, encoding="utf-8")
    return report


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _backpressure_section(events: list[dict]) -> str:
    if not events:
        return "- None"
    return _dataframe_to_markdown(pd.DataFrame(events).head(20))


def _dataframe_to_markdown(dataframe: pd.DataFrame) -> str:
    if dataframe.empty:
        return "_No rows_"
    headers = [str(column) for column in dataframe.columns]
    rows = [headers, ["---"] * len(headers)]
    for _, row in dataframe.iterrows():
        rows.append([str(row[column]) for column in dataframe.columns])
    return "\n".join("| " + " | ".join(values) + " |" for values in rows)
