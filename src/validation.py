"""Basic quality checks for the normalized billing dataset."""
import pandas as pd

REQUIRED = ["ProviderName", "BillingCurrency", "ChargePeriodStart",
            "ChargePeriodEnd", "ChargeCategory", "BilledCost", "ServiceName"]

def validate_focus_subset(df: pd.DataFrame) -> dict:
    report = {
        "row_count": int(len(df)),
        "missing_required": {c: int(df[c].isna().sum()) for c in REQUIRED},
        "duplicate_rows": int(df.duplicated().sum()),
        "providers": sorted(df["ProviderName"].dropna().unique().tolist()),
        "currencies": sorted(df["BillingCurrency"].dropna().unique().tolist()),
        "negative_billed_cost_rows": int((pd.to_numeric(df["BilledCost"], errors="coerce") < 0).sum())
    }
    return report

def assert_valid(df: pd.DataFrame):
    report = validate_focus_subset(df)
    failures = {k:v for k,v in report["missing_required"].items() if v}
    if failures:
        raise ValueError(f"Required fields contain nulls: {failures}")
    if report["duplicate_rows"]:
        raise ValueError("Duplicate normalized rows found.")
    return report
