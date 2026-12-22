
from pathlib import Path
import pandas as pd

INPUT_FILE = Path("data/processed_large/aws/aws_cleaned.csv")
OUTPUT_DIR = Path("data/processed_large/aws")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(INPUT_FILE, low_memory=False)

# Map AWS fields to FOCUS-aligned columns
focus = pd.DataFrame()

focus["BillingAccountId"] = (
    df["lineItem/UsageAccountId"].astype("string")
)

focus["BillingAccountName"] = pd.NA

focus["ProviderName"] = "Amazon Web Services"

focus["ServiceName"] = df["lineItem/ProductCode"]

focus["RegionId"] = df["product/region"]

focus["ChargePeriodStart"] = pd.to_datetime(
    df["lineItem/UsageStartDate"],
    errors="coerce",
    utc=True
)

focus["ChargePeriodEnd"] = (
    focus["ChargePeriodStart"] + pd.Timedelta(days=1)
)

focus["BilledCost"] = pd.to_numeric(
    df["lineItem/UnblendedCost"],
    errors="coerce"
)

focus["EffectiveCost"] = pd.to_numeric(
    df["reservation/EffectiveCost"],
    errors="coerce"
)

focus["BillingCurrency"] = "USD"

focus["ChargeCategory"] = "Usage"

focus["Tags"] = (
    df["resourceTags/user:Environment"].fillna("").astype(str)
    + ";"
    + df["resourceTags/user:PlanTier"].fillna("").astype(str)
)

focus["ResourceId"] = pd.NA

focus["ResourceName"] = pd.NA

focus["SkuPriceId"] = pd.NA

focus["ConsumedQuantity"] = pd.NA

focus["ConsumedUnit"] = pd.NA

# Save mapped AWS dataset
output_file = OUTPUT_DIR / "aws_focus_mapped.csv"
focus.to_csv(output_file, index=False)

# Generate field mapping dictionary
mapping = pd.DataFrame({
    "FOCUS_Field": [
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
        "ResourceName"
    ],
    "AWS_Source_Field": [
        "lineItem/UsageAccountId",
        "Constant",
        "lineItem/ProductCode",
        "product/region",
        "lineItem/UsageStartDate",
        "Derived from UsageStartDate",
        "lineItem/UnblendedCost",
        "reservation/EffectiveCost",
        "Constant USD",
        "Constant Usage (provisional)",
        "Environment and PlanTier tags",
        "Not available",
        "Not available"
    ]
})

mapping.to_csv(
    OUTPUT_DIR / "aws_focus_mapping_dictionary.csv",
    index=False
)

print("\nAWS FOCUS MAPPING COMPLETED")
print("Rows mapped:", len(focus))
print("\nMapped columns:")
print(focus.columns.tolist())
print("\nOutput saved:", output_file)
