
# FinOpsFlow – Cloud Billing Data Dictionary

## 1. Project Overview

FinOpsFlow is a multi-cloud billing data processing project designed to collect, clean, standardize, and analyze cloud billing data from:

- Amazon Web Services (AWS)
- Microsoft Azure
- Google Cloud Platform (GCP)

The pipeline processes raw billing datasets, handles missing and duplicate records, maps provider-specific billing fields into a common FOCUS-inspired schema, and exports the unified dataset in CSV and Parquet formats.

The standardized schema is FOCUS-inspired. It is not a claim of complete FOCUS 1.0 compliance.

## 2. Input Datasets

The project uses the following raw billing datasets:

| Cloud Provider | Input File | Description |
|---|---|---|
| AWS | `data/raw/aws/aws_cur_messy.csv` | AWS Cost and Usage Report billing data |
| Azure | `data/raw/azure/azure_billing_messy.csv` | Azure subscription and resource billing data |
| GCP | `data/raw/gcp/gcp_billing_messy.csv` | Google Cloud project and service billing data |

### 2.1 AWS Source Fields

| Source Field | Description |
|---|---|
| `lineItem/UsageAccountId` | AWS account identifier |
| `lineItem/ProductCode` | AWS service or product code |
| `product/region` | AWS resource region |
| `lineItem/UsageStartDate` | Usage start timestamp |
| `lineItem/UnblendedCost` | Unblended usage cost |
| `reservation/EffectiveCost` | Effective cost associated with reservation usage |
| `resourceTags/user:Environment` | Environment resource tag |
| `resourceTags/user:PlanTier` | Plan tier resource tag |

### 2.2 Azure Source Fields

| Source Field | Description |
|---|---|
| `SubscriptionId` | Azure subscription identifier |
| `Date` | Billing or usage date |
| `MeterCategory` | Azure service or meter category |
| `ResourceLocation` | Resource location |
| `PreTaxCost` | Cost before tax |
| `Tags` | Resource tags |

The selected Azure input dataset does not contain a billing currency field.

### 2.3 GCP Source Fields

| Source Field | Description |
|---|---|
| `project_id` | Google Cloud project identifier |
| `service_description` | Cloud service description |
| `usage_start_time` | Usage start timestamp |
| `location_region` | Resource region |
| `cost` | Billing cost |
| `credits_amount` | Credits amount |
| `labels` | Resource labels |

The selected GCP input dataset does not contain a billing currency field.

## 3. Standardized Output

**Output files:**

- `data/processed_large/unified/focus_unified.csv`
- `data/processed_large/unified/focus_unified.parquet`

The unified dataset contains 359,867 records and 19 standardized columns.

### 3.1 Standardized Column Definitions

| Standardized Field | Description | Source / Mapping |
|---|---|---|
| `BillingAccountId` | Identifier of the billing account or subscription | AWS: `lineItem/UsageAccountId`; Azure: `SubscriptionId`; GCP: unavailable |
| `BillingAccountName` | Name of the billing account | Not available in the selected mapping scripts; null |
| `ProviderName` | Name of the cloud provider | AWS: Amazon Web Services; Azure: Microsoft Azure; GCP: Google Cloud |
| `ServiceName` | Name or category of the cloud service | AWS: `lineItem/ProductCode`; Azure: `MeterCategory`; GCP: `service_description` |
| `RegionId` | Cloud resource region or location | AWS: `product/region`; Azure: `ResourceLocation`; GCP: `location_region` |
| `ChargePeriodStart` | Start of the charge or usage period | AWS: `lineItem/UsageStartDate`; Azure: `Date`; GCP: `usage_start_time` |
| `ChargePeriodEnd` | End of the charge period | Derived as the start timestamp plus one day |
| `BilledCost` | Cost reported by the source billing dataset | AWS: `lineItem/UnblendedCost`; Azure: `PreTaxCost`; GCP: `cost` |
| `EffectiveCost` | Effective cost after applying the available provider-specific cost logic | AWS: `reservation/EffectiveCost`; Azure: `BilledCost`; GCP: `cost` plus `credits_amount` |
| `BillingCurrency` | Currency associated with the billing amount | AWS: USD; Azure and GCP: unavailable in selected source datasets, so null |
| `ChargeCategory` | Category assigned to the billing charge | Set to `Usage` in the provider mapping scripts |
| `Tags` | Resource metadata and labels | AWS: Environment and PlanTier tags; Azure: `Tags`; GCP: `labels` |
| `ResourceId` | Unique identifier of a cloud resource | Not populated by the current provider mapping scripts |
| `ResourceName` | Name of a cloud resource | Not populated by the current provider mapping scripts |
| `SkuPriceId` | Identifier of the pricing SKU | Not populated by the current provider mapping scripts |
| `ConsumedQuantity` | Quantity of cloud resources consumed | Not populated by the current provider mapping scripts |
| `ConsumedUnit` | Unit used to measure resource consumption | Not populated by the current provider mapping scripts |
| `SourceCloud` | Identifies the original cloud provider | AWS, Azure, or GCP; assigned during unification |
| `ProjectId` | Google Cloud project identifier | GCP: `project_id`; null for AWS and Azure |

## 4. Cost Field Interpretation

The cost fields are mapped according to the available source data.

### AWS

- `BilledCost` is mapped from `lineItem/UnblendedCost`.
- `EffectiveCost` is mapped from `reservation/EffectiveCost`.
- `BillingCurrency` is populated as USD in the current mapping.

### Azure

- `BilledCost` is mapped from `PreTaxCost`.
- Currency symbols and commas are removed before converting the cost to numeric values.
- `EffectiveCost` is set equal to `BilledCost`.
- `BillingCurrency` is null because the selected input dataset does not contain a currency field.

### GCP

- `BilledCost` is mapped from `cost`.
- `EffectiveCost` is calculated using `cost` plus `credits_amount`, with missing credit amounts treated as zero.
- `BillingCurrency` is null because the selected input dataset does not contain a currency field.

**Important:** Missing currency values are preserved as null rather than assuming that Azure and GCP costs are in USD. The current dataset therefore does not support a claim that all provider costs are expressed in a common currency.

## 5. Data Cleaning and Preparation

The pipeline performs data preparation before creating the standardized output.

### 5.1 Missing Values

- Missing values are identified during cleaning and validation.
- Fields unavailable in the selected source datasets are represented as null in the standardized output.
- Missing values are not replaced with unsupported assumptions.

### 5.2 Duplicate Records

- Duplicate billing records are identified and removed during provider-specific cleaning.
- The cleaned datasets are used for the subsequent mapping and unification stages.

### 5.3 Cost Cleaning

- AWS cost fields are converted to numeric values.
- Azure `PreTaxCost` values are cleaned by removing currency symbols and commas before numeric conversion.
- GCP cost and credit fields are converted to numeric values.

### 5.4 Date Standardization

- Provider-specific date fields are converted into standardized timestamps.
- The current mapping scripts derive `ChargePeriodEnd` by adding one day to `ChargePeriodStart`.

### 5.5 Standardization

- Provider-specific field names are mapped to common standardized column names.
- The mapped provider datasets are combined into a unified dataset.
- The unified dataset is exported in CSV and Parquet formats.

## 6. Unified Dataset Summary

The current unified Parquet dataset has the following characteristics:

| Metric | Value |
|---|---:|
| Total records | 359,867 |
| Total columns | 19 |
| AWS records | 119,871 |
| Azure records | 119,998 |
| GCP records | 119,998 |
| Output format | Parquet and CSV |

### Provider Distribution

| Provider | Records |
|---|---:|
| Amazon Web Services | 119,871 |
| Microsoft Azure | 119,998 |
| Google Cloud | 119,998 |
| **Total** | **359,867** |

## 7. Data Quality and FOCUS Compliance

The project includes validation and a preliminary FOCUS compliance assessment.

The current unified dataset follows a common FOCUS-inspired structure. However, the preliminary audit identified missing mandatory fields and null-value violations.

Examples include:

- Missing billing currency values for Azure and GCP.
- Missing billing account identifiers for GCP.
- Missing billing account names.
- Other FOCUS fields that are not currently included in the 19-column schema.

The current output should therefore be described as a **FOCUS-inspired standardized multi-cloud billing dataset**, not as a fully FOCUS 1.0-compliant dataset.

Refer to `docs/FOCUS_COMPLIANCE_ASSESSMENT.md` for the preliminary compliance findings.

## 8. Output Usage

The standardized Parquet dataset can be used for:

- Multi-cloud billing analysis.
- Cloud provider cost comparisons, subject to currency limitations.
- Service-level cost aggregation.
- Daily and monthly cost reporting.
- DuckDB analytical queries.
- dbt data transformation and aggregation models.
- ClickHouse analytical benchmarking.

## 9. Important Limitations

1. The current standardized schema contains 19 fields and is not the complete FOCUS 1.0 schema.
2. Azure and GCP billing currency information is unavailable in the selected raw datasets.
3. Some resource and pricing fields are not populated by the current mapping scripts.
4. `ChargePeriodEnd` is currently derived by adding one day to the start timestamp.
5. Cross-cloud cost comparisons require consistent currency information, which is not currently available for all providers.