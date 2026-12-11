"""Market observations derived from recorded collection versions."""
from collections import Counter
from datetime import datetime
from statistics import median

from backend.services.kpi_service import _to_number


def online_activity(rows, first_seen):
    """Count a listing once, using its first successful collection timestamp."""
    daily = Counter()
    monthly = Counter()
    recent = []
    baseline = min(first_seen.values(), default=None)
    for stamp in first_seen.values():
        daily[stamp.strftime("%Y-%m-%d")] += 1
        monthly[stamp.strftime("%Y-%m")] += 1
    for row in rows:
        stamp = first_seen.get(row.get("detailUrl"))
        if stamp is None:
            continue
        recent.append({
            "title": row.get("content") or row.get("type") or "挂牌房源",
            "department": row.get("department"),
            "price": row.get("weight"),
            "area": row.get("height"),
            "url": row["detailUrl"],
            "firstSeen": stamp.isoformat(),
        })
    recent.sort(key=lambda item: (item["firstSeen"], item["url"]), reverse=True)
    unit_prices = [
        price * 10000 / area
        for row in rows
        if row.get("detailUrl") in first_seen
        and (area := _to_number(row.get("height"))) and area > 0
        and (price := _to_number(row.get("weight"))) is not None
    ]
    today = datetime.now().strftime("%Y-%m-%d")
    return {
        "discoveredCount": len(first_seen),
        "startedAt": baseline.isoformat() if baseline else None,
        "today": daily[today],
        "recent": recent[:12],
        "unitPrice": round(median(unit_prices)) if unit_prices else None,
        "daily": [{"period": period, "count": count} for period, count in sorted(daily.items())],
        "monthly": [{"period": period, "count": count} for period, count in sorted(monthly.items())],
    }
