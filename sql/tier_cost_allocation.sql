-- Allocate Untagged spend by each tagged tier's share of daily tagged cost.
CREATE OR REPLACE TABLE fact_allocated_tier_cost AS
WITH daily_tier_spend AS (
    SELECT
        usage_date,
        CASE LOWER(TRIM(plan_tier))
            WHEN 'enterprise' THEN 'Enterprise'
            WHEN 'pro' THEN 'Pro'
            WHEN 'free' THEN 'Free'
            ELSE 'Untagged'
        END AS tier_bucket,
        SUM(effective_cost) AS raw_cost
    FROM fact_cloud_cost
    GROUP BY usage_date, tier_bucket
),
tagged_totals AS (
    SELECT
        usage_date,
        SUM(CASE WHEN tier_bucket <> 'Untagged' THEN raw_cost ELSE 0 END) AS tagged_sum,
        SUM(CASE WHEN tier_bucket = 'Untagged' THEN raw_cost ELSE 0 END) AS untagged_sum
    FROM daily_tier_spend
    GROUP BY usage_date
)
SELECT
    d.usage_date,
    d.tier_bucket AS plan_tier,
    ROUND(d.raw_cost, 2) AS direct_cost_usd,
    ROUND(
        CASE
            WHEN t.tagged_sum > 0
                THEN d.raw_cost + t.untagged_sum * (d.raw_cost / t.tagged_sum)
            ELSE d.raw_cost + t.untagged_sum / 3.0
        END, 2
    ) AS allocated_cost_usd
FROM daily_tier_spend d
JOIN tagged_totals t USING (usage_date)
WHERE d.tier_bucket <> 'Untagged';

