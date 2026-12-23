{{ config(materialized='table') }}

SELECT
    ProviderName,
    ServiceName,
    BillingCurrency,
    COUNT(*) AS TotalRecords,
    COUNT(BilledCost) AS RecordsWithCost,
    COUNT(*) - COUNT(BilledCost) AS MissingCostRecords,
    SUM(BilledCost) AS TotalBilledCost,
    SUM(EffectiveCost) AS TotalEffectiveCost,
    MIN(BilledCost) AS MinimumBilledCost,
    MAX(BilledCost) AS MaximumBilledCost
FROM {{ ref('stg_focus_billing') }}
GROUP BY
    ProviderName,
    ServiceName,
    BillingCurrency
