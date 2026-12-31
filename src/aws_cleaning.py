
from pathlib import Path
import pandas as pd

RAW_FILE = Path("data/raw/aws/aws_cur_messy.csv")
OUTPUT_DIR = Path("data/processed_large/aws")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW_FILE, low_memory=False)

original_rows = len(df)

# Remove exact duplicate rows
df = df.drop_duplicates().copy()

# Convert cost columns to numeric
cost_columns = [
    "lineItem/UnblendedCost",
    "reservation/EffectiveCost"
]

for column in cost_columns:
    df[column] = (
        df[column]
        .astype("string")
        .str.replace("$", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.strip()
    )

    df[column] = pd.to_numeric(df[column], errors="coerce")

# Convert usage date to datetime
df["lineItem/UsageStartDate"] = pd.to_datetime(
    df["lineItem/UsageStartDate"],
    errors="coerce",
    utc=True
)

# Standardize text fields without inventing missing values
text_columns = [
    "lineItem/ProductCode",
    "product/region",
    "resourceTags/user:Environment",
    "resourceTags/user:PlanTier"
]

for column in text_columns:
    df[column] = df[column].astype("string").str.strip()

# Save cleaned dataset
output_file = OUTPUT_DIR / "aws_cleaned.csv"
df.to_csv(output_file, index=False)

# Save cleaning report
report = pd.DataFrame({
    "Metric": [
        "Original Rows",
        "Rows After Removing Duplicates",
        "Duplicate Rows Removed",
        "Remaining Missing Values",
        "Invalid Usage Dates",
        "Invalid Unblended Cost Values"
    ],
    "Value": [
        original_rows,
        len(df),
        original_rows - len(df),
        int(df.isna().sum().sum()),
        int(df["lineItem/UsageStartDate"].isna().sum()),
        int(df["lineItem/UnblendedCost"].isna().sum())
    ]
})

report.to_csv(OUTPUT_DIR / "aws_cleaning_report.csv", index=False)

print("\nAWS CLEANING REPORT")
print(report.to_string(index=False))
print("\nCleaned dataset saved:", output_file)
