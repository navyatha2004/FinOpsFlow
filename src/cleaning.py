"""Provider-neutral cleaning helpers. Raw files are never overwritten."""
import pandas as pd

def clean_frame(df: pd.DataFrame, provider: str) -> pd.DataFrame:
    out = df.copy()
    # Remove fully duplicated rows only. Do not fill missing resource identifiers.
    out = out.drop_duplicates().reset_index(drop=True)

    if provider == "aws":
        for c in ["bill/BillingPeriodStartDate", "lineItem/UsageStartDate", "lineItem/UsageEndDate"]:
            out[c] = pd.to_datetime(out[c], errors="coerce", utc=True)
        for c in ["lineItem/UsageAmount", "pricing/publicOnDemandRate", "lineItem/UnblendedCost"]:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    elif provider == "azure":
        out["UsageDate"] = pd.to_datetime(out["UsageDate"], errors="coerce", utc=True)
        for c in ["Quantity", "EffectivePrice", "CostInBillingCurrency"]:
            out[c] = pd.to_numeric(out[c], errors="coerce")
        # Tags are JSON text in the raw export. Keep malformed/missing tags as empty objects.
        import json
        def parse_tags(value):
            if pd.isna(value) or not str(value).strip():
                return {}
            try:
                parsed = json.loads(value)
                return parsed if isinstance(parsed, dict) else {}
            except (ValueError, TypeError):
                return {}
        out["Tags"] = out["Tags"].apply(parse_tags)
    elif provider == "gcp":
        for c in ["usage_start_time", "usage_end_time", "export_time"]:
            out[c] = pd.to_datetime(out[c], errors="coerce", utc=True)
        for c in ["usage.amount", "cost.amount"]:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    else:
        raise ValueError(f"Unknown provider: {provider}")

    return out

def read_any(path):
    """Demonstrates CSV and Parquet reading for later pipeline stages."""
    from .ingestion import read_table
    return read_table(path)
