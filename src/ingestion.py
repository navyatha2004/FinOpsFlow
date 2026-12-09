"""Read cloud billing inputs from CSV or Parquet."""
from pathlib import Path
import pandas as pd

def read_table(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix in {".parquet", ".pq"}:
        return pd.read_parquet(path)
    raise ValueError(f"Unsupported file type: {path.suffix}. Use CSV or Parquet.")

def load_raw_data(raw_dir: str | Path) -> dict[str, pd.DataFrame]:
    raw_dir = Path(raw_dir)
    files = {
        "aws": raw_dir / "aws_raw.csv",
        "azure": raw_dir / "azure_raw.csv",
        "gcp": raw_dir / "gcp_raw.csv",
    }
    missing = [str(p) for p in files.values() if not p.exists()]
    if missing:
        raise FileNotFoundError("Missing expected raw files: " + ", ".join(missing))
    return {provider: read_table(path) for provider, path in files.items()}
