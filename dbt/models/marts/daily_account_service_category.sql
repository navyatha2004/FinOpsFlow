SELECT
    CAST(ChargePeriodStart AS DATE) AS UsageDay,
    BillingAccountId,
    ServiceCategory,
    sum(BilledCost) AS BilledCost,
    sum(EffectiveCost) AS EffectiveCost,
    count(*) AS ChargeCount
FROM {{ ref('focus_cost') }}
GROUP BY 1, 2, 3
