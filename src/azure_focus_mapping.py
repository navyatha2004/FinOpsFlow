
from pathlib import Path
import pandas as pd

INPUT_FILE = Path("data/processed_large/azure/azure_cleaned.csv")
OUTPUT_DIR = Path("data/processed_large/azure")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(INPUT_FILE, low_memory=False)

focus = pd.DataFrame()

focus["BillingAccountId"] = df["SubscriptionId"]
focus["BillingAccountName"] = pd.NA
focus["ProviderName"] = "Microsoft Azure"
focus["ServiceName"] = df["MeterCategory"]
focus["RegionId"] = df["ResourceLocation"]

focus["ChargePeriodStart"] = pd.to_datetime(
    df["Date"],
    errors="coerce",
    format="mixed",
    utc=True
)

# Daily period end is provisional because source granularity
# must be confirmed before final FOCUS compliance.
focus["ChargePeriodEnd"] = (
    focus["ChargePeriodStart"] + pd.Timedelta(days=1)
)
cleaned_cost = (
    df["PreTaxCost"]
    .astype(str)
    .str.replace("$", "", regex=False)
    .str.replace(",", "", regex=False)
    .str.strip()
)

focus["BilledCost"] = pd.to_numeric(cleaned_cost, errors="coerce")

focus["EffectiveCost"] = focus["BilledCost"]

# Currency is not provided in the selected source columns.
focus["BillingCurrency"] = pd.NA

focus["ChargeCategory"] = "Usage"
focus["Tags"] = df["Tags"]
focus["ResourceId"] = pd.NA
focus["ResourceName"] = pd.NA
focus["SkuPriceId"] = pd.NA
focus["ConsumedQuantity"] = pd.NA
focus["ConsumedUnit"] = pd.NA

output_file = OUTPUT_DIR / "azure_focus_mapped.csv"
focus.to_csv(output_file, index=False)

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
    "Azure_Source_Field": [
        "SubscriptionId",
        "Constant",
        "MeterCategory",
        "ResourceLocation",
        "Date",
        "Derived from Date (provisional)",
        "PreTaxCost",
        "PreTaxCost (provisional)",
        "Not available in selected source columns",
        "Constant Usage (provisional)",
        "Tags",
        "Not available",
        "Not available"
    ]
})

mapping.to_csv(
    OUTPUT_DIR / "azure_focus_mapping_dictionary.csv",
    index=False
)

print("\nAZURE FOCUS MAPPING COMPLETED")
print("Rows mapped:", len(focus))
print("Mapped columns:", focus.columns.tolist())
print("Output saved:", output_file)
