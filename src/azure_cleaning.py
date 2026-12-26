
from pathlib import Path
import pandas as pd

RAW_FILE = Path("data/raw/azure/azure_billing_messy.csv")
OUTPUT_DIR = Path("data/processed_large/azure")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_DIR / "azure_cleaned.csv"
REPORT_FILE = OUTPUT_DIR / "azure_cleaning_report.csv"


def clean_azure_data():

    if not RAW_FILE.exists():
        raise FileNotFoundError(
            f"Azure raw dataset not found: {RAW_FILE}"
        )

    # Read raw Azure billing data
    df = pd.read_csv(RAW_FILE, low_memory=False)

    original_rows = len(df)

    # Remove exact duplicate records
    df = df.drop_duplicates().copy()

    duplicate_rows_removed = original_rows - len(df)

    # Clean cost values before numeric conversion
    cleaned_cost = (
        df["PreTaxCost"]
        .astype("string")
        .str.replace("$", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.strip()
    )

    # Convert cost values to numeric
    df["PreTaxCost"] = pd.to_numeric(
        cleaned_cost,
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
        df[column] = (
            df[column]
            .astype("string")
            .str.strip()
        )

    # Save cleaned dataset
    df.to_csv(OUTPUT_FILE, index=False)

    # Create cleaning report
    report = pd.DataFrame({
        "Metric": [
            "Original Rows",
            "Rows After Removing Duplicates",
            "Duplicate Rows Removed",
            "Remaining Missing Values",
            "Invalid Dates",
            "Invalid Cost Values",
            "Total Valid PreTaxCost"
        ],
        "Value": [
            original_rows,
            len(df),
            duplicate_rows_removed,
            int(df.isna().sum().sum()),
            int(df["Date"].isna().sum()),
            int(df["PreTaxCost"].isna().sum()),
            round(df["PreTaxCost"].sum(), 2)
        ]
    })

    report.to_csv(REPORT_FILE, index=False)

    print("\nAZURE CLEANING REPORT")
    print("=" * 45)
    print(report.to_string(index=False))

    print("\nCleaned dataset saved:", OUTPUT_FILE)
    print("Cleaning report saved:", REPORT_FILE)

    return df


if __name__ == "__main__":
    clean_azure_data()
