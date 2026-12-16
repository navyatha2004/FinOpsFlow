# Mid-project review status

## Week 1: ingestion and storage

- Generated mock AWS, Azure, and GCP billing data plus application telemetry.
- Converted provider files to typed Parquet and loaded billing data into DuckDB in chunks.
- Added an optional 10-million-row Parquet generator for scale experiments.

## Week 2: normalization and analytics

- Normalized AWS and Azure billing into a shared FOCUS 1.3-shaped model.
- Added dbt models for normalized costs and daily account/service-category totals.
- Added data-quality checks and an EC2/Azure VM schema audit.

## Review evidence and follow-up

- The recorded FOCUS audit passed for 240,000 AWS and Azure rows, including a shared 31-column schema for AWS EC2 and Azure VMs.
- The recorded 10-million-row monthly aggregation benchmark had a DuckDB median of 0.559 seconds.
- The ClickHouse benchmark has not been run: the local Docker service was unavailable during the previous review. Run `docker compose -f clickhouse/compose.yaml up -d`, then `python scripts/08_benchmark_clickhouse.py` to collect the ClickHouse result.
- The data is synthetic. These checks demonstrate the pipeline behavior and do not certify real provider exports.
