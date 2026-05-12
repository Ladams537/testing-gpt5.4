from __future__ import annotations

import json
import math
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest

from .config import PipelineConfig
from .utils import atomic_write_json, from_iso8601, load_json


@dataclass(slots=True)
class ProcessingResult:
    features: list[dict[str, Any]]
    anomalies: list[dict[str, Any]]
    batch_processing_seconds: float
    average_latency_ms: float


class HybridAnomalyDetector:
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.histories = defaultdict(lambda: deque(maxlen=config.processing.window_size))
        self.baselines = defaultdict(lambda: deque(maxlen=config.processing.baseline_window_size))
        self.feature_buffers = defaultdict(lambda: deque(maxlen=config.processing.model_training_window))
        self.type_vector_counts = defaultdict(int)
        self.models: dict[str, IsolationForest] = {}
        self.model_ready: dict[str, bool] = defaultdict(bool)

    def process_records(self, records: list[dict[str, Any]]) -> ProcessingResult:
        start = time.perf_counter()
        features: list[dict[str, Any]] = []
        anomalies: list[dict[str, Any]] = []
        latencies: list[float] = []
        batch_now = time.time()
        ordered_records = sorted(records, key=lambda record: (record["timestamp"], record["message_id"]))
        for record in ordered_records:
            feature_row, anomaly_row = self.process_record(record)
            features.append(feature_row)
            if anomaly_row is not None:
                anomalies.append(anomaly_row)
            latencies.append(
                max(
                    0.0,
                    (batch_now - from_iso8601(record["enqueued_at"]).timestamp()) * 1000,
                )
            )
        if self.config.processing.processing_delay_ms > 0:
            time.sleep(self.config.processing.processing_delay_ms / 1000)
        elapsed = time.perf_counter() - start
        return ProcessingResult(
            features=features,
            anomalies=anomalies,
            batch_processing_seconds=elapsed,
            average_latency_ms=float(np.mean(latencies)) if latencies else 0.0,
        )

    def process_record(self, record: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any] | None]:
        history = self.histories[record["device_id"]]
        baseline = self.baselines[record["device_id"]]
        reading = float(record["reading"])
        timestamp = from_iso8601(record["timestamp"])

        history_values = np.array([item[1] for item in history], dtype=float)
        baseline_values = np.array([item[1] for item in baseline], dtype=float)
        previous_value = history_values[-1] if len(history_values) else reading
        derivative = reading - previous_value

        rolling_mean = float(np.mean(history_values)) if len(history_values) else reading
        rolling_std = float(np.std(history_values)) if len(history_values) > 1 else 0.0
        rolling_min = float(np.min(history_values)) if len(history_values) else reading
        rolling_max = float(np.max(history_values)) if len(history_values) else reading
        short_values = np.append(history_values[-max(3, self.config.processing.window_size // 3) :], reading)
        short_mean = float(np.mean(short_values))
        long_mean = float(np.mean(baseline_values)) if len(baseline_values) else rolling_mean
        long_std = float(np.std(baseline_values)) if len(baseline_values) > 1 else max(rolling_std, 0.0)
        z_score = self._safe_zscore(reading, rolling_mean, rolling_std)
        modified_z = self._modified_zscore(reading, history_values)
        drift_signal = abs(short_mean - long_mean) / max(long_std, rolling_std, 1e-6)

        stat_score = float(
            np.clip(
                max(
                    abs(z_score) / max(self.config.processing.zscore_threshold, 1e-6),
                    abs(modified_z) / max(self.config.processing.modified_zscore_threshold, 1e-6),
                    drift_signal / 3.0,
                    abs(derivative) / max(rolling_std * 3.0, 0.25),
                ),
                0.0,
                1.0,
            )
        )
        vector = self._feature_vector(record["device_type"], reading, rolling_mean, rolling_std, derivative, short_mean, long_mean, timestamp.hour)
        ml_score = self._score_ml(record["device_type"], vector)
        combined_score = (
            self.config.processing.statistical_weight * stat_score
            + self.config.processing.ml_weight * ml_score
        )
        is_anomaly = (
            len(history_values) >= self.config.processing.min_history
            and (combined_score >= self.config.processing.anomaly_threshold or stat_score >= 0.96)
        )
        anomaly_type = None
        contributing_features: list[str] = []
        if is_anomaly:
            anomaly_type = self._classify_anomaly(record["device_type"], timestamp.hour, derivative, drift_signal, z_score, modified_z)
            contributing_features = self._contributing_features(derivative, drift_signal, z_score, modified_z, ml_score)

        feature_row = {
            "message_id": record["message_id"],
            "device_id": record["device_id"],
            "device_type": record["device_type"],
            "timestamp": record["timestamp"],
            "hour": timestamp.strftime("%Y%m%d%H"),
            "reading": reading,
            "rolling_mean": round(rolling_mean, 6),
            "rolling_std": round(rolling_std, 6),
            "rolling_min": round(rolling_min, 6),
            "rolling_max": round(rolling_max, 6),
            "short_mean": round(short_mean, 6),
            "baseline_mean": round(long_mean, 6),
            "baseline_std": round(long_std, 6),
            "derivative": round(float(derivative), 6),
            "z_score": round(z_score, 6),
            "modified_z_score": round(modified_z, 6),
            "drift_signal": round(drift_signal, 6),
            "statistical_score": round(stat_score, 6),
            "ml_score": round(ml_score, 6),
            "combined_score": round(float(combined_score), 6),
            "detected_anomaly": is_anomaly,
            "ground_truth_anomaly": bool(record.get("is_injected_anomaly")),
            "ground_truth_type": record.get("injected_anomaly_type"),
        }
        anomaly_row = None
        if is_anomaly:
            expected_low = rolling_mean - (self.config.processing.zscore_threshold * max(rolling_std, 1e-6))
            expected_high = rolling_mean + (self.config.processing.zscore_threshold * max(rolling_std, 1e-6))
            anomaly_row = {
                "message_id": record["message_id"],
                "device_id": record["device_id"],
                "device_type": record["device_type"],
                "timestamp": record["timestamp"],
                "hour": timestamp.strftime("%Y%m%d%H"),
                "anomaly_type": anomaly_type,
                "score": round(float(combined_score), 6),
                "contributing_features": json.dumps(contributing_features),
                "raw_value": reading,
                "expected_range": json.dumps({"lower": round(expected_low, 4), "upper": round(expected_high, 4)}),
                "ground_truth_anomaly": bool(record.get("is_injected_anomaly")),
                "ground_truth_type": record.get("injected_anomaly_type"),
            }

        history.append((record["timestamp"], reading))
        baseline.append((record["timestamp"], reading))
        if not is_anomaly or ml_score < 0.5:
            self.feature_buffers[record["device_type"]].append(vector)
            self.type_vector_counts[record["device_type"]] += 1
            self._maybe_retrain(record["device_type"])
        return feature_row, anomaly_row

    def save_state(self, path: Path) -> None:
        payload = {
            "histories": {
                device_id: list(values)
                for device_id, values in self.histories.items()
            },
            "baselines": {
                device_id: list(values)
                for device_id, values in self.baselines.items()
            },
            "feature_buffers": {
                device_type: [list(vector) for vector in vectors]
                for device_type, vectors in self.feature_buffers.items()
            },
            "type_vector_counts": dict(self.type_vector_counts),
        }
        atomic_write_json(path, payload)

    def load_state(self, path: Path) -> None:
        payload = load_json(path, default={})
        if not payload:
            return
        for device_id, values in payload.get("histories", {}).items():
            queue = deque(maxlen=self.config.processing.window_size)
            queue.extend((timestamp, float(reading)) for timestamp, reading in values)
            self.histories[device_id] = queue
        for device_id, values in payload.get("baselines", {}).items():
            queue = deque(maxlen=self.config.processing.baseline_window_size)
            queue.extend((timestamp, float(reading)) for timestamp, reading in values)
            self.baselines[device_id] = queue
        for device_type, vectors in payload.get("feature_buffers", {}).items():
            queue = deque(maxlen=self.config.processing.model_training_window)
            queue.extend(np.array(vector, dtype=float) for vector in vectors)
            self.feature_buffers[device_type] = queue
            self.type_vector_counts[device_type] = int(payload.get("type_vector_counts", {}).get(device_type, len(queue)))
            self._maybe_retrain(device_type, force=True)

    def _feature_vector(
        self,
        device_type: str,
        reading: float,
        rolling_mean: float,
        rolling_std: float,
        derivative: float,
        short_mean: float,
        long_mean: float,
        hour: int,
    ) -> np.ndarray:
        type_encoding = {
            "temperature": 0.0,
            "vibration": 1.0,
            "power_meter": 2.0,
        }
        return np.array(
            [
                reading,
                rolling_mean,
                rolling_std,
                derivative,
                short_mean,
                long_mean,
                math.sin(2 * math.pi * hour / 24),
                math.cos(2 * math.pi * hour / 24),
                type_encoding.get(device_type, 0.0),
            ],
            dtype=float,
        )

    def _score_ml(self, device_type: str, vector: np.ndarray) -> float:
        model = self.models.get(device_type)
        if model is None or not self.model_ready[device_type]:
            return 0.0
        decision = float(model.decision_function([vector])[0])
        return float(np.clip(max(0.0, -decision) / 0.12, 0.0, 1.0))

    def _maybe_retrain(self, device_type: str, force: bool = False) -> None:
        buffer = self.feature_buffers[device_type]
        if len(buffer) < self.config.processing.model_min_samples:
            return
        if not force and (self.type_vector_counts[device_type] % self.config.processing.model_retrain_interval != 0):
            return
        model = IsolationForest(
            contamination=self.config.processing.contamination,
            n_estimators=80,
            random_state=42,
        )
        model.fit(np.array(buffer, dtype=float))
        self.models[device_type] = model
        self.model_ready[device_type] = True

    def _safe_zscore(self, reading: float, mean: float, std: float) -> float:
        if std <= 1e-6:
            return 0.0
        return float((reading - mean) / std)

    def _modified_zscore(self, reading: float, history_values: np.ndarray) -> float:
        if len(history_values) < 3:
            return 0.0
        median = float(np.median(history_values))
        mad = float(np.median(np.abs(history_values - median)))
        if mad <= 1e-6:
            return 0.0
        return float(0.6745 * (reading - median) / mad)

    def _classify_anomaly(
        self,
        device_type: str,
        hour: int,
        derivative: float,
        drift_signal: float,
        z_score: float,
        modified_z: float,
    ) -> str:
        if drift_signal >= 1.8 and abs(derivative) < max(abs(z_score), 1.0) * 1.5:
            return "collective"
        if hour <= 5 and device_type in {"temperature", "power_meter"} and abs(derivative) < 8:
            return "contextual"
        if hour <= 5 and device_type == "vibration" and abs(derivative) < 1:
            return "contextual"
        if abs(modified_z) > self.config.processing.modified_zscore_threshold * 1.4 or abs(derivative) > 2.5:
            return "point"
        return "point"

    def _contributing_features(
        self,
        derivative: float,
        drift_signal: float,
        z_score: float,
        modified_z: float,
        ml_score: float,
    ) -> list[str]:
        signals = {
            "derivative": abs(derivative),
            "drift_signal": abs(drift_signal),
            "z_score": abs(z_score),
            "modified_z_score": abs(modified_z),
            "isolation_forest": abs(ml_score),
        }
        return [name for name, _ in sorted(signals.items(), key=lambda item: item[1], reverse=True)[:3]]
