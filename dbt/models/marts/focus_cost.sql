{{ config(tags=['focus_1_3']) }}

WITH focus_rows AS (
    SELECT
        *,
        CASE WHEN billed_cost < 0 THEN 'Credit' ELSE 'Usage' END AS charge_category,
        CASE
            WHEN provider = 'AWS' AND service_name = 'AmazonEC2' THEN 'Virtual Machine'
            WHEN provider = 'AZURE' AND service_name = 'Virtual Machines' THEN 'Virtual Machine'
            ELSE NULL
        END AS resource_type,
        CASE provider
            WHEN 'AWS' THEN 'Amazon Web Services'
            ELSE 'Microsoft Azure'
        END AS service_provider_name
    FROM {{ ref('stg_cloud_cost') }}
), mapped AS (
    SELECT
        CAST(billed_cost AS DECIMAL(18, 6)) AS BilledCost,
        CASE provider
            WHEN 'AWS' THEN 'mock-aws-payer-0001'
            ELSE 'mock-azure-billing-0001'
        END AS BillingAccountId,
        CASE provider
            WHEN 'AWS' THEN 'FinOpsFlow Mock AWS Payer'
            ELSE 'FinOpsFlow Mock Azure Billing Account'
        END AS BillingAccountName,
        'USD' AS BillingCurrency,
        timezone('UTC', CAST(date_trunc('month', usage_date) + INTERVAL '1 month' AS TIMESTAMP)) AS BillingPeriodEnd,
        timezone('UTC', CAST(date_trunc('month', usage_date) AS TIMESTAMP)) AS BillingPeriodStart,
        charge_category AS ChargeCategory,
        CAST(NULL AS VARCHAR) AS ChargeClass,
        concat('Mock daily charge for ', service_name) AS ChargeDescription,
        timezone('UTC', CAST(usage_date + INTERVAL '1 day' AS TIMESTAMP)) AS ChargePeriodEnd,
        timezone('UTC', CAST(usage_date AS TIMESTAMP)) AS ChargePeriodStart,
        CAST(billed_cost AS DECIMAL(18, 6)) AS ContractedCost,
        CAST(
            CASE
                WHEN charge_category = 'Credit' THEN billed_cost
                WHEN provider = 'AWS' THEN source_effective_cost
                ELSE billed_cost
            END AS DECIMAL(18, 6)
        ) AS EffectiveCost,
        service_provider_name AS HostProviderName,
        service_provider_name AS InvoiceIssuerName,
        CAST(CASE WHEN billed_cost < 0 THEN 0 ELSE billed_cost END AS DECIMAL(18, 6)) AS ListCost,
        CAST(NULL AS DECIMAL(18, 6)) AS PricingQuantity,
        CAST(NULL AS VARCHAR) AS PricingUnit,
        service_provider_name AS Provider,
        service_provider_name AS Publisher,
        region_id AS RegionId,
        CASE region_id
            WHEN 'us-east-1' THEN 'US East (N. Virginia)'
            WHEN 'us-west-2' THEN 'US West (Oregon)'
            WHEN 'ap-south-1' THEN 'Asia Pacific (Mumbai)'
            WHEN 'eu-west-1' THEN 'Europe (Ireland)'
            WHEN 'eastus' THEN 'East US'
            WHEN 'westus2' THEN 'West US 2'
            WHEN 'centralindia' THEN 'Central India'
            WHEN 'westeurope' THEN 'West Europe'
            ELSE region_id
        END AS RegionName,
        CASE
            WHEN resource_type IS NULL THEN NULL
            WHEN provider = 'AWS' THEN concat('i-', substr(md5(CAST(source_row_id AS VARCHAR)), 1, 8))
            ELSE concat('/subscriptions/', account_id,
                        '/resourceGroups/mock-finopsflow/providers/Microsoft.Compute/virtualMachines/mock-',
                        lpad(CAST(source_row_id AS VARCHAR), 10, '0'))
        END AS ResourceId,
        CASE
            WHEN resource_type IS NULL THEN NULL
            WHEN provider = 'AWS' THEN concat('mock-ec2-', lpad(CAST(source_row_id AS VARCHAR), 10, '0'))
            ELSE concat('mock-vm-', lpad(CAST(source_row_id AS VARCHAR), 10, '0'))
        END AS ResourceName,
        resource_type AS ResourceType,
        service_category AS ServiceCategory,
        service_name AS ServiceName,
        service_provider_name AS ServiceProviderName,
        account_id AS SubAccountId,
        account_id AS SubAccountName,
        to_json(struct_pack(Environment := coalesce(environment, 'unknown'), PlanTier := plan_tier)) AS Tags
    FROM focus_rows
)
SELECT
    BilledCost, BillingAccountId, BillingAccountName, BillingCurrency,
    BillingPeriodEnd, BillingPeriodStart, ChargeCategory, ChargeClass,
    ChargeDescription, ChargePeriodEnd, ChargePeriodStart, ContractedCost,
    EffectiveCost, HostProviderName, InvoiceIssuerName, ListCost,
    PricingQuantity, PricingUnit, Provider, Publisher, RegionId, RegionName,
    ResourceId, ResourceName, ResourceType, ServiceCategory, ServiceName,
    ServiceProviderName, SubAccountId, SubAccountName, Tags
FROM mapped
