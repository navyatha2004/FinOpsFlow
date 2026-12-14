"""Stream messy cloud billing CSVs into normalized Parquet and DuckDB."""

import json
import os
import re
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


def parse_num(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return 0.0
    value = str(val).strip()
    if not value or value.lower() in {"nan", "none", "null"}:
        return 0.0
    value = re.sub(r"^(USD|\$)+\s*", "", value, flags=re.I).replace(",", "").strip()
    try:
        return float(value)
    except ValueError:
        return 0.0


def parse_date_col(series):
    return pd.to_datetime(series, format="mixed", utc=True, errors="coerce").dt.strftime("%Y-%m-%d")


def extract_az_tier(tags):
    if not tags or not str(tags).strip().startswith("{"):
        return "Untagged"
    try:
        values = json.loads(tags)
        tier = str(values.get("PlanTier") or values.get("plan_tier") or "").strip().title()
        return tier or "Untagged"
    except (TypeError, ValueError):
        return "Untagged"


def extract_gcp_tier(labels):
    value = str(labels or "").strip()
    if value.startswith("["):
        try:
            for item in json.loads(value):
                if str(item.get("key", "")).lower() in {"plantier", "plan_tier", "tier"}:
                    tier = str(item.get("value", "")).strip().title()
                    if tier:
                        return tier
        except (TypeError, ValueError):
            pass
    for part in value.split(","):
        if "plan_tier=" in part:
            return part.split("=", 1)[1].strip().title()
    return "Untagged"


def normalize_aws(aws):
    return pd.DataFrame({
        "provider": "AWS",
        "account_id": aws["lineItem/UsageAccountId"].fillna("").astype(str).str.strip(),
        "usage_date": parse_date_col(aws["lineItem/UsageStartDate"]),
        "service": aws["lineItem/ProductCode"].fillna("").astype(str).str.strip(),
        "region": aws["product/region"].fillna("").astype(str).str.strip(),
        "env": (
            aws["resourceTags/user:Environment"].fillna("").astype(str)
            .str.strip().str.lower().replace({"production": "prod"})
        ),
        "plan_tier": (
            aws["resourceTags/user:PlanTier"].fillna("").astype(str)
            .str.strip().str.title()
            .replace({"": "Untagged", "Nan": "Untagged", "None": "Untagged"})
        ),
        "effective_cost": aws["reservation/EffectiveCost"].apply(parse_num),
        "unblended_cost": aws["lineItem/UnblendedCost"].apply(parse_num),
    })


def normalize_azure(azure):
    cost = azure["PreTaxCost"].apply(parse_num)
    return pd.DataFrame({
        "provider": "Azure",
        "account_id": azure["SubscriptionId"].fillna("").astype(str).str.strip(),
        "usage_date": parse_date_col(azure["Date"]),
        "service": azure["MeterCategory"].fillna("").astype(str).str.strip(),
        "region": azure["ResourceLocation"].fillna("").astype(str).str.strip(),
        "env": "prod",
        "plan_tier": azure["Tags"].fillna("").apply(extract_az_tier),
        "effective_cost": cost,
        "unblended_cost": cost,
    })


def normalize_gcp(gcp):
    cost = gcp["cost"].apply(parse_num)
    credits = gcp["credits_amount"].apply(parse_num)
    return pd.DataFrame({
        "provider": "GCP",
        "account_id": gcp["project_id"].fillna("").astype(str).str.strip(),
        "usage_date": parse_date_col(gcp["usage_start_time"]),
        "service": gcp["service_description"].fillna("").astype(str).str.strip(),
        "region": gcp["location_region"].fillna("").astype(str).str.strip(),
        "env": "prod",
        "plan_tier": gcp["labels"].apply(extract_gcp_tier),
        "effective_cost": (cost + credits).round(6),
        "unblended_cost": cost.round(6),
    })


PROVIDERS = [
    ("aws", "aws_cur_messy.csv", "aws_costs.parquet", normalize_aws),
    ("azure", "azure_billing_messy.csv", "azure_costs.parquet", normalize_azure),
    ("gcp", "gcp_billing_messy.csv", "gcp_costs.parquet", normalize_gcp),
]


def clean_and_load(
    raw_dir="data/raw",
    db_path="data/processed/finopsflow.duckdb",
    processed_dir="data/processed",
    chunk_size=100_000,
):
    processed_root = Path(processed_dir)
    processed_root.mkdir(parents=True, exist_ok=True)
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    telemetry_path = Path(raw_dir) / "telemetry" / "daily_app_telemetry.csv"
    telemetry = pd.read_csv(telemetry_path, dtype=str)
    telemetry["event_date"] = parse_date_col(telemetry["event_date"])
    telemetry["plan_tier"] = telemetry["plan_tier"].str.strip().str.title()
    telemetry["daily_active_users"] = telemetry["daily_active_users"].apply(parse_num).astype("int64")
    telemetry["api_calls"] = telemetry["api_calls"].apply(parse_num).astype("int64")
    telemetry["storage_gb"] = telemetry["storage_gb"].apply(parse_num)
    telemetry["monthly_arpu_usd"] = telemetry["monthly_arpu_usd"].apply(parse_num)
    telemetry["release_tag"] = telemetry["release_tag"].str.strip()

    telemetry_output = processed_root / "telemetry"
    telemetry_output.mkdir(parents=True, exist_ok=True)
    telemetry.to_parquet(telemetry_output / "daily_app_telemetry.parquet", index=False)

    con = duckdb.connect(db_path)
    con.register("tel_df", telemetry)
    con.execute("CREATE OR REPLACE TABLE raw_telemetry AS SELECT * FROM tel_df")
    con.unregister("tel_df")
    con.execute("DROP TABLE IF EXISTS fact_cloud_cost")

    for provider, filename, parquet_name, normalizer in PROVIDERS:
        input_path = Path(raw_dir) / provider / filename
        output_dir = processed_root / provider
        output_dir.mkdir(parents=True, exist_ok=True)
        parquet_path = output_dir / parquet_name
        writer = None
        output_schema = None
        rows_written = 0
        try:
            for raw_chunk in pd.read_csv(input_path, dtype=str, chunksize=chunk_size):
                cleaned = normalizer(raw_chunk)
                table = pa.Table.from_pandas(cleaned, preserve_index=False)
                if writer is None:
                    output_schema = table.schema
                    writer = pq.ParquetWriter(parquet_path, table.schema, compression="zstd")
                elif table.schema != output_schema:
                    table = table.cast(output_schema)
                writer.write_table(table)

                con.register("cost_chunk", cleaned)
                if rows_written == 0 and provider == "aws":
                    con.execute("CREATE TABLE fact_cloud_cost AS SELECT * FROM cost_chunk")
                else:
                    con.execute("INSERT INTO fact_cloud_cost BY NAME SELECT * FROM cost_chunk")
                con.unregister("cost_chunk")
                rows_written += len(cleaned)
        finally:
            if writer is not None:
                writer.close()
        if rows_written == 0:
            raise ValueError(f"No billing rows found in {input_path}")
        print(f"Loaded {provider}: {rows_written:,} rows -> {parquet_path}")

    con.execute("""
        CREATE OR REPLACE VIEW v_daily_unit_economics AS
        WITH daily_spend AS (
            SELECT usage_date, ROUND(SUM(effective_cost), 2) AS total_effective_cost
            FROM fact_cloud_cost
            GROUP BY 1
        ),
        daily_users AS (
            SELECT
                event_date AS usage_date,
                MAX(release_tag) AS release_tag,
                SUM(daily_active_users) AS total_dau,
                SUM(api_calls) AS total_api_calls
            FROM raw_telemetry
            GROUP BY 1
        )
        SELECT
            d.usage_date,
            u.release_tag,
            d.total_effective_cost,
            u.total_dau,
            u.total_api_calls,
            ROUND(d.total_effective_cost / NULLIF(u.total_dau, 0), 4) AS cost_per_dau_usd
        FROM daily_spend d
        JOIN daily_users u USING (usage_date)
        ORDER BY 1
    """)
    print("Loaded into DuckDB:", db_path)
    print(con.execute(
        "SELECT * FROM v_daily_unit_economics "
        "WHERE usage_date BETWEEN '2026-11-07' AND '2026-11-13'"
    ).df())
    con.close()


if __name__ == "__main__":
    clean_and_load()
