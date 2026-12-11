"""把 Kaggle 链家北京原始数据转换为项目 13 个槽位。

只做字段映射和数值转换，不生成原始标题、小区名或经纪人。

示例::

    python scripts/build_kaggle_dataset.py \
        --input data/raw/lianjia.zip \
        --output data/kaggle_beijing_2017.csv \
        --limit 5000
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.config import Config  # noqa: E402
from backend.domain.profile import DomainProfile  # noqa: E402

DISTRICT_MAP = {
    1: "东城区",
    2: "丰台区",
    3: "亦庄开发区",
    4: "大兴区",
    5: "房山区",
    6: "昌平区",
    7: "朝阳区",
    8: "海淀区",
    9: "石景山区",
    10: "西城区",
    11: "通州区",
    12: "门头沟区",
    13: "顺义区",
}

RENOVATION_MAP = {
    1: "其他",
    2: "毛坯",
    3: "简装",
    4: "精装",
}

FLOOR_MAP = {
    "高": "高楼层",
    "中": "中楼层",
    "低": "低楼层",
    "底": "低楼层",
}

REQUIRED_COLUMNS = (
    "url",
    "tradeTime",
    "totalPrice",
    "square",
    "livingRoom",
    "drawingRoom",
    "floor",
    "constructionTime",
    "renovationCondition",
    "district",
    "fiveYearsProperty",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_source(path: Path) -> pd.DataFrame:
    """读取 Kaggle ZIP 内的 new.csv 或直接读取 CSV。"""
    import pandas as pd
    if path.suffix.lower() == ".zip":
        with tempfile.TemporaryDirectory() as directory:
            with zipfile.ZipFile(path) as archive:
                csv_names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
                preferred = next((name for name in csv_names if Path(name).name.lower() == "new.csv"), None)
                csv_name = preferred or (csv_names[0] if csv_names else None)
                if csv_name is None:
                    raise ValueError("压缩包中没有 CSV 文件")
                archive.extract(csv_name, directory)
                csv_path = Path(directory) / csv_name
                return pd.read_csv(csv_path, encoding="gbk", low_memory=False)
    return pd.read_csv(path, encoding="gbk", low_memory=False)


def construction_year(value) -> int | None:
    match = re.search(r"((?:19|20)\d{2})", str(value or ""))
    return int(match.group(1)) if match else None


def floor_text(value) -> str | None:
    match = re.search(r"([高中低底])\s*(\d+)", str(value or ""))
    if not match:
        return None
    position = FLOOR_MAP.get(match.group(1))
    total = int(match.group(2))
    return f"{position}/共{total}层" if position and total else None


def number_text(value, digits: int = 2) -> str | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number.is_integer():
        return str(int(number))
    return f"{number:.{digits}f}".rstrip("0").rstrip(".")


def build_rows(frame: pd.DataFrame, year: int, limit: int) -> pd.DataFrame:
    import pandas as pd
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"原始数据缺少字段：{', '.join(missing)}")

    data = frame.copy()
    data["_trade_time"] = pd.to_datetime(data["tradeTime"], errors="coerce")
    data["_rooms_living"] = pd.to_numeric(data["livingRoom"], errors="coerce")
    data["_rooms_drawing"] = pd.to_numeric(data["drawingRoom"], errors="coerce")
    data["_square"] = pd.to_numeric(data["square"], errors="coerce")
    data["_total_price"] = pd.to_numeric(data["totalPrice"], errors="coerce")
    data["_district"] = pd.to_numeric(data["district"], errors="coerce")
    data["_renovation"] = pd.to_numeric(data["renovationCondition"], errors="coerce")
    data["_five_years"] = pd.to_numeric(data["fiveYearsProperty"], errors="coerce")
    data["_built_year"] = data["constructionTime"].map(construction_year)

    valid = (
        data["_trade_time"].dt.year.eq(year)
        & data["_rooms_living"].gt(0)
        & data["_rooms_drawing"].ge(0)
        & data["_square"].between(10, 1000)
        & data["_total_price"].between(10, 10000)
        & data["_district"].isin(DISTRICT_MAP)
        & data["url"].notna()
    )
    data = data.loc[valid].drop_duplicates("url")
    data = data.sort_values("_trade_time", ascending=False).head(limit)

    rows = []
    for _, item in data.iterrows():
        built_year = item["_built_year"]
        trade_year = int(item["_trade_time"].year)
        age = trade_year - built_year if built_year and 0 <= trade_year - built_year <= 100 else None
        renovation = RENOVATION_MAP.get(int(item["_renovation"])) if pd.notna(item["_renovation"]) else None
        five_years = item["_five_years"]
        rights = "满五年" if five_years == 1 else ("未满五年" if five_years == 0 else None)
        rows.append(
            {
                "type": f"{int(item['_rooms_living'])}室{int(item['_rooms_drawing'])}厅",
                "gender": renovation,
                "age": age,
                "time": item["_trade_time"].strftime("%m.%d"),
                "content": None,
                "docName": None,
                "docHospital": None,
                "department": DISTRICT_MAP[int(item["_district"])],
                "detailUrl": item["url"],
                "height": number_text(item["_square"]),
                "weight": number_text(item["_total_price"]),
                "illDuration": floor_text(item["floor"]),
                "allergy": rights,
            }
        )
    return pd.DataFrame(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="转换 Kaggle 链家北京真实历史数据")
    parser.add_argument("--input", required=True, help="原始 ZIP 或 CSV")
    parser.add_argument("--output", default="data/kaggle_beijing_2017.csv", help="输出 CSV")
    parser.add_argument("--limit", type=int, default=5000, help="最多保留条数")
    parser.add_argument("--year", type=int, default=2017, help="成交年份")
    args = parser.parse_args()

    source_path = Path(args.input)
    if not source_path.exists():
        print(f"原始数据不存在：{source_path}")
        return 1

    try:
        source = read_source(source_path)
        rows = build_rows(source, year=args.year, limit=max(1, args.limit))
    except Exception as exc:  # noqa: BLE001 - CLI 需要输出可读错误
        print(f"转换失败：{exc}")
        return 1

    profile = DomainProfile.load("house", Config.DOMAIN_DIR)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    rows.to_csv(output, index=False, columns=profile.slots, encoding="utf-8-sig")

    metadata = {
        "source": "Housing price in Beijing",
        "creator": "Ruiqurm",
        "source_page": "https://www.kaggle.com/datasets/ruiqurm/lianjia",
        "download_url": "https://www.kaggle.com/api/v1/datasets/download/ruiqurm/lianjia",
        "original_source": "https://bj.lianjia.com/chengjiao",
        "license": "CC BY-NC-SA 4.0",
        "source_encoding": "gbk",
        "record_kind": "historical_transaction",
        "trade_year": args.year,
        "rows": len(rows),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "output_sha256": sha256(output),
        "semantics": {
            "time": "成交日期 MM.DD",
            "weight": "成交总价，单位万元",
            "content": None,
            "docName": None,
            "docHospital": None,
        },
        "note": "未生成标题、小区名称、经纪人或其他源数据中不存在的内容。",
    }
    metadata_path = output.with_suffix(".meta.json")
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"转换完成：{len(rows)} 条")
    print(f"输出文件：{output.resolve()}")
    print(f"来源说明：{metadata_path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
