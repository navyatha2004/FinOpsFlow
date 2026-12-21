# FinOpsFlow — Weeks 1–3

This project ingests mock cloud billing and product telemetry, normalizes costs with FOCUS-shaped dbt models, and calculates unit economics in DuckDB.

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
- `dbt/models/marts/daily_unit_economics_allocation.sql`: allocate daily shared compute and database spend to plan tiers in proportion to their active users.
- `scripts/serve_dashboard_api.py`: expose the dbt unit-economics mart through a local, read-only DuckDB API.
- `dashboard/`: React and Recharts dashboard for spend, per-user cost, and plan-tier allocations.
- `dashboard/streamlit_app.py`: Python dashboard that reads the same dbt mart directly from DuckDB.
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

## Week 3: unit economics and dashboard

The `daily_unit_economics_allocation` dbt mart joins daily telemetry to FOCUS costs in the `Compute` and `Databases` service categories. For each day and category, it calculates cost per active user as shared effective cost divided by total DAU. It allocates that cost to each plan tier in proportion to the tier's share of DAU:

```text
tier allocated cost = shared service-category cost × tier DAU ÷ total DAU
```

The allocation preserves the daily category cost when DAU is positive. If telemetry is missing or total DAU is zero, the mart leaves the allocation null and labels the row so it is visible as unallocated. Telemetry is aggregated by plan tier and date; it does not contain individual user identities, so this is a proportional tier allocation rather than user-level billing.

The dashboard reads the dbt table through a local API that opens DuckDB read-only. It does not connect the browser directly to the database. Build the data and start the API from the project root:

```powershell
dbt build --project-dir dbt --profiles-dir dbt
python scripts/serve_dashboard_api.py
```

In a second terminal, start the React dashboard:

```powershell
cd dashboard
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. The dashboard uses Vite and React with Recharts; current Vite requires Node.js 20.19+ or 22.12+.

The Vite development server proxies `/api` to `http://127.0.0.1:8000` by default. Copy `dashboard/.env.example` to `dashboard/.env` and set `DASHBOARD_API_TARGET` when the dashboard API runs on another host or port.

### Streamlit option

The Streamlit dashboard reads the same materialized dbt mart directly from DuckDB in read-only mode, so it does not need the local dashboard API. From the repository root, install the Python requirements and run:

```powershell
python -m pip install -r requirements.txt
dbt build --project-dir dbt --profiles-dir dbt
python -m streamlit run dashboard/streamlit_app.py --server.address 127.0.0.1
```

Open `http://localhost:8501`. If the raw data has not been ingested yet, first run `python scripts/01_create_datasets.py` and `python scripts/02_clean_and_load_duckdb.py` from the repository root.

