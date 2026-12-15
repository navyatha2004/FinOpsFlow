
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent

DATASETS = {
    "AWS": BASE_DIR / "data/raw/aws/aws_cur_messy.csv",
    "Azure": BASE_DIR / "data/raw/azure/azure_billing_messy.csv",
    "GCP": BASE_DIR / "data/raw/gcp/gcp_billing_messy.csv",
    "Telemetry": BASE_DIR / "data/raw/telemetry/daily_app_telemetry.csv"
}

def profile_dataset(name, path):

    print("\n" + "=" * 60)
    print(f"{name} DATASET PROFILE")
    print("=" * 60)

    if not path.exists():
        print(f"File not found: {path}")
        return None

    df = pd.read_csv(path, low_memory=False)

    print("Filename:", path.name)
    print("Total rows:", len(df))
    print("Total columns:", len(df.columns))

    print("\nColumn names:")
    print(df.columns.tolist())

    print("\nData types:")
    print(df.dtypes)

    print("\nMissing values:")
    print(df.isnull().sum())

    print("\nDuplicate rows:", df.duplicated().sum())

    print("\nFirst five records:")
    print(df.head())

    return {
        "Dataset": name,
        "Rows": len(df),
        "Columns": len(df.columns),
        "Missing Values": int(df.isnull().sum().sum()),
        "Duplicates": int(df.duplicated().sum())
    }


if __name__ == "__main__":

    results = []

    for name, path in DATASETS.items():
        result = profile_dataset(name, path)

        if result:
            results.append(result)

    report = pd.DataFrame(results)

    output_dir = BASE_DIR / "data/processed_large"
    output_dir.mkdir(parents=True, exist_ok=True)

    report.to_csv(
        output_dir / "dataset_profile_report.csv",
        index=False
    )

    print("\nFINAL DATASET SUMMARY")
    print(report.to_string(index=False))

    print("\nDataset profiling completed successfully.")
