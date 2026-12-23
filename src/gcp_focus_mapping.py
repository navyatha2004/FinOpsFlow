
from pathlib import Path
import pandas as pd

INPUT_FILE = Path("data/processed_large/gcp/gcp_cleaned.csv")
OUTPUT_DIR = Path("data/processed_large/gcp")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(INPUT_FILE, low_memory=False)

focus = pd.DataFrame()

# Preserve the GCP project identifier as an additional source field.
focus["ProjectId"] = df["project_id"]

# Map available GCP billing fields.
# Actual billing account ID is not present in this dataset.
focus["BillingAccountId"] = pd.NA
focus["BillingAccountName"] = pd.NA

focus["ProviderName"] = "Google Cloud"
focus["ServiceName"] = df["service_description"]
focus["RegionId"] = df["location_region"]

focus["ChargePeriodStart"] = pd.to_datetime(
    df["usage_start_time"],
    errors="coerce",
    format="mixed",
    utc=True
)

# Provisional daily period end; confirm source granularity.
focus["ChargePeriodEnd"] = (
    focus["ChargePeriodStart"] + pd.Timedelta(days=1)
)

focus["BilledCost"] = pd.to_numeric(
    df["cost"], errors="coerce"
)

# Credits are generally negative adjustments.
focus["EffectiveCost"] = (
    pd.to_numeric(df["cost"], errors="coerce")
    + pd.to_numeric(df["credits_amount"], errors="coerce").fillna(0)
)

# Currency is not available in the selected source columns.
focus["BillingCurrency"] = pd.NA

focus["ChargeCategory"] = "Usage"
focus["Tags"] = df["labels"]

focus["ResourceId"] = pd.NA
focus["ResourceName"] = pd.NA
focus["SkuPriceId"] = pd.NA
focus["ConsumedQuantity"] = pd.NA
focus["ConsumedUnit"] = pd.NA

output_file = OUTPUT_DIR / "gcp_focus_mapped.csv"
focus.to_csv(output_file, index=False)

# Create mapping documentation.
mapping = pd.DataFrame({
    "FOCUS_Field": [
        "ProjectId",
        "BillingAccountId",
        "ProviderName",
        "ServiceName",
        "RegionId",
        "ChargePeriodStart",
        "ChargePeriodEnd",
        "BilledCost",
        "EffectiveCost",
        "BillingCurrency",
        "ChargeCategory",
        "Tags",
        "ResourceId",
        "ResourceName",
        "SkuPriceId",
        "ConsumedQuantity",
        "ConsumedUnit"
    ],
    "GCP_Source_Field": [
        "project_id",
        "Not available",
        "Constant: Google Cloud",
        "service_description",
        "location_region",
        "usage_start_time",
        "Derived from usage_start_time + 1 day (provisional)",
        "cost",
        "cost + credits_amount (provisional)",
        "Not available",
        "Constant: Usage (provisional)",
        "labels",
        "Not available",
        "Not available",
        "Not available",
        "Not available",
        "Not available"
    ]
})

mapping_file = OUTPUT_DIR / "gcp_focus_mapping_dictionary.csv"
mapping.to_csv(mapping_file, index=False)

print("\nGCP FOCUS MAPPING COMPLETED")
print("Rows mapped:", len(focus))
print("Mapped columns:", focus.columns.tolist())
print("Missing billing currency:", focus["BillingCurrency"].isna().sum())
print("Output saved:", output_file)
print("Mapping dictionary saved:", mapping_file)
