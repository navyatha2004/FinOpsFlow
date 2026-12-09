# FinOpsFlow Module 1 – Data Dictionary

## Scope and source files
This teaching pack contains synthetic provider-style data. Raw files are preserved under `data/raw/`; the pipeline writes derived files under `data/processed/`.

| Input | Grain | Main purpose |
|---|---|---|
| `aws_raw.csv` | AWS CUR-like line item | AWS usage, credits and commitment-covered usage |
| `azure_raw.csv` | Azure usage record | Azure meter usage, refunds and reservation-related rows |
| `gcp_raw.csv` | GCP billing export row | GCP service/SKU usage and credit metadata |
| `telemetry/daily_active_users.csv` | User-day | Active-user metrics; not billing grain |
| `telemetry/api_usage.csv` | Day-service | Request and latency metrics; not billing grain |
| `telemetry/deployment_events.csv` | Deployment event | Release timeline for anomaly analysis |

## Standardized output: `focus_unified.parquet`
The output is a practical FOCUS-inspired common subset. It is **not certified full FOCUS 1.0 conformance**. The pipeline intentionally leaves fields null when the source does not support a defensible value.

| Output column | Meaning | Mapping / treatment |
|---|---|---|
| `ProviderName` | Cloud provider | AWS, Microsoft Azure, Google Cloud |
| `PublisherName` | Publisher | Amazon Web Services, Microsoft, Google |
| `BillingCurrency` | Currency of the billed amount | AWS `lineItem/CurrencyCode`; Azure `BillingCurrency`; GCP `currency` |
| `BillingPeriodStart` | Inclusive billing period start | AWS billing-period field; Azure/GCP month derived from charge start |
| `BillingPeriodEnd` | Exclusive billing period end | First day of following month, derived |
| `ChargePeriodStart` | Start of usage/charge interval | Provider usage start or usage date |
| `ChargePeriodEnd` | End of usage/charge interval | Provider usage end; Azure date plus one day |
| `ChargeCategory` | Broad charge type | Usage, Credit, Purchase or Adjustment, based on provider charge metadata |
| `ChargeClass` | Charge classification | Set to Regular because correction/reversal classification is not reliably supplied |
| `ChargeDescription` | Human-readable charge/meter detail | Usage type, meter name or SKU description |
| `BilledCost` | Exported billed amount in billing currency | AWS `UnblendedCost`; Azure `CostInBillingCurrency`; GCP `cost.amount`; negative values preserved |
| `EffectiveCost` | Amortized/effective cost | Null: the source extracts do not provide enough consistent commitment amortization detail |
| `ListCost` | List-price extended cost | AWS usage quantity × public on-demand rate; null for Azure/GCP because comparable list rates are not supplied |
| `ContractedCost` | Contracted cost | Null because no defensible contracted amount is present |
| `ConsumedQuantity` | Quantity consumed | Provider usage/quantity field |
| `ConsumedUnit` | Unit for consumed quantity | Provider unit field, retained as supplied |
| `PricingQuantity` | Quantity used for pricing | Set equal to consumed quantity where available |
| `PricingUnit` | Unit used for pricing | Set equal to consumed unit |
| `PricingCategory` | Pricing model/category | AWS line item type approximation; Azure pricing model; null for GCP |
| `RegionId` | Provider region identifier | Provider region field |
| `ResourceId` | Provider resource identifier | Resource ID/URI/name; missing values remain null |
| `ResourceName` | Resource label/name | AWS SKU; Azure resource group; GCP resource name |
| `ServiceName` | Service name | Provider product/service field |
| `ServiceCategory` | Service grouping | AWS product code; Azure service family; GCP service description |
| `SubAccountId` | Child account/project/subscription identifier | Azure subscription; GCP project; null for AWS in this extract |
| `SubAccountName` | Child account display name | Azure invoice section; GCP project; null for AWS |
| `CommitmentDiscountId` | Commitment/credit reference | AWS reservation or Savings Plan ARN; Azure reservation marker; GCP credit name (metadata only) |
| `Tags` | Resource metadata as JSON text | AWS tags assembled from tag columns; Azure JSON tags; GCP labels assembled |
| `ChargeId` | Provider charge/line-item identifier | AWS line item ID; null where not provided |

## Source-specific cost interpretation
- **AWS:** `lineItem/UnblendedCost` is used as `BilledCost`. It is not assumed to equal amortized `EffectiveCost`, especially for discounted and Savings Plan-covered rows. `ListCost` is estimated from usage quantity × public on-demand rate.
- **Azure:** `CostInBillingCurrency` is used as `BilledCost`. `EffectivePrice` is a unit price, not an extended cost, so it is not copied into `EffectiveCost` or `ListCost`.
- **GCP:** `cost.amount` is retained as `BilledCost`. `credits.name` is retained as metadata and used to classify credit-related rows; credits are not added a second time.
- Negative costs are retained, not converted to positive values. Charge-category mapping is a documented approximation and should be reviewed against provider documentation and the FOCUS specification before production use.

## Cleaning rules
1. Preserve all raw files; never overwrite source CSVs.
2. Remove fully identical duplicate rows only.
3. Parse dates to UTC timestamps and numeric measures to numeric types.
4. Parse Azure `Tags` JSON. Malformed/missing tags become `{}`.
5. Do not fabricate missing resource IDs. Nulls remain null.
6. Do not fill missing costs or quantities with zero.
7. Telemetry is kept separate because its grain differs from billing. Do not calculate exact per-user cost without defining and documenting an allocation method.

## Telemetry input columns
- `daily_active_users.csv`: `activity_day`, `anon_user_key`, `subscription_tier`, `is_active`, `market`.
- `api_usage.csv`: `day_key`, `service_bucket`, `request_count`, `successful_requests`, `p95_latency_ms`.
- `deployment_events.csv`: `deployed_at`, `service_name`, `release_tag`, `change_note`.
