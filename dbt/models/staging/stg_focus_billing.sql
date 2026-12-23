{{ config(materialized='view') }}

SELECT
    BillingAccountId,
    BillingAccountName,
    ProviderName,
    ServiceName,
    RegionId,
    CAST(ChargePeriodStart AS TIMESTAMPTZ) AS ChargePeriodStart,
    CAST(ChargePeriodEnd AS TIMESTAMPTZ) AS ChargePeriodEnd,
    CAST(BilledCost AS DOUBLE) AS BilledCost,
    CAST(EffectiveCost AS DOUBLE) AS EffectiveCost,
    BillingCurrency,
    ChargeCategory,
    Tags,
    ResourceId,
    ResourceName,
    SkuPriceId,
    CAST(ConsumedQuantity AS DOUBLE) AS ConsumedQuantity,
    ConsumedUnit,
    SourceCloud,
    ProjectId
FROM read_parquet(
    'C:/Users/MY PC/Downloads/FinOpsFlow/data/processed_large/unified/focus_unified.parquet'
)
