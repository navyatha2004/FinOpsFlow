# FinOpsFlow — Week 1 and Week 2

This project focuses on billing ingestion, Parquet, DuckDB, provider normalization, and SQL transformations.

## Folder structure

Raw inputs and their processed outputs use matching subfolders:

```text
data/
├── raw/
│   ├── aws/aws_cur_messy.csv
│   ├── azure/azure_billing_messy.csv
│   ├── gcp/gcp_billing_messy.csv
│   └── telemetry/daily_app_telemetry.csv
└── processed/
    ├── aws/aws_costs.parquet
    ├── azure/azure_costs.parquet
    ├── gcp/gcp_costs.parquet
    ├── telemetry/daily_app_telemetry.parquet
    ├── finopsflow.duckdb
    └── [summary CSVs and optional scale data]
```

Each processed Parquet file contains cleaned, typed columns. AWS, Azure, and GCP outputs share the same cost schema: provider, usage date, service, region, environment, plan tier, effective cost, and unblended cost.

## Main files

- `scripts/01_create_datasets.py`: generate mock raw billing and telemetry data.
- `scripts/02_clean_and_load_duckdb.py`: read each billing CSV in 100,000-row chunks, write compressed Parquet, and incrementally load DuckDB.
- `scripts/03_generate_10m_parquet.py`: optional large-scale Parquet data for performance experiments.
- `scripts/05_export_focus_parquet.py`: optional combined FOCUS-aligned subset export.
- `scripts/06_finops_data_quality.py`: check billing and telemetry quality, then write a CSV report.
- `scripts/07_focus_vm_audit.py`: validate FOCUS 1.3 fields and compare EC2 and Azure VM schema.
- `scripts/08_benchmark_clickhouse.py`: load 10 million Parquet rows and time monthly aggregation.
- `dbt/models/marts/focus_cost.sql`: normalize AWS and Azure into FOCUS 1.3 Cost and Usage.
- `dbt/models/marts/daily_account_service_category.sql`: aggregate daily spend by account and service category.
- `clickhouse/compose.yaml`: start a local, single-node ClickHouse LTS instance.
- `sql/focus_cost_normalized.sql`: common billing schema projection.
- `sql/unit_economics_daily.sql`: daily cost-per-active-user query.
- `sql/tier_cost_allocation.sql`: daily tier allocation query.

## Run

From the project root:

```powershell
python -m pip install -r requirements.txt
python scripts/01_create_datasets.py
python scripts/02_clean_and_load_duckdb.py
dbt build --project-dir dbt --profiles-dir dbt
python scripts/07_focus_vm_audit.py
python scripts/05_export_focus_parquet.py
python scripts/06_finops_data_quality.py
```

The processed counterparts are written to `data/processed/{aws,azure,gcp,telemetry}/`. The data generator defaults to one million mock rows per provider. Generate and benchmark the 10-million-row dataset with:

```powershell
python scripts/03_generate_10m_parquet.py
docker compose -f clickhouse/compose.yaml up -d
python scripts/08_benchmark_clickhouse.py
```

The data quality report flags missing required billing fields and unusable DAU days, and calls out tier mapping, negative credits, and billing dates without telemetry for review. A daily Windows reminder is scheduled locally for 4:45 p.m.; it prompts you to review and commit real work rather than creating empty commits.

## Normalization scope

The FOCUS model targets version 1.3. It maps AWS `lineItem/UnblendedCost` to `BilledCost` and `reservation/EffectiveCost` to `EffectiveCost`; Azure `PreTaxCost` supplies both cost values because the mock Azure input has no separate amortized cost. Currency, billing account names, invoice issuer, provider/publisher, and missing list or contracted rates are deterministic mock assumptions. Pricing quantity and unit remain null because the inputs do not provide them. Resource IDs are synthetic for EC2 and Azure VM rows. These mock-data checks are not certification of real provider exports.

The FOCUS audit checks mandatory non-null fields, category values, billing and charge period boundaries, credit EffectiveCost rules, and that AWS EC2 and Azure VMs share the same typed 31-column schema. The ClickHouse benchmark performs one warm-up, records five query-cache-disabled monthly aggregation timings, and fails if the median is at least one second.

