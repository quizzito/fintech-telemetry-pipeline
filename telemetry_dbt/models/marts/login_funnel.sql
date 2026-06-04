{{ config(materialized='table') }}

WITH events AS (
    SELECT * FROM {{ ref('stg_raw_events') }}
    WHERE screen_name IN ('login', 'signup')
),
daily AS (
    SELECT
        DATE_TRUNC('day', event_timestamp)                       AS date,
        screen_name,
        COUNT(DISTINCT CASE WHEN event_type = 'screen_view'
              THEN session_id END)                               AS sessions_started,
        COUNT(DISTINCT CASE WHEN event_type = 'username_blur'
              THEN session_id END)                               AS sessions_completed_username,
        COUNT(DISTINCT CASE WHEN event_type = 'password_blur'
              THEN session_id END)                               AS sessions_completed_password,
        COUNT(DISTINCT CASE WHEN event_type = 'submit_attempt'
              THEN session_id END)                               AS sessions_submitted,
        COUNT(DISTINCT CASE WHEN event_type = 'submit_success'
              THEN session_id END)                               AS sessions_succeeded
    FROM events
    GROUP BY 1, 2
)
SELECT
    *,
    ROUND(100.0 * sessions_succeeded /
          NULLIF(sessions_started, 0), 2)                       AS overall_conversion_rate
FROM daily
ORDER BY date DESC, screen_name
