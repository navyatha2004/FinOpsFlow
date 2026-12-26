import pandas as pd
import pytest

from src.validation import validate_focus_subset, assert_valid


def valid_sample():
    return pd.DataFrame({
        "ProviderName": ["AWS", "Microsoft Azure"],
        "BillingCurrency": ["USD", "USD"],
        "ChargePeriodStart": ["2026-01-01", "2026-01-01"],
        "ChargePeriodEnd": ["2026-01-02", "2026-01-02"],
        "ChargeCategory": ["Usage", "Usage"],
        "BilledCost": [10.50, 20.00],
        "ServiceName": ["Amazon EC2", "Virtual Machines"],
    })


def test_valid_dataset_passes():
    result = assert_valid(valid_sample())

    assert result["row_count"] == 2
    assert result["duplicate_rows"] == 0


def test_missing_required_value_is_detected():
    df = valid_sample()
    df.loc[0, "BilledCost"] = None

    report = validate_focus_subset(df)

    assert report["missing_required"]["BilledCost"] == 1


def test_assert_valid_rejects_missing_required_value():
    df = valid_sample()
    df.loc[0, "ServiceName"] = None

    with pytest.raises(ValueError, match="Required fields contain nulls"):
        assert_valid(df)


def test_duplicate_rows_are_detected():
    df = valid_sample()
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)

    report = validate_focus_subset(df)

    assert report["duplicate_rows"] == 1


def test_assert_valid_rejects_duplicate_rows():
    df = valid_sample()
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)

    with pytest.raises(ValueError, match="Duplicate normalized rows found"):
        assert_valid(df)


def test_negative_billed_cost_is_counted():
    df = valid_sample()
    df.loc[0, "BilledCost"] = -5.00

    report = validate_focus_subset(df)

    assert report["negative_billed_cost_rows"] == 1


def test_provider_and_currency_are_reported():
    report = validate_focus_subset(valid_sample())

    assert report["providers"] == ["AWS", "Microsoft Azure"]
    assert report["currencies"] == ["USD"]
