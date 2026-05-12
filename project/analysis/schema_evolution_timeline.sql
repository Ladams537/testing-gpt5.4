SELECT
  device_id,
  device_type,
  schema_version,
  first_seen_event_ts,
  new_fields_json
FROM device_registry
ORDER BY first_seen_event_ts, device_id, schema_version;
