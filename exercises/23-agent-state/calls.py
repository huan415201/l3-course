"""Các lời gọi tool đã có kết quả, kể cả của agent con (bài 30).

Tool giao việc cho agent con để bằng chứng trong artifact của ToolMessage. LangGraph lưu artifact vào checkpoint cùng message,
và model không nhìn thấy nó.
"""
from langchain_core.messages import ToolMessage


def finished_calls(messages):
    """Trả về [(call, ToolMessage)]. Bỏ lời gọi bị chặn và lời gọi chưa có kết quả."""
    results = {m.tool_call_id: m for m in messages if isinstance(m, ToolMessage)}
    pairs = []
    for call in [c for m in messages for c in getattr(m, "tool_calls", [])]:
        result = results.get(call["id"])
        artifact = getattr(result, "artifact", None) or {}
        if result is None or artifact.get("blocked_by"):
            continue
        pairs.append((call, result))
        for e in artifact.get("evidence", []):
            id = f"{call['id']}/{e['call_id']}"
            pairs.append(({"name": e["tool"], "args": e["input"], "id": id, "type": "tool_call"},
                          ToolMessage(e["content"], name=e["tool"], tool_call_id=id, status="success" if e["outcome"] == "answered" else "error")))
    return pairs
