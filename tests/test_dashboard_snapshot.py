from pathlib import Path

from backend.app import create_app
from backend.config import TestConfig


def test_snapshot_uses_verified_historical_year_and_csv_source():
    class HistoricalConfig(TestConfig):
        DATA_SOURCE = "csv"
        CSV_PATH = str(Path(__file__).resolve().parents[1] / "data/kaggle_beijing_2017.csv")

    client = create_app(HistoricalConfig).test_client()
    result = client.get("/api/dashboard/snapshot").json["data"]
    assert result["total"] == 5000 and result["complete"]
    assert result["source"]["recordKind"] == "historical_transaction"
    assert result["source"]["city"] == "bj"
    assert {row["year"] for row in result["items"]} == {2017}
    assert {row["time"][:2] for row in result["items"]} == {"11", "12"}


def test_mock_snapshot_does_not_inherit_historical_year():
    client = create_app(TestConfig).test_client()
    result = client.get("/api/dashboard/snapshot").json["data"]
    assert result["source"]["kind"] == "mock"
    assert all("year" not in row for row in result["items"])
