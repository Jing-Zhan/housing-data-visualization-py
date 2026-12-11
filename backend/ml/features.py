"""把 13 个通用槽位还原成建模用的特征。

只用真实落库的字段：面积、户型、装修、楼层、朝向、房龄、区域。
``content``（标题）只给文本分类用；挂牌日期 ``time`` 全部是同一天的 ``MM.DD``、
没有年份，不能当时间序列信号，所以不进模型。

区域这一项决定了价格模型能不能用：历史成交数据里 ``department`` 是区县（13 个），
在线采集的列表页只到商圈（几十个、每类一两条），所以同一个编码器在两种数据上
会自动退化——出现次数低于 ``MIN_SUPPORT`` 的取值被并成"其他"，避免为每条样本
单开一个特征。
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any, Dict, List, Optional

import numpy as np

ROOM_RE = re.compile(r"(\d+)\s*室\s*(\d+)\s*厅")
DECORATIONS = {"精装": 2, "中装": 1, "简装": 1, "毛坯": 0}
FLOORS = {"高": 2, "中": 1, "低": 0}

NUMERIC = ["area", "rooms", "halls", "decoration", "floor", "south", "age"]
LABELS = {
    "area": "建筑面积", "rooms": "卧室数", "halls": "客厅数", "decoration": "装修等级",
    "floor": "楼层位置", "south": "朝南", "age": "房龄",
}
UNITS = {
    "area": "㎡", "rooms": "间", "halls": "间", "decoration": "0 毛坯/1 简装/2 精装",
    "floor": "0 低/1 中/2 高", "south": "1 是/0 否", "age": "年",
}

#: 一个取值至少出现这么多次才单独成列，否则并成"其他"
MIN_SUPPORT = 10

PRICE_BANDS = [
    (300.0, "300万以下"),
    (500.0, "300-500万"),
    (800.0, "500-800万"),
    (float("inf"), "800万以上"),
]


def to_number(value: Any) -> Optional[float]:
    """槽位里的数值是 varchar，统一在这里转成数字。"""
    if value is None or value == "":
        return None
    try:
        return float(str(value).replace(",", "").replace("㎡", "").replace("万", ""))
    except ValueError:
        return None


def split_layout(layout: Any) -> tuple:
    """``"2室1厅"`` → ``(2, 1)``。"""
    match = ROOM_RE.search(str(layout or ""))
    return (int(match.group(1)), int(match.group(2))) if match else (None, None)


def floor_level(text: Any) -> Optional[int]:
    """``"中楼层(共28层)"`` → ``1``。"""
    head = str(text or "")[:2]
    return next((level for key, level in FLOORS.items() if key in head), None)


def price_band(total: float) -> str:
    return next(label for upper, label in PRICE_BANDS if total < upper)


def to_sample(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """单条房源 → 建模样本；面积或户型缺失、越界时返回 ``None``。"""
    area = to_number(row.get("height"))
    rooms, halls = split_layout(row.get("type"))
    if area is None or rooms is None or not 5 <= area <= 1000:
        return None
    level = floor_level(row.get("illDuration"))
    total = to_number(row.get("weight"))
    return {
        "area": area, "rooms": float(rooms), "halls": float(halls),
        "decoration": float(DECORATIONS.get(str(row.get("gender") or "").strip(), 1)),
        "floor": float(level) if level is not None else None,
        "south": 1.0 if "南" in str(row.get("allergy") or "") else 0.0,
        "age": to_number(row.get("age")),
        "district": str(row.get("department") or "").strip() or "未填写",
        "weight": float(total) if total is not None and 10 <= total <= 10000 else None,
        "band": price_band(float(total)) if total is not None and 10 <= total <= 10000 else None,
        "layout": str(row.get("type") or ""),
        "content": str(row.get("content") or ""),
        "community": str(row.get("docHospital") or ""),
    }


def build_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """批量整理建模样本；总价缺失的行无法作为监督信号，直接剔除。"""
    samples = [sample for row in rows if (sample := to_sample(row)) is not None]
    return [sample for sample in samples if sample["weight"] is not None]


class Encoder:
    """把样本转成数值向量。分类取值用 one-hot，低频取值合并。"""

    def __init__(self, samples: List[Dict[str, Any]]) -> None:
        self.medians = {key: _median([sample[key] for sample in samples]) for key in NUMERIC}
        counts = Counter(sample["district"] for sample in samples)
        self.districts = sorted(name for name, count in counts.items() if count >= MIN_SUPPORT)
        self.names = NUMERIC + [f"区域={name}" for name in self.districts]
        self.labels = [LABELS[key] for key in NUMERIC] + self.districts

    def vector(self, sample: Dict[str, Any]) -> List[float]:
        values = [float(sample[key] if sample[key] is not None else self.medians[key]) for key in NUMERIC]
        values.extend(1.0 if sample["district"] == name else 0.0 for name in self.districts)
        return values

    def matrix(self, samples: List[Dict[str, Any]]) -> np.ndarray:
        return np.array([self.vector(sample) for sample in samples])


def _median(values: List[Optional[float]]) -> float:
    """缺失值用中位数补齐；整列都空时用 0，避免把 nan 喂进模型。"""
    present = [value for value in values if value is not None]
    return float(np.median(present)) if present else 0.0
