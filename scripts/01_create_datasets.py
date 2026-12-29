import json, os, numpy as np, pandas as pd

def create_sample_csvs(base_dir='data/raw', rows_per_cloud=1_000_000, chunk_size=50_000):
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

    # Build and append bounded batches: the million-row default should work on
    # ordinary laptops without holding every provider column in memory at once.
    aws_path = f'{base_dir}/aws/aws_cur_messy.csv'
    azure_path = f'{base_dir}/azure/azure_billing_messy.csv'
    gcp_path = f'{base_dir}/gcp/gcp_billing_messy.csv'
    for path in (aws_path, azure_path, gcp_path):
        if os.path.exists(path):
            os.remove(path)

    for start in range(0, rows_per_cloud, chunk_size):
        n = min(chunk_size, rows_per_cloud - start)
        batch = start // chunk_size

        # AWS CUR shaped input.
        aws_d = rng.choice(dates, size=n)
        aws_svc = rng.choice(
            ['AmazonEC2', 'AmazonRDS', 'AmazonS3', 'AWSLambda', 'AmazonEKS', 'AmazonCloudWatch', 'AWSDataTransfer'],
            size=n, p=[0.30, 0.18, 0.14, 0.12, 0.14, 0.05, 0.07],
        )
        aws_tier = rng.choice(['Enterprise', 'enterprise', 'Pro', 'Free', 'shared', '', None], size=n)
        aws_usage = np.round(rng.lognormal(1.25, 1.12, size=n), 4)
        aws_rate = np.select(
            [aws_svc == 'AmazonEC2', aws_svc == 'AmazonRDS', aws_svc == 'AmazonEKS', aws_svc == 'AWSDataTransfer'],
            [0.195, 0.345, 0.285, 0.092], default=0.020,
        )
        aws_cost = aws_usage * aws_rate
        aws_bug = (pd.to_datetime(aws_d) >= bug_date) & np.isin(aws_svc, ['AmazonEC2', 'AmazonEKS']) & np.isin(aws_tier, ['Enterprise', 'enterprise', 'shared'])
        aws_cost = np.where(aws_bug, aws_cost * 1.42, aws_cost)
        aws_cost = np.where(rng.random(n) < 0.04, -np.abs(aws_cost) * 0.6, aws_cost)
        aws_cost = np.where(rng.random(n) < 0.06, 0.0, aws_cost)
        df_aws = pd.DataFrame({
            'lineItem/UsageAccountId': rng.choice(['111122223333', '444455556666', '777788889999'], size=n),
            'lineItem/UsageStartDate': pd.to_datetime(aws_d).strftime('%Y-%m-%dT00:00:00Z'),
            'lineItem/ProductCode': aws_svc,
            'product/region': rng.choice(['us-east-1', 'us-west-2', 'ap-south-1', 'eu-west-1'], size=n),
            'resourceTags/user:Environment': rng.choice(['prod', 'PROD', 'Production', ' prod ', 'staging', ''], size=n),
            'resourceTags/user:PlanTier': aws_tier,
            'lineItem/UnblendedCost': np.round(aws_cost, 6).astype(object),
            'reservation/EffectiveCost': np.round(aws_cost * 0.85, 6).astype(object),
        })
        if batch == 0:
            idx = rng.choice(n, size=min(400, n), replace=False)
            df_aws.loc[idx, 'lineItem/UnblendedCost'] = df_aws.loc[idx, 'lineItem/UnblendedCost'].apply(lambda x: f' ${x} ')
        df_aws.to_csv(aws_path, mode='w' if batch == 0 else 'a', header=(batch == 0), index=False)

        # Azure consumption shaped input.
        az_d = rng.choice(dates, size=n)
        az_sub = rng.choice(['phinops-prod-ai-01', 'phinops-enterprise-core', 'phinops-shared-data'], size=n)
        az_cat = rng.choice(['Virtual Machines', 'Azure Cosmos DB', 'Storage', 'Azure Kubernetes Service', 'Cognitive Services'], size=n)
        az_qty = np.round(rng.lognormal(1.05, 1.06, size=n), 4)
        az_rate = np.select([az_cat == 'Cognitive Services', az_cat == 'Azure Cosmos DB', az_cat == 'Virtual Machines'], [0.45, 0.31, 0.21], default=0.24)
        az_cost = az_qty * az_rate
        az_bug = (pd.to_datetime(az_d) >= bug_date) & np.isin(az_cat, ['Cognitive Services', 'Azure Cosmos DB']) & (az_sub == 'phinops-enterprise-core')
        az_cost = np.where(az_bug, az_cost * 1.38, az_cost)
        az_cost = np.where(rng.random(n) < 0.04, -np.abs(az_cost) * 0.5, az_cost)
        az_tags = rng.choice(['', '{"env": "PROD"}', '{"Environment": "Production", "PlanTier": "Enterprise"}', '{"Environment": "Production", "PlanTier": "Pro"}', 'env:prod;tier:Free', '{broken_json: true'], size=n)
        df_az = pd.DataFrame({
            'SubscriptionId': az_sub,
            'Date': np.where(rng.random(n) < 0.72, pd.to_datetime(az_d).strftime('%Y-%m-%d'), pd.to_datetime(az_d).strftime('%m/%d/%Y')),
            'MeterCategory': az_cat,
            'ResourceLocation': rng.choice(['eastus', 'westus2', 'centralindia', 'westeurope'], size=n),
            'PreTaxCost': np.round(az_cost, 6).astype(object), 'Tags': az_tags,
        })
        if batch == 0:
            idx = rng.choice(n, size=min(400, n), replace=False)
            df_az.loc[idx, 'PreTaxCost'] = df_az.loc[idx, 'PreTaxCost'].apply(lambda x: f'${x}')
        df_az.to_csv(azure_path, mode='w' if batch == 0 else 'a', header=(batch == 0), index=False)

        # GCP billing export shaped input, including credits and mixed labels.
        gcp_d = rng.choice(dates, size=n)
        gcp_proj = rng.choice(['phinops-flow-prod-ai', 'phinops-flow-enterprise-dedicated', 'phinops-flow-shared-platform'], size=n)
        gcp_svc = rng.choice(['Compute Engine', 'BigQuery', 'Cloud Storage', 'Kubernetes Engine', 'Vertex AI'], size=n)
        gcp_amt = np.round(rng.lognormal(1.12, 1.08, size=n), 4)
        gcp_rate = np.select([gcp_svc == 'Vertex AI', gcp_svc == 'BigQuery', gcp_svc == 'Compute Engine'], [0.42, 0.29, 0.20], default=0.24)
        gcp_cost = gcp_amt * gcp_rate
        gcp_bug = (pd.to_datetime(gcp_d) >= bug_date) & np.isin(gcp_svc, ['Compute Engine', 'Kubernetes Engine', 'Vertex AI', 'BigQuery']) & (gcp_proj == 'phinops-flow-enterprise-dedicated')
        gcp_cost = np.where(gcp_bug, gcp_cost * 1.40, gcp_cost)
        gcp_cred = np.where(rng.random(n) < 0.18, -np.abs(gcp_cost) * 0.25, 0.0)
        gcp_labels = rng.choice(['[]', json.dumps([{'key': 'env', 'value': 'Production'}, {'key': 'plan_tier', 'value': 'Enterprise'}]), json.dumps([{'key': 'env', 'value': 'Production'}, {'key': 'plan_tier', 'value': 'Pro'}]), 'env=prod,plan_tier=Free'], size=n)
        df_gcp = pd.DataFrame({
            'project_id': gcp_proj, 'service_description': gcp_svc,
            'usage_start_time': np.where(rng.random(n) < 0.75, pd.to_datetime(gcp_d).strftime('%Y-%m-%d 00:00:00 UTC'), pd.to_datetime(gcp_d).strftime('%Y/%m/%d')),
            'location_region': rng.choice(['us-central1', 'us-east1', 'asia-south1', 'europe-west1'], size=n),
            'cost': np.round(gcp_cost, 6).astype(object), 'credits_amount': np.round(gcp_cred, 6), 'labels': gcp_labels,
        })
        if batch == 0:
            idx = rng.choice(n, size=min(400, n), replace=False)
            df_gcp.loc[idx, 'cost'] = df_gcp.loc[idx, 'cost'].apply(lambda x: f'USD {x}')
        df_gcp.to_csv(gcp_path, mode='w' if batch == 0 else 'a', header=(batch == 0), index=False)
        print(f'Generated batch {batch + 1}: {start + n:,}/{rows_per_cloud:,} rows per provider')

if __name__ == '__main__':
    create_sample_csvs()
    print('Raw CSVs and telemetry created in data/raw/')
