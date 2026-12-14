import os
import duckdb


def run_anomaly_detection(
    db_path="data/processed/finopsflow.duckdb",
    out_dir="data/processed",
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
    print(f"\nExported CSVs to: {out_dir}")

    con.close()


if __name__ == "__main__":
    run_anomaly_detection()