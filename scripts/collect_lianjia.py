"""采集链家二手房列表页并写出 CSV。

示例::

    python scripts/collect_lianjia.py --district pudong --pages 1 --limit 30
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.adapters.crawler_adapter import LianjiaCrawlerAdapter  # noqa: E402
from backend.config import Config  # noqa: E402
from backend.domain.profile import DomainProfile  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="采集链家二手房列表页")
    parser.add_argument("--city", choices=("bj", "sh"), default="bj", help="城市站点")
    parser.add_argument(
        "--district",
        action="append",
        dest="districts",
        help="区域拼音，可重复传入，例如 --district pudong --district minhang",
    )
    parser.add_argument("--pages", type=int, default=1, help="每个区域采集页数")
    parser.add_argument("--limit", type=int, default=30, help="最多保留条数")
    parser.add_argument("--interval", type=float, default=5.0, help="分页间隔秒数，最低 5 秒")
    parser.add_argument(
        "--collected-at",
        type=date.fromisoformat,
        default=date.today(),
        help="列表页无挂牌日期时使用的采集日期，格式 YYYY-MM-DD",
    )
    parser.add_argument(
        "--output",
        default="data/current_beijing_snapshot.csv",
        help="CSV 输出路径",
    )
    args = parser.parse_args()

    profile = DomainProfile.load("house", Config.DOMAIN_DIR)
    adapter = LianjiaCrawlerAdapter(
        profile,
        city=args.city,
        districts=args.districts or [""],
        pages=args.pages,
        limit=args.limit,
        interval=args.interval,
        collected_at=args.collected_at,
    )

    try:
        rows = adapter.fetch(limit=args.limit)
    except Exception as exc:  # noqa: BLE001 - CLI 需要输出可读错误
        print(f"采集失败：{exc}")
        return 1

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=profile.slots)
        writer.writeheader()
        writer.writerows(rows)

    unique_urls = {row.get("detailUrl") for row in rows if row.get("detailUrl")}
    metadata_path = output.with_suffix(".meta.json")
    metadata = {
        "source": "链家当前房源列表页",
        "city": args.city,
        "site": adapter.base_url,
        "collected_at": datetime.now().isoformat(timespec="seconds"),
        "rows": len(rows),
        "unique_urls": len(unique_urls),
        "login_used": False,
        "semantics": {
            "time": "列表页未提供原始挂牌日期，当前使用采集日期 MM.DD",
            "weight": "当前挂牌总价，单位万元",
        },
    }
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"采集完成：{len(rows)} 条，唯一链接 {len(unique_urls)} 条")
    print(f"输出文件：{output.resolve()}")
    print(f"来源说明：{metadata_path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
