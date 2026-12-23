
from pathlib import Path
import pandas as pd

BASE_DIR = Path("data/processed_large")
OUTPUT_DIR = BASE_DIR / "unified"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

INPUT_FILES = {
    "AWS": BASE_DIR / "aws" / "aws_focus_mapped.csv",
    "Azure": BASE_DIR / "azure" / "azure_focus_mapped.csv",
    "GCP": BASE_DIR / "gcp" / "gcp_focus_mapped.csv"
}

datasets = []

for provider, file_path in INPUT_FILES.items():
    if not file_path.exists():
        raise FileNotFoundError(f"Missing input file: {file_path}")

    df = pd.read_csv(file_path, low_memory=False)

    # Preserve the original provider field and add a source identifier.
    df["SourceCloud"] = provider

    datasets.append(df)

    print(f"{provider}: {len(df)} rows loaded")

# Align columns automatically, retaining GCP-specific ProjectId.
unified = pd.concat(datasets, ignore_index=True, sort=False)

# Keep provider and source information in the output.
output_file = OUTPUT_DIR / "focus_unified.csv"
unified.to_csv(output_file, index=False)

# Generate provider-level summary.
provider_summary = (
    unified.groupby("SourceCloud")
    .agg(
        RowCount=("SourceCloud", "size"),
        MissingBillingCurrency=("BillingCurrency", lambda x: x.isna().sum()),
        MissingBilledCost=("BilledCost", lambda x: x.isna().sum())
    )
    .reset_index()
)

summary_file = OUTPUT_DIR / "focus_unified_summary.csv"
provider_summary.to_csv(summary_file, index=False)

print("\nUNIFIED MULTI-CLOUD DATASET CREATED")
print("Total rows:", len(unified))
print("Total columns:", len(unified.columns))
print("Providers:", unified["ProviderName"].unique().tolist())
print("\nProvider summary:")
print(provider_summary.to_string(index=False))
print("\nOutput:", output_file)
print("Summary:", summary_file)
