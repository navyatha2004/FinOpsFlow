
from pathlib import Path
import pandas as pd

BASE = Path("data/processed_large")

FILES = {
    "AWS mapped": BASE / "aws/aws_focus_mapped.csv",
    "Azure mapped": BASE / "azure/azure_focus_mapped.csv",
    "GCP mapped": BASE / "gcp/gcp_focus_mapped.csv",
    "Unified CSV": BASE / "unified/focus_unified.csv",
    "Unified Parquet": BASE / "unified/focus_unified.parquet",
    "Data dictionary": BASE / "unified/focus_data_dictionary.csv"
}

print("\nFINAL FOCUS PIPELINE VALIDATION")

for name, path in FILES.items():
    if not path.exists():
        raise FileNotFoundError(f"Missing {name}: {path}")
    print(f"PASS: {name} exists ({path.stat().st_size:,} bytes)")

csv = pd.read_csv(FILES["Unified CSV"], low_memory=False)
parquet = pd.read_parquet(FILES["Unified Parquet"])
dictionary = pd.read_csv(FILES["Data dictionary"])

expected_rows = 119871 + 119998 + 119998

checks = {
    "Expected unified row count": len(csv) == expected_rows,
    "CSV and Parquet row counts match": len(csv) == len(parquet),
    "Expected 19 unified columns": len(csv.columns) == 19,
    "All three providers present": set(csv["ProviderName"].dropna().unique()) == {
        "Amazon Web Services",
        "Microsoft Azure",
        "Google Cloud"
    },
    "All source cloud labels present": set(csv["SourceCloud"].dropna().unique()) == {
        "AWS", "Azure", "GCP"
    },
    "Dictionary documents all columns": set(csv.columns) == set(dictionary["FieldName"])
}

print("\nVALIDATION CHECKS")

for name, passed in checks.items():
    print(f"{'PASS' if passed else 'FAIL'}: {name}")

if not all(checks.values()):
    raise ValueError("One or more final pipeline checks failed.")

summary = (
    csv.groupby("SourceCloud")
    .size()
    .reset_index(name="Rows")
)

print("\nPROVIDER ROW COUNTS")
print(summary.to_string(index=False))

print("\nFINAL RESULT: ALL CHECKS PASSED")
