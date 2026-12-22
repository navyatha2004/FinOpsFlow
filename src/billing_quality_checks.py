
from pathlib import Path
import pandas as pd

BASE_DIR = Path("data/processed_large")

DATASETS = {
    "AWS": {
        "file": BASE_DIR / "aws/aws_cleaned.csv",
        "core": [
            "lineItem/UsageAccountId",
            "lineItem/UsageStartDate",
            "lineItem/ProductCode"
        ],
        "cost": "lineItem/UnblendedCost"
    },
    "Azure": {
        "file": BASE_DIR / "azure/azure_cleaned.csv",
        "core": [
            "SubscriptionId",
            "Date",
            "MeterCategory"
        ],
        "cost": "PreTaxCost"
    },
    "GCP": {
        "file": BASE_DIR / "gcp/gcp_cleaned.csv",
        "core": [
            "project_id",
            "service_description",
            "usage_start_time"
        ],
        "cost": "cost"
    }
}

results = []

for provider, config in DATASETS.items():
    df = pd.read_csv(config["file"], low_memory=False)

    missing_columns = [
        col for col in config["core"] + [config["cost"]]
        if col not in df.columns
    ]

    if missing_columns:
        print(f"ERROR: {provider} missing columns: {missing_columns}")
        continue

    core_missing = int(df[config["core"]].isna().sum().sum())

    costs = pd.to_numeric(df[config["cost"]], errors="coerce")
    missing_costs = int(costs.isna().sum())

    duplicates = int(df.duplicated().sum())
    negative_costs = int((costs < 0).sum())

    if core_missing > 0:
        status = "FAIL"
    elif duplicates > 0 or missing_costs > 0:
        status = "REVIEW"
    else:
        status = "PASS"

    results.append({
        "Provider": provider,
        "Rows": len(df),
        "Columns": len(df.columns),
        "Duplicate_Rows": duplicates,
        "Missing_Core_Values": core_missing,
        "Missing_Cost_Values": missing_costs,
        "Negative_Cost_Values": negative_costs,
        "Quality_Status": status
    })

report = pd.DataFrame(results)

output_dir = BASE_DIR / "quality"
output_dir.mkdir(parents=True, exist_ok=True)

output_file = output_dir / "billing_quality_report.csv"
report.to_csv(output_file, index=False)

print("\nMULTI-CLOUD BILLING DATA QUALITY REPORT")
print(report.to_string(index=False))
print("\nReport saved:", output_file)
