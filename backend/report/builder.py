"""报告数据块：全部从当前读取源现算，不写死任何示例数字。"""

from __future__ import annotations

from datetime import datetime
from statistics import median
from typing import Any, Dict, List

from flask import Flask

from backend.ml.features import price_band, to_number
from backend.runtime import get_profile, get_snapshot
from backend.services.data_service import aggregate_rows, filter_rows

TEMPLATES = {
    "tpl-month": {
        "title": "市场月报",
        "desc": "概览指标 + 区域分布 + 户型结构 + 价格分档",
        "sections": ("overview", "districts", "layouts", "bands"),
    },
    "tpl-region": {
        "title": "区域分析",
        "desc": "区域排名 + 均价对比 + 明细样本",
        "sections": ("overview", "districts", "samples"),
    },
    "tpl-summary": {
        "title": "市场摘要",
        "desc": "只保留核心指标与关键结论",
        "sections": ("overview", "bands"),
    },
}

RECORD_KIND = {
    "online_listings": "在线挂牌快照",
    "historical_transaction": "历史成交样本",
    "listing_snapshot": "离线挂牌快照",
}


def _metrics(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    prices = [value for value in (to_number(row.get("weight")) for row in rows) if value is not None]
    areas = [value for value in (to_number(row.get("height")) for row in rows) if value is not None]
    units = [price / area for price, area in zip(prices, areas) if area]
    return {
        "total": len(rows),
        "avgPrice": round(sum(prices) / len(prices), 1) if prices else None,
        "medianPrice": round(median(prices), 1) if prices else None,
        "minPrice": round(min(prices), 1) if prices else None,
        "maxPrice": round(max(prices), 1) if prices else None,
        "avgArea": round(sum(areas) / len(areas), 1) if areas else None,
        "avgUnitPrice": round(sum(units) / len(units), 1) if units else None,
    }


def _bands(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    counts: Dict[str, int] = {}
    for row in rows:
        price = to_number(row.get("weight"))
        if price is None or not 10 <= price <= 10000:
            continue
        label = price_band(price)
        counts[label] = counts.get(label, 0) + 1
    order = ["300万以下", "300-500万", "500-800万", "800万以上"]
    return [{"name": name, "count": counts.get(name, 0)} for name in order]


def build(app: Flask, template_id: str, title: str, filters: Dict[str, Any]) -> Dict[str, Any]:
    """按筛选条件现算报告；数据来源就是页面上看的那份快照。"""
    rows, source = get_snapshot(app)
    profile = get_profile(app)
    matched = filter_rows(
        rows,
        department=filters.get("department") or None,
        type=filters.get("type") or None,
        gender=filters.get("gender") or None,
        time=filters.get("time") or None,
    )
    template = TEMPLATES[template_id]
    groups = aggregate_rows(matched, "department")
    return {
        "templateId": template_id,
        "templateName": template["title"],
        "sections": list(template["sections"]),
        "title": title or f"{profile.title} · {template['title']}",
        "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "domain": profile.name,
        "filters": {key: value for key, value in filters.items() if value},
        "source": {
            "label": source.get("label"),
            "kind": source.get("kind"),
            "recordKind": RECORD_KIND.get(source.get("recordKind"), "未标注"),
            "revision": source.get("revision"),
            "loadedAt": source.get("loadedAt"),
            "recordCount": len(rows),
        },
        "matched": len(matched),
        "metrics": _metrics(matched),
        "districts": groups[:10],
        "layouts": aggregate_rows(matched, "type")[:8],
        "bands": _bands(matched),
        "decorations": [
            {"name": name or "未填写", "count": count}
            for name, count in _count(matched, "gender")[:6]
        ],
        "samples": [
            {key: row.get(key) for key in ("department", "docHospital", "type", "gender", "height", "weight", "time")}
            for row in matched[:15]
        ],
    }


def _count(rows: List[Dict[str, Any]], key: str) -> List[tuple]:
    counter: Dict[str, int] = {}
    for row in rows:
        name = str(row.get(key) or "")
        counter[name] = counter.get(name, 0) + 1
    return sorted(counter.items(), key=lambda item: -item[1])
