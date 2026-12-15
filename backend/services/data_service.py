"""数据采集落库服务：采集 → 入库（去重+版本快照）→ 更新数据源状态。

供 ``/api/data/refresh`` 接口与定时调度器共用。
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from flask import Flask

from backend.adapters.base import AdapterConfigError
from backend.repo.case_repo import CaseRepository
from backend.repo.source_repo import SourceRepository
from backend.runtime import get_profile
from backend.services.kpi_service import _to_number


class DataCollectionError(RuntimeError):
    """采集或入库失败。"""


class DatabaseUnavailable(DataCollectionError):
    """数据库不可用。"""


class DemoDataRejected(DataCollectionError):
    """采集源为 mock 时拒绝写库，避免演示数据污染真实数据（HTTP 409）。"""


def collect_once(
    app: Flask,
    source: Optional[str] = None,
    options: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """执行一次采集并落库，返回 ``{total, inserted, skipped, invalid, source}``。

    采集源由 ``source`` 显式指定（默认取 ``DATA_SOURCE`` 配置），与页面读取源
    （``DATA_READ_SOURCE``）分离；采集源为 ``mock`` 时拒绝写库，避免演示数据
    污染真实数据（见 docs/13 第 3.3 节）。

    数据源运行状态（开始/成功/失败）在内部记录；数据库不可用时抛
    :class:`DatabaseUnavailable`，采集源为 mock 时抛 :class:`DemoDataRejected`，
    适配器配置有问题时抛 :class:`AdapterConfigError`，其余采集/入库失败抛
    :class:`DataCollectionError`。
    """
    from backend.adapters.registry import create_adapter
    from backend.runtime import _adapter_options

    source = (source or app.config.get("DATA_SOURCE", "mock")).lower()
    if source == "mock":
        raise DemoDataRejected(
            "演示数据不入库：采集源为 mock，请改用 csv 或 crawler 后重试"
        )
    if options is None:
        options = _adapter_options(app, source)

    try:
        adapter = create_adapter(get_profile(app), source, **options)
    except ValueError as exc:
        raise AdapterConfigError(str(exc)) from exc
    db_config = app.config["DB_CONFIG"]
    case_repo = CaseRepository(db_config)
    source_repo = SourceRepository(db_config)
    code = adapter.key

    if not case_repo.ping():
        raise DatabaseUnavailable("数据库不可用，无法入库")

    source_repo.upsert_source(
        code,
        adapter.label,
        source_type=adapter.kind,
        description=f"定时/手动采集（DATA_SOURCE={code}）",
    )
    source_repo.record_run(code, "开始采集")

    try:
        rows = adapter.fetch()
    except (ValueError, FileNotFoundError) as exc:
        source_repo.record_failure(code, f"采集配置有误：{exc}")
        raise AdapterConfigError(str(exc)) from exc
    except Exception as exc:
        source_repo.record_failure(code, f"采集失败：{exc}")
        raise DataCollectionError(f"采集失败：{exc}") from exc

    try:
        result = case_repo.insert_with_version(
            rows, action="refresh", description=f"{code} 采集入库", update_existing=code == "crawler"
        )
    except Exception as exc:
        source_repo.record_failure(code, f"入库失败：{exc}")
        raise DataCollectionError(f"入库失败：{exc}") from exc

    message = f"采集 {len(rows)} 条，新增 {result.inserted}，更新 {result.updated}，无变化 {result.skipped}"
    if result.invalid:
        message += f"，数据异常跳过 {result.invalid}"
    if result.completeness is not None and result.completeness < 0.9:
        message += f"；字段完整率 {result.completeness:.0%} 低于 90%，请检查数据"
    source_repo.record_success(code, delta=result.inserted, message=message)

    return {
        "total": len(rows),
        "inserted": result.inserted,
        "updated": result.updated,
        "skipped": result.skipped,
        "invalid": result.invalid,
        "source": code,
    }


def historical_count(rows: List[Dict[str, Any]]) -> int:
    """数出其中的历史成交记录。

    历史成交的详情链接落在 ``/chengjiao/`` 下，在线挂牌在 ``/ershoufang/`` 下。
    两类数据的口径不同（成交价 vs 挂牌价、成交日期 vs 挂牌日期），
    混进 ``cases`` 会让大屏把它们当成同一批挂牌样本。
    """
    return sum(1 for row in rows if "/chengjiao/" in str(row.get("detailUrl") or ""))


def filter_rows(rows, department=None, type=None, gender=None, time=None):
    """按区域/户型/装修/挂牌日期过滤数据行（FR-10/FR-11）。

    ``time`` 按前缀匹配，约定传 ``MM``（如 "03"）或 ``MM.DD``（如 "03.15"）；
    其余字段精确匹配；参数为空时不过滤。返回新列表，不修改原数据。
    """
    filters = {
        "department": department,
        "type": type,
        "gender": gender,
        "time": time,
    }
    active = {
        key: str(value).strip()
        for key, value in filters.items()
        if value is not None and str(value).strip()
    }
    if not active:
        return rows

    result = []
    for row in rows:
        matched = True
        for key, value in active.items():
            cell = str(row.get(key) or "")
            if key == "time":
                if not cell.startswith(value):
                    matched = False
                    break
            elif cell != value:
                matched = False
                break
        if matched:
            result.append(row)
    return result


def aggregate_rows(rows, dimension):
    """按维度分组统计数量与均价（FR-12 区域地图、筛选联动、报告生成依赖）。

    ``dimension`` 取值 ``department``（区域）、``type``（户型）、``time``（月份，
    取挂牌日期前两位；**仅用于同一年的月度分布**）；返回按数量倒序的
    ``[{name, count, avgHeight, avgWeight}]``，均价单位与领域配置一致（㎡ / 万）。
    """
    buckets = {}
    for row in rows:
        if dimension == "time":
            key = str(row.get("time") or "")[:2]
        else:
            key = str(row.get(dimension) or "")
        if not key:
            key = "未填写"
        bucket = buckets.setdefault(
            key, {"count": 0, "height_sum": 0.0, "height_n": 0, "weight_sum": 0.0, "weight_n": 0}
        )
        bucket["count"] += 1
        height = _to_number(row.get("height"))
        weight = _to_number(row.get("weight"))
        if height is not None:
            bucket["height_sum"] += height
            bucket["height_n"] += 1
        if weight is not None:
            bucket["weight_sum"] += weight
            bucket["weight_n"] += 1

    items = []
    for name, bucket in buckets.items():
        items.append(
            {
                "name": name,
                "count": bucket["count"],
                "avgHeight": round(bucket["height_sum"] / bucket["height_n"], 1) if bucket["height_n"] else None,
                "avgWeight": round(bucket["weight_sum"] / bucket["weight_n"], 1) if bucket["weight_n"] else None,
            }
        )
    items.sort(key=lambda item: -item["count"])
    return items
