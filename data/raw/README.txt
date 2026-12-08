# FinOpsFlow – Messy Multi-Cloud Synthetic Dataset Pack

## What this pack is
All records are synthetic and safe for practice. No real customer, account, subscription, project, or billing data is included.
The raw provider files are intentionally inconsistent and imperfect so your team must implement ingestion, cleaning, mapping, and FOCUS normalization.

## Files
- aws/aws_cur_raw_messy.csv (84 rows): AWS CUR-like billing with EC2, S3, RDS, Lambda, EBS; CUR-style names; credits, discounted usage, Savings Plan-covered usage; missing resource IDs.
- azure/azure_usage_raw_messy.csv (77 rows): Azure-style usage export with Virtual Machines, Storage, Azure SQL, Functions, Managed Disks; different column names; JSON tags; refunds and reservation-related rows.
- gcp/gcp_billing_export_raw_messy.csv (73 rows): GCP billing-export-like data with Compute Engine, Cloud Storage, BigQuery, Cloud Run, Cloud SQL; dotted field names; credits and missing resource names.
- telemetry/daily_active_users_raw.csv: synthetic daily active-user records with plan/tier.
- telemetry/service_api_usage_raw.csv: daily service-level request counts and latency.
- telemetry/deployment_events_raw.csv: a few deployment events for anomaly investigation.

## Important implementation notes
1. These are intentionally provider-specific raw-like schemas, NOT FOCUS datasets. Do not simply rename every cost field to BilledCost.
2. Preserve original raw files. Write cleaned and normalized output to a separate processed folder.
3. Keep cost amounts, currencies, units, usage intervals, service names, resource identifiers, and tags/labels.
4. Negative amounts represent synthetic credits/refunds. Decide and document how each charge/adjustment type maps to FOCUS 1.0.
5. AWS UnblendedCost, Azure CostInBillingCurrency, and GCP cost.amount have different semantics. Review source-specific billing meaning before mapping to FOCUS BilledCost / EffectiveCost.
6. Missing resource IDs are intentional. Do not fabricate resource identifiers; preserve nulls.
7. Telemetry has a different grain from billing. Define how daily service costs are allocated before claiming exact per-user costs.
8. This pack is small for initial development. Scale only after the pipeline works and tests pass.

## Suggested team challenge
- AWS ingestion: parse CUR-style slash-separated column names and line item types.
- Azure ingestion: parse dates, JSON tags, meter names, charge types.
- GCP ingestion: parse dotted column names, timestamps, labels, credits.
- Shared normalization: map all three into the FOCUS 1.0 target schema and validate required fields.
- Analytics: daily cost by provider/service, cost per premium active user, cost per API request, deployment-linked cost changes.

## Caution
This is a teaching dataset inspired by common provider export patterns, not a copy of official AWS/Azure/GCP exports. Validate mappings against the FOCUS 1.0 specification and official provider documentation. It intentionally contains a few inconsistent labels and null values, but is not designed to represent every edge case in real cloud billing.
