"""HTTP routes for housing chat and its registered tools."""
from collections import OrderedDict
from threading import Lock
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, request

from backend.agent.chat import ModelError, run_chat
from backend.agent.tools import REGISTRY
from backend.runtime import get_profile

bp = Blueprint("ai", __name__)
sessions_lock = Lock()


def response(data=None, status=200, message="success"):
    return jsonify({"code": status, "message": message, "data": data}), status


def configured():
    return bool(current_app.config["AGENT_MODEL"] and current_app.config["AGENT_API_KEY"])


@bp.get("/api/ai/health")
def health():
    return response({
        "status": "ready" if configured() else "unconfigured",
        "domain": get_profile(current_app).name,
        "module": "ai-agent",
    })


@bp.get("/api/ai/tools")
@bp.get("/api/agent/tools")
def tools():
    return response([{"name": name, "desc": spec[1]} for name, spec in REGISTRY.items()])


@bp.post("/api/ai/chat")
@bp.post("/api/agent/chat")
def chat():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return response(status=400, message="请求必须是 JSON 对象")
    question = payload.get("question")
    if not isinstance(question, str) or not question.strip() or len(question) > 2000:
        return response(status=400, message="question 必须包含 1 至 2000 个字符")
    session = payload.get("session")
    if session is not None and (not isinstance(session, str) or len(session) != 32):
        return response(status=400, message="会话标识格式无效")
    if not configured():
        return response(status=503, message="模型尚未配置，请设置 AGENT_MODEL 和 AGENT_API_KEY")
    app = current_app._get_current_object()
    with sessions_lock:
        sessions = app.extensions.setdefault("agent_sessions", OrderedDict())
        history = sessions.get(session, [])
        if session and not history:
            return response(status=404, message="会话已过期，请新建对话")
    question = question.strip()
    try:
        result = run_chat(app, question, history)
    except ModelError as exc:
        return response(status=502, message=str(exc))
    token = uuid4().hex
    with sessions_lock:
        sessions[token] = [*history, {"role": "user", "content": question}, {
            "role": "assistant", "content": result["answer"][:4000],
        }][-12:]
        while len(sessions) > 256:
            sessions.popitem(last=False)
    return response({**result, "session": token})
