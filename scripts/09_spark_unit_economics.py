"""Build the daily shared-cost unit economics mart with Apache Spark.

Runs locally with PySpark or on Databricks using the active SparkSession. On
Databricks, pass Unity Catalog/Volumes paths with --focus-path, --telemetry-path,
and --output-path.
"""

import argparse
import glob
import os
import sys
from pathlib import Path

import pandas as pd
# Windows commonly has `python` but not the `python3` alias expected by
# PySpark's launcher. Point both Spark Python processes to this interpreter.
os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

# Repair stale wildcard JAVA_HOME values (for example `jdk-17.*`) before Spark
# launches its JVM. Keep a valid user-provided Java installation unchanged.
java_home = os.environ.get("JAVA_HOME", "")
if not java_home or not (Path(java_home) / "bin" / "java.exe").is_file():
    candidates = []
    for pattern in (
        r"C:\Program Files\Eclipse Adoptium\jdk-*",
        r"C:\Program Files\Java\jdk-*",
    ):
        candidates.extend(Path(path) for path in glob.glob(pattern))
    valid = [path for path in candidates if (path / "bin" / "java.exe").is_file()]
    if valid:
        os.environ["JAVA_HOME"] = str(sorted(valid, key=lambda path: path.name)[-1])

from pyspark.sql import SparkSession, functions as F


def build_spark_mart(focus_path, telemetry_path, output_path, master=None):
    builder = (
        SparkSession.builder
        .appName("FinOpsFlow-Unit-Economics")
        .config("spark.ui.enabled", "false")
    )
    if master:
        builder = builder.master(master)
    spark = builder.getOrCreate()

    costs = (
        spark.read.parquet(focus_path)
        .select(
            F.to_date("ChargePeriodStart").alias("usage_day"),
            F.col("ServiceCategory").alias("service_category"),
            F.col("EffectiveCost").cast("double").alias("shared_effective_cost"),
        )
        .filter(F.col("service_category").isin("Compute", "Databases"))
        .groupBy("usage_day", "service_category")
        .agg(F.sum("shared_effective_cost").alias("shared_effective_cost"))
    )
    users = (
        spark.read.parquet(telemetry_path)
        .select(
            F.to_date("event_date").alias("usage_day"),
            F.col("daily_active_users").cast("long").alias("daily_active_users"),
        )
        .groupBy("usage_day")
        .agg(F.sum("daily_active_users").alias("total_active_users"))
    )
    mart = (
        costs.join(users, "usage_day", "left")
        .withColumn(
            "cost_per_active_user",
            F.when(F.col("total_active_users") > 0,
                   F.col("shared_effective_cost") / F.col("total_active_users")),
        )
        .withColumn(
            "allocation_status",
            F.when(F.col("total_active_users").isNull(), "missing_telemetry")
             .when(F.col("total_active_users") <= 0, "zero_active_users")
             .otherwise("allocated"),
        )
        .orderBy(F.col("usage_day").desc(), "service_category")
    )
    mart.show(12, truncate=False)
    # This mart is only two rows per day. Collecting the aggregated result and
    # writing with PyArrow avoids Hadoop winutils.exe requirements on Windows;
    # the joins and aggregations above still execute in Spark.
    output_file = Path(output_path)
    if output_file.suffix.lower() != ".parquet":
        output_file = output_file.with_suffix(".parquet")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    mart.toPandas().to_parquet(output_file, index=False, compression="zstd")
    print(f"Spark unit economics Parquet: {output_file}")
    spark.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--focus-path", default="data/processed/focus_cost.parquet")
    parser.add_argument("--telemetry-path", default="data/processed/telemetry/daily_app_telemetry.parquet")
    parser.add_argument("--output-path", default="data/processed/spark/daily_unit_economics.parquet")
    # Leave master unset by default so Databricks can use its active cluster.
    # spark-submit/pyspark chooses local mode when run standalone on a laptop.
    parser.add_argument("--master", default=os.environ.get("SPARK_MASTER"))
    args = parser.parse_args()
    build_spark_mart(args.focus_path, args.telemetry_path, args.output_path, args.master)


if __name__ == "__main__":
    main()
