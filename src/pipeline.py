"""Run: python -m src.pipeline from the FinOpsFlow project root."""
from pathlib import Path
import json
from .ingestion import load_raw_data
from .cleaning import clean_frame
from .normalization import normalize_all
from .validation import assert_valid

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    raw = load_raw_data(RAW)
    cleaned = {name: clean_frame(df, name) for name, df in raw.items()}
    for name, df in cleaned.items():
        df.to_parquet(PROCESSED / f"{name}.parquet", index=False)
    focus = normalize_all(cleaned)
    report = assert_valid(focus)
    focus.to_parquet(PROCESSED / "focus_unified.parquet", index=False)
    (PROCESSED / "validation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Module 1 pipeline completed.")
    print(json.dumps(report, indent=2))
    print(f"Parquet outputs saved in: {PROCESSED}")

if __name__ == "__main__":
    main()
