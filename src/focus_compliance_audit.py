import duckdb
import pandas as pd
import json
from pathlib import Path

source = Path("data/processed_large/unified/focus_unified.parquet")
output = Path("data/processed_large/unified")

mandatory = [
    "BilledCost", "BillingAccountId", "BillingAccountName",
    "BillingCurrency", "BillingPeriodEnd", "BillingPeriodStart",
    "ChargeCategory", "ChargeClass", "ChargeDescription",
    "ChargePeriodEnd", "ChargePeriodStart", "ContractedCost",
    "EffectiveCost", "InvoiceIssuer", "ListCost",
    "PricingQuantity", "PricingUnit", "Provider",
    "Publisher", "ServiceCategory", "ServiceName"
]

null_policies = {
    "BillingAccountName": "Conditional: null only if provider does not support display names",
    "ChargeClass": "Conditional: null for non-corrections or current-period corrections",
    "ChargeDescription": "Should not be null; nulls are permitted",
}

con = duckdb.connect()
table = f"read_parquet('{source.as_posix()}')"

description = con.execute(
    f"DESCRIBE SELECT * FROM {table}"
).fetchdf()

available = {
    row["column_name"]: row["column_type"]
    for _, row in description.iterrows()
}

total_rows = con.execute(
    f"SELECT COUNT(*) FROM {table}"
).fetchone()[0]

results = []

for column in mandatory:
    if column not in available:
        results.append({
            "FOCUSColumn": column,
            "FeatureLevel": "Mandatory",
            "Present": False,
            "NullPolicy": null_policies.get(column, "Nulls not allowed"),
            "NullCount": None,
            "BlankCount": None,
            "Status": "MISSING_COLUMN"
        })
        continue

    dtype = available[column]

    blank_expr = (
        f"""COUNT(*) FILTER (
            WHERE TRIM(CAST("{column}" AS VARCHAR)) = ''
        )"""
        if dtype.upper().startswith(("VARCHAR", "STRING"))
        else "0"
    )

    null_count, blank_count = con.execute(f"""
        SELECT
            COUNT(*) FILTER (WHERE "{column}" IS NULL),
            {blank_expr}
        FROM {table}
    """).fetchone()

    if blank_count > 0:
        status = "BLANK_VALUE_ISSUE"
    elif null_count == 0:
        status = "PRESENT_VALID"
    elif column in ("BillingAccountName", "ChargeClass"):
        status = "CONDITIONAL_NULL_REVIEW"
    elif column == "ChargeDescription":
        status = "RECOMMENDED_VALUE_MISSING"
    else:
        status = "NULL_VIOLATION"

    results.append({
        "FOCUSColumn": column,
        "FeatureLevel": "Mandatory",
        "Present": True,
        "NullPolicy": null_policies.get(column, "Nulls not allowed"),
        "NullCount": null_count,
        "BlankCount": blank_count,
        "Status": status
    })

con.close()

df = pd.DataFrame(results)

output.mkdir(parents=True, exist_ok=True)

df.to_csv(output / "focus_compliance_audit.csv", index=False)

summary = {
    "specification": "FOCUS 1.0",
    "dataset_rows": total_rows,
    "dataset_columns": len(available),
    "mandatory_columns_checked": len(mandatory),
    "mandatory_columns_present": int(df["Present"].sum()),
    "mandatory_columns_missing": int((~df["Present"]).sum()),
    "null_violations": int((df["Status"] == "NULL_VIOLATION").sum()),
    "conditional_null_reviews": int(
        (df["Status"] == "CONDITIONAL_NULL_REVIEW").sum()
    ),
    "recommended_values_missing": int(
        (df["Status"] == "RECOMMENDED_VALUE_MISSING").sum()
    ),
    "blank_value_issues": int(
        (df["Status"] == "BLANK_VALUE_ISSUE").sum()
    ),
    "strict_compliance": False,
    "note": "Column-level preliminary audit. Full FOCUS conformance validation, semantic mapping and source reconciliation remain necessary."
}

(output / "focus_compliance_summary.json").write_text(
    json.dumps(summary, indent=4)
)

print("\nFOCUS 1.0 REFINED AUDIT")
print(df.to_string(index=False))
print("\nSUMMARY")
print(json.dumps(summary, indent=4))
