"""Read-only functions available to the housing Agent."""
from bisect import bisect_right
from collections import Counter
from math import isfinite

import numpy as np

from backend.services.data_service import aggregate_rows, filter_rows
from backend.services.kpi_service import _to_number, average

DIMENSIONS = ["department", "type", "gender", "time", "docHospital"]
FILTERS = {
    "department": {"type": "string", "description": "区域全名"},
    "type": {"type": "string", "description": "完整户型，如 2室1厅"},
    "gender": {"type": "string", "description": "装修"},
    "time": {"type": "string", "pattern": r"^\d{2}(\.\d{2})?$", "description": "月份 MM 或挂牌日期 MM.DD。数据不包含年份"},
    "bedrooms": {"type": "integer", "minimum": 0, "maximum": 20, "description": "卧室数量，如两居传 2"},
    "min_price": {"type": "number", "minimum": 0},
    "max_price": {"type": "number", "minimum": 0},
    "min_area": {"type": "number", "minimum": 0},
    "max_area": {"type": "number", "minimum": 0},
}
DIMENSION = {"type": "string", "enum": DIMENSIONS}


def select_rows(rows, filters):
    filters = filters.copy()
    bedrooms = filters.pop("bedrooms", None)
    if bedrooms is not None:
        rows = [row for row in rows if str(row.get("type") or "").startswith(f"{bedrooms}室")]
    for name, slot in (("price", "weight"), ("area", "height")):
        lower = filters.pop(f"min_{name}", 0)
        upper = filters.pop(f"max_{name}", float("inf"))
        if lower > upper:
            raise ValueError("范围下限不能超过上限")
        if lower or upper != float("inf"):
            rows = [row for row in rows if (value := _to_number(row.get(slot))) is not None and lower <= value <= upper]
    return filter_rows(rows, **filters)


def query_cases(rows, limit=10, **filters):
    rows = select_rows(rows, filters)
    fields = ("department", "type", "docHospital", "time", "height", "weight", "gender")
    return {"total": len(rows), "items": [{key: row.get(key) for key in fields} for row in rows[:limit]]}


def aggregate_stats(rows, dimension, **filters):
    rows = select_rows(rows, filters)
    groups = aggregate_rows(rows, dimension)
    return {
        "total": len(rows), "groupCount": len(groups), "avgWeight": average(rows, "weight"),
        "avgHeight": average(rows, "height"), "items": groups[:50],
    }


def price_distribution(rows, thresholds, **filters):
    if sorted(set(thresholds)) != thresholds or not all(map(isfinite, thresholds)):
        raise ValueError("价格分界值必须严格递增")
    counts = Counter()
    missing = 0
    for row in select_rows(rows, filters):
        price = _to_number(row.get("weight"))
        if price is None or not isfinite(price):
            missing += 1
        else:
            counts[bisect_right(thresholds, price)] += 1
    labels = [f"< {thresholds[0]}"]
    labels.extend(f"[{low}, {high})" for low, high in zip(thresholds, thresholds[1:]))
    labels.append(f"≥ {thresholds[-1]}")
    return {"missing": missing, "items": [{"name": label, "count": counts[i]} for i, label in enumerate(labels)]}


def list_meta(rows, dimension):
    values = Counter(str(row.get(dimension) or "") for row in rows)
    if dimension == "time":
        values = Counter(str(row.get("time") or "")[:2] for row in rows)
    values.pop("", None)
    return {"values": [value for value, _ in values.most_common(100)]}


def render_chart(result, chart_type, metric):
    items = [{"name": item["name"], "value": item[metric]} for item in result["items"] if item.get(metric) is not None]
    if not items:
        raise ValueError("来源没有所选指标")
    labels = {"count": "房源数量（套）", "avgWeight": "平均总价（万元）", "avgHeight": "平均面积（㎡）"}
    return {"type": chart_type, "title": labels[metric], "items": items}


def draft_report(rows, title, dimension, **filters):
    stats = aggregate_stats(rows, dimension, **filters)
    return {
        "title": title,
        "summary": {key: stats[key] for key in ("total", "avgWeight", "avgHeight")},
        "dimension": dimension,
        "groups": stats["items"],
    }


def predict_price(rows, area, rooms, halls=1, district=None, age=None):
    """用与预测页同一套特征和模型（线性回归）估算挂牌总价。"""
    from backend.ml.estimators import LinearRegressor
    from backend.ml.features import Encoder, build_rows, to_sample

    samples = build_rows(rows)
    if len(samples) < 10:
        raise ValueError(f"可训练样本只有 {len(samples)} 条，不足以训练价格模型")
    encoder = Encoder(samples)
    model = LinearRegressor().fit(encoder.matrix(samples), [sample["weight"] for sample in samples])
    sample = to_sample({
        "height": area, "type": f"{rooms}室{halls}厅", "gender": None,
        "illDuration": None, "allergy": None, "age": age, "department": district,
    })
    if sample is None:
        raise ValueError("面积或户型不合法")
    value = float(model.predict(np.asarray([encoder.vector(sample)]))[0])
    return {
        "value": round(value, 1), "unit": "万元", "samples": len(samples),
        "district": sample["district"],
        "note": f"线性回归，{encoder.districts and '含区域' or '不含区域'}特征，"
                f"{len(samples)} 条样本；样本少时误差较大，仅供参考",
    }


def find_similar(rows, text, top_k=3):
    from backend.ml.service import similar

    return {"items": similar(rows, text, top_k)}


REGISTRY = {
    "query_cases": (query_cases, "筛选房源，返回样本明细与匹配总数。价格单位万元，面积单位㎡", {**FILTERS, "limit": {"type": "integer", "minimum": 1, "maximum": 50}}, []),
    "aggregate_stats": (aggregate_stats, "按区域、户型、装修、月份或小区统计数量、均价和面积", {**FILTERS, "dimension": DIMENSION}, ["dimension"]),
    "price_distribution": (price_distribution, "按递增的万元分界值统计价格分布", {**FILTERS, "thresholds": {"type": "array", "minItems": 1, "maxItems": 12, "items": {"type": "number", "minimum": 0}}}, ["thresholds"]),
    "list_meta": (list_meta, "查询维度取值，用于匹配数据实际用词", {"dimension": DIMENSION}, ["dimension"]),
    "draft_report": (draft_report, "生成带指标与分组数据的房源分析报告草稿", {
        **FILTERS, "title": {"type": "string", "maxLength": 100}, "dimension": DIMENSION,
    }, ["title", "dimension"]),
    "render_chart": (render_chart, "将本轮统计或价格分箱工具返回的 result_id 转为图表", {
        "result_id": {"type": "string"},
        "chart_type": {"type": "string", "enum": ["bar", "line", "pie"]},
        "metric": {"type": "string", "enum": ["count", "avgWeight", "avgHeight"]},
    }, ["result_id", "chart_type", "metric"]),
    "predict_price": (predict_price, "用已训练的线性回归估算挂牌总价，单位万元；返回样本量与可信度说明", {
        "area": {"type": "number", "minimum": 5, "maximum": 1000},
        "rooms": {"type": "integer", "minimum": 1, "maximum": 9},
        "halls": {"type": "integer", "minimum": 0, "maximum": 5},
        "district": {"type": "string", "description": "区域全名，以 list_meta 返回的取值为准"},
        "age": {"type": "number", "minimum": 0, "maximum": 100},
    }, ["area", "rooms"]),
    "find_similar": (find_similar, "按标题字符相似度检索相似房源", {
        "text": {"type": "string", "minLength": 2, "maxLength": 200},
        "top_k": {"type": "integer", "minimum": 1, "maximum": 10},
    }, ["text"]),
}


def declarations():
    return [
        {"type": "function", "function": {
            "name": name, "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required, "additionalProperties": False},
        }}
        for name, (_, description, properties, required) in REGISTRY.items()
    ]
