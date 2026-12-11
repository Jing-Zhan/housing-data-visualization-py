"""大屏聚合接口。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from sqlite3 import Error as HistoryDatabaseError

from flask import Blueprint, current_app, jsonify, request, Response

from backend.adapters.csv_adapter import CsvAdapter
from backend.config import PROJECT_DIR
from backend.repo.market_history import load_market_history
from backend.repo.case_repo import CaseRepository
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
    database = Path(current_app.config.get("MARKET_HISTORY_DB") or Path(current_app.instance_path) / "market_history.sqlite3")
    try:
        data = load_market_history(PROJECT_DIR / "data", database)
    except (OSError, HistoryDatabaseError):
        current_app.logger.exception("历史成交库读取失败")
        return jsonify({"code": 503, "message": "历史数据暂不可用", "data": None}), 503
    return jsonify({"code": 200, "message": "success", "data": data})
