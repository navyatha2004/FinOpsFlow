
from pathlib import Path
import pandas as pd

INPUT_FILE = Path("data/processed_large/unified/focus_unified.csv")
OUTPUT_FILE = Path("data/processed_large/unified/focus_unified.parquet")

df = pd.read_csv(INPUT_FILE, low_memory=False)

# Convert timestamps and numeric fields.
for column in ["ChargePeriodStart", "ChargePeriodEnd"]:
    df[column] = pd.to_datetime(
        df[column], errors="coerce", utc=True
    )

for column in ["BilledCost", "EffectiveCost", "ConsumedQuantity"]:
    df[column] = pd.to_numeric(df[column], errors="coerce")

# Export standardized data.
df.to_parquet(
    OUTPUT_FILE,
    engine="pyarrow",
    index=False,
    compression="snappy"
)

# Read back and verify the Parquet file.
verified = pd.read_parquet(OUTPUT_FILE)

print("\nPARQUET EXPORT COMPLETED")
print("CSV rows:", len(df))
print("Parquet rows:", len(verified))
print("Columns:", len(verified.columns))
print("Providers:", verified["ProviderName"].unique().tolist())
print("Row count matches:", len(df) == len(verified))
print("Output:", OUTPUT_FILE)
print("File size (MB):", round(OUTPUT_FILE.stat().st_size / (1024 * 1024), 2))

if len(df) != len(verified):
    raise ValueError("Parquet row count validation failed!")
