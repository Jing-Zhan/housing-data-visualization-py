"""HTTP routes for housing chat: 对话（阻塞 / 流式）、会话历史、模型配置、工具清单。

对话历史落在 ``instance/chat_history.sqlite3``（已被 gitignore），进程重启后仍在。
模型配置落在 ``instance/agent_config.json``（同样被忽略），密钥用 Fernet 加密后存储，
接口只回显掩码，明文密钥永远不会回到浏览器。
"""
import json
import sqlite3
from pathlib import Path
from queue import Queue
from threading import Thread
from uuid import uuid4

from flask import Blueprint, Response, current_app, jsonify, request

from backend.agent import settings as agent_settings
from backend.agent.chat import ModelError, run_chat
from backend.agent.tools import REGISTRY
from backend.repo.chat_repo import ChatRepository
from backend.runtime import get_profile

bp = Blueprint("ai", __name__)

UNCONFIGURED = "模型尚未配置：请在「模型设置」里填写接口地址、模型名与密钥"


def response(data=None, status=200, message="success"):
    return jsonify({"code": status, "message": message, "data": data}), status


def chat_path(app) -> Path:
    configured = app.config.get("CHAT_DB_PATH")
    return Path(configured) if configured else Path(app.instance_path) / "chat_history.sqlite3"


def repo(app=None) -> ChatRepository:
    app = app or current_app._get_current_object()
    return ChatRepository(chat_path(app))


def configured(app=None) -> bool:
    current = agent_settings.resolve(app or current_app._get_current_object())
    return bool(current["model"] and current["apiKey"])


# --------------------------------------------------------------------- 健康与工具
@bp.get("/api/ai/health")
def health():
    app = current_app._get_current_object()
    public = agent_settings.public(app)
    return response({
        "status": "ready" if public["keySet"] and public["model"] else "unconfigured",
        "domain": get_profile(app).name,
        "module": "ai-agent",
        **{key: public[key] for key in ("model", "baseUrl", "timeout", "keySet", "keyHint", "source")},
    })


@bp.get("/api/ai/tools")
@bp.get("/api/agent/tools")
def tools():
    return response([{"name": name, "desc": spec[1]} for name, spec in REGISTRY.items()])


# --------------------------------------------------------------------- 模型配置
@bp.get("/api/ai/config")
def get_config():
    return response(agent_settings.public(current_app))


@bp.put("/api/ai/config")
@bp.post("/api/ai/config")
def put_config():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return response(status=400, message="请求必须是 JSON 对象")
    base_url = str(payload.get("baseUrl") or "").strip()
    model = str(payload.get("model") or "").strip()
    if not base_url.startswith(("http://", "https://")):
        return response(status=400, message="接口地址必须以 http:// 或 https:// 开头")
    if not model:
        return response(status=400, message="模型名不能为空")
    timeout = payload.get("timeout")
    if timeout not in (None, ""):
        try:
            timeout = int(timeout)
        except (TypeError, ValueError):
            return response(status=400, message="超时时间必须是整数秒")
        if not 10 <= timeout <= 600:
            return response(status=400, message="超时时间需在 10 到 600 秒之间")
    if not payload.get("apiKey") and not agent_settings.resolve(current_app)["apiKey"]:
        return response(status=400, message="首次配置必须填写密钥")
    return response(agent_settings.save(current_app, {
        "baseUrl": base_url, "model": model, "apiKey": payload.get("apiKey"), "timeout": timeout,
    }))


@bp.delete("/api/ai/config")
def delete_config():
    return response(agent_settings.clear(current_app))


# --------------------------------------------------------------------- 会话历史
@bp.get("/api/ai/sessions")
def list_sessions():
    try:
        limit = min(int(request.args.get("limit", 20)), 100)
    except ValueError:
        return response(status=400, message="limit 必须是整数")
    try:
        items = repo().list_sessions(limit)
    except sqlite3.Error:
        return response(status=503, message="对话历史库不可用，无法读取会话列表")
    return response({"items": items})


@bp.get("/api/ai/sessions/<session_id>")
def session_detail(session_id):
    try:
        store = repo()
        if not store.exists(session_id):
            return response(status=404, message="会话不存在或已删除")
        messages = store.messages(session_id, limit=200)
    except sqlite3.Error:
        return response(status=503, message="对话历史库不可用，无法读取会话")
    return response({"id": session_id, "messages": messages})


@bp.delete("/api/ai/sessions/<session_id>")
def delete_session(session_id):
    try:
        deleted = repo().delete(session_id)
    except sqlite3.Error:
        return response(status=503, message="对话历史库不可用，无法删除会话")
    if not deleted:
        return response(status=404, message="会话不存在或已删除")
    return response({"deleted": True})


# --------------------------------------------------------------------- 对话
def _payload():
    """校验请求体，返回 ``((status, message) 或 None, question, session)``。"""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return (400, "请求必须是 JSON 对象"), None, None
    question = payload.get("question")
    if not isinstance(question, str) or not question.strip() or len(question) > 2000:
        return (400, "question 必须包含 1 至 2000 个字符"), None, None
    session = payload.get("session")
    if session is not None and (not isinstance(session, str) or len(session) != 32):
        return (400, "会话标识格式无效"), None, None
    return None, question.strip(), session


def _gate():
    """两个对话接口共用的前置检查：``(错误响应, app, store, session, history, question)``。"""
    error, question, session = _payload()
    if error:
        return response(status=error[0], message=error[1]), None, None, None, None, None
    app = current_app._get_current_object()
    if not configured(app):
        return response(status=503, message=UNCONFIGURED), None, None, None, None, None
    store = repo()
    try:
        if session:
            if not store.exists(session):
                return response(status=404, message="会话不存在或已删除"), None, None, None, None, None
            history = store.history(session)
        else:
            session = uuid4().hex
            store.create(session, question)
            history = []
        store.append(session, "user", question)
    except sqlite3.Error:
        return response(status=503, message="对话历史库不可用，无法保存会话"), None, None, None, None, None
    return None, app, store, session, history, question


def _remember(store, session, answer, result):
    store.append(session, "assistant", answer, {
        "toolCalls": result.get("toolCalls") or [],
        "charts": result.get("charts") or [],
    })


@bp.post("/api/ai/chat")
@bp.post("/api/agent/chat")
def chat():
    failed, app, store, session, history, question = _gate()
    if failed:
        return failed
    try:
        result = run_chat(app, question, history)
    except ModelError as exc:
        return response(status=502, message=str(exc))
    _remember(store, session, result["answer"], result)
    return response({**result, "session": session})


@bp.post("/api/ai/chat/stream")
@bp.post("/api/agent/chat/stream")
def chat_stream():
    """流式对话：SSE 推送 round / thinking / delta / reset / tool / done / error。

    模型调用和工具执行在读线程里跑，事件经队列转给生成器，
    所以推送节奏由模型的 token 产出决定，而不是等整轮跑完。
    """
    failed, app, store, session, history, question = _gate()
    if failed:
        return failed

    events = Queue()

    def emit(kind, payload):
        events.put({"event": kind, "data": payload})

    def work():
        try:
            result = run_chat(app, question, history, emit=emit)
            _remember(store, session, result["answer"], result)
            emit("done", {**result, "session": session})
        except ModelError as exc:
            emit("error", {"message": str(exc), "session": session})
        except Exception:  # noqa: BLE001  - 线程里不能把异常留成静默
            app.logger.exception("流式对话失败")
            emit("error", {"message": "服务内部错误", "session": session})
        finally:
            events.put(None)

    Thread(target=work, daemon=True).start()

    def generate():
        while True:
            item = events.get()
            if item is None:
                return
            yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"

    return Response(generate(), mimetype="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",   # 让 nginx 之类的反代不要缓冲
        "Connection": "keep-alive",
    })
