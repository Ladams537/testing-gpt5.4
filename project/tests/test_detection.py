from __future__ import annotations

from datetime import UTC, datetime, timedelta

from pipeline.detection import HybridAnomalyDetector

from .conftest import make_config


def test_hybrid_detector_recall_and_precision(base_config, tmp_path):
    config = make_config(
        base_config,
        tmp_path / "data",
        **{
            "generator.device_count": 9,
            "processing.window_size": 20,
            "processing.baseline_window_size": 50,
            "processing.min_history": 10,
            "processing.model_min_samples": 20,
            "processing.model_retrain_interval": 30,
            "processing.anomaly_threshold": 0.5,
        },
    )
    detector = HybridAnomalyDetector(config)
    start = datetime(2026, 3, 15, 3, 0, tzinfo=UTC)
    records = []
    truth_ids = set()
    device_types = ["temperature", "vibration", "power_meter"]
    for device_type in device_types:
        for index in range(90):
            if device_type == "temperature":
                baseline = 18.0 + 0.08 * index
            elif device_type == "vibration":
                baseline = 1.4 + 0.01 * index
            else:
                baseline = 95.0 + 0.25 * index
            anomaly_type = None
            reading = baseline
            if index in {25, 55}:
                reading += 9.5 if device_type == "temperature" else 2.1 if device_type == "vibration" else 48.0
                anomaly_type = "point"
            elif index in {35, 65}:
                reading += 7.2 if device_type == "temperature" else 0.75 if device_type == "vibration" else 32.0
                anomaly_type = "contextual"
            elif 72 <= index <= 78:
                reading += (index - 71) * (0.55 if device_type == "temperature" else 0.09 if device_type == "vibration" else 2.6)
                anomaly_type = "collective"
            record = {
                "message_id": f"{device_type}-{index}",
                "device_id": f"{device_type}-device",
                "device_type": device_type,
                "timestamp": (start + timedelta(seconds=index)).isoformat(),
                "enqueued_at": datetime.now(tz=UTC).isoformat(),
                "reading": reading,
                "is_injected_anomaly": anomaly_type is not None,
                "injected_anomaly_type": anomaly_type,
            }
            if anomaly_type:
                truth_ids.add(record["message_id"])
            records.append(record)

    result = detector.process_records(records)
    predicted_ids = {row["message_id"] for row in result.anomalies}
    true_positives = len(predicted_ids & truth_ids)
    false_positives = len(predicted_ids - truth_ids)
    false_negatives = len(truth_ids - predicted_ids)
    precision = true_positives / max(len(predicted_ids), 1)
    recall = true_positives / max(len(truth_ids), 1)

    assert recall >= 0.8, f"Expected recall >= 0.8, got {recall:.2f} with {false_negatives} misses."
    assert precision >= 0.6, f"Expected precision >= 0.6, got {precision:.2f} with {false_positives} false positives."
