{{ config(materialized='table') }}

SELECT
    CAST(ChargePeriodStart AS DATE) AS BillingDate,
    ProviderName,
    ServiceName,
    BillingCurrency,
    COUNT(*) AS TotalRecords,
    COUNT(BilledCost) AS RecordsWithCost,
    COUNT(*) - COUNT(BilledCost) AS MissingCostRecords,
    SUM(BilledCost) AS TotalBilledCost,
    SUM(EffectiveCost) AS TotalEffectiveCost
FROM {{ ref('stg_focus_billing') }}
GROUP BY
    CAST(ChargePeriodStart AS DATE),
    ProviderName,
    ServiceName,
    BillingCurrency
