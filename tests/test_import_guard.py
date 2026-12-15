"""历史成交不能导进在线挂牌表。

2026-12 出过一次问题：把 kaggle_beijing_2017.csv 用 import_csv 导进了 cases，
5000 条成交样本和 30 条在线挂牌混在一起，大屏把成交价算进了挂牌均价。
"""

import io

from backend.app import create_app
from backend.config import TestConfig

HISTORICAL_CSV = (
    "type,department,detailUrl,height,weight\n"
    "2室1厅,东城区,https://bj.lianjia.com/chengjiao/101102447542.html,37.87,424.6\n"
)

LIVE_CSV = (
    "type,department,detailUrl,height,weight\n"
    "2室1厅,东城区,https://bj.lianjia.com/ershoufang/101141007772.html,58.32,280\n"
)


def upload(body, filename="data.csv"):
    api = create_app(TestConfig).test_client()
    return api.post(
        "/api/data/import",
        data={"file": (io.BytesIO(body.encode("utf-8")), filename)},
        content_type="multipart/form-data",
    )


def test_historical_csv_is_rejected_with_reason():
    response = upload(HISTORICAL_CSV, "kaggle_beijing_2017.csv")
    assert response.status_code == 409
    message = response.json["message"]
    assert "历史成交" in message
    assert "2017 历史成交" in message


def test_online_listing_csv_is_not_rejected_at_the_guard():
    """在线挂牌不该被这道闸拦住，它应该走到后面的入库步骤。"""
    response = upload(LIVE_CSV)
    assert response.status_code != 409
