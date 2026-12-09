"""Map AWS CUR-like, Azure and GCP exports into a shared FOCUS-inspired schema.

This is a documented teaching subset, not a claim of complete FOCUS 1.0 conformance.
Validate field definitions and provider semantics against the current FOCUS specification.
"""
import pandas as pd
import json

TARGET_COLUMNS = [
    "ProviderName", "PublisherName", "BillingCurrency",
    "BillingPeriodStart", "BillingPeriodEnd",
    "ChargePeriodStart", "ChargePeriodEnd",
    "ChargeCategory", "ChargeClass", "ChargeDescription",
    "BilledCost", "EffectiveCost", "ListCost", "ContractedCost",
    "ConsumedQuantity", "ConsumedUnit", "PricingQuantity", "PricingUnit",
    "PricingCategory", "RegionId", "ResourceId", "ResourceName",
    "ServiceName", "ServiceCategory", "SubAccountId", "SubAccountName",
    "CommitmentDiscountId", "Tags", "ChargeId"
]

def _month_end_exclusive(series):
    starts = pd.to_datetime(series, utc=True, errors="coerce").dt.tz_localize(None).dt.to_period("M").dt.start_time
    return (starts + pd.offsets.MonthBegin(1)).dt.tz_localize("UTC")

def _tags_json(value):
    if isinstance(value, dict):
        return json.dumps(value, sort_keys=True)
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "{}"
    return str(value)

def normalize_aws(df):
    x = df.copy()
    start = pd.to_datetime(x["lineItem/UsageStartDate"], utc=True, errors="coerce")
    end = pd.to_datetime(x["lineItem/UsageEndDate"], utc=True, errors="coerce")
    cost = pd.to_numeric(x["lineItem/UnblendedCost"], errors="coerce")
    typ = x["lineItem/LineItemType"].fillna("").astype(str)
    category = typ.map({
        "Usage": "Usage", "DiscountedUsage": "Usage",
        "SavingsPlanCoveredUsage": "Usage", "Credit": "Credit"
    }).fillna("Adjustment")
    tags = x.apply(lambda r: {
        "team": r.get("resourceTags/user:team"),
        "environment": r.get("resourceTags/user:environment"),
        "application": r.get("resourceTags/user:application")
    }, axis=1)
    out = pd.DataFrame({
        "ProviderName": "AWS", "PublisherName": "Amazon Web Services",
        "BillingCurrency": x["lineItem/CurrencyCode"],
        "BillingPeriodStart": pd.to_datetime(x["bill/BillingPeriodStartDate"], utc=True, errors="coerce"),
        "BillingPeriodEnd": _month_end_exclusive(x["bill/BillingPeriodStartDate"]),
        "ChargePeriodStart": start, "ChargePeriodEnd": end,
        "ChargeCategory": category, "ChargeClass": "Regular",
        "ChargeDescription": x["lineItem/UsageType"].fillna(x["product/ProductName"]),
        "BilledCost": cost,
        # UnblendedCost is not a reliable amortized effective cost for commitment-covered rows.
        "EffectiveCost": pd.NA,
        "ListCost": pd.to_numeric(x["lineItem/UsageAmount"], errors="coerce") * pd.to_numeric(x["pricing/publicOnDemandRate"], errors="coerce"),
        "ContractedCost": pd.NA,
        "ConsumedQuantity": x["lineItem/UsageAmount"], "ConsumedUnit": x["pricing/unit"],
        "PricingQuantity": x["lineItem/UsageAmount"], "PricingUnit": x["pricing/unit"],
        "PricingCategory": typ.map({"Usage":"OnDemand","DiscountedUsage":"Committed","SavingsPlanCoveredUsage":"Committed","Credit":"Other"}).fillna("Other"),
        "RegionId": x["product/region"], "ResourceId": x["lineItem/ResourceId"],
        "ResourceName": x["product/sku"], "ServiceName": x["product/ProductName"],
        "ServiceCategory": x["lineItem/ProductCode"],
        "SubAccountId": pd.NA, "SubAccountName": pd.NA,
        "CommitmentDiscountId": x["reservation/ReservationARN"].fillna(x["savingsPlan/SavingsPlanARN"]),
        "Tags": tags.map(_tags_json), "ChargeId": x["identity/LineItemId"]
    })
    out["ChargeClass"] = "Regular"
    return out[TARGET_COLUMNS]

def normalize_azure(df):
    x = df.copy()
    day = pd.to_datetime(x["UsageDate"], utc=True, errors="coerce")
    cost = pd.to_numeric(x["CostInBillingCurrency"], errors="coerce")
    typ = x["ChargeType"].fillna("").astype(str)
    category = typ.map({"Usage":"Usage", "Refund":"Credit", "Purchase":"Purchase", "UnusedReservation":"Adjustment"}).fillna("Adjustment")
    out = pd.DataFrame({
        "ProviderName": "Microsoft Azure", "PublisherName": "Microsoft",
        "BillingCurrency": x["BillingCurrency"],
        "BillingPeriodStart": day.dt.to_period("M").dt.start_time.dt.tz_localize("UTC"),
        "BillingPeriodEnd": (day.dt.tz_localize(None).dt.to_period("M").dt.start_time + pd.offsets.MonthBegin(1)).dt.tz_localize("UTC"),
        "ChargePeriodStart": day, "ChargePeriodEnd": day + pd.Timedelta(days=1),
        "ChargeCategory": category, "ChargeClass": "Regular",
        "ChargeDescription": x["MeterName"].fillna(x["ConsumedService"]),
        "BilledCost": cost,
        # CostInBillingCurrency is billed cost; EffectivePrice is a rate, not an amortized total cost.
        "EffectiveCost": pd.NA, "ListCost": pd.NA, "ContractedCost": pd.NA,
        "ConsumedQuantity": x["Quantity"], "ConsumedUnit": x["UnitOfMeasure"],
        "PricingQuantity": x["Quantity"], "PricingUnit": x["UnitOfMeasure"],
        "PricingCategory": x["PricingModel"],
        "RegionId": x["MeterRegion"], "ResourceId": x["ResourceUri"],
        "ResourceName": x["ResourceGroup"], "ServiceName": x["ConsumedService"],
        "ServiceCategory": x["ServiceFamily"],
        "SubAccountId": x["SubscriptionGuid"], "SubAccountName": x["InvoiceSection"],
        "CommitmentDiscountId": x["PricingModel"].where(x["PricingModel"].eq("Reservation")),
        "Tags": x["Tags"].map(_tags_json), "ChargeId": pd.NA
    })
    return out[TARGET_COLUMNS]

def normalize_gcp(df):
    x = df.copy()
    start = pd.to_datetime(x["usage_start_time"], utc=True, errors="coerce")
    end = pd.to_datetime(x["usage_end_time"], utc=True, errors="coerce")
    cost = pd.to_numeric(x["cost.amount"], errors="coerce")
    credit_name = x["credits.name"].fillna("").astype(str)
    category = pd.Series("Usage", index=x.index)
    category[(cost < 0) | credit_name.ne("")] = "Credit"
    tags = x.apply(lambda r: {
        "team": r.get("labels.team"), "environment": r.get("labels.env"),
        "product": r.get("labels.product")
    }, axis=1)
    out = pd.DataFrame({
        "ProviderName": "Google Cloud", "PublisherName": "Google",
        "BillingCurrency": x["currency"],
        "BillingPeriodStart": start.dt.to_period("M").dt.start_time.dt.tz_localize("UTC"),
        "BillingPeriodEnd": (start.dt.tz_localize(None).dt.to_period("M").dt.start_time + pd.offsets.MonthBegin(1)).dt.tz_localize("UTC"),
        "ChargePeriodStart": start, "ChargePeriodEnd": end,
        "ChargeCategory": category, "ChargeClass": "Regular",
        "ChargeDescription": x["sku.description"].fillna(x["service.description"]),
        "BilledCost": cost,
        # GCP cost.amount is retained as exported; credits are not separately re-added.
        "EffectiveCost": pd.NA, "ListCost": pd.NA, "ContractedCost": pd.NA,
        "ConsumedQuantity": x["usage.amount"], "ConsumedUnit": x["usage.unit"],
        "PricingQuantity": x["usage.amount"], "PricingUnit": x["usage.unit"],
        "PricingCategory": pd.NA,
        "RegionId": x["location.region"], "ResourceId": x["resource.name"],
        "ResourceName": x["resource.name"], "ServiceName": x["service.description"],
        "ServiceCategory": x["service.description"],
        "SubAccountId": x["project.id"], "SubAccountName": x["project.id"],
        "CommitmentDiscountId": credit_name.where(credit_name.ne("")),
        "Tags": tags.map(_tags_json), "ChargeId": pd.NA
    })
    return out[TARGET_COLUMNS]

def normalize_all(cleaned):
    frames = [
        normalize_aws(cleaned["aws"]),
        normalize_azure(cleaned["azure"]),
        normalize_gcp(cleaned["gcp"])
    ]
    return pd.concat(frames, ignore_index=True)
