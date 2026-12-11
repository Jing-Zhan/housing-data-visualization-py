"""模型预测接口：清单、指标、单条预测与相似检索。"""

from backend.app import create_app
from backend.config import TestConfig


def client():
    return create_app(TestConfig).test_client()


def catalogue(**params):
    return client().get("/api/ai/models", query_string=params).json["data"]


def test_catalogue_covers_every_model_and_matches_source_rows():
    data = catalogue()
    app_client = client()
    summary = app_client.get("/api/data/summary").json["data"]
    assert data["samples"] == summary["total"]
    assert data["sourceRows"] >= data["samples"]
    assert {model["id"] for model in data["models"]} == {
        "price-linear", "price-tree", "price-forest", "band-knn", "layout-nb"
    }
    for model in data["models"]:
        assert model["metrics"]["task"] in ("regression", "classification")
        assert model["inputs"]


def test_regression_prediction_exposes_process_and_metrics():
    response = client().post("/api/ai/predict", json={
        "modelId": "price-linear",
        "inputs": {"area": 89, "rooms": 2, "halls": 1, "gender": "精装",
                   "illDuration": "中楼层", "allergy": "南北", "age": 10},
    })
    assert response.status_code == 200
    data = response.json["data"]
    assert data["task"] == "regression"
    assert data["result"]["low"] <= data["result"]["value"] <= data["result"]["high"]
    assert len(data["process"]["curve"]) == 24
    assert data["process"]["scatter"]
    assert data["metrics"]["rmse"] > 0
    assert data["process"]["contributions"]


def test_text_model_returns_ranked_probabilities():
    response = client().post("/api/ai/predict", json={
        "modelId": "layout-nb", "inputs": {"content": "南北通透 精装两居 近地铁"},
    })
    assert response.status_code == 200
    data = response.json["data"]
    probabilities = data["process"]["probabilities"]
    assert data["result"]["label"] == probabilities[0]["label"]
    assert abs(sum(item["probability"] for item in probabilities) - 1) < 0.01


def test_invalid_input_is_rejected():
    api = client()
    assert api.post("/api/ai/predict", json={"modelId": "nope", "inputs": {}}).status_code == 400
    assert api.post("/api/ai/predict", json={"modelId": "price-linear", "inputs": {"area": 0}}).status_code == 400
    assert api.post("/api/ai/predict", json=["not", "object"]).status_code == 400


def test_similar_returns_scores_in_descending_order():
    data = client().post("/api/ai/similar", json={
        "content": "南北通透 精装两居", "topK": 3,
    }).json["data"]
    scores = [item["score"] for item in data["items"]]
    assert scores == sorted(scores, reverse=True)
    assert data["total"] == len(scores)
