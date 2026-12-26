import pandas as pd
import pytest

from src.ingestion import read_table


def test_read_csv(tmp_path):
    file_path = tmp_path / "sample.csv"
    original = pd.DataFrame({
        "ProviderName": ["AWS"],
        "BilledCost": [10.50],
    })
    original.to_csv(file_path, index=False)

    result = read_table(file_path)

    assert len(result) == 1
    assert result.loc[0, "ProviderName"] == "AWS"
    assert result.loc[0, "BilledCost"] == 10.50


def test_read_parquet(tmp_path):
    file_path = tmp_path / "sample.parquet"
    original = pd.DataFrame({
        "ProviderName": ["Microsoft Azure"],
        "BilledCost": [20.00],
    })
    original.to_parquet(file_path, index=False)

    result = read_table(file_path)

    assert len(result) == 1
    assert result.loc[0, "ProviderName"] == "Microsoft Azure"
    assert result.loc[0, "BilledCost"] == 20.00


def test_unsupported_file_format(tmp_path):
    file_path = tmp_path / "sample.txt"
    file_path.write_text("unsupported data")

    with pytest.raises(ValueError):
        read_table(file_path)
