"""离线验证采集解析与导入清洗，不访问外网和数据库。

用法::

    python scripts/verify_adapter_module.py
"""

from __future__ import annotations

import sys
import tempfile
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.adapters.crawler_adapter import LianjiaCrawlerAdapter  # noqa: E402
from backend.adapters.csv_adapter import CsvAdapter  # noqa: E402
from backend.config import Config  # noqa: E402
from backend.domain.profile import DomainProfile  # noqa: E402

PROFILE = DomainProfile.load("house", Config.DOMAIN_DIR)

FAKE_PAGE = """
<html><body>
  <div class="info clear">
    <div class="title"><a href="https://sh.lianjia.com/ershoufang/10001.html">满五唯一 近地铁 精装两居</a></div>
    <div class="address">
      <div class="houseInfo">
        <a href="/xiaoqu/1/">阳光花园</a> | 2室1厅 | 89.5平米 | 南 | 精装 |
        中楼层(共18层) | 2005年建 | 板楼
      </div>
      <div class="positionInfo">阳光花园 - 浦东</div>
    </div>
    <div class="priceInfo"><div class="totalPrice"><span>420</span><span>万</span></div></div>
  </div>
  <div class="info clear">
    <div class="title"><a href="https://sh.lianjia.com/ershoufang/10002.html">南北通透 简装三居</a></div>
    <div class="address">
      <div class="houseInfo">
        <a href="/xiaoqu/2/">锦绣家园</a> | 3室2厅 | 128平方米 | 南北 | 简装 |
        高楼层(共26层) | 2012年建
      </div>
      <div class="positionInfo">锦绣家园 - 闵行</div>
    </div>
    <div class="priceInfo"><div class="totalPrice"><span>760</span><span>万</span></div></div>
  </div>
</body></html>
"""


def check(name: str, condition: bool, detail: str = "") -> bool:
    print(f"[{'PASS' if condition else 'FAIL'}] {name}" + (f"：{detail}" if detail else ""))
    return condition


def main() -> int:
    results = []
    crawler = LianjiaCrawlerAdapter(
        PROFILE,
        districts=["pudong"],
        pages=1,
        limit=30,
        collected_at=date(2026, 12, 6),
        fetcher=lambda _url, _headers: FAKE_PAGE,
    )
    rows = crawler.fetch(limit=30)
    results.append(check("默认城市为北京", crawler.base_url.startswith("https://bj.lianjia.com/")))
    results.append(check("网页解析出房源", len(rows) == 2, f"rows={len(rows)}"))
    results.append(check("13 个槽位完整", set(rows[0]) == set(PROFILE.slots)))
    results.append(check("户型与面积清洗", rows[0]["type"] == "2室1厅" and rows[0]["height"] == "89.5"))
    results.append(check("总价单位为万元", rows[0]["weight"] == "420"))
    results.append(check("详情链接为完整 URL", rows[0]["detailUrl"].startswith("https://")))
    results.append(check("采集日期为 MM.DD", rows[0]["time"] == "12.06"))
    results.append(check("能识别登录验证页", crawler._looks_like_login("<meta name='ke-passport' content='LOGIN'>")))

    csv_text = (
        "type,gender,age,time,content,docName,docHospital,department,detailUrl,height,weight,illDuration,allergy\n"
        "2室1厅,精装修,6年,2026年3月15日,满五唯一,王××,阳光花园,浦东,"
        "//example.com/house/1,89.5㎡,420万元,中楼层/共18层,南北\n"
        ",简装,12,03-12,缺少详情链接,,锦绣家园,闵行,,,760,,南北\n"
    )
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "dirty.csv"
        path.write_text(csv_text, encoding="utf-8-sig")
        adapter = CsvAdapter(PROFILE, path=path)
        imported = adapter.fetch()

        excel_path = Path(directory) / "dirty.xlsx"
        frame = pd.read_csv(path, encoding="utf-8-sig")
        frame.to_excel(excel_path, index=False)
        excel_adapter = CsvAdapter(PROFILE, path=excel_path)
        excel_rows = excel_adapter.fetch()

    results.append(check("CSV 脏数据可清洗", imported[0]["gender"] == "精装" and imported[0]["age"] == "6"))
    results.append(check("ISO 日期转 MM.DD", imported[0]["time"] == "03.15"))
    results.append(check("面积与总价归一", imported[0]["height"] == "89.5" and imported[0]["weight"] == "420"))
    results.append(check("协议相对链接补全", imported[0]["detailUrl"] == "https://example.com/house/1"))
    results.append(check("错误行给出提示", len(adapter.errors) == 1 and adapter.errors[0]["line"] == 3))
    results.append(
        check(
            "Excel 文件可读取并清洗",
            len(excel_rows) == 2
            and excel_rows[0]["time"] == "03.15"
            and excel_rows[0]["height"] == "89.5",
        )
    )

    passed = sum(results)
    print(f"\n结果：{passed}/{len(results)} 项通过")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
