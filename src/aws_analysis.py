
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = BASE_DIR / "data/raw/aws/aws_cur_messy.csv"
OUTPUT_DIR = BASE_DIR / "data/processed_large/aws"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def analyze_aws():

    print("Starting AWS billing analysis...")

    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"AWS dataset not found: {INPUT_FILE}")

    df = pd.read_csv(INPUT_FILE, low_memory=False)

    # Convert cost columns to numeric
    cost_columns = [
        "lineItem/UnblendedCost",
        "reservation/EffectiveCost"
    ]

    for column in cost_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    # Convert usage date to datetime
    df["lineItem/UsageStartDate"] = pd.to_datetime(
        df["lineItem/UsageStartDate"],
        errors="coerce",
        utc=True
    )

    # Dataset overview
    report = pd.DataFrame({
        "Metric": [
            "Total Rows",
            "Total Columns",
            "Missing Values",
            "Duplicate Rows",
            "Unique AWS Accounts",
            "Unique Services",
            "Unique Regions",
            "Invalid Usage Dates",
            "Total Unblended Cost",
            "Total Effective Cost"
        ],
        "Value": [
            len(df),
            len(df.columns),
            int(df.isnull().sum().sum()),
            int(df.duplicated().sum()),
            df["lineItem/UsageAccountId"].nunique(),
            df["lineItem/ProductCode"].nunique(),
            df["product/region"].nunique(),
            int(df["lineItem/UsageStartDate"].isnull().sum()),
            df["lineItem/UnblendedCost"].sum(),
            df["reservation/EffectiveCost"].sum()
        ]
    })

    report.to_csv(
        OUTPUT_DIR / "aws_analysis_report.csv",
        index=False
    )

    # Cost summary by AWS service
    service_summary = (
        df.groupby("lineItem/ProductCode", dropna=False)
        .agg(
            Record_Count=("lineItem/ProductCode", "size"),
            Total_Unblended_Cost=("lineItem/UnblendedCost", "sum"),
            Total_Effective_Cost=("reservation/EffectiveCost", "sum")
        )
        .reset_index()
    )

    service_summary.to_csv(
        OUTPUT_DIR / "aws_service_summary.csv",
        index=False
    )

    # Cost summary by AWS region
    region_summary = (
        df.groupby("product/region", dropna=False)
        .agg(
            Record_Count=("product/region", "size"),
            Total_Unblended_Cost=("lineItem/UnblendedCost", "sum"),
            Total_Effective_Cost=("reservation/EffectiveCost", "sum")
        )
        .reset_index()
    )

    region_summary.to_csv(
        OUTPUT_DIR / "aws_region_summary.csv",
        index=False
    )

    print("\nAWS ANALYSIS COMPLETED")
    print(report.to_string(index=False))

    print("\nService Summary:")
    print(service_summary.head(10).to_string(index=False))

    print("\nRegion Summary:")
    print(region_summary.head(10).to_string(index=False))

    print("\nReports saved in:", OUTPUT_DIR)


if __name__ == "__main__":
    analyze_aws()
