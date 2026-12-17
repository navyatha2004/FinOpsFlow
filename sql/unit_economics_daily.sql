-- Daily infrastructure unit economics from normalized billing and telemetry.
CREATE OR REPLACE VIEW v_daily_unit_economics AS
WITH daily_spend AS (
    SELECT usage_date, ROUND(SUM(effective_cost), 2) AS total_effective_cost
    FROM fact_cloud_cost
    GROUP BY usage_date
),
daily_users AS (
    SELECT
        event_date AS usage_date,
        MAX(release_tag) AS release_tag,
        SUM(daily_active_users) AS total_dau,
        SUM(api_calls) AS total_api_calls
    FROM raw_telemetry
    GROUP BY event_date
)
SELECT
    d.usage_date,
    u.release_tag,
    d.total_effective_cost,
    u.total_dau,
    u.total_api_calls,
    ROUND(d.total_effective_cost / NULLIF(u.total_dau, 0), 4) AS cost_per_dau_usd,
    ROUND(d.total_effective_cost / NULLIF(u.total_api_calls, 0), 6) AS cost_per_api_call_usd
FROM daily_spend d
JOIN daily_users u USING (usage_date);

