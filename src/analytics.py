from pathlib import Path

import duckdb
import pandas as pd


TELEMETRY_FILE = Path("data/raw/telemetry/daily_app_telemetry.csv")
BILLING_FILE = Path("data/processed_large/unified/focus_unified.parquet")
OUTPUT_DIR = Path("data/processed_large/analytics")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def main():
    # Load telemetry
    telemetry = pd.read_csv(TELEMETRY_FILE)

    telemetry["event_date"] = pd.to_datetime(
        telemetry["event_date"],
        format="mixed",
        errors="coerce"
    ).dt.normalize()

    numeric_columns = [
        "daily_active_users",
        "api_calls",
        "storage_gb",
        "monthly_arpu_usd",
    ]

    for column in numeric_columns:
        telemetry[column] = pd.to_numeric(
            telemetry[column].astype("string").str.replace(",", "", regex=False),
            errors="coerce"
        )

    if telemetry["event_date"].isna().any():
        raise ValueError("Telemetry contains invalid dates.")

    if telemetry[numeric_columns].isna().any().any():
        raise ValueError("Telemetry contains invalid numeric values.")

    if telemetry.duplicated(["event_date", "plan_tier"]).any():
        raise ValueError("Duplicate date-plan telemetry records found.")

    # Aggregate DAU by date and plan
    plan_dau = (
        telemetry.groupby(["event_date", "plan_tier"], as_index=False)
        ["daily_active_users"].sum()
    )

    daily_dau = (
        plan_dau.groupby("event_date", as_index=False)
        ["daily_active_users"].sum()
        .rename(columns={"daily_active_users": "total_daily_dau"})
    )

    # Load billing costs with verified currency only
    con = duckdb.connect()

    daily_cost = con.execute("""
        SELECT
            CAST(ChargePeriodStart AS DATE) AS billing_date,
            SUM(EffectiveCost) AS eligible_effective_cost_usd,
            COUNT(*) AS billing_records
        FROM read_parquet(?)
        WHERE BillingCurrency = 'USD'
          AND EffectiveCost IS NOT NULL
        GROUP BY 1
        ORDER BY 1
    """, [str(BILLING_FILE)]).df()

    con.close()

    daily_cost["billing_date"] = pd.to_datetime(
        daily_cost["billing_date"]
    ).dt.normalize()

    # Match billing and telemetry dates
    allocation = plan_dau.merge(
        daily_dau,
        on="event_date",
        how="left",
        validate="many_to_one"
    )

    allocation = allocation.merge(
        daily_cost,
        left_on="event_date",
        right_on="billing_date",
        how="inner",
        validate="many_to_one"
    )

    if allocation.empty:
        raise ValueError("No matching billing and telemetry dates found.")

    if (allocation["total_daily_dau"] <= 0).any():
        raise ValueError("Daily total DAU must be greater than zero.")

    # Allocate eligible USD costs using each plan's DAU share
    allocation["dau_share"] = (
        allocation["daily_active_users"] /
        allocation["total_daily_dau"]
    )

    allocation["allocated_cost_usd"] = (
        allocation["eligible_effective_cost_usd"] *
        allocation["dau_share"]
    )

    allocation["cost_per_active_user_usd"] = (
        allocation["allocated_cost_usd"] /
        allocation["daily_active_users"]
    )

    allocation = allocation.sort_values(
        ["event_date", "plan_tier"]
    )

    # Save detailed allocation
    allocation.to_csv(
        OUTPUT_DIR / "plan_cost_allocation.csv",
        index=False
    )

    # Save daily eligible USD costs
    daily_cost.to_csv(
        OUTPUT_DIR / "daily_cloud_cost_usd.csv",
        index=False
    )

    # Summarize by plan
    summary = (
        allocation.groupby("plan_tier", as_index=False)
        .agg(
            total_allocated_cost_usd=("allocated_cost_usd", "sum"),
            total_dau_days=("daily_active_users", "sum"),
            average_daily_dau=("daily_active_users", "mean"),
            average_daily_cost_per_user_usd=(
                "cost_per_active_user_usd", "mean"
            ),
        )
    )

    summary.to_csv(
        OUTPUT_DIR / "cost_allocation_summary.csv",
        index=False
    )

    # Reconciliation check: allocated cost must equal eligible daily cost
    allocated_totals = (
        allocation.groupby("event_date")["allocated_cost_usd"].sum()
    )

    expected_totals = (
        allocation.groupby("event_date")
        ["eligible_effective_cost_usd"].first()
    )

    difference = (allocated_totals - expected_totals).abs()

    if difference.max() > 0.000001:
        raise AssertionError("Cost allocation reconciliation failed.")

    print("\n========== COST ALLOCATION COMPLETE ==========")
    print("Matched dates:", allocation["event_date"].nunique())
    print("Plan records:", len(allocation))
    print("\nPlan allocation summary:")
    print(summary.to_string(index=False))

    print("\n========== RECONCILIATION ==========")
    print("Maximum daily difference:", difference.max())
    print("Reconciliation: PASSED")

    print("\nOutput files:")
    print(OUTPUT_DIR / "plan_cost_allocation.csv")
    print(OUTPUT_DIR / "daily_cloud_cost_usd.csv")
    print(OUTPUT_DIR / "cost_allocation_summary.csv")


if __name__ == "__main__":
    main()
