"""报告生成接口：模板、真实数字、HTML/DOCX 下载。"""

from backend.app import create_app
from backend.config import TestConfig


def client():
    return create_app(TestConfig).test_client()


def test_health_lists_templates_and_formats():
    data = client().get("/api/reports/health").json["data"]
    assert data["status"] == "ready"
    assert set(data["formats"]) == {"html", "docx"}
    assert "tpl-month" in data["templates"]


def test_generated_report_uses_the_same_snapshot_as_the_list():
    api = client()
    total = api.get("/api/data/summary").json["data"]["total"]
    report = api.post("/api/reports/generate", json={"templateId": "tpl-month", "filters": {}}).json["data"]
    assert report["matched"] == total
    assert report["source"]["recordCount"] == total
    assert report["metrics"]["total"] == total
    assert report["source"]["revision"]
    # 分档合计必须等于匹配样本数，否则说明有样本被静默丢掉
    assert sum(item["count"] for item in report["bands"]) == total


def test_filters_narrow_the_report():
    api = client()
    rows = api.get("/api/data/cases", query_string={"limit": 200}).json["data"]["items"]
    district = rows[0]["department"]
    expected = sum(1 for row in rows if row["department"] == district)
    report = api.post("/api/reports/generate", json={
        "templateId": "tpl-region", "filters": {"department": district},
    }).json["data"]
    assert report["matched"] == expected


def test_download_serves_html_and_docx():
    api = client()
    report = api.post("/api/reports/generate", json={"templateId": "tpl-summary"}).json["data"]
    html = api.get(report["downloadUrl"])
    assert html.status_code == 200
    assert report["title"] in html.data.decode("utf-8")
    docx = api.get(report["downloadUrlDocx"])
    assert docx.status_code == 200
    assert docx.data[:2] == b"PK"


def test_unknown_template_and_expired_report():
    api = client()
    assert api.post("/api/reports/generate", json={"templateId": "nope"}).status_code == 400
    assert api.get("/api/reports/deadbeef.html").status_code == 404
