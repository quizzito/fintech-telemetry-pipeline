{{ config(materialized='view') }}

SELECT
    id,
    session_id,
    event_type,
    timestamp::timestamptz                              AS event_timestamp,
    platform,
    app_version,
    device_type,
    screen_name,
    (properties->>'char_count')::int                   AS char_count,
    (properties->>'completion_pct')::float             AS completion_pct,
    (properties->>'time_in_field_ms')::int             AS time_in_field_ms,
    (properties->>'did_delete_retype')::boolean        AS did_delete_retype,
    (properties->>'final_char_count')::int             AS final_char_count,
    (properties->>'time_spent_ms')::int                AS time_spent_ms,
    (properties->>'total_time_ms')::int                AS total_time_ms,
    (properties->>'error_code')                        AS error_code,
    (properties->>'amount_value')::float               AS amount_value,
    (properties->>'method_type')                       AS method_type,
    properties,
    received_at
FROM raw.telemetry_events
WHERE session_id IS NOT NULL
  AND event_type IS NOT NULL
