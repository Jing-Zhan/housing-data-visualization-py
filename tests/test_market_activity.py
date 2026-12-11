from datetime import datetime

from backend.app import create_app
from backend.config import TestConfig
from backend.services.market_activity import online_activity


def test_activity_separates_observation_months_and_prioritizes_latest():
    rows = [
        {"detailUrl": "a", "height": 50, "weight": 200},
        {"detailUrl": "b", "height": 100, "weight": 300},
        {"detailUrl": "imported", "height": 100, "weight": 900},
    ]
    recorded = {"a": datetime(2025, 12, 31), "b": datetime(2026, 1, 1)}
    result = online_activity(rows, recorded)
    assert result["monthly"] == [
        {"period": "2025-12", "count": 1}, {"period": "2026-01", "count": 1},
    ]
    assert [item["url"] for item in result["recent"]] == ["b", "a"]
    assert result["unitPrice"] == 35000


def test_historical_trend_serves_full_months_without_replacing_active_source(tmp_path):
    app = create_app(TestConfig)
    app.config['MARKET_HISTORY_DB'] = tmp_path / 'history.sqlite3'
    client = app.test_client()
    response = client.get("/api/dashboard/historical-trend")
    assert response.status_code == 200
    history = response.json["data"]
    city = max(history["series"].values(), key=len)
    assert [row["period"] for row in city] == [
        f"{year}-{month:02d}" for year in range(2011, 2018) for month in range(1, 13)
    ]
    assert sum(row["count"] for row in city) == 318122
    assert len(history["recent"]) == 89
    assert history["registrations"][-1]["period"] == "2026-11"
    assert (tmp_path / "history.sqlite3").is_file()
    assert client.get("/api/dashboard/snapshot").json["data"]["source"]["kind"] == "mock"
