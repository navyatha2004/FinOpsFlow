from pathlib import Path
import duckdb

root = Path("/app/superset_home")
db_path = root / "finopsflow_superset.duckdb"
con = duckdb.connect(str(db_path))
con.execute("CREATE SCHEMA IF NOT EXISTS finopsflow")
databricks_output = Path("/app/input/databricks/daily_unit_economics")
databricks_parts = sorted(databricks_output.glob("part-*.parquet"))

if databricks_parts:
    con.execute("""CREATE OR REPLACE TABLE finopsflow.daily_unit_economics AS
    SELECT * FROM read_parquet('/app/input/databricks/daily_unit_economics/part-*.parquet')""")
    print("Daily unit economics loaded from Databricks Spark output")
else:
    con.execute("""CREATE OR REPLACE TABLE finopsflow.daily_unit_economics AS
WITH costs AS (
  SELECT CAST(ChargePeriodStart AS DATE) AS usage_day, ServiceCategory AS service_category,
         SUM(CAST(EffectiveCost AS DOUBLE)) AS shared_effective_cost
  FROM read_parquet('/app/input/focus_cost.parquet')
  WHERE ServiceCategory IN ('Compute', 'Databases')
  GROUP BY 1, 2
), users AS (
  SELECT CAST(event_date AS DATE) AS usage_day, SUM(CAST(daily_active_users AS BIGINT)) AS total_active_users
  FROM read_parquet('/app/input/daily_app_telemetry.parquet') GROUP BY 1
)
SELECT c.usage_day, c.service_category, c.shared_effective_cost, u.total_active_users,
       c.shared_effective_cost / NULLIF(u.total_active_users, 0) AS cost_per_active_user,
       CASE WHEN u.total_active_users IS NULL THEN 'missing_telemetry'
            WHEN u.total_active_users <= 0 THEN 'zero_active_users' ELSE 'allocated' END AS allocation_status
FROM costs c LEFT JOIN users u USING (usage_day)""")
    print("Daily unit economics derived from local FOCUS and telemetry inputs")

con.execute("""CREATE OR REPLACE TABLE finopsflow.resource_cost_anomalies AS
SELECT * FROM read_csv_auto('/app/input/resource_cost_anomalies.csv', header=true)""")
print(con.execute("SELECT COUNT(*) FROM finopsflow.daily_unit_economics").fetchone()[0], "unit-economics rows ready")
print(con.execute("SELECT COUNT(*) FROM finopsflow.resource_cost_anomalies").fetchone()[0], "resource anomaly rows ready")
con.close()
