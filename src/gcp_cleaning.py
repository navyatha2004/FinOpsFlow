
from pathlib import Path
import pandas as pd

RAW_FILE = Path("data/raw/gcp/gcp_billing_messy.csv")
OUTPUT_DIR = Path("data/processed_large/gcp")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW_FILE, low_memory=False)

original_rows = len(df)

# Remove exact duplicate records
df = df.drop_duplicates().copy()

# Clean currency prefixes and convert cost to numeric
df["cost"] = (
    df["cost"]
    .astype("string")
    .str.replace("USD", "", regex=False)
    .str.replace(",", "", regex=False)
    .str.strip()
)

df["cost"] = pd.to_numeric(df["cost"], errors="coerce")

df["credits_amount"] = (
    df["credits_amount"]
    .astype("string")
    .str.replace("USD", "", regex=False)
    .str.replace(",", "", regex=False)
    .str.strip()
)

df["credits_amount"] = pd.to_numeric(
    df["credits_amount"], errors="coerce"
)

# Parse usage timestamp
df["usage_start_time"] = pd.to_datetime(
    df["usage_start_time"],
    errors="coerce",
    format="mixed",
    utc=True
)

# Clean text columns
text_columns = [
    "project_id",
    "service_description",
    "location_region",
    "labels"
]

for column in text_columns:
    df[column] = df[column].astype("string").str.strip()

# Save cleaned dataset
output_file = OUTPUT_DIR / "gcp_cleaned.csv"
df.to_csv(output_file, index=False)

# Generate cleaning report
report = pd.DataFrame({
    "Metric": [
        "Original Rows",
        "Rows After Removing Duplicates",
        "Duplicate Rows Removed",
        "Remaining Missing Values",
        "Invalid Usage Timestamps",
        "Invalid Cost Values",
        "Invalid Credits Values"
    ],
    "Value": [
        original_rows,
        len(df),
        original_rows - len(df),
        int(df.isna().sum().sum()),
        int(df["usage_start_time"].isna().sum()),
        int(df["cost"].isna().sum()),
        int(df["credits_amount"].isna().sum())
    ]
})

report.to_csv(OUTPUT_DIR / "gcp_cleaning_report.csv", index=False)

print("\nGCP CLEANING REPORT")
print(report.to_string(index=False))
print("\nCleaned dataset saved:", output_file)
