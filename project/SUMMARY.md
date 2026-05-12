# Streaming IoT Pipeline Summary

## Architecture

```mermaid
flowchart LR
    A["IoT simulator\n50+ devices / 3 device types"] --> B["File queue\npartition-000..N JSONL"]
    B --> C["Ingestion layer\nbatch reader + checkpoints"]
    C --> D["Schema registry\nnew-field detection"]
    C --> E["Raw Parquet staging\npartitioned by device_type + hour"]
    E --> F["Hybrid processor\nrolling stats + Isolation Forest"]
    F --> G["Features Parquet"]
    F --> H["Anomalies Parquet"]
    D --> I["DuckDB device_registry table"]
    E --> J["DuckDB raw_data view"]
    G --> K["DuckDB processed_features view"]
    H --> L["DuckDB anomalies view"]
    J --> M["Markdown report + SQL analysis"]
    K --> M
    L --> M
```

## Design Decisions

- Queueing uses append-only JSONL files, one per partition, so the full system runs locally without external infrastructure.
- Exactly-once behavior is enforced with per-partition offset checkpoints and deterministic batch file names; the restart test proves resume does not create duplicate `message_id` rows.
- Schema evolution is preserved by keeping unknown fields in the raw records and recording per-device schema versions in `device_registry`.
- Real-time anomaly detection combines rolling statistical signals with an Isolation Forest retrained on recent normal-looking feature vectors.
- DuckDB exposes Parquet-backed `raw_data`, `processed_features`, and `anomalies` views while keeping `device_registry` and `pipeline_runs` as managed tables.

## Sample Run Metrics

- Sample config: 60 devices, 4 partitions, 6-minute simulated window, 1-4 Hz per device.
- Messages processed: 52,200
- Throughput: 254.88 msg/sec
- Average end-to-end latency: 75,597.48 ms
- Detected anomalies: 7,513
- Ground-truth anomalies injected: 3,980
- Recall: 97.41%
- Precision estimate: 51.60%
- False positive estimate: 48.40%
- Schema evolution events: 21 version bumps
- Backpressure events: 203

## Validation

- `pytest` result: 5 passed in 436.14s
- Unit accuracy test: recall >= 80% and precision >= 60% on synthetic known-anomaly data
- Integration test: 10-minute simulated run verified queue, Parquet, DuckDB, and report output
- Schema evolution test: verified new fields such as `firmware_version` persist into storage
- Backpressure test: verified slowed processing triggers logged backpressure events
- Exactly-once test: verified restart/resume produces no duplicate `message_id` rows
