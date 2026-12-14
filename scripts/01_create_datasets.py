import json, os, numpy as np, pandas as pd

def create_sample_csvs(base_dir='data/raw', rows_per_cloud=1_000_000):
    os.makedirs(f'{base_dir}/aws', exist_ok=True)
    os.makedirs(f'{base_dir}/azure', exist_ok=True)
    os.makedirs(f'{base_dir}/gcp', exist_ok=True)
    os.makedirs(f'{base_dir}/telemetry', exist_ok=True)
    rng = np.random.default_rng(2026)
    dates = pd.date_range('2026-09-01', '2026-11-29', freq='D')
    bug_date = pd.Timestamp('2026-11-10')

    tel_rows = []
    for idx, d in enumerate(dates):
        wknd = 0.76 if d.weekday() >= 5 else 1.0
        growth = 1.0 + (idx * 0.0028)
        free_dau = int(48000 * growth * wknd * rng.uniform(0.95, 1.05))
        pro_dau = int(9200 * growth * wknd * rng.uniform(0.96, 1.04))
        ent_dau = int(1600 * growth * wknd * rng.uniform(0.97, 1.03))
        d_str = d.strftime('%Y-%m-%d') if rng.random() > 0.15 else d.strftime('%m/%d/%Y')
        rel = 'v2.4.1' if d < bug_date else 'v2.5.0-hotfix'
        tel_rows.extend([
            {'event_date': d_str, 'plan_tier': 'Free', 'daily_active_users': f'{free_dau:,}' if rng.random() < 0.08 else str(free_dau), 'api_calls': str(int(free_dau * rng.uniform(16, 22))), 'storage_gb': str(round(1400 + idx * 9.2, 2)), 'monthly_arpu_usd': '0.00', 'release_tag': rel},
            {'event_date': d_str, 'plan_tier': 'Pro', 'daily_active_users': str(pro_dau), 'api_calls': f'{int(pro_dau * rng.uniform(85, 110)):,}' if rng.random() < 0.08 else str(int(pro_dau * rng.uniform(85, 110))), 'storage_gb': str(round(5400 + idx * 28.5, 2)), 'monthly_arpu_usd': '49.00', 'release_tag': rel},
            {'event_date': d_str, 'plan_tier': 'Enterprise', 'daily_active_users': str(ent_dau), 'api_calls': str(int(ent_dau * rng.uniform(430, 510))), 'storage_gb': '' if rng.random() < 0.03 else str(round(16200 + idx * 74.0, 2)), 'monthly_arpu_usd': '499.00', 'release_tag': rel},
        ])
    pd.DataFrame(tel_rows).to_csv(f'{base_dir}/telemetry/daily_app_telemetry.csv', index=False)

    aws_d = rng.choice(dates, size=rows_per_cloud)
    aws_svc = rng.choice(['AmazonEC2', 'AmazonRDS', 'AmazonS3', 'AWSLambda', 'AmazonEKS', 'AmazonCloudWatch', 'AWSDataTransfer'], size=rows_per_cloud, p=[0.30, 0.18, 0.14, 0.12, 0.14, 0.05, 0.07])
    aws_tier = rng.choice(['Enterprise', 'enterprise', 'Pro', 'Free', 'shared', '', None], size=rows_per_cloud)
    aws_usage = np.round(rng.lognormal(1.25, 1.12, size=rows_per_cloud), 4)
    aws_rate = np.where(aws_svc == 'AmazonEC2', 0.195, np.where(aws_svc == 'AmazonRDS', 0.345, np.where(aws_svc == 'AmazonEKS', 0.285, np.where(aws_svc == 'AWSDataTransfer', 0.092, 0.020))))
    aws_cost = aws_usage * aws_rate
    aws_bug = (pd.to_datetime(aws_d) >= bug_date) & np.isin(aws_svc, ['AmazonEC2', 'AmazonEKS']) & np.isin(aws_tier, ['Enterprise', 'enterprise', 'shared'])
    aws_cost = np.where(aws_bug, aws_cost * 1.42, aws_cost)
    aws_cost = np.where(rng.random(rows_per_cloud) < 0.04, -np.abs(aws_cost) * 0.6, aws_cost)
    aws_cost = np.where(rng.random(rows_per_cloud) < 0.06, 0.0, aws_cost)
    df_aws = pd.DataFrame({
        'lineItem/UsageAccountId': rng.choice(['111122223333', '444455556666', '777788889999'], size=rows_per_cloud),
        'lineItem/UsageStartDate': pd.to_datetime(aws_d).strftime('%Y-%m-%dT00:00:00Z'),
        'lineItem/ProductCode': aws_svc,
        'product/region': rng.choice(['us-east-1', 'us-west-2', 'ap-south-1', 'eu-west-1'], size=rows_per_cloud),
        'resourceTags/user:Environment': rng.choice(['prod', 'PROD', 'Production', ' prod ', 'staging', ''], size=rows_per_cloud),
        'resourceTags/user:PlanTier': aws_tier,
        'lineItem/UnblendedCost': np.round(aws_cost, 6).astype(object),
        'reservation/EffectiveCost': np.round(aws_cost * 0.85, 6).astype(object),
    })
    idx_aws = rng.choice(rows_per_cloud, size=400, replace=False)
    df_aws.loc[idx_aws, 'lineItem/UnblendedCost'] = df_aws.loc[idx_aws, 'lineItem/UnblendedCost'].apply(lambda x: f' ${x} ')
    df_aws.to_csv(f'{base_dir}/aws/aws_cur_messy.csv', index=False)

    az_d = rng.choice(dates, size=rows_per_cloud)
    az_sub = rng.choice(['phinops-prod-ai-01', 'phinops-enterprise-core', 'phinops-shared-data'], size=rows_per_cloud)
    az_cat = rng.choice(['Virtual Machines', 'Azure Cosmos DB', 'Storage', 'Azure Kubernetes Service', 'Cognitive Services'], size=rows_per_cloud)
    az_qty = np.round(rng.lognormal(1.05, 1.06, size=rows_per_cloud), 4)
    az_rate = np.where(az_cat == 'Cognitive Services', 0.45, np.where(az_cat == 'Azure Cosmos DB', 0.31, np.where(az_cat == 'Virtual Machines', 0.21, 0.24)))
    az_cost = az_qty * az_rate
    az_bug = (pd.to_datetime(az_d) >= bug_date) & np.isin(az_cat, ['Cognitive Services', 'Azure Cosmos DB']) & (az_sub == 'phinops-enterprise-core')
    az_cost = np.where(az_bug, az_cost * 1.38, az_cost)
    az_cost = np.where(rng.random(rows_per_cloud) < 0.04, -np.abs(az_cost) * 0.5, az_cost)
    az_tags = rng.choice(['', '{"env": "PROD"}', '{"Environment": "Production", "PlanTier": "Enterprise"}', '{"Environment": "Production", "PlanTier": "Pro"}', 'env:prod;tier:Free', '{broken_json: true'], size=rows_per_cloud)
    df_az = pd.DataFrame({
        'SubscriptionId': az_sub,
        'Date': np.where(rng.random(rows_per_cloud) < 0.72, pd.to_datetime(az_d).strftime('%Y-%m-%d'), pd.to_datetime(az_d).strftime('%m/%d/%Y')),
        'MeterCategory': az_cat,
        'ResourceLocation': rng.choice(['eastus', 'westus2', 'centralindia', 'westeurope'], size=rows_per_cloud),
        'PreTaxCost': np.round(az_cost, 6).astype(object),
        'Tags': az_tags,
    })
    idx_az = rng.choice(rows_per_cloud, size=400, replace=False)
    df_az.loc[idx_az, 'PreTaxCost'] = df_az.loc[idx_az, 'PreTaxCost'].apply(lambda x: f'${x}')
    df_az.to_csv(f'{base_dir}/azure/azure_billing_messy.csv', index=False)

    gcp_d = rng.choice(dates, size=rows_per_cloud)
    gcp_proj = rng.choice(['phinops-flow-prod-ai', 'phinops-flow-enterprise-dedicated', 'phinops-flow-shared-platform'], size=rows_per_cloud)
    gcp_svc = rng.choice(['Compute Engine', 'BigQuery', 'Cloud Storage', 'Kubernetes Engine', 'Vertex AI'], size=rows_per_cloud)
    gcp_amt = np.round(rng.lognormal(1.12, 1.08, size=rows_per_cloud), 4)
    gcp_rate = np.where(gcp_svc == 'Vertex AI', 0.42, np.where(gcp_svc == 'BigQuery', 0.29, np.where(gcp_svc == 'Compute Engine', 0.20, 0.24)))
    gcp_cost = gcp_amt * gcp_rate
    gcp_bug = (pd.to_datetime(gcp_d) >= bug_date) & np.isin(gcp_svc, ['Compute Engine', 'Kubernetes Engine', 'Vertex AI', 'BigQuery']) & (gcp_proj == 'phinops-flow-enterprise-dedicated')
    gcp_cost = np.where(gcp_bug, gcp_cost * 1.40, gcp_cost)
    gcp_cred = np.where(rng.random(rows_per_cloud) < 0.18, -np.abs(gcp_cost) * 0.25, 0.0)
    gcp_labels = rng.choice(['[]', json.dumps([{'key': 'env', 'value': 'Production'}, {'key': 'plan_tier', 'value': 'Enterprise'}]), json.dumps([{'key': 'env', 'value': 'Production'}, {'key': 'plan_tier', 'value': 'Pro'}]), 'env=prod,plan_tier=Free'], size=rows_per_cloud)
    df_gcp = pd.DataFrame({
        'project_id': gcp_proj,
        'service_description': gcp_svc,
        'usage_start_time': np.where(rng.random(rows_per_cloud) < 0.75, pd.to_datetime(gcp_d).strftime('%Y-%m-%d 00:00:00 UTC'), pd.to_datetime(gcp_d).strftime('%Y/%m/%d')),
        'location_region': rng.choice(['us-central1', 'us-east1', 'asia-south1', 'europe-west1'], size=rows_per_cloud),
        'cost': np.round(gcp_cost, 6).astype(object),
        'credits_amount': np.round(gcp_cred, 6),
        'labels': gcp_labels,
    })
    idx_gcp = rng.choice(rows_per_cloud, size=400, replace=False)
    df_gcp.loc[idx_gcp, 'cost'] = df_gcp.loc[idx_gcp, 'cost'].apply(lambda x: f'USD {x}')
    df_gcp.to_csv(f'{base_dir}/gcp/gcp_billing_messy.csv', index=False)

if __name__ == '__main__':
    create_sample_csvs()
    print('Raw CSVs and telemetry created in data/raw/')
