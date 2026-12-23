# FOCUS 1.0 Compliance Assessment

## 1. Audit Overview

The FinOpsFlow unified multi-cloud billing dataset was assessed against 21 selected mandatory columns from the FOCUS 1.0 specification.

| Metric | Result |
|---|---:|
| Dataset rows | 359,867 |
| Dataset columns | 19 |
| FOCUS columns checked | 21 |
| Mandatory columns present | 9 |
| Mandatory columns missing | 12 |
| Columns with null violations | 4 |
| Conditional null reviews | 1 |
| Blank-value issues | 0 |
| Strict compliance | Not achieved |

## 2. Missing Mandatory Columns

The following checked FOCUS columns were not present in the unified dataset:

- BillingPeriodEnd
- BillingPeriodStart
- ChargeClass
- ChargeDescription
- ContractedCost
- InvoiceIssuer
- ListCost
- PricingQuantity
- PricingUnit
- Provider
- Publisher
- ServiceCategory

These fields require further source-field mapping or documented treatment before claiming full FOCUS compliance.

## 3. Null-Value Violations

Four present columns contain null values:

| Column | Null count |
|---|---:|
| BilledCost | 1,200 |
| BillingAccountId | 119,998 |
| BillingCurrency | 239,996 |
| EffectiveCost | 800 |

These require investigation and appropriate remediation or documented handling.

## 4. Conditional Null Review

`BillingAccountName` is present but contains 359,867 null values.

Its null policy is conditional: nulls may be acceptable where a provider does not support display names. Provider-specific evidence is required before determining whether these nulls are compliant.

## 5. Present and Valid Columns

The following checked columns have no null or blank values:

- ChargeCategory
- ChargePeriodEnd
- ChargePeriodStart
- ServiceName

## 6. Engineering Work Completed

The project includes:

- AWS, Azure, and GCP billing data ingestion.
- Billing data cleaning and duplicate handling.
- Multi-cloud FOCUS field mapping.
- Unified CSV and Parquet outputs.
- DuckDB analytical database.
- dbt staging and mart models.
- dbt model tests and documentation generation.
- Preliminary FOCUS compliance audit with CSV and JSON reports.

## 7. Conclusion and Limitations

The current unified dataset does not meet strict FOCUS 1.0 compliance based on this preliminary column-level audit.

Further work is required to map the missing columns, investigate null violations, review conditional fields, and validate field semantics and source reconciliation.

This report is a preliminary column-level assessment. It is not a certification of complete FOCUS conformance.
