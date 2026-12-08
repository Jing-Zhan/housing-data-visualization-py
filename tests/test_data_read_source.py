"""DATA_READ_SOURCE 读取开关的单元测试（mock 仓储，不连真实数据库）。"""

from backend.app import create_app
from backend.config import TestConfig
from backend.repo.case_repo import CaseRepository
from backend.runtime import get_rows


class DbReadConfig(TestConfig):
    """读取开关切到 db 的测试配置。"""

    DATA_READ_SOURCE = "db"


DB_ROW = {
    "type": "库里的行",
    "gender": None,
    "age": None,
    "time": None,
    "content": "来自数据库",
    "docName": None,
    "docHospital": None,
    "department": None,
    "detailUrl": "https://example.com/db/1",
    "height": None,
    "weight": None,
    "illDuration": None,
    "allergy": None,
}


def test_db_mode_returns_db_rows(monkeypatch):
    """配置 db 且库中有数据：返回库里的行，不是 mock。"""
    monkeypatch.setattr(CaseRepository, "ping", lambda self: True)
    monkeypatch.setattr(CaseRepository, "list_cases", lambda self, limit=None: [DB_ROW])

    app = create_app(DbReadConfig())
    rows = get_rows(app, refresh=True)
    assert rows == [DB_ROW]


def test_db_mode_empty_db_falls_back_to_adapter(monkeypatch):
    """配置 db 且库为空：回退适配器，条数大于 0。"""
    monkeypatch.setattr(CaseRepository, "ping", lambda self: True)
    monkeypatch.setattr(CaseRepository, "list_cases", lambda self, limit=None: [])

    app = create_app(DbReadConfig())
    rows = get_rows(app, refresh=True)
    assert len(rows) > 0


def test_db_mode_connection_error_falls_back(monkeypatch):
    """配置 db 且连接失败：回退适配器，不抛异常。"""

    def _boom(self):
        raise ConnectionError("connection refused")

    monkeypatch.setattr(CaseRepository, "ping", _boom)

    app = create_app(DbReadConfig())
    rows = get_rows(app, refresh=True)
    assert len(rows) > 0
