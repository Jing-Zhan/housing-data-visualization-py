import json

from backend.agent import chat


def call(name, arguments, call_id):
    return {"tool_calls": [{
        "id": call_id, "type": "function",
        "function": {"name": name, "arguments": json.dumps(arguments)},
    }]}


def test_model_controls_tool_sequence_and_follow_up(monkeypatch, chat_client):
    requests = []
    events = []

    def snapshot(_app):
        events.append("snapshot")
        return [{"department": "朝阳区", "type": "2室1厅", "weight": 420, "height": 90}]

    def model(_settings, messages, tools, timeout, on_delta=None, on_reasoning=None):
        events.append("model")
        requests.append(list(messages))
        assert timeout > 0
        assert {tool["function"]["name"] for tool in tools} >= {"aggregate_stats", "render_chart"}
        if len(requests) == 1:
            return call("aggregate_stats", {"dimension": "type", "department": "朝阳区"}, "stats")
        if len(requests) == 2:
            assert json.loads(messages[-1]["content"])["total"] == 1
            return call("render_chart", {"result_id": "stats", "chart_type": "bar", "metric": "count"}, "chart")
        if len(requests) == 3:
            assert json.loads(messages[-1]["content"])["items"] == [{"name": "2室1厅", "value": 1}]
            return {"content": "朝阳区有 1 套。"}
        assert [message["role"] for message in messages] == ["system", "user", "assistant", "user"]
        return {"content": "你想按海淀区继续查询。"}

    monkeypatch.setattr(chat, "model_message", model)
    monkeypatch.setattr(chat, "snapshot", snapshot)
    response = chat_client.post("/api/agent/chat", json={"question": "朝阳按户型统计并画图"})
    assert response.status_code == 200
    result = response.json["data"]
    assert events == ["model", "snapshot", "model", "model"]
    assert [item["name"] for item in result["toolCalls"]] == ["aggregate_stats", "render_chart"]
    assert result["charts"][0]["items"][0]["value"] == 1
    assert chat_client.post("/api/ai/chat", json={"question": "那海淀呢", "session": result["session"]}).status_code == 200


def test_invalid_tool_arguments_return_error_to_model(monkeypatch, chat_client):
    def model(_settings, messages, _tools, _timeout, on_delta=None, on_reasoning=None):
        if messages[-1]["role"] == "user":
            return call("query_cases", {"limit": 999}, "invalid")
        assert "error" in json.loads(messages[-1]["content"])
        return {"content": "明细最多返回 50 条。"}

    monkeypatch.setattr(chat, "model_message", model)
    response = chat_client.post("/api/ai/chat", json={"question": "列出 999 条"})
    assert response.json["data"]["toolCalls"][0]["status"] == "error"
    assert chat_client.post("/api/ai/chat", json={"question": []}).status_code == 400
