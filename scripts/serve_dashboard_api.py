"""Serve the dbt unit-economics mart to the local React dashboard."""

import json
import os
from datetime import date, datetime
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import duckdb


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(
    os.environ.get("FINOPSFLOW_DB_PATH", ROOT / "data" / "processed" / "finopsflow.duckdb")
)
if not DB_PATH.is_absolute():
    DB_PATH = ROOT / DB_PATH

MODEL_SCHEMA = "finopsflow"
MODEL_NAME = "daily_unit_economics_allocation"
ANOMALY_TABLE_NAME = "fact_resource_cost_anomalies"


def quote_identifier(identifier):
    return '"' + identifier.replace('"', '""') + '"'


MODEL_RELATION = ".".join(
    quote_identifier(identifier)
    for identifier in (DB_PATH.stem, MODEL_SCHEMA, MODEL_NAME)
)
ANOMALY_RELATION = ".".join(
    quote_identifier(identifier)
    for identifier in (DB_PATH.stem, MODEL_SCHEMA, ANOMALY_TABLE_NAME)
)


def json_value(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


class DashboardAPIHandler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            self.send_json(200, {"status": "ok", "database_exists": DB_PATH.exists()})
            return
        if path == "/api/anomalies":
            if not DB_PATH.exists():
                self.send_json(503, {
                    "error": f"DuckDB file not found: {DB_PATH}. Run the ingestion and anomaly scan first."
                })
                return
            try:
                with duckdb.connect(str(DB_PATH), read_only=True) as connection:
                    table_exists = connection.execute(
                        """
                        SELECT COUNT(*)
                        FROM duckdb_tables()
                        WHERE database_name = ? AND schema_name = ? AND table_name = ?
                        """,
                        [DB_PATH.stem, MODEL_SCHEMA, ANOMALY_TABLE_NAME],
                    ).fetchone()[0]
                    if not table_exists:
                        self.send_json(503, {
                            "error": "The resource anomaly table is missing. "
                                     "Run python scripts/04_anomaly_detection.py first."
                        })
                        return
                    cursor = connection.execute(
                        f"""
                        SELECT usage_date, resource_label, provider, account_id,
                               service, region, daily_cost, prior_day_cost,
                               rolling_7d_cost, pct_vs_rolling_7d,
                               anomaly_score, anomaly_status
                        FROM {ANOMALY_RELATION}
                        WHERE anomaly_status = 'ANOMALY'
                        ORDER BY usage_date DESC, anomaly_score DESC
                        LIMIT 100
                        """
                    )
                    columns = [description[0] for description in cursor.description]
                    rows = [
                        {column: json_value(value) for column, value in zip(columns, row)}
                        for row in cursor.fetchall()
                    ]
                self.send_json(200, {"rows": rows})
            except (duckdb.Error, OSError) as error:
                self.send_json(500, {"error": f"Could not read anomaly results: {error}"})
            return
        if path != "/api/unit-economics":
            self.send_json(404, {"error": "Endpoint not found"})
            return
        if not DB_PATH.exists():
            self.send_json(503, {
                "error": f"DuckDB file not found: {DB_PATH}. Run the ingestion and dbt build steps first."
            })
            return

        try:
            with duckdb.connect(str(DB_PATH), read_only=True) as connection:
                model_exists = connection.execute(
                    """
                    SELECT COUNT(*)
                    FROM duckdb_tables()
                    WHERE database_name = ? AND schema_name = ? AND table_name = ?
                    """,
                    [DB_PATH.stem, MODEL_SCHEMA, MODEL_NAME],
                ).fetchone()[0]
                if not model_exists:
                    self.send_json(503, {
                        "error": "The dbt unit-economics model is missing. "
                                 "Run dbt build --project-dir dbt --profiles-dir dbt first."
                    })
                    return

                cursor = connection.execute(
                    f"""
                    SELECT usage_day, service_category, plan_tier, tier_active_users,
                           total_active_users, total_api_calls, release_tag,
                           shared_effective_cost, allocated_effective_cost,
                           cost_per_active_user, allocation_status
                    FROM {MODEL_RELATION}
                    ORDER BY usage_day, service_category, plan_tier
                    """
                )
                columns = [description[0] for description in cursor.description]
                rows = [
                    {column: json_value(value) for column, value in zip(columns, row)}
                    for row in cursor.fetchall()
                ]
            self.send_json(200, {"rows": rows})
        except (duckdb.Error, OSError) as error:
            self.send_json(500, {"error": f"Could not read the dbt mart: {error}"})

    def log_message(self, format_string, *args):
        print(f"{self.log_date_time_string()} {self.address_string()} {format_string % args}")


def main():
    host = os.environ.get("DASHBOARD_API_HOST", "127.0.0.1")
    port = int(os.environ.get("DASHBOARD_API_PORT", "8000"))
    server = ThreadingHTTPServer((host, port), DashboardAPIHandler)
    print(f"FinOpsFlow dashboard API: http://{host}:{port}/api/unit-economics")
    print(f"FinOpsFlow anomaly API: http://{host}:{port}/api/anomalies")
    print(f"Read-only DuckDB: {DB_PATH}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping dashboard API")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
