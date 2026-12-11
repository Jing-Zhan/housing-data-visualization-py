"""模型预测接口：模型清单、按模型预测、交叉验证指标、相似房源检索。

算法与训练放在 ``backend/ml/``，这里只做参数校验和 JSON 组装。
``dataset`` 参数决定用哪份训练数据，返回值里带上快照 revision，
前端因此能标明"这些指标算在哪一批数据上"。
"""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from backend.ml.service import NotEnoughData, catalogue, load_state, predict, similar
from backend.runtime import get_snapshot

bp = Blueprint("predict", __name__, url_prefix="/api/ai")


def _envelope(data, status=200, message="success"):
    return jsonify({"code": status, "message": message, "data": data}), status


def _dataset(value=None) -> str:
    return str(value or request.args.get("dataset") or "online")


@bp.get("/models")
def models():
    """可选择的模型清单，带 5 折交叉验证指标。"""
    return _envelope(catalogue(current_app, _dataset()))


@bp.get("/model")
def model_info():
    """模型评估页用的汇总：状态、样本量、每个模型的指标与混淆矩阵。"""
    data = catalogue(current_app, _dataset())
    return _envelope({
        "status": "ready" if data["samples"] >= 10 else "not_trained",
        **data,
    })


@bp.post("/predict")
def run_predict():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _envelope(None, 400, "请求必须是 JSON 对象")
    model_id = payload.get("modelId")
    if not isinstance(model_id, str) or not model_id:
        return _envelope(None, 400, "modelId 不能为空")
    inputs = payload.get("inputs") or {}
    if not isinstance(inputs, dict):
        return _envelope(None, 400, "inputs 必须是对象")
    try:
        return _envelope(predict(current_app, _dataset(payload.get("dataset")), model_id, inputs))
    except NotEnoughData as exc:
        return _envelope(None, 409, str(exc))
    except ValueError as exc:
        return _envelope(None, 400, str(exc))


@bp.post("/similar")
def run_similar():
    payload = request.get_json(silent=True) or {}
    text = str(payload.get("content") or "").strip()
    if not text:
        return _envelope(None, 400, "content 不能为空")
    top_k = min(int(payload.get("topK") or 5), 10)
    rows, source = get_snapshot(current_app)
    items = similar(rows, text, top_k)
    return _envelope({"input": text, "topK": top_k, "total": len(items), "items": items,
                      "readRevision": source["revision"]})
