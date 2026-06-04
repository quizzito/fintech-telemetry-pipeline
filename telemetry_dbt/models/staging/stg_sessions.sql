{{ config(materialized='table') }}

WITH base AS (SELECT * FROM {{ ref('stg_raw_events') }}),
session_summary AS (
    SELECT
        session_id,
        MIN(event_timestamp)                                    AS session_start,
        MAX(event_timestamp)                                    AS session_end,
        COUNT(*)                                                AS total_events,
        MAX(CASE WHEN event_type = 'submit_success' THEN 1 END) AS had_submit_success,
        MAX(CASE WHEN event_type = 'submit_failure' THEN 1 END) AS had_submit_failure,
        MAX(CASE WHEN event_type = 'funding_success' THEN 1 END) AS had_funding_success,
        MAX(platform)                                           AS platform,
        MAX(app_version)                                        AS app_version,
        BOOL_OR(screen_name = 'signup')                        AS is_signup_session,
        BOOL_OR(screen_name = 'login')                         AS is_login_session
    FROM base
    GROUP BY session_id
)
SELECT
    *,
    EXTRACT(EPOCH FROM (session_end - session_start)) AS session_duration_seconds,
    CASE WHEN had_submit_success = 1 THEN 1 ELSE 0 END AS converted
FROM session_summary
