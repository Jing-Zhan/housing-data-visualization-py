"""运行时模型配置：前端可改，落在 ``instance/`` 下（已被 gitignore），密钥加密存储。

优先级：页面保存的配置 > ``.env`` > 默认值。

关于"前端加密"能做什么、不能做什么，见 ``docs/15-模型配置与对话历史.md``：
浏览器端的加密保护不了密钥本身（bundle 里有解密逻辑），所以这里的设计是
**密钥只上行不下行**——页面能写、能看掩码，永远拿不回明文；真正的静态保护在服务端这一层。
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from cryptography.fernet import Fernet, InvalidToken

CONFIG_NAME = "agent_config.json"
SECRET_NAME = "agent_secret.key"


def _config_path(app) -> Path:
    configured = app.config.get("AGENT_CONFIG_FILE")
    return Path(configured) if configured else Path(app.instance_path) / CONFIG_NAME


def _fernet(app) -> Fernet:
    """本机密钥文件，首次使用时生成；权限尽量收紧到当前用户。"""
    path = _config_path(app).parent / SECRET_NAME
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(Fernet.generate_key())
        path.chmod(0o600)
    return Fernet(path.read_bytes().strip())


def _stored(app) -> Dict[str, Any]:
    if not app.config.get("AGENT_USE_STORED_CONFIG"):
        return {}
    path = _config_path(app)
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def mask(api_key: str) -> str:
    if not api_key:
        return ""
    return f"{api_key[:6]}…{api_key[-4:]}" if len(api_key) > 12 else "已配置"


def resolve(app) -> Dict[str, Any]:
    """算出当前生效的模型配置，供对话与健康检查使用。"""
    stored = _stored(app)
    api_key = ""
    if stored.get("apiKey"):
        try:
            api_key = _fernet(app).decrypt(stored["apiKey"].encode()).decode()
        except (InvalidToken, ValueError):
            app.logger.warning("模型配置里的密钥解不开，已忽略；请在设置页重新填写")
    if not api_key:
        api_key = app.config.get("AGENT_API_KEY", "")
    return {
        "baseUrl": stored.get("baseUrl") or app.config["AGENT_BASE_URL"],
        "model": stored.get("model") or app.config["AGENT_MODEL"],
        "apiKey": api_key,
        "timeout": int(stored.get("timeout") or app.config["AGENT_TIMEOUT"]),
        "updatedAt": stored.get("updatedAt"),
        "source": "saved" if stored else ("env" if app.config.get("AGENT_API_KEY") else "none"),
    }


def public(app) -> Dict[str, Any]:
    """给前端的视图：只回显掩码，永远不返回明文密钥。"""
    current = resolve(app)
    return {
        "baseUrl": current["baseUrl"],
        "model": current["model"],
        "timeout": current["timeout"],
        "keySet": bool(current["apiKey"]),
        "keyHint": mask(current["apiKey"]),
        "updatedAt": current["updatedAt"],
        "source": current["source"],
        "stored": bool(_stored(app)),
    }


def save(app, payload: Dict[str, Any]) -> Dict[str, Any]:
    """写入配置。``apiKey`` 留空表示保留原来的密钥。"""
    stored = _stored(app)
    api_key = str(payload.get("apiKey") or "").strip()
    encrypted = _fernet(app).encrypt(api_key.encode()).decode() if api_key else stored.get("apiKey", "")
    record = {
        "baseUrl": str(payload.get("baseUrl") or stored.get("baseUrl") or app.config["AGENT_BASE_URL"]).strip(),
        "model": str(payload.get("model") or stored.get("model") or "").strip(),
        "timeout": int(payload.get("timeout") or stored.get("timeout") or app.config["AGENT_TIMEOUT"]),
        "apiKey": encrypted,
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    path = _config_path(app)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    path.chmod(0o600)
    return public(app)


def clear(app) -> Dict[str, Any]:
    """删掉页面保存的配置，回落到 ``.env``。"""
    _config_path(app).unlink(missing_ok=True)
    return public(app)
