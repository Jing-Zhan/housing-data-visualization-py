"""把 CSV / Excel 导入 cases 表。

用法::

    python scripts/import_csv.py --file data/sample_house.csv --domain house
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.adapters.csv_adapter import CsvAdapter  # noqa: E402
from backend.config import Config  # noqa: E402
from backend.domain.profile import DomainProfile  # noqa: E402
from backend.repo.case_repo import CaseRepository  # noqa: E402
from backend.repo.source_repo import SourceRepository  # noqa: E402
from backend.services.data_service import historical_count  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="导入离线房源数据")
    parser.add_argument("--file", required=True, help="CSV 或 Excel 文件路径")
    parser.add_argument("--domain", default="house", help="领域配置名")
    parser.add_argument("--limit", type=int, default=None, help="最多导入条数")
    args = parser.parse_args()

    profile = DomainProfile.load(args.domain, Config.DOMAIN_DIR)
    adapter = CsvAdapter(profile, path=args.file)
    try:
        rows = adapter.fetch(limit=args.limit)
    except Exception as exc:  # noqa: BLE001 - CLI 需要输出可读错误
        print(f"解析失败：{exc}")
        return 1

    print(f"解析完成：{len(rows)} 条")
    for error in getattr(adapter, "errors", []):
        print(f"校验提示：{error['message']}")

    historical = historical_count(rows)
    if historical:
        print(f"拒绝导入：这是历史成交数据（{historical} 条），和历史挂牌的口径不同。")
        print("请在市场总览顶部切到「2017 历史成交」查看，那份数据直接读 data/kaggle_beijing_2017.csv。")
        return 1

    repo = CaseRepository(Config.DB_CONFIG)
    source_repo = SourceRepository(Config.DB_CONFIG)
    if not repo.ping():
        print("数据库连接失败，请检查 .env 中的 DB_* 配置")
        return 1

    source_repo.upsert_source(
        "csv", "离线文件", source_type="file", description="CSV/Excel 脚本导入"
    )
    source_repo.record_run("csv", f"导入 {args.file}")

    try:
        result = repo.insert_with_version(
            rows, action="import", description=f"脚本导入 {args.file}"
        )
    except Exception as exc:  # noqa: BLE001 - CLI 需要输出可读错误
        source_repo.record_failure("csv", f"入库失败：{exc}")
        print(f"入库失败：{exc}")
        return 1

    source_repo.record_success(
        "csv",
        delta=result.inserted,
        message=f"导入 {len(rows)} 条，新增 {result.inserted}，跳过 {result.skipped}",
    )
    print(
        f"写入完成：新增 {result.inserted} 条，跳过重复 {result.skipped} 条，"
        f"异常 {result.invalid} 条，当前总数 {repo.count()} 条"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
