"""Export the dbt-built FOCUS 1.3 Cost and Usage model to CSV and Parquet."""

from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "finopsflow.duckdb"
OUT_DIR = ROOT / "data" / "processed"
FOCUS_RELATION = 'finopsflow.finopsflow.focus_cost'
FOCUS_COLUMNS = [
    "BilledCost", "BillingAccountId", "BillingAccountName", "BillingCurrency",
    "BillingPeriodEnd", "BillingPeriodStart", "ChargeCategory", "ChargeClass",
    "ChargeDescription", "ChargePeriodEnd", "ChargePeriodStart", "ContractedCost",
    "EffectiveCost", "HostProviderName", "InvoiceIssuerName", "ListCost",
    "PricingQuantity", "PricingUnit", "Provider", "Publisher", "RegionId",
    "RegionName", "ResourceId", "ResourceName", "ResourceType", "ServiceCategory",
    "ServiceName", "ServiceProviderName", "SubAccountId", "SubAccountName", "Tags",
]
TIMESTAMP_COLUMNS = {"BillingPeriodEnd", "BillingPeriodStart", "ChargePeriodEnd", "ChargePeriodStart"}


def main():
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}. Run ingestion and dbt first.")

    csv_path = OUT_DIR / "focus_cost.csv"
    parquet_path = OUT_DIR / "focus_cost.parquet"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    csv_projection = ",\n            ".join(
        f"strftime({column} AT TIME ZONE 'UTC', '%Y-%m-%dT%H:%M:%SZ') AS {column}"
        if column in TIMESTAMP_COLUMNS else column
        for column in FOCUS_COLUMNS
    )
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        # Keep export usable on laptops with limited RAM. DuckDB streams COPY
        # output; limiting worker memory avoids oversized parallel buffers.
        con.execute("SET memory_limit='1GB'")
        con.execute("SET threads=1")
        try:
            con.execute(f"SELECT 1 FROM {FOCUS_RELATION} LIMIT 0")
        except duckdb.CatalogException as exc:
            raise RuntimeError(
                "FOCUS dbt model is missing. Run: dbt build --project-dir dbt --profiles-dir dbt"
            ) from exc
        con.execute(
            f"COPY (SELECT {csv_projection} FROM {FOCUS_RELATION}) TO '{csv_path.as_posix()}' "
            "(HEADER, DELIMITER ',')"
        )
        con.execute(
            f"COPY (SELECT * FROM {FOCUS_RELATION}) TO '{parquet_path.as_posix()}' "
            "(FORMAT PARQUET, COMPRESSION ZSTD)"
        )
    print(f"FOCUS CSV: {csv_path}")
    print(f"FOCUS Parquet: {parquet_path}")


if __name__ == "__main__":
    main()
