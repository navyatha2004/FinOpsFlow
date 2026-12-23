{{ config(materialized='table') }}

SELECT
    DATE_TRUNC('month', ChargePeriodStart)::DATE AS BillingMonth,
    ProviderName,
    BillingCurrency,
    COUNT(*) AS TotalRecords,
    COUNT(BilledCost) AS RecordsWithCost,
    COUNT(*) - COUNT(BilledCost) AS MissingCostRecords,
    SUM(BilledCost) AS TotalBilledCost,
    SUM(EffectiveCost) AS TotalEffectiveCost
FROM {{ ref('stg_focus_billing') }}
GROUP BY
    DATE_TRUNC('month', ChargePeriodStart)::DATE,
    ProviderName,
    BillingCurrency
