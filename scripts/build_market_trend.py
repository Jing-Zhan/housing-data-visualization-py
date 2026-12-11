"""Generate monthly statistics from the original Kaggle Beijing transactions."""
import argparse
import csv
import io
import json
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import median

from build_kaggle_dataset import DISTRICT_MAP


def summarize(records):
    groups = defaultdict(lambda: defaultdict(list))
    seen = set()
    for row in records:
        url = row["url"]
        if not url or url in seen:
            continue
        try:
            traded = date.fromisoformat(row["tradeTime"])
            price = float(row["totalPrice"])
            area = float(row["square"])
        except (ValueError, TypeError):
            continue
        if not (2011 <= traded.year <= 2017 and 10 <= area <= 1000 and 10 <= price <= 10000):
            continue
        seen.add(url)
        month = traded.strftime("%Y-%m")
        unit_price = price * 10000 / area
        groups["全市样本"][month].append(unit_price)
        district = DISTRICT_MAP.get(int(row["district"])) if row["district"].isdigit() else None
        if district:
            groups[district][month].append(unit_price)
    return {
        key: [
            {"period": month, "count": len(prices), "unitPrice": round(median(prices))}
            for month, prices in sorted(group.items())
        ]
        for key, group in groups.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, default=Path("data/kaggle_beijing_monthly.json"))
    args = parser.parse_args()
    if args.input.suffix.lower() == ".zip":
        with zipfile.ZipFile(args.input) as archive:
            member = next(name for name in archive.namelist() if Path(name).name.lower() == "new.csv")
            with io.TextIOWrapper(archive.open(member), encoding="gbk", newline="") as handle:
                series = summarize(csv.DictReader(handle))
    else:
        with args.input.open(encoding="gbk", newline="") as handle:
            series = summarize(csv.DictReader(handle))
    result = {
        "source": "Ruiqurm / Housing price in Beijing",
        "sourcePage": "https://www.kaggle.com/datasets/ruiqurm/lianjia",
        "license": "CC BY-NC-SA 4.0",
        "kind": "historical_transactions",
        "series": series,
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
