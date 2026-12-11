"""大屏聚合接口。"""

from __future__ import annotations

import json
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request, Response

from backend.adapters.csv_adapter import CsvAdapter
from backend.config import PROJECT_DIR
from backend.repo.case_repo import CaseRepository
from backend.repo.source_repo import SourceRepository
from backend.services.market_activity import online_activity
from backend.runtime import csv_source, get_profile, get_rows, get_snapshot
from backend.services import chart_service, kpi_service

bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")


@bp.get("/overview")
def overview():
    """一次返回大屏所需全部数据，前端只渲染不计算。"""
    app = current_app
    profile = get_profile(app)
    rows = get_rows(app)

    return jsonify(
        {
            "code": 200,
            "message": "success",
            "data": {
                "domain": profile.name,
                "title": profile.title,
                "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "kpi": kpi_service.summarize(rows, profile),
                "charts": chart_service.build_all(rows, profile),
            },
        }
    )


@bp.get("/cases")
def cases():
    """分页返回明细，供大屏列表使用。"""
    app = current_app
    profile = get_profile(app)
    limit = min(int(request.args.get("limit", 50)), 500)
    rows = get_rows(app)
    return jsonify(
        {
            "code": 200,
            "message": "success",
            "data": {
                "total": len(rows),
                "slots": profile.slots,
                "labels": [profile.label(slot) for slot in profile.slots],
                "items": rows[:limit],
            },
        }
    )


@bp.get("/snapshot")
def snapshot():
    """Return a bounded batch for dashboard filtering and its actual read source."""
    if request.args.get("dataset") == "historical":
        profile = get_profile(current_app)
        if profile.name != "house":
            return jsonify({"code": 404, "message": "此领域没有北京历史样本", "data": None}), 404
        path = PROJECT_DIR / "data" / "kaggle_beijing_2017.csv"
        stamp = f"kaggle-{path.stat().st_mtime_ns}-{path.with_suffix('.meta.json').stat().st_mtime_ns}"
        cached = current_app.extensions.get("housing_history")
        if not cached or cached[1]["revision"] != stamp:
            source = {**csv_source(path), "kind": "csv", "revision": stamp, "autoRefresh": False}
            if not source.get("year"):
                return jsonify({"code": 503, "message": "历史数据来源校验失败", "data": None}), 503
            rows = [{**row, "year": source["year"]} for row in CsvAdapter(profile, path=str(path)).fetch()]
            cached = current_app.extensions["housing_history"] = rows, source
        rows, source = cached
    else:
        rows, source = get_snapshot(current_app)
    revision = source["revision"]
    if request.if_none_match.contains_weak(revision):
        response = Response(status=304)
        response.set_etag(revision)
        return response
    activity = None
    if source.get("recordKind") == "online_listings":
        cached_activity = current_app.extensions.get("housing_market_activity")
        if cached_activity is None or cached_activity[0] != revision:
            try:
                timestamps = CaseRepository(current_app.config["DB_CONFIG"]).listing_first_seen()
                cached_activity = (revision, online_activity(rows, timestamps))
                current_app.extensions["housing_market_activity"] = cached_activity
            except Exception:
                current_app.logger.warning("读取挂牌采集历史失败", exc_info=True)
                cached_activity = (revision, None)
        activity = cached_activity[1]
    response = jsonify({
        "code": 200, "message": "success",
        "data": {
            "items": rows[:5000],
            "total": len(rows),
            "complete": len(rows) <= 5000,
            "source": source,
            "activity": activity,
        },
    })
    response.set_etag(revision)
    response.cache_control.private = True
    response.cache_control.no_cache = True
    return response


@bp.get("/historical-trend")
def historical_trend():
    path = PROJECT_DIR / "data" / "kaggle_beijing_monthly.json"
    if not path.is_file():
        return jsonify({"code": 503, "message": "历史月度统计尚不可用", "data": None}), 503
    return jsonify({"code": 200, "message": "success", "data": json.loads(path.read_text(encoding="utf-8"))})


@bp.get("/collection-status")
def collection_status():
    try:
        source = SourceRepository(current_app.config["DB_CONFIG"]).get_source("crawler") or {}
    except Exception:
        return jsonify({"code": 503, "message": "采集状态暂不可用", "data": None}), 503
    success = source.get("last_success_at")
    attempt = source.get("last_run_at")
    return jsonify({"code": 200, "message": "success", "data": {
        "lastSuccess": success.isoformat() if success else None,
        "lastRun": attempt.isoformat() if attempt else None,
        "lastMessage": source.get("last_message"),
        "status": source.get("status"),
        "scheduled": current_app.config.get("SCHEDULER_ENABLED", False),
        "intervalSeconds": current_app.config.get("SCHEDULER_INTERVAL"),
    }})
