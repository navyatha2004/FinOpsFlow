WITH source_cost AS (
    SELECT
        row_number() OVER () AS source_row_id,
        upper(trim(provider)) AS provider,
        trim(account_id) AS account_id,
        CAST(usage_date AS DATE) AS usage_date,
        trim(service) AS service_name,
        trim(region) AS region_id,
        nullif(trim(env), '') AS environment,
        coalesce(nullif(trim(plan_tier), ''), 'Untagged') AS plan_tier,
        CAST(unblended_cost AS DECIMAL(18, 6)) AS billed_cost,
        CAST(effective_cost AS DECIMAL(18, 6)) AS source_effective_cost
    FROM {{ source('finopsflow', 'fact_cloud_cost') }}
    WHERE upper(trim(provider)) IN ('AWS', 'AZURE')
), categorized AS (
    SELECT *,
        CASE
            WHEN provider = 'AWS' AND service_name = 'AmazonEC2' THEN 'Compute'
            WHEN provider = 'AWS' AND service_name = 'AmazonRDS' THEN 'Databases'
            WHEN provider = 'AWS' AND service_name = 'AmazonS3' THEN 'Storage'
            WHEN provider = 'AWS' AND service_name = 'AWSLambda' THEN 'Compute'
            WHEN provider = 'AWS' AND service_name = 'AmazonEKS' THEN 'Compute'
            WHEN provider = 'AWS' AND service_name = 'AmazonCloudWatch' THEN 'Management and Governance'
            WHEN provider = 'AWS' AND service_name = 'AWSDataTransfer' THEN 'Networking'
            WHEN provider = 'AZURE' AND service_name = 'Virtual Machines' THEN 'Compute'
            WHEN provider = 'AZURE' AND service_name = 'Azure Cosmos DB' THEN 'Databases'
            WHEN provider = 'AZURE' AND service_name = 'Storage' THEN 'Storage'
            WHEN provider = 'AZURE' AND service_name = 'Azure Kubernetes Service' THEN 'Compute'
            WHEN provider = 'AZURE' AND service_name = 'Cognitive Services' THEN 'AI and Machine Learning'
            ELSE 'Other'
        END AS service_category
    FROM source_cost
)
SELECT * FROM categorized
