
from pathlib import Path
import pandas as pd

RAW_FILE = Path("data/raw/gcp/gcp_billing_messy.csv")
OUTPUT_DIR = Path("data/processed_large/gcp")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_DIR / "gcp_ingested.parquet"

def ingest_gcp_data():
    if not RAW_FILE.exists():
        raise FileNotFoundError(f"GCP dataset not found: {RAW_FILE}")

    df = pd.read_csv(RAW_FILE, low_memory=False)

    required_columns = [
        "project_id",
        "service_description",
        "usage_start_time",
        "location_region",
        "cost",
        "credits_amount",
        "labels"
    ]

    missing_columns = [
        col for col in required_columns if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(f"Missing GCP columns: {missing_columns}")

    df.to_parquet(OUTPUT_FILE, index=False)

    print("GCP ingestion completed successfully.")
    print(f"Rows ingested: {len(df)}")
    print(f"Columns ingested: {len(df.columns)}")
    print(f"Output file: {OUTPUT_FILE}")
    print(f"Output size: {OUTPUT_FILE.stat().st_size:,} bytes")

    return df

if __name__ == "__main__":
    ingest_gcp_data()
