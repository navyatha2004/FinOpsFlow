
from pathlib import Path
import pandas as pd

RAW_FILE = Path("data/raw/telemetry/daily_app_telemetry.csv")
OUTPUT_DIR = Path("data/processed_large/telemetry")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW_FILE, low_memory=False)

numeric_columns = [
    "daily_active_users",
    "api_calls",
    "storage_gb",
    "monthly_arpu_usd"
]

for column in numeric_columns:
    df[column] = pd.to_numeric(df[column], errors="coerce")

df["event_date"] = pd.to_datetime(
    df["event_date"], errors="coerce"
)

report = pd.DataFrame({
    "Metric": [
        "Total Rows",
        "Total Columns",
        "Missing Values",
        "Duplicate Rows",
        "Unique Plan Tiers",
        "Unique Release Tags",
        "Invalid Event Dates",
        "Invalid Numeric Values",
        "Total Daily Active Users",
        "Total API Calls",
        "Average Storage GB",
        "Average Monthly ARPU USD"
    ],
    "Value": [
        len(df),
        len(df.columns),
        int(df.isna().sum().sum()),
        int(df.duplicated().sum()),
        df["plan_tier"].nunique(),
        df["release_tag"].nunique(),
        int(df["event_date"].isna().sum()),
        int(df[numeric_columns].isna().sum().sum()),
        df["daily_active_users"].sum(),
        df["api_calls"].sum(),
        round(df["storage_gb"].mean(), 2),
        round(df["monthly_arpu_usd"].mean(), 2)
    ]
})

plan_summary = (
    df.groupby("plan_tier", dropna=False)
    .agg(
        Record_Count=("plan_tier", "size"),
        Total_Active_Users=("daily_active_users", "sum"),
        Total_API_Calls=("api_calls", "sum"),
        Average_Storage_GB=("storage_gb", "mean"),
        Average_ARPU_USD=("monthly_arpu_usd", "mean")
    )
    .reset_index()
)

report.to_csv(
    OUTPUT_DIR / "telemetry_analysis_report.csv", index=False
)
plan_summary.to_csv(
    OUTPUT_DIR / "telemetry_plan_summary.csv", index=False
)

print("\nAPPLICATION TELEMETRY ANALYSIS")
print(report.to_string(index=False))
print("\nPLAN-WISE SUMMARY")
print(plan_summary.to_string(index=False))

print("\nTelemetry analysis completed successfully.")