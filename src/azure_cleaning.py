
from pathlib import Path
import pandas as pd

RAW_FILE = Path("data/raw/azure/azure_billing_messy.csv")
OUTPUT_DIR = Path("data/processed_large/azure")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW_FILE, low_memory=False)

original_rows = len(df)

# Remove exact duplicate records
df = df.drop_duplicates().copy()

# Convert cost to numeric
df["PreTaxCost"] = pd.to_numeric(
    df["PreTaxCost"].astype(str).str.replace(",", "", regex=False),
    errors="coerce"
)

# Parse mixed date formats
df["Date"] = pd.to_datetime(
    df["Date"],
    errors="coerce",
    format="mixed",
    utc=True
)

# Clean text columns
text_columns = [
    "SubscriptionId",
    "MeterCategory",
    "ResourceLocation",
    "Tags"
]

for column in text_columns:
    df[column] = df[column].astype("string").str.strip()

# Save cleaned dataset
output_file = OUTPUT_DIR / "azure_cleaned.csv"
df.to_csv(output_file, index=False)

# Create cleaning report
report = pd.DataFrame({
    "Metric": [
        "Original Rows",
        "Rows After Removing Duplicates",
        "Duplicate Rows Removed",
        "Remaining Missing Values",
        "Invalid Dates",
        "Invalid Cost Values"
    ],
    "Value": [
        original_rows,
        len(df),
        original_rows - len(df),
        int(df.isna().sum().sum()),
        int(df["Date"].isna().sum()),
        int(df["PreTaxCost"].isna().sum())
    ]
})

report.to_csv(OUTPUT_DIR / "azure_cleaning_report.csv", index=False)

print("\nAZURE CLEANING REPORT")
print(report.to_string(index=False))
print("\nCleaned dataset saved:", output_file)
