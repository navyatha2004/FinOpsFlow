"""Validate the FOCUS 1.3 output and compare AWS EC2 with Azure VM schema."""

import csv
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "finopsflow.duckdb"
OUT_PATH = ROOT / "data" / "processed" / "focus_vm_normalization_audit.csv"
RELATION = "finopsflow.finopsflow.focus_cost"
NON_NULL_REQUIRED = [
    "BilledCost", "BillingAccountId", "BillingCurrency", "BillingPeriodEnd",
    "BillingPeriodStart", "ChargeCategory", "ChargePeriodEnd", "ChargePeriodStart",
    "ContractedCost", "EffectiveCost", "InvoiceIssuerName", "ListCost", "Provider",
    "Publisher", "ServiceCategory", "ServiceName", "ServiceProviderName",
]
REQUIRED_COLUMNS = NON_NULL_REQUIRED + [
    "BillingAccountName", "ChargeClass", "ChargeDescription", "PricingQuantity", "PricingUnit",
    "ResourceId", "ResourceName", "ResourceType", "SubAccountId", "SubAccountName", "Tags",
]
SERVICE_CATEGORIES = {
    "AI and Machine Learning", "Analytics", "Business Applications", "Compute",
    "Databases", "Developer Tools", "Multicloud", "Identity", "Integration",
    "Internet of Things", "Management and Governance", "Media", "Migration",
    "Mobile", "Networking", "Security", "Storage",
}


def main():
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}. Run ingestion and dbt first.")

    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        try:
            columns = con.execute(f"DESCRIBE {RELATION}").fetchall()
        except duckdb.CatalogException as exc:
            raise RuntimeError(
                "FOCUS dbt model is missing. Run: dbt build --project-dir dbt --profiles-dir dbt"
            ) from exc

        schema = {column[0]: column[1] for column in columns}
        missing = sorted(set(REQUIRED_COLUMNS) - set(schema))
        if missing:
            raise RuntimeError(f"FOCUS 1.3 required columns missing: {missing}")

        null_counts = con.execute(
            "SELECT " + ", ".join(
                f"count(*) FILTER (WHERE \"{name}\" IS NULL)" for name in NON_NULL_REQUIRED
            ) + f" FROM {RELATION}"
        ).fetchone()
        bad_nulls = {
            name: count for name, count in zip(NON_NULL_REQUIRED, null_counts) if count
        }
        if bad_nulls:
            raise RuntimeError(f"FOCUS mandatory fields contain nulls: {bad_nulls}")

        invalid_categories = con.execute(
            f"SELECT DISTINCT ServiceCategory FROM {RELATION} "
            "WHERE ServiceCategory NOT IN (" + ", ".join("?" for _ in SERVICE_CATEGORIES) + ")",
            sorted(SERVICE_CATEGORIES),
        ).fetchall()
        if invalid_categories:
            raise RuntimeError(f"Invalid FOCUS ServiceCategory values: {invalid_categories}")

        bad_periods = con.execute(f"""
            SELECT count(*) FROM {RELATION}
            WHERE ChargePeriodEnd <= ChargePeriodStart
               OR BillingPeriodEnd <= BillingPeriodStart
               OR ChargePeriodStart < BillingPeriodStart
               OR ChargePeriodStart >= BillingPeriodEnd
        """).fetchone()[0]
        if bad_periods:
            raise RuntimeError(f"Invalid charge or billing periods: {bad_periods} rows")

        bad_credit_costs = con.execute(f"""
            SELECT count(*) FROM {RELATION}
            WHERE ChargeCategory = 'Credit' AND EffectiveCost <> BilledCost
        """).fetchone()[0]
        if bad_credit_costs:
            raise RuntimeError(f"FOCUS Credit EffectiveCost rule failed: {bad_credit_costs} rows")

        bad_resource_rows = con.execute(f"""
            SELECT count(*) FROM {RELATION}
            WHERE (ResourceId IS NULL AND (ResourceName IS NOT NULL OR ResourceType IS NOT NULL))
               OR (ResourceId IS NOT NULL AND (ResourceName IS NULL OR ResourceType IS NULL))
        """).fetchone()[0]
        if bad_resource_rows:
            raise RuntimeError(f"FOCUS resource ID/name/type consistency failed: {bad_resource_rows} rows")

        aws_row = con.execute(f"""
            SELECT * FROM {RELATION}
            WHERE Provider = 'Amazon Web Services' AND ServiceName = 'AmazonEC2'
            ORDER BY ChargePeriodStart LIMIT 1
        """).fetchone()
        azure_row = con.execute(f"""
            SELECT * FROM {RELATION}
            WHERE Provider = 'Microsoft Azure' AND ServiceName = 'Virtual Machines'
            ORDER BY ChargePeriodStart LIMIT 1
        """).fetchone()
        if aws_row is None or azure_row is None:
            raise RuntimeError("Audit needs at least one AWS EC2 row and one Azure VM row")

        fields = [item[0] for item in con.description]
        aws_schema = {
            column[0]: column[1]
            for column in con.execute(
                f"DESCRIBE SELECT * FROM {RELATION} WHERE Provider = 'Amazon Web Services' AND ServiceName = 'AmazonEC2'"
            ).fetchall()
        }
        azure_schema = {
            column[0]: column[1]
            for column in con.execute(
                f"DESCRIBE SELECT * FROM {RELATION} WHERE Provider = 'Microsoft Azure' AND ServiceName = 'Virtual Machines'"
            ).fetchall()
        }
        if aws_schema != azure_schema:
            raise RuntimeError("AWS EC2 and Azure VM output schemas do not match")
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        with OUT_PATH.open("w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(("focus_column", "duckdb_type", "aws_ec2_sample", "azure_vm_sample", "same_type"))
            for name, aws_value, azure_value in zip(fields, aws_row, azure_row):
                same_type = aws_schema[name] == azure_schema[name]
                writer.writerow((name, schema[name], aws_value, azure_value, same_type))

        if aws_row[fields.index("ResourceType")] != "Virtual Machine":
            raise RuntimeError("AWS EC2 resource type did not normalize to Virtual Machine")
        if azure_row[fields.index("ResourceType")] != "Virtual Machine":
            raise RuntimeError("Azure VM resource type did not normalize to Virtual Machine")
        if aws_row[fields.index("ServiceCategory")] != "Compute":
            raise RuntimeError("AWS EC2 did not normalize to ServiceCategory=Compute")
        if azure_row[fields.index("ServiceCategory")] != "Compute":
            raise RuntimeError("Azure VM did not normalize to ServiceCategory=Compute")

        count = con.execute(f"SELECT count(*) FROM {RELATION}").fetchone()[0]

    print(f"FOCUS 1.3 checks passed for {count:,} AWS/Azure rows")
    print(f"AWS EC2 and Azure VM share {len(fields)} columns and DuckDB types")
    print(f"Audit detail: {OUT_PATH}")


if __name__ == "__main__":
    main()
