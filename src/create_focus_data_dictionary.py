
from pathlib import Path
import pandas as pd

OUTPUT_DIR = Path("data/processed_large/unified")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

dictionary = [
    ("BillingAccountId", "string", "Cloud billing account or subscription identifier", "AWS account ID / Azure SubscriptionId; unavailable for GCP"),
    ("BillingAccountName", "string", "Billing account display name", "Not available in selected source fields"),
    ("ProviderName", "string", "Cloud service provider", "Constant provider name"),
    ("ServiceName", "string", "Cloud service or product name", "AWS product / Azure MeterCategory / GCP service_description"),
    ("RegionId", "string", "Cloud region identifier", "AWS region / Azure ResourceLocation / GCP location_region"),
    ("ChargePeriodStart", "datetime UTC", "Start of the charge or usage period", "AWS and Azure source dates / GCP usage_start_time"),
    ("ChargePeriodEnd", "datetime UTC", "End of the charge or usage period", "Derived as start plus one day; provisional"),
    ("BilledCost", "numeric", "Cost reported by the billing source", "AWS UnblendedCost / Azure PreTaxCost / GCP cost"),
    ("EffectiveCost", "numeric", "Mapped effective cost", "AWS EffectiveCost / Azure PreTaxCost / GCP cost plus credits_amount; provisional"),
    ("BillingCurrency", "string", "Currency of the billed cost", "Available in AWS mapping; unavailable for Azure and GCP"),
    ("ChargeCategory", "string", "Classification of the charge", "Usage constant; provisional"),
    ("Tags", "string", "Resource or billing labels and tags", "AWS tags / Azure Tags / GCP labels"),
    ("ResourceId", "string", "Identifier of the billed resource", "Not available in selected source fields"),
    ("ResourceName", "string", "Name of the billed resource", "Not available in selected source fields"),
    ("SkuPriceId", "string", "SKU or pricing identifier", "Not available in selected source fields"),
    ("ConsumedQuantity", "numeric", "Quantity of consumed cloud usage", "Not available in selected source fields"),
    ("ConsumedUnit", "string", "Unit associated with consumed quantity", "Not available in selected source fields"),
    ("ProjectId", "string", "Google Cloud project identifier", "GCP project_id; AWS and Azure are blank"),
    ("SourceCloud", "string", "Source dataset identifier", "Added during multi-cloud consolidation")
]

df = pd.DataFrame(
    dictionary,
    columns=[
        "FieldName",
        "DataType",
        "Description",
        "SourceMapping"
    ]
)

output_file = OUTPUT_DIR / "focus_data_dictionary.csv"
df.to_csv(output_file, index=False)

print("\nFOCUS DATA DICTIONARY CREATED")
print("Documented fields:", len(df))
print("Output:", output_file)
print("\nDictionary preview:")
print(df[["FieldName", "DataType"]].to_string(index=False))
