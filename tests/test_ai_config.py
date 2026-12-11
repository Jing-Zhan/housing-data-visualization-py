"""模型配置接口：可写可读、只回显掩码、不落明文。"""

import json

from backend.config import Config


def test_config_starts_unconfigured(config_client):
    data = config_client.get("/api/ai/config").json["data"]
    assert data["keySet"] is False
    assert data["keyHint"] == ""
    assert data["source"] == "none"
    assert config_client.get("/api/ai/health").json["data"]["status"] == "unconfigured"


def test_saving_config_never_returns_the_key(config_client, tmp_path):
    secret = "demo-key-abcdefghijklmnopqrstuvwxyz"   # 故意不用 sk- 前缀，免得被当成真密钥
    saved = config_client.put("/api/ai/config", json={
        "baseUrl": "https://api.deepseek.com", "model": "deepseek-flash",
        "apiKey": secret, "timeout": 100,
    }).json["data"]

    assert saved["keySet"] is True
    assert saved["keyHint"] == "demo-k…wxyz"
    assert secret not in json.dumps(saved, ensure_ascii=False)

    fetched = config_client.get("/api/ai/config").json["data"]
    assert fetched["model"] == "deepseek-flash"
    assert fetched["timeout"] == 100
    assert secret not in json.dumps(fetched, ensure_ascii=False)
    assert config_client.get("/api/ai/health").json["data"]["status"] == "ready"

    # 落盘的是密文，不是明文
    raw = (tmp_path / "agent_config.json").read_text(encoding="utf-8")
    assert secret not in raw
    assert "apiKey" in raw


def test_updating_without_key_keeps_the_old_one(config_client):
    config_client.put("/api/ai/config", json={
        "baseUrl": "https://api.deepseek.com", "model": "deepseek-flash", "apiKey": "demo-key-keep-000111222333",
    })
    updated = config_client.put("/api/ai/config", json={
        "baseUrl": "https://api.deepseek.com", "model": "deepseek-v4-pro",
    }).json["data"]
    assert updated["model"] == "deepseek-v4-pro"
    assert updated["keySet"] is True
    assert updated["keyHint"] == "demo-k…2333"


def test_invalid_config_is_rejected(config_client):
    api = config_client
    assert api.put("/api/ai/config", json={"baseUrl": "ftp://x", "model": "m", "apiKey": "k"}).status_code == 400
    assert api.put("/api/ai/config", json={"baseUrl": "https://x", "model": "", "apiKey": "k"}).status_code == 400
    assert api.put("/api/ai/config", json={"baseUrl": "https://x", "model": "m"}).status_code == 400  # 首次必须有 key
    assert api.put("/api/ai/config", json={
        "baseUrl": "https://x", "model": "m", "apiKey": "k", "timeout": 5,
    }).status_code == 400
    assert api.put("/api/ai/config", json=["nope"]).status_code == 400


def test_clearing_falls_back_to_env(config_client):
    config_client.put("/api/ai/config", json={
        "baseUrl": "https://api.deepseek.com", "model": "deepseek-flash", "apiKey": "demo-key-clear-999888777666",
    })
    cleared = config_client.delete("/api/ai/config").json["data"]
    assert cleared["keySet"] is False
    assert cleared["stored"] is False
    assert config_client.get("/api/ai/health").json["data"]["status"] == "unconfigured"


def test_default_config_path_is_gitignored():
    """默认配置文件必须落在 instance/ 下，而且仓库确实忽略了它。"""
    from pathlib import Path

    from backend.app import create_app
    from backend.config import Config, PROJECT_DIR

    app = create_app(Config)
    instance = Path(app.instance_path).resolve()
    assert instance == (PROJECT_DIR / "instance").resolve()
    assert (Path(PROJECT_DIR) / "agent_config.json").exists() is False

    ignored = (PROJECT_DIR / ".gitignore").read_text(encoding="utf-8")
    assert "/instance/" in ignored
    assert ".env" in ignored
