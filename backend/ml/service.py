"""训练、评估与推理编排：训练数据来源与页面上看到的数据一一对应。"""

from __future__ import annotations

from collections import Counter
from math import sqrt
from typing import Any, Dict, List

import numpy as np
from flask import Flask

from backend.ml.estimators import classification_metrics, regression_metrics
from backend.ml.features import LABELS, UNITS, Encoder, build_rows, to_sample
from backend.ml.registry import DATASETS, FOLDS, MODELS, MODEL_INDEX, TABULAR_INPUTS, TEXT_INPUTS
from backend.runtime import get_snapshot, history_snapshot

STATE_PREFIX = "ml_state:"
MIN_SAMPLES = 2 * FOLDS


class NotEnoughData(ValueError):
    """落库样本不足，无法训练。"""


def dataset_rows(app: Flask, dataset: str) -> tuple:
    if dataset not in DATASETS:
        raise ValueError(f"未知训练数据：{dataset}，可选 {', '.join(DATASETS)}")
    return history_snapshot(app) if dataset == "history" else get_snapshot(app)


def load_state(app: Flask, dataset: str) -> Dict[str, Any]:
    """按快照 revision 缓存样本与交叉验证结果，数据变了自动重算。"""
    rows, source = dataset_rows(app, dataset)
    revision = source["revision"]
    key = STATE_PREFIX + dataset
    state = app.extensions.get(key)
    if state and state["revision"] == revision:
        return state
    samples = build_rows(rows)
    state = {
        "dataset": dataset, "revision": revision, "rows": len(rows), "samples": samples,
        "encoder": Encoder(samples), "evaluation": None, "cv": None,
        "loadedAt": source.get("loadedAt"), "label": source.get("label"),
    }
    app.extensions[key] = state
    return state


def _require(state: Dict[str, Any]) -> None:
    if len(state["samples"]) < MIN_SAMPLES:
        raise NotEnoughData(f"可训练样本只有 {len(state['samples'])} 条，至少需要 {MIN_SAMPLES} 条")


def _xy(spec: Dict[str, Any], state: Dict[str, Any]) -> tuple:
    samples = state["samples"]
    if spec["features"] == "text":
        return [s["content"] for s in samples], [s["layout"] for s in samples]
    return state["encoder"].matrix(samples), [s[spec["target"]] for s in samples]


def _folds(count: int, seed: int = 42) -> List[np.ndarray]:
    return list(np.array_split(np.random.default_rng(seed).permutation(count), FOLDS))


def cross_validate(spec: Dict[str, Any], state: Dict[str, Any]) -> tuple:
    """5 折交叉验证：每折留一份做测试、其余训练。

    返回 ``(metrics, predictions)``；``predictions`` 逐样本保留折外预测值，
    前端用它画"真实 vs 预测"散点，这是判断模型好坏最直接的一张图。
    """
    X, y = _xy(spec, state)
    text = spec["features"] == "text"
    predictions: List[Any] = [None] * len(X)
    for test in _folds(len(X)):
        train = np.setdiff1d(np.arange(len(X)), test)
        model = spec["build"]().fit([X[i] for i in train] if text else X[train], [y[i] for i in train])
        for index in test:
            predictions[index] = (
                model.predict_proba(X[index]) if spec["task"] == "classification"
                else float(model.predict(np.asarray([X[index]]))[0])
            )
    if spec["task"] == "regression":
        return {"task": "regression", **regression_metrics(np.array(predictions), np.array(y, dtype=float))}, predictions
    labels = [max(item, key=item.get) for item in predictions]
    return {"task": "classification", **classification_metrics([str(v) for v in y], labels, sorted({str(v) for v in y}))}, predictions


def _usable(spec: Dict[str, Any], state: Dict[str, Any]) -> bool:
    """该数据集是否具备这个模型需要的字段。

    历史成交样本没有原始标题（``content`` 全空），文本分类在上面能"训练"出
    一个高准确率却毫无意义的模型——直接判为不可用，不给假指标。
    """
    return spec.get("requires") != "content" or any(sample["content"] for sample in state["samples"])


def evaluate_all(app: Flask, state: Dict[str, Any]) -> tuple:
    if state["evaluation"] is None:
        evaluation, cv = {}, {}
        for spec in MODELS:
            if len(state["samples"]) < MIN_SAMPLES:
                evaluation[spec["id"]] = {"status": "insufficient", "message": f"样本不足：{len(state['samples'])} 条"}
                cv[spec["id"]] = []
            elif not _usable(spec, state):
                evaluation[spec["id"]] = {"status": "unavailable", "message": "该数据集的标题描述字段为空，无法做文本分类"}
                cv[spec["id"]] = []
            else:
                evaluation[spec["id"]], cv[spec["id"]] = cross_validate(spec, state)
        state["evaluation"], state["cv"] = evaluation, cv
    return state["evaluation"], state["cv"]


def _inputs(state: Dict[str, Any], spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    """按数据集实际可用取值生成表单：没有区县选项时就不显示区域。"""
    if spec["features"] == "text":
        return TEXT_INPUTS
    form = [dict(item) for item in TABULAR_INPUTS]
    if state["encoder"].districts:
        form.insert(0, {
            "key": "district", "label": "区域", "type": "select", "default": state["encoder"].districts[0],
            "options": [{"value": name, "label": name} for name in state["encoder"].districts],
        })
    return form


def catalogue(app: Flask, dataset: str) -> Dict[str, Any]:
    """模型清单：前端下拉与模型评估页共用同一份结果。"""
    state = load_state(app, dataset)
    evaluation, _ = evaluate_all(app, state)
    encoder = state["encoder"]
    return {
        "dataset": dataset,
        "datasetLabel": DATASETS[dataset],
        "sourceLabel": state["label"],
        "revision": state["revision"],
        "loadedAt": state["loadedAt"],
        "sourceRows": state["rows"],
        "samples": len(state["samples"]),
        "folds": FOLDS,
        "districts": encoder.districts,
        "features": [{"key": key, "label": LABELS[key], "unit": UNITS[key]} for key in LABELS]
        + [{"key": f"区域={name}", "label": f"区域={name}", "unit": ""} for name in encoder.districts],
        "models": [
            {
                "id": spec["id"], "name": spec["name"], "task": spec["task"], "target": spec["target"],
                "unit": spec["unit"], "description": spec["description"],
                "inputs": _inputs(state, spec), "metrics": evaluation[spec["id"]],
            }
            for spec in MODELS
        ],
    }


def _sample_from_inputs(inputs: Dict[str, Any], encoder: Encoder) -> Dict[str, Any]:
    """表单值还原成槽位后再走同一套 ``to_sample``，特征口径只有一份。"""
    row = {
        "height": inputs.get("area"),
        "type": f"{inputs.get('rooms')}室{inputs.get('halls')}厅",
        "gender": inputs.get("gender"),
        "illDuration": inputs.get("illDuration"),
        "allergy": inputs.get("allergy"),
        "age": inputs.get("age"),
        "department": inputs.get("district"),
    }
    sample = to_sample(row)
    if sample is None:
        raise ValueError("面积或户型不合法，无法构造特征")
    return sample


def predict(app: Flask, dataset: str, model_id: str, inputs: Dict[str, Any]) -> Dict[str, Any]:
    spec = MODEL_INDEX.get(model_id)
    if spec is None:
        raise ValueError(f"未知模型：{model_id}")
    state = load_state(app, dataset)
    _require(state)
    if not _usable(spec, state):
        raise NotEnoughData("该训练数据没有标题描述字段，无法做户型识别；请切换到在线采集数据")
    evaluation, cv = evaluate_all(app, state)
    X, y = _xy(spec, state)
    model = spec["build"]().fit(X, y)

    if spec["features"] == "text":
        text = str(inputs.get("content") or "").strip()
        if not text:
            raise ValueError("content 不能为空")
        probabilities = model.predict_proba(text)
        label = max(probabilities, key=probabilities.get)
        process = {"kind": "text", "probabilities": _ranked(probabilities), "evidence": model.evidence(text)}
        return _response(state, spec, evaluation[model_id],
                         {"label": label, "confidence": round(probabilities[label], 4)}, process)

    sample = _sample_from_inputs(inputs, state["encoder"])
    row = np.asarray([state["encoder"].vector(sample)])
    areas = [item["area"] for item in state["samples"]]

    if spec["task"] == "regression":
        value = float(model.predict(row)[0])
        margin = float(evaluation[model_id]["rmse"])
        process = {
            "kind": "regression",
            "features": {key: round(float(sample[key]), 2) for key in LABELS if sample.get(key) is not None},
            "district": sample["district"],
            "contributions": _contributions(model, sample, state["encoder"]),
            "curve": _area_curve(model, sample, state["encoder"], min(areas), max(areas)),
            "scatter": _scatter(state["samples"], cv[model_id]),
            "rules": model.rules(state["encoder"].labels) if hasattr(model, "rules") else [],
        }
        result = {"value": round(value, 1), "low": round(max(0.0, value - margin), 1),
                  "high": round(value + margin, 1)}
        return _response(state, spec, evaluation[model_id], result, process)

    probabilities = model.predict_proba(row[0])
    label = max(probabilities, key=probabilities.get)
    process = {
        "kind": "classification",
        "probabilities": _ranked(probabilities),
        "neighbours": [{"label": name, "distance": round(d, 3)} for name, d in model.neighbours(row[0])],
    }
    return _response(state, spec, evaluation[model_id],
                     {"label": label, "confidence": round(probabilities[label], 4)}, process)


def _ranked(probabilities: Dict[str, float]) -> List[Dict[str, Any]]:
    return [{"label": name, "probability": round(value, 4)}
            for name, value in sorted(probabilities.items(), key=lambda item: -item[1])]


def _contributions(model, sample: Dict[str, Any], encoder: Encoder) -> List[Dict[str, Any]]:
    """线性模型的每一项贡献（系数 × 取值），量纲与目标一致。"""
    if not hasattr(model, "coef_"):
        return []
    vector_ = encoder.vector(sample)
    items = [
        {"key": name, "label": LABELS.get(name, name), "value": round(float(value), 2),
         "coefficient": round(float(coef), 3), "effect": round(float(coef) * float(value), 1)}
        for name, value, coef in zip(encoder.names, vector_, model.coef_) if value
    ]
    items.sort(key=lambda item: -abs(item["effect"]))
    return items


def _area_curve(model, sample: Dict[str, Any], encoder: Encoder, low: float, high: float) -> List[Dict[str, Any]]:
    """固定其余特征、把面积扫一遍，得到可以直接画出来的预测曲线。"""
    return [
        {"area": round(float(area), 1),
         "value": round(float(model.predict(np.asarray([encoder.vector({**sample, "area": float(area)})]))[0]), 1)}
        for area in np.linspace(low, high, 24)
    ]


def _scatter(samples: List[Dict[str, Any]], fitted: List[float], limit: int = 600) -> List[Dict[str, Any]]:
    """真实 vs 折外预测。历史数据 5,000 条，等距抽样到 600 点够画图。"""
    step = max(1, len(samples) // limit)
    return [
        {"actual": round(sample["weight"], 1), "fitted": round(float(guess), 1), "area": round(sample["area"], 1)}
        for sample, guess in list(zip(samples, fitted))[::step]
    ]


def _response(state, spec, metrics, result, process) -> Dict[str, Any]:
    return {
        "dataset": state["dataset"], "revision": state["revision"], "samples": len(state["samples"]),
        "modelId": spec["id"], "modelName": spec["name"], "task": spec["task"],
        "target": spec["target"], "unit": spec["unit"],
        "result": result, "process": process, "metrics": metrics,
    }


def similar(rows: List[Dict[str, Any]], text: str, top_k: int) -> List[Dict[str, Any]]:
    """按标题字符 2-gram 余弦相似度检索相似房源。"""
    def grams(value: str) -> Counter:
        clean = "".join(str(value or "").split())
        return Counter(clean[i : i + 2] for i in range(max(0, len(clean) - 1)))

    query = grams(text)
    if not query:
        return []
    norm = sqrt(sum(count**2 for count in query.values()))
    scored = []
    for row in rows:
        candidate = grams(row.get("content"))
        dot = sum(count * candidate.get(gram, 0) for gram, count in query.items())
        if not dot:
            continue
        scored.append((dot / (norm * sqrt(sum(count**2 for count in candidate.values()))), row))
    scored.sort(key=lambda item: -item[0])
    return [
        {"score": round(score, 4), "title": row.get("content"), "department": row.get("department"),
         "type": row.get("type"), "weight": row.get("weight"), "height": row.get("height"),
         "detailUrl": row.get("detailUrl")}
        for score, row in scored[:top_k]
    ]
