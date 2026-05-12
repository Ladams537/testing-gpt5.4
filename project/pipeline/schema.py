from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .utils import append_jsonl, atomic_write_json, load_json, now_utc, to_iso8601


@dataclass(slots=True)
class SchemaEvent:
    device_id: str
    device_type: str
    schema_version: int
    fields: list[str]
    new_fields: list[str]
    first_seen_event_ts: str
    logged_at: str


class SchemaRegistry:
    def __init__(self, registry_path, events_log_path):
        self.registry_path = registry_path
        self.events_log_path = events_log_path
        self.state = load_json(
            registry_path,
            default={
                "global_fields": [],
                "devices": {},
            },
        )

    def register_records(self, records: list[dict[str, Any]]) -> list[SchemaEvent]:
        events: list[SchemaEvent] = []
        for record in records:
            event = self.register_record(record)
            if event is not None:
                events.append(event)
        if events:
            append_jsonl(self.events_log_path, [asdict(event) for event in events])
        atomic_write_json(self.registry_path, self.state)
        return events

    def register_record(self, record: dict[str, Any]) -> SchemaEvent | None:
        current_fields = sorted(record.keys())
        global_fields = set(self.state["global_fields"])
        global_fields.update(current_fields)
        self.state["global_fields"] = sorted(global_fields)

        device_entry = self.state["devices"].setdefault(
            record["device_id"],
            {
                "device_type": record["device_type"],
                "schema_version": 0,
                "fields": [],
                "history": [],
            },
        )
        known_fields = set(device_entry["fields"])
        new_fields = sorted(set(current_fields) - known_fields)
        if not new_fields:
            return None

        device_entry["schema_version"] += 1
        device_entry["fields"] = sorted(set(device_entry["fields"]).union(current_fields))
        history_entry = {
            "schema_version": device_entry["schema_version"],
            "fields": device_entry["fields"],
            "new_fields": new_fields,
            "first_seen_event_ts": record["timestamp"],
            "logged_at": to_iso8601(now_utc()),
        }
        device_entry["history"].append(history_entry)
        return SchemaEvent(
            device_id=record["device_id"],
            device_type=record["device_type"],
            schema_version=device_entry["schema_version"],
            fields=list(device_entry["fields"]),
            new_fields=new_fields,
            first_seen_event_ts=record["timestamp"],
            logged_at=history_entry["logged_at"],
        )

    def latest_versions(self) -> dict[str, int]:
        return {
            device_id: payload["schema_version"]
            for device_id, payload in self.state["devices"].items()
        }
