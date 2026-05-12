# Pipeline Run Report

## Run Summary

- Total messages processed: 52200
- Generated messages: 52200
- Throughput: 254.88 msg/sec
- Average end-to-end latency: 75597.48 ms
- Max queue depth observed: 52200
- Detected anomalies: 7513

## Detection Quality

- True positives: 3877
- False positives: 3636
- False negatives: 103
- Precision estimate: 51.60%
- Recall estimate: 97.41%
- False positive estimate: 48.40%
- Injected ground-truth anomalies: 3980

## Anomaly Detection Rate by Device Type and Anomaly Type

| device_type | anomaly_type | detected_anomalies |
| --- | --- | --- |
| power_meter | collective | 40 |
| power_meter | contextual | 449 |
| power_meter | point | 2397 |
| temperature | collective | 29 |
| temperature | contextual | 1185 |
| temperature | point | 779 |
| vibration | collective | 84 |
| vibration | contextual | 1265 |
| vibration | point | 1285 |

## Anomaly Frequency by Hour of Day

| hour_of_day | anomaly_type | anomaly_count |
| --- | --- | --- |
| 3 | collective | 153 |
| 3 | contextual | 2899 |
| 3 | point | 4461 |

## Schema Evolution Events

- Total schema evolution events logged: 21
| device_id | device_type | schema_version | first_seen_event_ts | new_fields_json |
| --- | --- | --- | --- | --- |
| powe-014 | power_meter | 2 | 2026-03-15 03:00:06.200000 | ["calibration_offset", "error_code", "firmware_version"] |
| temp-039 | temperature | 2 | 2026-03-15 03:00:06.200000 | ["calibration_offset", "error_code", "firmware_version"] |
| vibr-022 | vibration | 2 | 2026-03-15 03:00:06.200000 | ["calibration_offset", "error_code", "firmware_version"] |
| powe-044 | power_meter | 2 | 2026-03-15 03:00:06.250000 | ["calibration_offset", "error_code", "firmware_version"] |
| powe-059 | power_meter | 2 | 2026-03-15 03:00:06.250000 | ["calibration_offset", "error_code", "firmware_version"] |
| temp-021 | temperature | 2 | 2026-03-15 03:00:06.250000 | ["calibration_offset", "error_code", "firmware_version"] |
| temp-030 | temperature | 2 | 2026-03-15 03:00:06.250000 | ["calibration_offset", "error_code", "firmware_version"] |
| vibr-049 | vibration | 2 | 2026-03-15 03:00:06.250000 | ["calibration_offset", "error_code", "firmware_version"] |
| powe-053 | power_meter | 2 | 2026-03-15 03:00:06.333000 | ["calibration_offset", "error_code", "firmware_version"] |
| powe-056 | power_meter | 2 | 2026-03-15 03:00:06.333000 | ["calibration_offset", "error_code", "firmware_version"] |
| powe-023 | power_meter | 2 | 2026-03-15 03:00:06.500000 | ["calibration_offset", "error_code", "firmware_version"] |
| powe-041 | power_meter | 2 | 2026-03-15 03:00:06.500000 | ["calibration_offset", "error_code", "firmware_version"] |
| temp-024 | temperature | 2 | 2026-03-15 03:00:06.500000 | ["calibration_offset", "error_code", "firmware_version"] |
| temp-048 | temperature | 2 | 2026-03-15 03:00:06.500000 | ["calibration_offset", "error_code", "firmware_version"] |
| temp-057 | temperature | 2 | 2026-03-15 03:00:06.500000 | ["calibration_offset", "error_code", "firmware_version"] |
| vibr-013 | vibration | 2 | 2026-03-15 03:00:07.200000 | ["calibration_offset", "error_code", "firmware_version"] |
| temp-000 | temperature | 2 | 2026-03-15 03:00:07.250000 | ["calibration_offset", "error_code", "firmware_version"] |
| vibr-007 | vibration | 2 | 2026-03-15 03:00:07.333000 | ["calibration_offset", "error_code", "firmware_version"] |
| powe-005 | power_meter | 2 | 2026-03-15 03:00:07.500000 | ["calibration_offset", "error_code", "firmware_version"] |
| temp-006 | temperature | 2 | 2026-03-15 03:00:07.500000 | ["calibration_offset", "error_code", "firmware_version"] |

## Backpressure Events

| batch_id | logged_at | queue_depth | reason | sleep_seconds |
| --- | --- | --- | --- | --- |
| partition-000-offset-00000000-00000250 | 2026-03-15T16:48:03.244342+00:00 | 52200 | queue depth exceeded high watermark | 0.08 |
| partition-002-offset-00000000-00000250 | 2026-03-15T16:48:03.404156+00:00 | 52200 | queue depth exceeded high watermark | 0.08 |
| partition-003-offset-00000000-00000250 | 2026-03-15T16:48:04.076345+00:00 | 52200 | queue depth exceeded high watermark | 0.08 |
| partition-001-offset-00000000-00000250 | 2026-03-15T16:48:05.102591+00:00 | 52200 | queue depth exceeded high watermark | 0.08 |
| partition-003-offset-00000250-00000500 | 2026-03-15T16:48:06.020999+00:00 | 51200 | queue depth exceeded high watermark | 0.08 |
| partition-002-offset-00000250-00000500 | 2026-03-15T16:48:06.881771+00:00 | 51200 | queue depth exceeded high watermark | 0.08 |
| partition-001-offset-00000250-00000500 | 2026-03-15T16:48:07.806290+00:00 | 51200 | queue depth exceeded high watermark | 0.08 |
| partition-000-offset-00000250-00000500 | 2026-03-15T16:48:08.759133+00:00 | 51200 | queue depth exceeded high watermark | 0.08 |
| partition-001-offset-00000500-00000750 | 2026-03-15T16:48:09.751172+00:00 | 50200 | queue depth exceeded high watermark | 0.08 |
| partition-003-offset-00000500-00000750 | 2026-03-15T16:48:10.686326+00:00 | 50200 | queue depth exceeded high watermark | 0.08 |
| partition-002-offset-00000500-00000750 | 2026-03-15T16:48:11.595405+00:00 | 50200 | queue depth exceeded high watermark | 0.08 |
| partition-000-offset-00000500-00000750 | 2026-03-15T16:48:12.552210+00:00 | 50200 | queue depth exceeded high watermark | 0.08 |
| partition-001-offset-00000750-00001000 | 2026-03-15T16:48:13.501065+00:00 | 49200 | queue depth exceeded high watermark | 0.08 |
| partition-002-offset-00000750-00001000 | 2026-03-15T16:48:14.446528+00:00 | 49200 | queue depth exceeded high watermark | 0.08 |
| partition-003-offset-00000750-00001000 | 2026-03-15T16:48:15.422139+00:00 | 49200 | queue depth exceeded high watermark | 0.08 |
| partition-000-offset-00000750-00001000 | 2026-03-15T16:48:16.370452+00:00 | 49200 | queue depth exceeded high watermark | 0.08 |
| partition-001-offset-00001000-00001250 | 2026-03-15T16:48:17.260785+00:00 | 48200 | queue depth exceeded high watermark | 0.08 |
| partition-002-offset-00001000-00001250 | 2026-03-15T16:48:18.295149+00:00 | 48200 | queue depth exceeded high watermark | 0.08 |
| partition-003-offset-00001000-00001250 | 2026-03-15T16:48:19.266880+00:00 | 48200 | queue depth exceeded high watermark | 0.08 |
| partition-000-offset-00001000-00001250 | 2026-03-15T16:48:20.106486+00:00 | 48200 | queue depth exceeded high watermark | 0.08 |

## Metrics Snapshot

```json
{
  "average_latency_ms": 75597.4835,
  "backpressure_events": 203,
  "completed_at": "2026-03-15T16:51:27.966001+00:00",
  "generated_anomalies": 3980,
  "generated_messages": 52200,
  "max_queue_depth": 52200,
  "run_id": "run-20260315164803",
  "schema_events": 81,
  "started_at": "2026-03-15T16:48:03.161683+00:00",
  "stopped_early": false,
  "throughput_msgs_per_sec": 254.8774,
  "total_detected_anomalies": 7513,
  "total_messages_processed": 52200
}
```
