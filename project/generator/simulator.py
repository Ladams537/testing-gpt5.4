from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

import numpy as np

from pipeline.config import PipelineConfig
from pipeline.utils import ensure_directory, from_iso8601, now_utc, to_iso8601


DEVICE_PARAMS = {
    "temperature": {
        "unit": "C",
        "noise": 0.45,
        "point_scale": 7.5,
        "contextual_offset": 8.0,
        "drift_step": 0.28,
        "base": lambda hour, minute, bias: 19.5
        + 4.2 * math.sin(2 * math.pi * ((hour - 14) / 24))
        + 0.5 * math.sin(2 * math.pi * (minute / 60))
        + bias,
    },
    "vibration": {
        "unit": "mm_s",
        "noise": 0.08,
        "point_scale": 1.25,
        "contextual_offset": 0.7,
        "drift_step": 0.045,
        "base": lambda hour, minute, bias: 1.5
        + 0.35 * math.sin(2 * math.pi * ((hour - 9) / 24))
        + 0.08 * math.sin(2 * math.pi * (minute / 60))
        + bias,
    },
    "power_meter": {
        "unit": "kW",
        "noise": 4.8,
        "point_scale": 42.0,
        "contextual_offset": 36.0,
        "drift_step": 1.6,
        "base": lambda hour, minute, bias: 95
        + 22 * math.sin(2 * math.pi * ((hour - 10) / 24))
        + 5 * math.sin(2 * math.pi * (minute / 60))
        + bias,
    },
}


@dataclass(slots=True)
class DriftSchedule:
    start_sequence: int
    end_sequence: int
    slope: float


@dataclass(slots=True)
class DeviceProfile:
    device_id: str
    device_type: str
    partition_id: int
    frequency_hz: int
    site_id: str
    bias: float
    battery_level: float
    schema_evolved: bool = False
    sequence: int = 0
    firmware_version: str = "1.0.0"
    drift_schedule: DriftSchedule | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GenerationResult:
    total_messages: int
    total_anomalies: int
    schema_evolved_devices: int
    queue_files: list[str]
    ground_truth_records: int


class IoTSensorSimulator:
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.random = random.Random(config.generator.random_seed)
        self.np_random = np.random.default_rng(config.generator.random_seed)
        self.devices = self._build_devices()

    def generate(self) -> GenerationResult:
        ensure_directory(self.config.paths.queue_dir)
        queue_paths = [
            self.config.paths.queue_dir / f"partition-{partition_id:03d}.jsonl"
            for partition_id in range(self.config.generator.partitions)
        ]
        for queue_path in queue_paths:
            queue_path.unlink(missing_ok=True)

        handles = {
            partition_id: (self.config.paths.queue_dir / f"partition-{partition_id:03d}.jsonl").open(
                "a", encoding="utf-8"
            )
            for partition_id in range(self.config.generator.partitions)
        }
        current_wall_clock = now_utc()
        start_ts = from_iso8601(self.config.generator.start_time_utc)
        total_messages = 0
        total_anomalies = 0
        ground_truth_records: list[dict[str, Any]] = []
        evolving_devices = {
            profile.device_id
            for profile in self.random.sample(
                self.devices,
                k=max(1, int(len(self.devices) * self.config.generator.schema_evolution_fraction)),
            )
        }

        try:
            for second_index in range(self.config.generator.duration_minutes * 60):
                second_ts = start_ts + timedelta(seconds=second_index)
                for profile in self.devices:
                    for sample_index in range(profile.frequency_hz):
                        profile.sequence += 1
                        total_messages += 1
                        if (
                            total_messages >= self.config.generator.schema_evolution_after_messages
                            and profile.device_id in evolving_devices
                        ):
                            profile.schema_evolved = True
                            profile.firmware_version = f"2.{profile.partition_id}.{(profile.sequence // 50) % 7}"
                        offset_ms = int((sample_index + 1) * (1000 / (profile.frequency_hz + 1)))
                        event_ts = second_ts + timedelta(milliseconds=offset_ms)
                        message = self._build_message(profile, event_ts, current_wall_clock)
                        handles[profile.partition_id].write(json.dumps(message, sort_keys=True))
                        handles[profile.partition_id].write("\n")
                        if message["is_injected_anomaly"]:
                            total_anomalies += 1
                            ground_truth_records.append(
                                {
                                    "message_id": message["message_id"],
                                    "device_id": message["device_id"],
                                    "device_type": message["device_type"],
                                    "timestamp": message["timestamp"],
                                    "anomaly_type": message["injected_anomaly_type"],
                                    "reading": message["reading"],
                                }
                            )
                        current_wall_clock = current_wall_clock + timedelta(milliseconds=1)
        finally:
            for handle in handles.values():
                handle.close()

        return GenerationResult(
            total_messages=total_messages,
            total_anomalies=total_anomalies,
            schema_evolved_devices=sum(1 for device in self.devices if device.schema_evolved),
            queue_files=[str(path) for path in queue_paths],
            ground_truth_records=len(ground_truth_records),
        ), ground_truth_records

    def _build_devices(self) -> list[DeviceProfile]:
        device_types = ["temperature", "vibration", "power_meter"]
        devices: list[DeviceProfile] = []
        total_messages = self.config.generator.duration_minutes * 60
        for index in range(self.config.generator.device_count):
            device_type = device_types[index % len(device_types)]
            partition_id = index % self.config.generator.partitions
            frequency_hz = self.random.randint(
                self.config.generator.frequencies.minimum_hz,
                self.config.generator.frequencies.maximum_hz,
            )
            profile = DeviceProfile(
                device_id=f"{device_type[:4]}-{index:03d}",
                device_type=device_type,
                partition_id=partition_id,
                frequency_hz=frequency_hz,
                site_id=f"site-{chr(ord('a') + (index % 4))}",
                bias=float(self.np_random.normal(0, DEVICE_PARAMS[device_type]["noise"] * 2)),
                battery_level=round(self.random.uniform(62.0, 100.0), 2),
            )
            collective_probability = min(
                1.0,
                self.config.generator.collective_device_fraction
                * (self.config.generator.collective_share / 0.2 if self.config.generator.collective_share else 0.0),
            )
            if self.random.random() < collective_probability:
                total_device_messages = total_messages * frequency_hz
                start_sequence = self.random.randint(
                    self.config.generator.warmup_messages + 5,
                    max(self.config.generator.warmup_messages + 6, int(total_device_messages * 0.55)),
                )
                duration = max(8, int(total_device_messages * 0.12))
                profile.drift_schedule = DriftSchedule(
                    start_sequence=start_sequence,
                    end_sequence=min(total_device_messages, start_sequence + duration),
                    slope=DEVICE_PARAMS[device_type]["drift_step"] * self.random.uniform(0.85, 1.35),
                )
            devices.append(profile)
        return devices

    def _build_message(self, profile: DeviceProfile, event_ts, wall_clock) -> dict[str, Any]:
        timestamp = to_iso8601(event_ts)
        event_hour = event_ts.hour
        event_minute = event_ts.minute
        base_reading = DEVICE_PARAMS[profile.device_type]["base"](event_hour, event_minute, profile.bias)
        reading = float(base_reading + self.np_random.normal(0, DEVICE_PARAMS[profile.device_type]["noise"]))
        anomaly_type = None
        if profile.sequence > self.config.generator.warmup_messages:
            reading, anomaly_type = self._maybe_apply_anomaly(profile, reading, event_hour)
        reading = max(0.0, round(reading, 4))
        message = {
            "message_id": f"{profile.device_id}-{profile.sequence:08d}",
            "partition_id": profile.partition_id,
            "sequence": profile.sequence,
            "timestamp": timestamp,
            "device_id": profile.device_id,
            "device_type": profile.device_type,
            "site_id": profile.site_id,
            "reading": reading,
            "unit": DEVICE_PARAMS[profile.device_type]["unit"],
            "reading_hz": profile.frequency_hz,
            "battery_level": profile.battery_level,
            "reported_schema_version": 2 if profile.schema_evolved else 1,
            "is_injected_anomaly": anomaly_type is not None,
            "injected_anomaly_type": anomaly_type,
            "enqueued_at": to_iso8601(wall_clock),
        }
        if profile.schema_evolved:
            message["firmware_version"] = profile.firmware_version
            message["calibration_offset"] = round(profile.bias, 4)
            message["error_code"] = (
                f"E-{profile.partition_id}{profile.sequence % 9}"
                if anomaly_type is not None and self.random.random() < 0.55
                else None
            )
        return message

    def _maybe_apply_anomaly(self, profile: DeviceProfile, reading: float, event_hour: int) -> tuple[float, str | None]:
        params = DEVICE_PARAMS[profile.device_type]
        if profile.drift_schedule and profile.drift_schedule.start_sequence <= profile.sequence <= profile.drift_schedule.end_sequence:
            progress = profile.sequence - profile.drift_schedule.start_sequence + 1
            reading += progress * profile.drift_schedule.slope
            return reading, "collective"

        point_probability = self.config.generator.anomaly_rate * self.config.generator.point_share
        contextual_probability = self.config.generator.anomaly_rate * self.config.generator.contextual_share
        roll = self.random.random()
        if roll < point_probability:
            direction = -1 if self.random.random() < 0.25 and profile.device_type != "temperature" else 1
            reading += direction * params["point_scale"] * self.random.uniform(0.85, 1.2)
            return reading, "point"

        if roll < point_probability + contextual_probability and event_hour <= 5:
            reading += params["contextual_offset"] * self.random.uniform(0.9, 1.15)
            return reading, "contextual"

        return reading, None
