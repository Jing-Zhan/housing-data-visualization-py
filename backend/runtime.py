"""运行时上下文：领域配置、数据源与演示数据的加载与缓存。"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from uuid import uuid4
from pathlib import Path
from typing import Any, Dict, List, Optional

from flask import Flask

from backend.adapters.base import AdapterConfigError, DataSourceAdapter
from backend.adapters.csv_adapter import CsvAdapter
from backend.adapters.registry import create_adapter
from backend.config import PROJECT_DIR
from backend.domain.profile import DomainProfile

PROFILE_KEY = "domain_profile"
ADAPTER_KEY = "data_adapter"
ROWS_KEY = "data_rows"


def init_runtime(app: Flask) -> DomainProfile:
    """应用启动时加载领域配置与数据源适配器。"""
    profile = DomainProfile.load(app.config["DOMAIN"], app.config["DOMAIN_DIR"])
    kind = app.config.get("DATA_SOURCE", "mock")
    adapter = create_adapter(profile, kind, **_adapter_options(app, kind))
    app.extensions[PROFILE_KEY] = profile
    app.extensions[ADAPTER_KEY] = adapter
    app.extensions[ROWS_KEY] = None
    return profile


def _adapter_options(app: Flask, kind: str) -> Dict[str, Any]:
    """按数据源类型组装适配器参数（配置出口，见 docs/13 第 3.2 节）。"""
    kind = (kind or "mock").lower()
    if kind == "mock":
        return {"rows": app.config.get("MOCK_ROWS", 300)}
    if kind == "csv":
        return {"path": app.config.get("CSV_PATH", "")}
    if kind == "crawler":
        return {
            "city": app.config.get("CRAWLER_CITY", "bj"),
            "pages": app.config.get("CRAWLER_PAGES", 1),
            "limit": app.config.get("CRAWLER_LIMIT", 30),
            "interval": app.config.get("CRAWLER_INTERVAL", 5),
        }
    return {}


def get_profile(app: Flask) -> DomainProfile:
    profile = app.extensions.get(PROFILE_KEY)
    if profile is None:
        profile = init_runtime(app)
    return profile


def get_adapter(app: Flask) -> DataSourceAdapter:
    adapter = app.extensions.get(ADAPTER_KEY)
    if adapter is None:
        init_runtime(app)
        adapter = app.extensions[ADAPTER_KEY]
    return adapter


def get_rows(app: Flask, limit: Optional[int] = None, refresh: bool = False) -> List[Dict[str, Any]]:
    """读取数据行，默认缓存一次，避免每次请求都重新生成。

    数据来源由 ``DATA_READ_SOURCE`` 控制：
    - ``mock``（默认）：适配器缓存，行为与之前一致，前端无感；
    - ``db``：数据库优先，库不可用或为空时回退适配器（评审第三轮结构性问题修复）。
    """
    cached = app.extensions.get(ROWS_KEY)
    if cached is not None and not refresh:
        rows, _ = cached
        return rows if limit is None else rows[:limit]

    if app.config.get("DATA_READ_SOURCE") == "db":
        collecting = get_adapter(app).key == "crawler"
        # 标签描述的是"库里这批数据从哪来"，与调度器开没开无关；调度器状态只决定空库时是否等待增量。
        record_kind = "online_listings" if collecting else None
        online = collecting and app.config.get("SCHEDULER_ENABLED")
        try:
            from backend.repo.case_repo import CaseRepository

            repo = CaseRepository(app.config["DB_CONFIG"])
            if repo.ping():
                rows = repo.list_cases(limit=5000)
                if rows or online:
                    source = {"kind": "db", "label": "本地数据库"}
                    if record_kind:
                        source["recordKind"] = record_kind
                    cache_snapshot(app, rows, source)
                    return rows if limit is None else rows[:limit]
        except Exception:
            app.logger.warning("数据库读取失败")
        if online:
            if cached is not None:
                return cached[0] if limit is None else cached[0][:limit]
            cache_snapshot(app, [], {"kind": "unavailable", "label": "在线采集数据库暂不可用"})
            return []

    rows = fetch_from_adapter(app)
    adapter = get_adapter(app)
    source = {"kind": adapter.key, "label": adapter.label}
    if adapter.key == "csv":
        source.update(csv_source(Path(adapter.options["path"])))
        if source.get("year"):
            rows = [{**row, "year": source["year"]} for row in rows]
    cache_snapshot(app, rows, source)
    return rows if limit is None else rows[:limit]


def cache_snapshot(app: Flask, rows: List[Dict[str, Any]], source: dict) -> None:
    app.extensions[ROWS_KEY] = (rows, {
        **source,
        "revision": uuid4().hex,
        "loadedAt": datetime.now(timezone.utc).isoformat(),
        "autoRefresh": app.config.get("DATA_READ_SOURCE") == "db",
    })


def get_snapshot(app: Flask) -> tuple:
    get_rows(app)
    return app.extensions[ROWS_KEY]


def csv_source(path: Path) -> dict:
    """Read provenance attached to this file, without assigning years to other datasets."""
    try:
        meta = json.loads(path.with_suffix(".meta.json").read_text(encoding="utf-8"))
        if not isinstance(meta, dict):
            return {}
        checksum = meta.get("output_sha256")
        if checksum:
            raw = path.read_bytes()
            canonical = raw.replace(b"\r\n", b"\n")
            if not any(hashlib.sha256(content).hexdigest() == checksum for content in
                       (raw, canonical, canonical.replace(b"\n", b"\r\n"))):
                return {}
    except (OSError, ValueError):
        return {}
    historical = meta.get("record_kind") == "historical_transaction"
    year = meta.get("trade_year")
    collected_at = meta.get("collected_at")
    if not historical and isinstance(collected_at, str) and collected_at[:4].isdigit():
        year = int(collected_at[:4])
    return {
        "label": meta.get("source") or "离线文件",
        "recordKind": "historical_transaction" if historical else "listing_snapshot" if collected_at else "file",
        "year": year if type(year) is int and 1900 <= year <= 2099 else None,
        "city": meta.get("city"),
        "collectedAt": collected_at,
    }


def history_snapshot(app: Flask) -> tuple:
    """北京历史成交样本（Kaggle 离线集），与在线挂牌快照分开缓存。

    行情页和大屏历史趋势、模型预测的训练数据都用这一份，
    保证同一条数据在各处只有一种口径。文件未换时复用上一次解析结果。
    """
    path = PROJECT_DIR / "data" / "kaggle_beijing_2017.csv"
    stamp = f"kaggle-{path.stat().st_mtime_ns}-{path.with_suffix('.meta.json').stat().st_mtime_ns}"
    cached = app.extensions.get("housing_history")
    if cached and cached[1]["revision"] == stamp:
        return cached
    source = {**csv_source(path), "kind": "csv", "revision": stamp, "autoRefresh": False}
    if not source.get("year"):
        raise AdapterConfigError("历史数据来源校验失败：meta 缺少有效年份或文件已改动")
    rows = [{**row, "year": source["year"]} for row in CsvAdapter(get_profile(app), path=str(path)).fetch()]
    app.extensions["housing_history"] = rows, source
    return rows, source


def fetch_from_adapter(app: Flask, limit: Optional[int] = None) -> List[Dict[str, Any]]:
    """调用适配器取数，并把配置类异常转成 :class:`AdapterConfigError`。

    适配器在缺少参数或文件不存在时抛 ``ValueError`` / ``FileNotFoundError``，
    这类问题由配置引起，接口层统一返回 400，与真正的服务端故障区分开。
    """
    try:
        return get_adapter(app).fetch(limit=limit)
    except (ValueError, FileNotFoundError) as exc:
        raise AdapterConfigError(str(exc)) from exc


def refresh_rows(app: Flask, limit: Optional[int] = None) -> List[Dict[str, Any]]:
    return get_rows(app, limit=limit, refresh=True)
