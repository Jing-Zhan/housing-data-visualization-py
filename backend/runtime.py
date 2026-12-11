"""运行时上下文：领域配置、数据源与演示数据的加载与缓存。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from flask import Flask

from backend.adapters.base import AdapterConfigError, DataSourceAdapter
from backend.adapters.registry import create_adapter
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
        return cached if limit is None else cached[:limit]

    if app.config.get("DATA_READ_SOURCE") == "db":
        try:
            from backend.repo.case_repo import CaseRepository

            repo = CaseRepository(app.config["DB_CONFIG"])
            if repo.ping():
                rows = repo.list_cases(limit=limit or 5000)
                if rows:
                    app.extensions[ROWS_KEY] = rows
                    return rows
        except Exception:
            app.logger.warning("读取数据库失败，回退到适配器数据")

    rows = fetch_from_adapter(app, limit=limit)
    app.extensions[ROWS_KEY] = rows
    return rows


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
