"""导出与错误码回归测试。

覆盖 docs/13 测试结论里发现的三处问题：

1. 读库模式下列表行多一个 ``id``，导出曾抛 ``ValueError`` 变成 500；
2. csv 数据源缺 ``CSV_PATH`` 或文件不存在时，曾只返回「服务内部错误」；
3. 采集源为 mock 时拒绝写库，曾返回 500，语义上应返回 409。
"""

from backend.app import create_app
from backend.config import TestConfig
from backend.repo.case_repo import CaseRepository

# 模拟读库返回的行：13 个槽位之外还带主键 id
DB_ROW = {
    "id": 1,
    "type": "2室1厅",
    "gender": "精装",
    "age": "10",
    "time": "11.17",
    "content": None,
    "docName": None,
    "docHospital": None,
    "department": "朝阳区",
    "detailUrl": "https://example.com/db/1",
    "height": "66.88",
    "weight": "384",
    "illDuration": "中楼层",
    "allergy": None,
}


class DbReadConfig(TestConfig):
    """读取开关切到 db 的测试配置。"""

    DATA_READ_SOURCE = "db"


class CsvWithoutPathConfig(TestConfig):
    """csv 数据源但没填 CSV_PATH。"""

    DATA_SOURCE = "csv"
    CSV_PATH = ""


class CsvMissingFileConfig(TestConfig):
    """csv 数据源但文件不存在。"""

    DATA_SOURCE = "csv"
    CSV_PATH = "data/这个文件不存在.csv"


def test_export_ignores_extra_db_keys(monkeypatch):
    """读库行带 id 时导出仍成功，表头只含 13 个槽位。"""
    monkeypatch.setattr(CaseRepository, "ping", lambda self: True)
    monkeypatch.setattr(CaseRepository, "list_cases", lambda self, limit=None: [DB_ROW])

    app = create_app(DbReadConfig())
    response = app.test_client().get("/api/data/export")

    assert response.status_code == 200
    text = response.data.decode("utf-8-sig")
    header = text.splitlines()[0].split(",")
    assert header == list(app.extensions["domain_profile"].slots)
    assert "id" not in header
    assert "朝阳区" in text


def test_export_in_mock_mode_still_works():
    """mock 模式下导出行为不变。"""
    app = create_app(TestConfig())
    response = app.test_client().get("/api/data/export")
    assert response.status_code == 200
    assert response.data.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM，Excel 友好


def test_csv_without_path_returns_400():
    """CSV_PATH 为空时返回 400，并说明缺少 path。"""
    app = create_app(CsvWithoutPathConfig())
    response = app.test_client().get("/api/data/cases?limit=1")

    assert response.status_code == 400
    assert "path" in response.get_json()["message"]


def test_csv_missing_file_returns_400():
    """CSV 文件不存在时返回 400，并说明文件不存在。"""
    app = create_app(CsvMissingFileConfig())
    response = app.test_client().get("/api/data/cases?limit=1")

    assert response.status_code == 400
    assert "不存在" in response.get_json()["message"]


def test_refresh_with_mock_source_returns_409():
    """采集源为 mock 时拒绝写库，返回 409 而不是 500。"""
    app = create_app(TestConfig())  # DATA_SOURCE=mock
    response = app.test_client().post("/api/data/refresh")

    assert response.status_code == 409
    assert "mock" in response.get_json()["message"]
