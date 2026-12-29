import argparse
import json
import os
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import duckdb
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler


def detect_resource_cost_anomalies(
    con,
    out_dir,
    contamination=0.05,
    min_history=14,
):
    # Aggregate and fit with bounded DuckDB memory/parallelism. The result has
    # only resource-day rows, but large source tables can otherwise spawn
    # parallel hash buffers that exceed laptop memory.
    con.execute("SET memory_limit='1GB'")
    con.execute("SET threads=1")
    resource_rows = con.execute("""
        SELECT
            CAST(usage_date AS DATE) AS usage_date,
            provider,
            account_id,
            service,
            region,
            SUM(effective_cost) AS daily_cost
        FROM fact_cloud_cost
        GROUP BY 1, 2, 3, 4, 5
        ORDER BY 1, 2, 3, 4, 5
    """).df()

    if resource_rows.empty:
        raise ValueError("fact_cloud_cost contains no rows to scan")

    resource_rows["usage_date"] = pd.to_datetime(resource_rows["usage_date"])
    resource_rows["resource_key"] = (
        resource_rows["provider"].astype(str)
        + "|"
        + resource_rows["account_id"].astype(str)
        + "|"
        + resource_rows["service"].astype(str)
        + "|"
        + resource_rows["region"].astype(str)
    )
    resource_rows["resource_label"] = (
        resource_rows["provider"].astype(str)
        + "/"
        + resource_rows["account_id"].astype(str)
        + "/"
        + resource_rows["service"].astype(str)
        + "/"
        + resource_rows["region"].astype(str)
    )

    resource_rows = resource_rows.sort_values(
        ["resource_key", "usage_date"]
    )
    resource_rows["observation_count"] = resource_rows.groupby(
        "resource_key"
    )["usage_date"].transform("size")
    resource_rows = resource_rows[
        resource_rows["observation_count"] >= min_history
    ].copy()
    if resource_rows.empty:
        raise ValueError(
            f"No resource has at least {min_history} daily spend observations"
        )

    grouped_cost = resource_rows.groupby("resource_key", sort=False)["daily_cost"]
    resource_rows["prior_day_cost"] = grouped_cost.shift(1)
    resource_rows["rolling_7d_cost"] = grouped_cost.transform(
        lambda values: values.shift(1).rolling(7).mean()
    )
    resource_rows["rolling_7d_std"] = grouped_cost.transform(
        lambda values: values.shift(1).rolling(7).std()
    )
    resource_rows["cost_change_pct"] = (
        (resource_rows["daily_cost"] - resource_rows["prior_day_cost"])
        / resource_rows["prior_day_cost"].replace(0, np.nan)
    )
    resource_rows["pct_vs_rolling_7d"] = (
        (resource_rows["daily_cost"] - resource_rows["rolling_7d_cost"])
        / resource_rows["rolling_7d_cost"].replace(0, np.nan)
    )
    resource_rows["day_of_week"] = resource_rows["usage_date"].dt.dayofweek
    resource_mean = grouped_cost.transform("mean")
    resource_std = grouped_cost.transform("std").replace(0, np.nan)
    resource_rows["daily_cost_z"] = (
        (resource_rows["daily_cost"] - resource_mean) / resource_std
    )
    resource_rows["prior_day_cost_z"] = (
        (resource_rows["prior_day_cost"] - resource_mean) / resource_std
    )
    resource_rows["rolling_7d_cost_z"] = (
        (resource_rows["rolling_7d_cost"] - resource_mean) / resource_std
    )

    feature_columns = [
        "daily_cost_z",
        "prior_day_cost_z",
        "rolling_7d_cost_z",
        "cost_change_pct",
        "pct_vs_rolling_7d",
        "day_of_week",
    ]
    feature_rows = resource_rows[feature_columns].replace(
        [np.inf, -np.inf], np.nan
    ).fillna(0.0)
    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(feature_rows)
    model = IsolationForest(
        n_estimators=200,
        contamination=contamination,
        random_state=42,
        n_jobs=-1,
    )
    predictions = model.fit_predict(scaled_features)
    resource_rows["anomaly"] = predictions == -1
    resource_rows["anomaly_score"] = -model.decision_function(scaled_features)

    anomalies = resource_rows
    anomalies["usage_date"] = anomalies["usage_date"].dt.strftime("%Y-%m-%d")
    anomalies["anomaly_status"] = np.where(
        anomalies["anomaly"], "ANOMALY", "NORMAL"
    )
    output_columns = [
        "usage_date",
        "resource_key",
        "resource_label",
        "provider",
        "account_id",
        "service",
        "region",
        "daily_cost",
        "prior_day_cost",
        "rolling_7d_cost",
        "pct_vs_rolling_7d",
        "anomaly_score",
        "anomaly_status",
    ]
    anomalies = anomalies[output_columns].sort_values(
        ["usage_date", "resource_key"]
    )
    output_path = os.path.join(out_dir, "resource_cost_anomalies.csv")
    anomalies.to_csv(output_path, index=False)
    return anomalies


def trigger_webhook(webhook_url, anomalies):
    latest_date = anomalies["usage_date"].max()
    latest_anomalies = anomalies[
        (anomalies["usage_date"] == latest_date)
        & (anomalies["anomaly_status"] == "ANOMALY")
    ]
    if latest_anomalies.empty:
        print(f"No latest-day resource anomalies for {latest_date}; webhook not sent")
        return

    serializable_anomalies = latest_anomalies.where(
        pd.notna(latest_anomalies), None
    ).to_dict(orient="records")
    payload = {
        "event": "finopsflow.cost_anomaly",
        "detected_at": datetime.now(timezone.utc).isoformat(),
        "usage_date": latest_date,
        "anomaly_count": len(latest_anomalies),
        "anomalies": serializable_anomalies,
    }
    request = Request(
        webhook_url,
        data=json.dumps(payload, default=str).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            status = response.status
            if status < 200 or status >= 300:
                raise RuntimeError(f"Webhook returned HTTP {status}")
    except HTTPError as error:
        raise RuntimeError(
            f"Webhook returned HTTP {error.code}: {error.reason}"
        ) from error
    except URLError as error:
        raise RuntimeError(f"Webhook request failed: {error.reason}") from error

    print(
        f"Webhook sent for {len(latest_anomalies)} anomaly(s) "
        f"on {latest_date}"
    )


def run_anomaly_detection(
    db_path="data/processed/finopsflow.duckdb",
    out_dir="data/processed",
    webhook_url=None,
    contamination=0.05,
    min_history=14,
):
    os.makedirs(out_dir, exist_ok=True)
    con = duckdb.connect(db_path)

    # 1. Allocate Untagged / Shared costs proportionally by daily tagged tier spend
    con.execute("""
        CREATE OR REPLACE TABLE fact_allocated_tier_cost AS
        WITH daily_tier_spend AS (
            SELECT
                usage_date,
                CASE LOWER(TRIM(plan_tier))
                    WHEN 'enterprise' THEN 'Enterprise'
                    WHEN 'pro' THEN 'Pro'
                    WHEN 'free' THEN 'Free'
                    ELSE 'Untagged'
                END AS tier_bucket,
                SUM(effective_cost) AS raw_cost
            FROM fact_cloud_cost
            GROUP BY 1, 2
        ),
        tagged_totals AS (
            SELECT
                usage_date,
                SUM(CASE WHEN tier_bucket != 'Untagged' THEN raw_cost ELSE 0 END) AS tagged_sum,
                SUM(CASE WHEN tier_bucket = 'Untagged' THEN raw_cost ELSE 0 END) AS untagged_sum
            FROM daily_tier_spend
            GROUP BY 1
        )
        SELECT
            d.usage_date,
            d.tier_bucket AS plan_tier,
            ROUND(d.raw_cost, 2) AS direct_cost_usd,
            ROUND(
                CASE
                    WHEN d.tier_bucket = 'Untagged' THEN 0.0
                    WHEN t.tagged_sum > 0 THEN d.raw_cost + (t.untagged_sum * (d.raw_cost / t.tagged_sum))
                    ELSE d.raw_cost + (t.untagged_sum / 3.0)
                END,
                2
            ) AS allocated_cost_usd
        FROM daily_tier_spend d
        JOIN tagged_totals t USING (usage_date)
        WHERE d.tier_bucket != 'Untagged'
        ORDER BY 1, 2
    """)

    # 2. Day-of-week-aware overall CPD anomaly detection (separates weekday vs weekend)
    con.execute("""
        CREATE OR REPLACE TABLE fact_unit_cost_anomalies AS
        WITH tagged_dates AS (
            SELECT
                usage_date,
                release_tag,
                total_effective_cost,
                total_dau,
                cost_per_dau_usd,
                CASE
                    WHEN EXTRACT(ISODOW FROM CAST(usage_date AS DATE)) IN (6, 7) THEN 1
                    ELSE 0
                END AS is_weekend
            FROM v_daily_unit_economics
        ),
        with_baseline AS (
            SELECT
                usage_date,
                release_tag,
                is_weekend,
                total_effective_cost,
                total_dau,
                cost_per_dau_usd,
                AVG(cost_per_dau_usd) OVER (
                    PARTITION BY is_weekend
                    ORDER BY usage_date
                    ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING
                ) AS same_daytype_baseline_cpd,
                STDDEV_POP(cost_per_dau_usd) OVER (
                    PARTITION BY is_weekend
                    ORDER BY usage_date
                    ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING
                ) AS same_daytype_std_cpd,
                LAG(total_effective_cost) OVER (ORDER BY usage_date) AS prev_day_cost
            FROM tagged_dates
        )
        SELECT
            usage_date,
            release_tag,
            CASE WHEN is_weekend = 1 THEN 'Weekend' ELSE 'Weekday' END AS day_type,
            total_effective_cost,
            total_dau,
            cost_per_dau_usd,
            ROUND(same_daytype_baseline_cpd, 4) AS baseline_cpd,
            ROUND(
                ((cost_per_dau_usd - same_daytype_baseline_cpd) / NULLIF(same_daytype_baseline_cpd, 0)) * 100,
                1
            ) AS pct_vs_baseline,
            ROUND(
                (cost_per_dau_usd - same_daytype_baseline_cpd) / NULLIF(same_daytype_std_cpd, 0),
                2
            ) AS z_score,
            ROUND(
                ((total_effective_cost - prev_day_cost) / NULLIF(prev_day_cost, 0)) * 100,
                1
            ) AS dod_spend_pct,
            CASE
                WHEN ((cost_per_dau_usd - same_daytype_baseline_cpd) / NULLIF(same_daytype_baseline_cpd, 0)) >= 0.20
                  OR ((cost_per_dau_usd - same_daytype_baseline_cpd) / NULLIF(same_daytype_std_cpd, 0)) >= 2.0
                THEN 'CPD_ANOMALY'
                ELSE 'NORMAL'
            END AS anomaly_status
        FROM with_baseline
        ORDER BY usage_date
    """)

    # 3. Export clean CSV deliverables for reporting / review
    con.execute(
        f"COPY (SELECT * FROM v_daily_unit_economics ORDER BY usage_date) "
        f"TO '{out_dir}/daily_unit_economics.csv' (HEADER, DELIMITER ',')"
    )
    con.execute(
        f"COPY (SELECT * FROM fact_allocated_tier_cost ORDER BY usage_date, plan_tier) "
        f"TO '{out_dir}/allocated_tier_cost.csv' (HEADER, DELIMITER ',')"
    )
    con.execute(
        f"COPY (SELECT * FROM fact_unit_cost_anomalies ORDER BY usage_date) "
        f"TO '{out_dir}/unit_cost_anomalies.csv' (HEADER, DELIMITER ',')"
    )

    anomalies_df = con.execute("""
        SELECT
            usage_date,
            release_tag,
            day_type,
            total_effective_cost,
            cost_per_dau_usd,
            baseline_cpd,
            pct_vs_baseline,
            z_score,
            dod_spend_pct,
            anomaly_status
        FROM fact_unit_cost_anomalies
        WHERE usage_date >= '2026-11-08'
        ORDER BY usage_date
    """).df()

    print("=== Day-of-Week-Aware CPD & Spend Check (Nov 8 onward) ===")
    print(anomalies_df.to_string(index=False))

    resource_anomalies = detect_resource_cost_anomalies(
        con,
        out_dir,
        contamination=contamination,
        min_history=min_history,
    )
    con.register("resource_anomalies_df", resource_anomalies)
    con.execute("CREATE SCHEMA IF NOT EXISTS finopsflow.finopsflow")
    con.execute(
        "CREATE OR REPLACE TABLE finopsflow.finopsflow.fact_resource_cost_anomalies "
        "AS SELECT * FROM resource_anomalies_df"
    )
    con.unregister("resource_anomalies_df")
    print(
        "\n=== Isolation Forest Resource Cost Scan ==="
        f"\nDetected {int(resource_anomalies['anomaly_status'].eq('ANOMALY').sum())} "
        "resource-day anomaly(s)"
    )
    print(
        resource_anomalies[
            resource_anomalies["anomaly_status"] == "ANOMALY"
        ].tail(10).to_string(index=False)
    )
    if webhook_url:
        trigger_webhook(webhook_url, resource_anomalies)
    else:
        print("No ANOMALY_WEBHOOK_URL configured; webhook not sent")

    print(f"\nExported CSVs to: {out_dir}")

    con.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Detect resource cost anomalies and optionally post a webhook."
    )
    parser.add_argument(
        "--db-path",
        default="data/processed/finopsflow.duckdb",
    )
    parser.add_argument(
        "--out-dir",
        default="data/processed",
    )
    parser.add_argument(
        "--webhook-url",
        default=os.environ.get("ANOMALY_WEBHOOK_URL"),
    )
    parser.add_argument(
        "--contamination",
        type=float,
        default=0.05,
    )
    parser.add_argument(
        "--min-history",
        type=int,
        default=14,
    )
    args = parser.parse_args()
    run_anomaly_detection(
        db_path=args.db_path,
        out_dir=args.out_dir,
        webhook_url=args.webhook_url,
        contamination=args.contamination,
        min_history=args.min_history,
    )
