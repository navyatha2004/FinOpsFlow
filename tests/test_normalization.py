import pandas as pd

from src.normalization import (
    TARGET_COLUMNS,
    normalize_aws,
    normalize_azure,
    normalize_gcp,
    normalize_all,
)


def aws_sample():
    return pd.DataFrame([{
        "lineItem/UsageStartDate": "2026-01-01",
        "lineItem/UsageEndDate": "2026-01-02",
        "lineItem/UnblendedCost": "10.50",
        "lineItem/LineItemType": "Usage",
        "lineItem/CurrencyCode": "USD",
        "bill/BillingPeriodStartDate": "2026-01-01",
        "lineItem/UsageType": "BoxUsage",
        "product/ProductName": "Amazon EC2",
        "lineItem/UsageAmount": "2",
        "pricing/publicOnDemandRate": "5.25",
        "pricing/unit": "Hrs",
        "product/region": "us-east-1",
        "lineItem/ResourceId": "i-123",
        "product/sku": "EC2-SKU",
        "lineItem/ProductCode": "AmazonEC2",
        "reservation/ReservationARN": None,
        "savingsPlan/SavingsPlanARN": None,
        "identity/LineItemId": "aws-001",
        "resourceTags/user:team": "engineering",
        "resourceTags/user:environment": "test",
        "resourceTags/user:application": "web",
    }])


def azure_sample():
    return pd.DataFrame([{
        "UsageDate": "2026-01-01",
        "CostInBillingCurrency": "10.50",
        "ChargeType": "Usage",
        "BillingCurrency": "USD",
        "MeterName": "D2s v5",
        "ConsumedService": "Virtual Machines",
        "Quantity": 2,
        "UnitOfMeasure": "Hours",
        "PricingModel": "OnDemand",
        "MeterRegion": "eastus",
        "ResourceUri": "/subscriptions/test/vm/123",
        "ResourceGroup": "test-rg",
        "ServiceFamily": "Compute",
        "SubscriptionGuid": "sub-123",
        "InvoiceSection": "Production",
        "Tags": {"team": "engineering"},
    }])


def gcp_sample():
    return pd.DataFrame([{
        "usage_start_time": "2026-01-01T00:00:00Z",
        "usage_end_time": "2026-01-02T00:00:00Z",
        "cost.amount": 10.50,
        "credits.name": None,
        "currency": "USD",
        "sku.description": "Compute instance",
        "service.description": "Compute Engine",
        "usage.amount": 2,
        "usage.unit": "hours",
        "location.region": "us-central1",
        "resource.name": "vm-123",
        "project.id": "project-123",
        "labels.team": "engineering",
        "labels.env": "test",
        "labels.product": "web",
    }])


def test_aws_normalization():
    result = normalize_aws(aws_sample())

    assert list(result.columns) == TARGET_COLUMNS
    assert result.loc[0, "ProviderName"] == "AWS"
    assert result.loc[0, "ServiceName"] == "Amazon EC2"
    assert result.loc[0, "BilledCost"] == 10.50


def test_azure_normalization():
    result = normalize_azure(azure_sample())

    assert list(result.columns) == TARGET_COLUMNS
    assert result.loc[0, "ProviderName"] == "Microsoft Azure"
    assert result.loc[0, "ServiceName"] == "Virtual Machines"
    assert result.loc[0, "BilledCost"] == 10.50


def test_gcp_normalization():
    result = normalize_gcp(gcp_sample())

    assert list(result.columns) == TARGET_COLUMNS
    assert result.loc[0, "ProviderName"] == "Google Cloud"
    assert result.loc[0, "BilledCost"] == 10.50


def test_all_providers_use_same_schema():
    result = normalize_all({
        "aws": aws_sample(),
        "azure": azure_sample(),
        "gcp": gcp_sample(),
    })

    assert list(result.columns) == TARGET_COLUMNS
    assert len(result) == 3
    assert set(result["ProviderName"]) == {
        "AWS", "Microsoft Azure", "Google Cloud"
    }


def test_aws_ec2_and_azure_vm_share_focus_schema():
    aws = normalize_aws(aws_sample())
    azure = normalize_azure(azure_sample())

    assert list(aws.columns) == list(azure.columns)
    assert "BilledCost" in aws.columns
    assert "ServiceName" in azure.columns
