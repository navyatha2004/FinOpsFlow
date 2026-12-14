"""Run lightweight data quality checks against the prepared FinOps DuckDB model."""

import csv
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "finopsflow.duckdb"
REPORT_PATH = ROOT / "data" / "processed" / "finops_data_quality.csv"


def main():
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}. Run scripts/02_clean_and_load_duckdb.py first."
        )

    checks = []
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        cost_rows = con.execute("SELECT COUNT(*) FROM fact_cloud_cost").fetchone()[0]
        checks.append(("cloud_cost_rows", "PASS" if cost_rows else "FAIL", cost_rows,
                       "> 0", "Normalized billing rows loaded"))

        missing_cost_fields = con.execute("""
            SELECT COUNT(*) FROM fact_cloud_cost
            WHERE usage_date IS NULL OR provider IS NULL OR TRIM(provider) = ''
               OR service IS NULL OR TRIM(service) = '' OR effective_cost IS NULL
        """).fetchone()[0]
        checks.append(("required_cost_fields", "PASS" if not missing_cost_fields else "FAIL",
                       missing_cost_fields, "0 missing rows", "Date, provider, service, and effective cost"))

        unknown_tiers = con.execute("""
            SELECT COUNT(*) FROM fact_cloud_cost
            WHERE plan_tier IS NULL OR LOWER(TRIM(plan_tier)) NOT IN
                  ('free', 'pro', 'enterprise', 'untagged')
        """).fetchone()[0]
        checks.append(("unmapped_plan_tiers", "WARN" if unknown_tiers else "PASS",
                       unknown_tiers, "0 preferred", "Rows outside the known tier vocabulary"))

        negative_costs = con.execute(
            "SELECT COUNT(*) FROM fact_cloud_cost WHERE effective_cost < 0"
        ).fetchone()[0]
        checks.append(("negative_effective_costs", "WARN" if negative_costs else "PASS",
                       negative_costs, "Review credits and adjustments", "Negative costs may be valid credits"))

        unmatched_dates = con.execute("""
            SELECT COUNT(*) FROM (
                SELECT DISTINCT usage_date FROM fact_cloud_cost
                EXCEPT
                SELECT DISTINCT event_date FROM raw_telemetry
            )
        """).fetchone()[0]
        checks.append(("billing_dates_without_telemetry", "WARN" if unmatched_dates else "PASS",
                       unmatched_dates, "0 preferred", "Billing dates without a matching telemetry date"))

        zero_user_days = con.execute("""
            SELECT COUNT(*) FROM (
                SELECT event_date FROM raw_telemetry
                GROUP BY event_date HAVING SUM(daily_active_users) <= 0
            )
        """).fetchone()[0]
        checks.append(("nonpositive_dau_days", "FAIL" if zero_user_days else "PASS",
                       zero_user_days, "0", "Days where cost per active user cannot be calculated"))

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_PATH.open("w", newline="", encoding="utf-8") as report:
        writer = csv.writer(report)
        writer.writerow(("check", "status", "observed", "expected", "details"))
        writer.writerows(checks)

    for check, status, observed, expected, details in checks:
        print(f"{status:4} {check}: {observed} (expected {expected}) — {details}")
    print(f"\nReport: {REPORT_PATH}")

    if any(status == "FAIL" for _, status, *_ in checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
