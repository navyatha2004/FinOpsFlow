{{ config(materialized='table') }}

WITH telemetry_by_tier AS (
    SELECT
        CAST(event_date AS DATE) AS usage_day,
        COALESCE(NULLIF(TRIM(plan_tier), ''), 'Untagged') AS plan_tier,
        SUM(CAST(daily_active_users AS BIGINT)) AS tier_active_users,
        SUM(CAST(api_calls AS BIGINT)) AS tier_api_calls,
        MAX(release_tag) AS release_tag
    FROM {{ source('finopsflow', 'raw_telemetry') }}
    GROUP BY 1, 2
), daily_telemetry AS (
    SELECT
        usage_day,
        SUM(tier_active_users) AS total_active_users,
        SUM(tier_api_calls) AS total_api_calls,
        MAX(release_tag) AS release_tag
    FROM telemetry_by_tier
    GROUP BY 1
), daily_shared_cost AS (
    SELECT
        CAST(ChargePeriodStart AS DATE) AS usage_day,
        ServiceCategory AS service_category,
        SUM(EffectiveCost) AS shared_effective_cost
    FROM {{ ref('focus_cost') }}
    WHERE ServiceCategory IN ('Compute', 'Databases')
    GROUP BY 1, 2
)

SELECT
    cost.usage_day,
    cost.service_category,
    tier.plan_tier,
    tier.tier_active_users,
    telemetry.total_active_users,
    telemetry.total_api_calls,
    telemetry.release_tag,
    CAST(cost.shared_effective_cost AS DECIMAL(18, 6)) AS shared_effective_cost,
    CAST(
        CASE
            WHEN telemetry.total_active_users > 0
                THEN cost.shared_effective_cost * tier.tier_active_users
                     / telemetry.total_active_users
            ELSE NULL
        END AS DECIMAL(18, 6)
    ) AS allocated_effective_cost,
    CAST(
        CASE
            WHEN telemetry.total_active_users > 0
                THEN cost.shared_effective_cost / telemetry.total_active_users
            ELSE NULL
        END AS DECIMAL(18, 6)
    ) AS cost_per_active_user,
    CASE
        WHEN telemetry.total_active_users IS NULL THEN 'missing_telemetry'
        WHEN telemetry.total_active_users = 0 THEN 'zero_active_users'
        ELSE 'allocated'
    END AS allocation_status
FROM daily_shared_cost AS cost
LEFT JOIN telemetry_by_tier AS tier USING (usage_day)
LEFT JOIN daily_telemetry AS telemetry USING (usage_day)
