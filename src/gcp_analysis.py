
from pathlib import Path
import pandas as pd

RAW_FILE = Path("data/raw/gcp/gcp_billing_messy.csv")
OUTPUT_DIR = Path("data/processed_large/gcp")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW_FILE, low_memory=False)

df["cost"] = pd.to_numeric(df["cost"], errors="coerce")
df["credits_amount"] = pd.to_numeric(
    df["credits_amount"], errors="coerce"
)
df["usage_start_time"] = pd.to_datetime(
    df["usage_start_time"], errors="coerce", utc=True
)

report = pd.DataFrame({
    "Metric": [
        "Total Rows",
        "Total Columns",
        "Missing Values",
        "Duplicate Rows",
        "Unique Projects",
        "Unique Services",
        "Unique Regions",
        "Invalid Usage Dates",
        "Invalid Cost Values",
        "Total Cost",
        "Total Credits"
    ],
    "Value": [
        len(df),
        len(df.columns),
        int(df.isna().sum().sum()),
        int(df.duplicated().sum()),
        df["project_id"].nunique(),
        df["service_description"].nunique(),
        df["location_region"].nunique(),
        int(df["usage_start_time"].isna().sum()),
        int(df["cost"].isna().sum()),
        round(df["cost"].sum(), 2),
        round(df["credits_amount"].sum(), 2)
    ]
})

service_summary = (
    df.groupby("service_description", dropna=False)
    .agg(
        Record_Count=("service_description", "size"),
        Total_Cost=("cost", "sum"),
        Total_Credits=("credits_amount", "sum")
    )
    .reset_index()
    .sort_values("Total_Cost", ascending=False)
)

region_summary = (
    df.groupby("location_region", dropna=False)
    .agg(
        Record_Count=("location_region", "size"),
        Total_Cost=("cost", "sum"),
        Total_Credits=("credits_amount", "sum")
    )
    .reset_index()
    .sort_values("Total_Cost", ascending=False)
)

report.to_csv(OUTPUT_DIR / "gcp_analysis_report.csv", index=False)
service_summary.to_csv(
    OUTPUT_DIR / "gcp_service_summary.csv", index=False
)
region_summary.to_csv(
    OUTPUT_DIR / "gcp_region_summary.csv", index=False
)

print("\nGCP BILLING ANALYSIS")
print(report.to_string(index=False))
print("\nTOP 10 SERVICES")
print(service_summary.head(10).to_string(index=False))
print("\nTOP 10 REGIONS")
print(region_summary.head(10).to_string(index=False))

print("\nGCP analysis completed successfully.")
