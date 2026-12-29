# FinOpsFlow — Cloud Cost Management Platform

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
- `scripts/02_clean_and_load_duckdb.py`: read each billing CSV in 10,000-row chunks, write compressed Parquet, and incrementally load DuckDB.
- `scripts/03_generate_10m_parquet.py`: optional large-scale Parquet data for performance experiments.
- `scripts/04_anomaly_detection.py`: generate unit-economics reports, scan resource-level daily spend with Isolation Forest, and optionally post a webhook.
- `scripts/05_export_focus_parquet.py`: optional combined FOCUS-aligned subset export.
- `scripts/06_finops_data_quality.py`: check billing and telemetry quality, then write a CSV report.
- `scripts/07_focus_vm_audit.py`: validate FOCUS 1.3 fields and compare EC2 and Azure VM schema.
- `scripts/08_benchmark_clickhouse.py`: load 10 million Parquet rows and time monthly aggregation.
- `scripts/09_spark_unit_economics.py`: use local PySpark to join the FOCUS Parquet mart with telemetry and write a daily cost-per-active-user Parquet result.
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

Run the dashboard API helper tests with:

```powershell
python -m unittest discover -s tests
```

Start the local dashboard API separately:

```powershell
python scripts/serve_dashboard_api.py
```

The API serves the unit-economics mart at `http://127.0.0.1:8000/api/unit-economics`
and resource anomalies at `http://127.0.0.1:8000/api/anomalies`. Set
`FINOPSFLOW_DB_PATH` to use a DuckDB database outside the default processed-data
location.

The processed counterparts are written to `data/processed/{aws,azure,gcp,telemetry}/`. The data generator defaults to one million mock rows per provider and uses a fixed seed and date range, so rerunning it with the same row count produces the same mock inputs. Generate and benchmark the 10-million-row dataset with:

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

The dashboard's premium cost per user-day uses only the allocated Compute and Database spend assigned to Pro and Enterprise tiers, divided by Pro and Enterprise active user-days. This keeps the premium metric consistent with the proportional tier allocation.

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

The dashboard includes:

- Cost per active user-day and cost per Pro/Enterprise premium user-day
- A spend-allocation waterfall for Compute, Databases, allocated, and unallocated cost
- A Sankey flow from total cloud spend through service categories and plan-tier business units to the exact filtered cost-per-active-user-day metric
- A live Isolation Forest anomaly table served from the DuckDB anomaly mart

### Apache Spark option

The PySpark job independently recomputes daily Compute and Database cost per active user from the FOCUS Parquet export and telemetry Parquet. Install the optional Spark dependency and run it from the project root:

```powershell
python -m pip install -r requirements-spark.txt
python scripts/09_spark_unit_economics.py
```

The local result is written to `data/processed/spark/daily_unit_economics.parquet`. The script uses the running Python interpreter for both Spark processes and applies a PyArrow write for the small aggregate output to avoid Hadoop `winutils.exe` requirements on Windows. It leaves Spark's master unset by default so an attached Databricks session can be used; standalone PySpark uses local mode.

### Databricks workspace option

`databricks/notebooks/unit_economics.py` is the Databricks-native notebook version of the Spark mart. It reads the FOCUS and telemetry Parquet inputs from a Unity Catalog Volume, aggregates shared Compute and Database cost by day, allocates cost per active user, writes a Parquet result to the Volume, and publishes the result as a Delta table.

To deploy it to your workspace:

1. Install the Databricks CLI and authenticate with a named profile:

   ```powershell
   databricks auth login --host https://<workspace-host> --profile <profile-name>
   ```

2. Create a managed Volume (or choose an existing one), then upload the two inputs:

   ```powershell
   databricks volumes create <catalog> <schema> <volume> MANAGED --profile <profile-name>
   databricks fs cp data/processed/focus_cost.parquet dbfs:/Volumes/<catalog>/<schema>/<volume>/focus_cost.parquet --profile <profile-name>
   databricks fs cp data/processed/telemetry/daily_app_telemetry.parquet dbfs:/Volumes/<catalog>/<schema>/<volume>/daily_app_telemetry.parquet --profile <profile-name>
   ```

3. Import the notebook to your workspace and create a notebook task using Serverless compute:

   ```powershell
   databricks workspace import "/Users/<workspace-user>/FinOpsFlow Unit Economics" --file databricks/notebooks/unit_economics.py --format SOURCE --language PYTHON --profile <profile-name>
   ```

The notebook defaults to `/Volumes/workspace/default/finopsflow_data`. Update `VOLUME_PATH` in the first code cell if you use a different Volume. On a successful run, the output table is `workspace.default.finopsflow_daily_unit_economics`. Serverless notebook compute runs Python/Spark; a SQL warehouse is for SQL-only work.

After a successful Databricks run, copy its Parquet output back to the local project so Superset can report from the Spark result:

```powershell
databricks fs cp -r dbfs:/Volumes/workspace/default/finopsflow_data/daily_unit_economics data/processed/databricks/daily_unit_economics --profile <profile-name>
docker compose -f superset/compose.yaml up --build -d
```

When the Databricks output is present, the Superset initializer loads it into its local DuckDB reporting copy. If it is absent, Superset derives the same mart from the local FOCUS and telemetry Parquet inputs. Generated Databricks and local Spark outputs are ignored by Git.

### Apache Superset option

Start the local Superset service after generating `focus_cost.parquet`, telemetry Parquet, and `resource_cost_anomalies.csv`:

```powershell
docker compose -f superset/compose.yaml up --build -d
```

Open `http://127.0.0.1:8088` and sign in with the local demo account `admin` / `admin`. The container builds a DuckDB 1.5.6 reporting database from the Parquet outputs because the project database was created with DuckDB 2.x and the current Superset image uses Python 3.10. Superset connects to the derived file read-only. The dashboard `FinOpsFlow Cloud Cost Intelligence` contains daily shared spend, cost per active user, and resource anomaly charts. This Compose setup is for local demonstration only.

The resource anomaly model uses Isolation Forest with a default 5% contamination setting. A flagged observation is an unusual resource-day pattern, not necessarily a cost increase; use the displayed variance and billing context to prioritize review.

The Vite development server proxies `/api` to `http://127.0.0.1:8000` by default. Copy `dashboard/.env.example` to `dashboard/.env` and set `DASHBOARD_API_TARGET` when the dashboard API runs on another host or port.

### Streamlit option

The Streamlit dashboard reads the same materialized dbt mart directly from DuckDB in read-only mode, so it does not need the local dashboard API. From the repository root, install the Python requirements and run:

```powershell
python -m pip install -r requirements.txt
dbt build --project-dir dbt --profiles-dir dbt
python -m streamlit run dashboard/streamlit_app.py --server.address 127.0.0.1
```

Open `http://localhost:8501`. If the raw data has not been ingested yet, first run `python scripts/01_create_datasets.py` and `python scripts/02_clean_and_load_duckdb.py` from the repository root.

## Week 4: resource anomaly detection

Run the Isolation Forest scan after ingestion:

```powershell
python scripts/04_anomaly_detection.py
```

## Final review: run the complete platform

The project has a single end-to-end review command for local execution:

```powershell
python -m pip install -r requirements.txt
python scripts/01_create_datasets.py
python scripts/02_clean_and_load_duckdb.py
dbt build --project-dir dbt --profiles-dir dbt
python scripts/07_focus_vm_audit.py
python scripts/05_export_focus_parquet.py
python scripts/06_finops_data_quality.py
python scripts/04_anomaly_detection.py
docker compose -f clickhouse/compose.yaml up -d
python scripts/08_benchmark_clickhouse.py
```

Then launch the dashboard API and React app in separate terminals:

```powershell
python scripts/serve_dashboard_api.py
```

```powershell
cd dashboard
npm run dev
```

Open `http://127.0.0.1:5173`.

### Review evidence

| Review point | Evidence |
| --- | --- |
| Massive ingestion | 1,000,000 AWS + 1,000,000 Azure + 1,000,000 GCP rows |
| OLAP | DuckDB normalized table plus local ClickHouse benchmark |
| FOCUS normalization | 2,000,000 AWS/Azure rows; 31-column AWS EC2/Azure VM schema match |
| dbt transformation | 39 dbt models/tests passed |
| Unit economics | 540 daily category-tier allocation rows |
| Anomaly detection | Isolation Forest resource scan with optional webhook |
| Performance | 10,000,000-row ClickHouse monthly aggregation median under 1 second |
| Spark | Local PySpark job produced 180 daily Compute/Database unit-economics rows |
| Dashboard | React/Recharts + Sankey connected to the dbt mart through a read-only API; Superset contains spend, unit-cost, and anomaly charts |

The script scans provider/account/service/region cost groups, exports `data/processed/resource_cost_anomalies.csv`, and prints the latest resource-day anomalies. Set `ANOMALY_WEBHOOK_URL` to send the latest anomalies as JSON; without the variable, it performs a dry run:

```powershell
$env:ANOMALY_WEBHOOK_URL = "https://example.com/finops-anomaly"
python scripts/04_anomaly_detection.py
```

The scan also creates `finopsflow.finopsflow.fact_resource_cost_anomalies`, which the dashboard API exposes at `/api/anomalies`.

