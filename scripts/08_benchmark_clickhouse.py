"""Load the 10M-row Parquet fixture into ClickHouse and benchmark monthly SUM."""

import statistics
import time
import http.client
import base64
import os
import urllib.error
import urllib.request


CLICKHOUSE_URL = os.environ.get(
    "CLICKHOUSE_HTTP_URL", "http://127.0.0.1:8123/"
)
CLICKHOUSE_USER = os.environ.get("CLICKHOUSE_USER", "finopsflow")
CLICKHOUSE_PASSWORD = os.environ.get("CLICKHOUSE_PASSWORD", "finopsflow")
EXPECTED_ROWS = 10_000_000
SETUP_QUERIES = [
    "CREATE DATABASE IF NOT EXISTS finopsflow",
    "DROP TABLE IF EXISTS finopsflow.costs",
    """CREATE TABLE IF NOT EXISTS finopsflow.costs (
    ServiceProviderName LowCardinality(String),
    UsageDate Date CODEC(DoubleDelta, ZSTD(1)),
    ServiceName LowCardinality(String),
    EffectiveCost Decimal64(6) CODEC(ZSTD(1)),
    PROJECTION monthly_rollup (
        SELECT toYYYYMM(UsageDate) AS BillingMonth, sum(EffectiveCost) AS EffectiveCost
        GROUP BY BillingMonth
    )
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(UsageDate)
ORDER BY (UsageDate, ServiceProviderName, ServiceName)""",
    "TRUNCATE TABLE finopsflow.costs",
    """INSERT INTO finopsflow.costs
SELECT 'AWS', toDate(date), service, toDecimal64(effective_cost, 6)
FROM file('finopsflow_10m/aws/*.parquet', 'Parquet')""",
    """INSERT INTO finopsflow.costs
SELECT 'Azure', toDate(date), service, toDecimal64(effective_cost, 6)
FROM file('finopsflow_10m/azure/*.parquet', 'Parquet')""",
    """INSERT INTO finopsflow.costs
SELECT 'GCP', toDate(date), service, toDecimal64(effective_cost, 6)
FROM file('finopsflow_10m/gcp/*.parquet', 'Parquet')""",
]
COUNT_SQL = "SELECT count() FROM finopsflow.costs FORMAT TabSeparated"
MONTHLY_SQL = """
SELECT toYYYYMM(UsageDate) AS BillingMonth, sum(EffectiveCost) AS EffectiveCost
FROM finopsflow.costs
GROUP BY BillingMonth
ORDER BY BillingMonth
SETTINGS use_query_cache = 0
FORMAT TabSeparated
"""


def query(sql):
    credentials = base64.b64encode(
        f"{CLICKHOUSE_USER}:{CLICKHOUSE_PASSWORD}".encode("utf-8")
    ).decode("ascii")
    request = urllib.request.Request(
        CLICKHOUSE_URL,
        data=sql.encode("utf-8"),
        headers={
            "Content-Type": "text/plain; charset=utf-8",
            "Authorization": f"Basic {credentials}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            return response.read().decode("utf-8").strip()
    except urllib.error.URLError as exc:
        raise RuntimeError(
            "ClickHouse is unavailable. Start it with: "
            "docker compose -f clickhouse/compose.yaml up -d"
        ) from exc


def wait_for_server(timeout_seconds=180):
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            query("SELECT 1")
            return
        except (
            RuntimeError,
            TimeoutError,
            ConnectionError,
            http.client.RemoteDisconnected,
        ):
            time.sleep(2)
    raise TimeoutError("ClickHouse did not become ready within 180 seconds")


def main():
    wait_for_server()
    print("Loading partitioned Parquet into ClickHouse...")
    for statement in SETUP_QUERIES:
        query(statement)
    row_count = int(query(COUNT_SQL))
    if row_count != EXPECTED_ROWS:
        raise RuntimeError(f"Expected {EXPECTED_ROWS:,} rows, loaded {row_count:,}")

    # One warm-up followed by measured runs; query cache is disabled for every run.
    query(MONTHLY_SQL)
    timings = []
    monthly_result = ""
    for run in range(5):
        start = time.perf_counter()
        monthly_result = query(MONTHLY_SQL)
        timings.append(time.perf_counter() - start)

    median_seconds = statistics.median(timings)
    print(f"Rows: {row_count:,}")
    print(f"Monthly EffectiveCost totals:\n{monthly_result}")
    print("Query seconds: " + ", ".join(f"{value:.3f}" for value in timings))
    print(f"Median: {median_seconds:.3f}s (target: < 1.000s)")
    if median_seconds >= 1.0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
