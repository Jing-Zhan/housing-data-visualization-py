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

    historical = client.get("/api/dashboard/snapshot?dataset=historical").json["data"]
    assert historical["source"]["recordKind"] == "historical_transaction"
    assert not historical["source"]["autoRefresh"]
    assert historical["total"] == 5000
    assert client.get("/api/dashboard/snapshot").json["data"]["source"]["kind"] == "mock"



def test_database_snapshot_revision_changes_after_cache_refresh(monkeypatch):
    from backend.repo.case_repo import CaseRepository
    from backend.runtime import refresh_rows

    class DatabaseConfig(TestConfig):
        DATA_READ_SOURCE = "db"

    rows = [{"department": "朝阳区"}]
    monkeypatch.setattr(CaseRepository, "ping", lambda self: True)
    monkeypatch.setattr(CaseRepository, "list_cases", lambda self, limit: list(rows))
    app = create_app(DatabaseConfig)
    client = app.test_client()
    first = client.get("/api/dashboard/snapshot")
    headers = {"If-None-Match": first.headers["ETag"]}
    assert first.json["data"]["source"]["autoRefresh"]
    assert client.get("/api/dashboard/snapshot", headers=headers).status_code == 304
    rows.append({"department": "海淀区"})
    refresh_rows(app)
    updated = client.get("/api/dashboard/snapshot", headers=headers)
    assert updated.status_code == 200
    assert updated.headers["ETag"] != first.headers["ETag"]
    assert updated.json["data"]["total"] == 2
