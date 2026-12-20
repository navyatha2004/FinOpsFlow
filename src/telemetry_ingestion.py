
from pathlib import Path
import pandas as pd

RAW_FILE = Path("data/raw/telemetry/daily_app_telemetry.csv")
OUTPUT_DIR = Path("data/processed_large/telemetry")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_DIR / "telemetry_ingested.parquet"

def ingest_telemetry_data():
    if not RAW_FILE.exists():
        raise FileNotFoundError(
            f"Telemetry dataset not found: {RAW_FILE}"
        )

    df = pd.read_csv(RAW_FILE, low_memory=False)

    required_columns = [
        "event_date",
        "plan_tier",
        "daily_active_users",
        "api_calls",
        "storage_gb",
        "monthly_arpu_usd",
        "release_tag"
    ]

    missing_columns = [
        col for col in required_columns if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing telemetry columns: {missing_columns}"
        )

    df.to_parquet(OUTPUT_FILE, index=False)

    print("Telemetry ingestion completed successfully.")
    print(f"Rows ingested: {len(df)}")
    print(f"Columns ingested: {len(df.columns)}")
    print(f"Output file: {OUTPUT_FILE}")
    print(f"Output size: {OUTPUT_FILE.stat().st_size:,} bytes")

    return df

if __name__ == "__main__":
    ingest_telemetry_data()