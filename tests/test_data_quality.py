import pandas as pd
import pytest

from src.cleaning import clean_frame


def test_aws_cleaning_removes_duplicates_and_converts_values():
    df = pd.DataFrame({
        "bill/BillingPeriodStartDate": ["2026-01-01", "2026-01-01"],
        "lineItem/UsageStartDate": ["2026-01-02", "2026-01-02"],
        "lineItem/UsageEndDate": ["2026-01-03", "2026-01-03"],
        "lineItem/UsageAmount": ["2.5", "2.5"],
        "pricing/publicOnDemandRate": ["4.0", "4.0"],
        "lineItem/UnblendedCost": ["10.50", "10.50"],
    })

    result = clean_frame(df, "aws")

    assert len(result) == 1
    assert pd.api.types.is_datetime64_any_dtype(result["lineItem/UsageStartDate"])
    assert result.loc[0, "lineItem/UnblendedCost"] == 10.50


def test_azure_cleaning_converts_values_and_parses_tags():
    df = pd.DataFrame({
        "UsageDate": ["2026-01-01"],
        "Quantity": ["3.5"],
        "EffectivePrice": ["2.0"],
        "CostInBillingCurrency": ["7.0"],
        "Tags": ['{"environment": "test"}'],
    })

    result = clean_frame(df, "azure")

    assert result.loc[0, "Quantity"] == 3.5
    assert result.loc[0, "CostInBillingCurrency"] == 7.0
    assert result.loc[0, "Tags"] == {"environment": "test"}
    assert pd.api.types.is_datetime64_any_dtype(result["UsageDate"])


def test_azure_invalid_tags_become_empty_objects():
    df = pd.DataFrame({
        "UsageDate": ["2026-01-01"],
        "Quantity": ["1"],
        "EffectivePrice": ["2"],
        "CostInBillingCurrency": ["2"],
        "Tags": ["invalid-json"],
    })

    result = clean_frame(df, "azure")

    assert result.loc[0, "Tags"] == {}


def test_gcp_cleaning_converts_dates_and_costs():
    df = pd.DataFrame({
        "usage_start_time": ["2026-01-01"],
        "usage_end_time": ["2026-01-02"],
        "export_time": ["2026-01-03"],
        "usage.amount": ["5.5"],
        "cost.amount": ["12.75"],
    })

    result = clean_frame(df, "gcp")

    assert result.loc[0, "usage.amount"] == 5.5
    assert result.loc[0, "cost.amount"] == 12.75
    assert pd.api.types.is_datetime64_any_dtype(result["usage_start_time"])


def test_invalid_numeric_values_become_null():
    df = pd.DataFrame({
        "usage_start_time": ["invalid-date"],
        "usage_end_time": ["2026-01-02"],
        "export_time": ["2026-01-03"],
        "usage.amount": ["not-a-number"],
        "cost.amount": ["invalid-cost"],
    })

    result = clean_frame(df, "gcp")

    assert pd.isna(result.loc[0, "usage_start_time"])
    assert pd.isna(result.loc[0, "usage.amount"])
    assert pd.isna(result.loc[0, "cost.amount"])


def test_duplicate_rows_are_removed():
    df = pd.DataFrame({
        "usage_start_time": ["2026-01-01", "2026-01-01"],
        "usage_end_time": ["2026-01-02", "2026-01-02"],
        "export_time": ["2026-01-03", "2026-01-03"],
        "usage.amount": ["5", "5"],
        "cost.amount": ["10", "10"],
    })

    result = clean_frame(df, "gcp")

    assert len(result) == 1


def test_unknown_provider_is_rejected():
    with pytest.raises(ValueError, match="Unknown provider"):
        clean_frame(pd.DataFrame({"value": [1]}), "unknown")
