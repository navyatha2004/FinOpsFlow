"""Generate exactly ``total_rows`` partitioned Parquet rows for OLAP benchmarks."""

import os
import time

import numpy as np
import pandas as pd

def generate_10m_parquet(out_dir='data/processed/finopsflow_10m', total_rows=10_000_000):
    os.makedirs(f'{out_dir}/aws', exist_ok=True)
    os.makedirs(f'{out_dir}/azure', exist_ok=True)
    os.makedirs(f'{out_dir}/gcp', exist_ok=True)
    rng = np.random.default_rng(2026)
    dates = pd.date_range('2026-09-01', '2026-11-29', freq='D')
    bug_date = pd.Timestamp('2026-11-10')
    chunks = 5
    partition_count = 3 * chunks
    base_rows, remainder = divmod(total_rows, partition_count)
    partition_rows = [base_rows + (idx < remainder) for idx in range(partition_count)]
    t0 = time.time()
    for c in range(chunks):
        aws_n = partition_rows[c * 3]
        azure_n = partition_rows[c * 3 + 1]
        gcp_n = partition_rows[c * 3 + 2]
        ad = rng.choice(dates, size=aws_n)
        asvc = rng.choice(['AmazonEC2', 'AmazonRDS', 'AmazonS3', 'AWSLambda', 'AmazonEKS'], size=aws_n)
        atier = rng.choice(['Enterprise', 'Pro', 'Free', 'shared', ''], size=aws_n)
        acost = np.round(rng.lognormal(1.2, 1.1, size=aws_n) * 0.22, 6)
        acost = np.where((pd.to_datetime(ad) >= bug_date) & np.isin(asvc, ['AmazonEC2', 'AmazonEKS']) & np.isin(atier, ['Enterprise', 'shared']), acost * 1.42, acost)
        pd.DataFrame({'provider': 'AWS', 'date': pd.to_datetime(ad).strftime('%Y-%m-%d'), 'service': asvc, 'tier_tag': atier, 'effective_cost': acost}).to_parquet(f'{out_dir}/aws/part_{c:02d}.parquet', index=False)

        zd = rng.choice(dates, size=azure_n)
        zcat = rng.choice(['Virtual Machines', 'Azure Cosmos DB', 'Storage', 'Azure Kubernetes Service', 'Cognitive Services'], size=azure_n)
        zsub = rng.choice(['phinops-prod-ai-01', 'phinops-enterprise-core', 'phinops-shared-data'], size=azure_n)
        zcost = np.round(rng.lognormal(1.05, 1.05, size=azure_n) * 0.25, 6)
        zcost = np.where((pd.to_datetime(zd) >= bug_date) & np.isin(zcat, ['Cognitive Services', 'Azure Cosmos DB']) & (zsub == 'phinops-enterprise-core'), zcost * 1.38, zcost)
        pd.DataFrame({'provider': 'Azure', 'date': pd.to_datetime(zd).strftime('%Y-%m-%d'), 'service': zcat, 'subscription': zsub, 'effective_cost': zcost}).to_parquet(f'{out_dir}/azure/part_{c:02d}.parquet', index=False)

        gd = rng.choice(dates, size=gcp_n)
        gsvc = rng.choice(['Compute Engine', 'BigQuery', 'Cloud Storage', 'Kubernetes Engine', 'Vertex AI'], size=gcp_n)
        gproj = rng.choice(['phinops-flow-prod-ai', 'phinops-flow-enterprise-dedicated', 'phinops-flow-shared-platform'], size=gcp_n)
        gcost = np.round(rng.lognormal(1.1, 1.08, size=gcp_n) * 0.24, 6)
        gcost = np.where((pd.to_datetime(gd) >= bug_date) & np.isin(gsvc, ['Compute Engine', 'Kubernetes Engine', 'Vertex AI', 'BigQuery']) & (gproj == 'phinops-flow-enterprise-dedicated'), gcost * 1.40, gcost)
        pd.DataFrame({'provider': 'GCP', 'date': pd.to_datetime(gd).strftime('%Y-%m-%d'), 'service': gsvc, 'project': gproj, 'effective_cost': gcost}).to_parquet(f'{out_dir}/gcp/part_{c:02d}.parquet', index=False)
        print(f'Batch {c+1}/{chunks} complete ({time.time()-t0:.1f}s)')

if __name__ == '__main__':
    generate_10m_parquet()
