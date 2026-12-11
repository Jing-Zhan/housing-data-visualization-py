"""对话历史：会话创建、续聊、列表、详情与删除。"""


def client(chat_client):
    return chat_client


def fake_model(monkeypatch):
    """不真的请求模型，返回一句固定回答，顺便记下收到的上下文。"""
    from backend.agent import chat

    seen = []

    def model(_settings, messages, _tools, _timeout, on_delta=None, on_reasoning=None):
        seen.append([message.get("content") for message in messages if message["role"] != "system"])
        return {"content": "回答第 %d 次" % len(seen)}

    monkeypatch.setattr(chat, "model_message", model)
    return seen


def test_turn_creates_session_and_persists_both_messages(chat_client, monkeypatch):
    fake_model(monkeypatch)
    data = chat_client.post("/api/ai/chat", json={"question": "库里有多少套房？"}).json["data"]
    session = data["session"]
    assert len(session) == 32

    detail = chat_client.get(f"/api/ai/sessions/{session}").json["data"]
    rows = detail["messages"]
    assert [row["role"] for row in rows] == ["user", "assistant"]
    assert rows[0]["content"] == "库里有多少套房？"
    assert rows[1]["content"].startswith("回答第 1 次")
    assert "toolCalls" in rows[1]["meta"]

    listing = chat_client.get("/api/ai/sessions").json["data"]["items"]
    assert listing[0]["id"] == session
    assert listing[0]["title"] == "库里有多少套房？"
    assert listing[0]["message_count"] == 2


def test_session_id_is_stable_across_turns(chat_client, monkeypatch):
    seen = fake_model(monkeypatch)
    first = chat_client.post("/api/ai/chat", json={"question": "第一问"}).json["data"]["session"]
    second = chat_client.post("/api/ai/chat", json={"question": "第二问", "session": first}).json["data"]["session"]
    assert second == first
    # 第二问带着第一轮的历史一起发给了模型
    assert "第一问" in seen[1]
    assert len(chat_client.get(f"/api/ai/sessions/{first}").json["data"]["messages"]) == 4


def test_history_survives_a_process_restart(chat_client, monkeypatch, tmp_path):
    """以前历史放在进程内存里，重启就丢；现在写在盘上，重新建 app 仍读得到。"""
    from backend.app import create_app
    from backend.config import TestConfig

    fake_model(monkeypatch)
    session = chat_client.post("/api/ai/chat", json={"question": "会被记住的问题"}).json["data"]["session"]

    class Restarted(TestConfig):
        CHAT_DB_PATH = str(tmp_path / "chat.sqlite3")

    fresh = create_app(Restarted).test_client()      # 相当于重启后新起一个进程
    detail = fresh.get(f"/api/ai/sessions/{session}").json["data"]
    assert detail["messages"][0]["content"] == "会被记住的问题"
    assert fresh.get("/api/ai/sessions").json["data"]["items"][0]["id"] == session


def test_delete_removes_session_and_messages(chat_client, monkeypatch):
    fake_model(monkeypatch)
    session = chat_client.post("/api/ai/chat", json={"question": "删掉我"}).json["data"]["session"]

    assert chat_client.delete(f"/api/ai/sessions/{session}").status_code == 200
    assert chat_client.get(f"/api/ai/sessions/{session}").status_code == 404
    assert chat_client.delete(f"/api/ai/sessions/{session}").status_code == 404
    assert all(item["id"] != session for item in chat_client.get("/api/ai/sessions").json["data"]["items"])


def test_unknown_or_bad_session_is_rejected(chat_client, monkeypatch):
    fake_model(monkeypatch)
    assert chat_client.post("/api/ai/chat", json={"question": "x", "session": "0" * 32}).status_code == 404
    assert chat_client.post("/api/ai/chat", json={"question": "x", "session": "too-short"}).status_code == 400


def test_chat_is_unavailable_before_configuration(unconfigured_client):
    response = unconfigured_client.post("/api/ai/chat", json={"question": "你好"})
    assert response.status_code == 503
    assert "模型尚未配置" in response.json["message"]
