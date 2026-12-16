
from pathlib import Path
import pandas as pd

RAW_FILE = Path("data/raw/azure/azure_billing_messy.csv")
OUTPUT_DIR = Path("data/processed_large/azure")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW_FILE, low_memory=False)

cost_column = "PreTaxCost"

df[cost_column] = pd.to_numeric(
    df[cost_column].astype(str).str.replace(",", "", regex=False),
    errors="coerce"
)

df["Date"] = pd.to_datetime(
    df["Date"],
    errors="coerce",
    format="mixed"
)

report = pd.DataFrame({
    "Metric": [
        "Total Rows",
        "Total Columns",
        "Missing Values",
        "Duplicate Rows",
        "Unique Subscriptions",
        "Unique Services",
        "Unique Regions",
        "Invalid Dates",
        "Invalid Cost Values",
        "Total PreTax Cost"
    ],
    "Value": [
        len(df),
        len(df.columns),
        int(df.isna().sum().sum()),
        int(df.duplicated().sum()),
        df["SubscriptionId"].nunique(),
        df["MeterCategory"].nunique(),
        df["ResourceLocation"].nunique(),
        int(df["Date"].isna().sum()),
        int(df[cost_column].isna().sum()),
        round(df[cost_column].sum(), 2)
    ]
})

service_summary = (
    df.groupby("MeterCategory", dropna=False)
    .agg(
        Record_Count=("MeterCategory", "size"),
        Total_PreTax_Cost=(cost_column, "sum")
    )
    .reset_index()
    .sort_values("Total_PreTax_Cost", ascending=False)
)

region_summary = (
    df.groupby("ResourceLocation", dropna=False)
    .agg(
        Record_Count=("ResourceLocation", "size"),
        Total_PreTax_Cost=(cost_column, "sum")
    )
    .reset_index()
    .sort_values("Total_PreTax_Cost", ascending=False)
)

report.to_csv(OUTPUT_DIR / "azure_analysis_report.csv", index=False)
service_summary.to_csv(OUTPUT_DIR / "azure_service_summary.csv", index=False)
region_summary.to_csv(OUTPUT_DIR / "azure_region_summary.csv", index=False)

print("\nAZURE BILLING ANALYSIS")
print(report.to_string(index=False))
print("\nTOP 10 SERVICES")
print(service_summary.head(10).to_string(index=False))
print("\nTOP 10 REGIONS")
print(region_summary.head(10).to_string(index=False))

print("\nAzure analysis completed successfully.")
