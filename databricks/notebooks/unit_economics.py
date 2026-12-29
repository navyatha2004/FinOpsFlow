# Databricks notebook source
# MAGIC %md
# MAGIC # FinOpsFlow: Databricks unit economics
# MAGIC
# MAGIC Read the uploaded FOCUS and daily telemetry Parquet files from a Unity Catalog volume, aggregate shared compute and database cost by day, allocate cost per active user, and publish both a Parquet output and a Delta table.

# COMMAND ----------
from pyspark.sql import functions as F

VOLUME_PATH = "/Volumes/workspace/default/finopsflow_data"
FOCUS_PATH = f"{VOLUME_PATH}/focus_cost.parquet"
TELEMETRY_PATH = f"{VOLUME_PATH}/daily_app_telemetry.parquet"
OUTPUT_PATH = f"{VOLUME_PATH}/daily_unit_economics"
TABLE_NAME = "workspace.default.finopsflow_daily_unit_economics"

# COMMAND ----------
focus_source = spark.read.parquet(FOCUS_PATH)
telemetry_source = spark.read.parquet(TELEMETRY_PATH)

required_focus_columns = {"ChargePeriodStart", "ServiceCategory", "EffectiveCost"}
required_telemetry_columns = {"event_date", "daily_active_users"}
missing_focus_columns = required_focus_columns - set(focus_source.columns)
missing_telemetry_columns = required_telemetry_columns - set(telemetry_source.columns)

if missing_focus_columns:
    raise ValueError(f"FOCUS input is missing columns: {sorted(missing_focus_columns)}")
if missing_telemetry_columns:
    raise ValueError(f"Telemetry input is missing columns: {sorted(missing_telemetry_columns)}")

print(f"FOCUS source rows: {focus_source.count():,}")
print(f"Telemetry source rows: {telemetry_source.count():,}")

# COMMAND ----------
shared_costs = (
    focus_source
    .select(
        F.to_date("ChargePeriodStart").alias("usage_day"),
        F.col("ServiceCategory").alias("service_category"),
        F.col("EffectiveCost").cast("double").alias("shared_effective_cost"),
    )
    .filter(F.col("service_category").isin("Compute", "Databases"))
    .groupBy("usage_day", "service_category")
    .agg(F.sum("shared_effective_cost").alias("shared_effective_cost"))
)

active_users = (
    telemetry_source
    .select(
        F.to_date("event_date").alias("usage_day"),
        F.col("daily_active_users").cast("long").alias("daily_active_users"),
    )
    .groupBy("usage_day")
    .agg(F.sum("daily_active_users").alias("total_active_users"))
)

daily_unit_economics = (
    shared_costs
    .join(active_users, on="usage_day", how="left")
    .withColumn(
        "cost_per_active_user",
        F.when(
            F.col("total_active_users") > 0,
            F.col("shared_effective_cost") / F.col("total_active_users"),
        ),
    )
    .withColumn(
        "allocation_status",
        F.when(F.col("total_active_users").isNull(), "missing_telemetry")
        .when(F.col("total_active_users") <= 0, "zero_active_users")
        .otherwise("allocated"),
    )
    .orderBy(F.col("usage_day").desc(), "service_category")
)

# COMMAND ----------
display(daily_unit_economics.limit(30))

summary = daily_unit_economics.agg(
    F.count("*").alias("day_category_rows"),
    F.sum("shared_effective_cost").alias("shared_cost_usd"),
    F.sum(F.when(F.col("allocation_status") == "allocated", 1).otherwise(0)).alias("allocated_rows"),
    F.sum(F.when(F.col("allocation_status") != "allocated", 1).otherwise(0)).alias("unallocated_rows"),
).first()

print(f"Day/category rows: {summary['day_category_rows']:,}")
print(f"Shared compute + database cost: ${summary['shared_cost_usd']:,.2f}")
print(f"Allocated rows: {summary['allocated_rows']:,}")
print(f"Unallocated rows: {summary['unallocated_rows']:,}")

# COMMAND ----------
(
    daily_unit_economics
    .write
    .mode("overwrite")
    .parquet(OUTPUT_PATH)
)

(
    daily_unit_economics
    .write
    .format("delta")
    .mode("overwrite")
    .saveAsTable(TABLE_NAME)
)

print(f"Parquet output: {OUTPUT_PATH}")
print(f"Delta table: {TABLE_NAME}")
