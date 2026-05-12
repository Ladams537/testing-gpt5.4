from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .utils import atomic_write_json, load_json


@dataclass(slots=True)
class QueueBatch:
    partition_id: int
    start_offset: int
    end_offset: int
    records: list[dict[str, Any]]

    @property
    def batch_id(self) -> str:
        return f"partition-{self.partition_id:03d}-offset-{self.start_offset:08d}-{self.end_offset:08d}"


class FileQueueReader:
    def __init__(self, queue_dir: Path, checkpoint_path: Path, partitions: int, batch_size: int):
        self.queue_dir = queue_dir
        self.checkpoint_path = checkpoint_path
        self.partitions = partitions
        self.batch_size = batch_size
        self.offsets = load_json(
            checkpoint_path,
            default={str(partition_id): 0 for partition_id in range(partitions)},
        )
        self._messages = self._load_messages()

    def _load_messages(self) -> dict[int, list[dict[str, Any]]]:
        payload: dict[int, list[dict[str, Any]]] = {}
        for partition_id in range(self.partitions):
            queue_path = self.queue_dir / f"partition-{partition_id:03d}.jsonl"
            messages: list[dict[str, Any]] = []
            if queue_path.exists():
                with queue_path.open("r", encoding="utf-8") as handle:
                    for line in handle:
                        line = line.strip()
                        if line:
                            messages.append(json.loads(line))
            payload[partition_id] = messages
        return payload

    def has_pending(self) -> bool:
        return any(int(self.offsets[str(partition_id)]) < len(self._messages[partition_id]) for partition_id in range(self.partitions))

    def queue_depth(self) -> int:
        return sum(
            len(self._messages[partition_id]) - int(self.offsets[str(partition_id)])
            for partition_id in range(self.partitions)
        )

    def next_batches(self) -> list[QueueBatch]:
        batches: list[QueueBatch] = []
        for partition_id in range(self.partitions):
            start_offset = int(self.offsets[str(partition_id)])
            partition_messages = self._messages[partition_id]
            if start_offset >= len(partition_messages):
                continue
            end_offset = min(start_offset + self.batch_size, len(partition_messages))
            batches.append(
                QueueBatch(
                    partition_id=partition_id,
                    start_offset=start_offset,
                    end_offset=end_offset,
                    records=partition_messages[start_offset:end_offset],
                )
            )
        batches.sort(key=lambda batch: batch.records[0]["timestamp"] if batch.records else "")
        return batches

    def commit(self, batch: QueueBatch) -> None:
        self.offsets[str(batch.partition_id)] = batch.end_offset
        atomic_write_json(self.checkpoint_path, self.offsets)

