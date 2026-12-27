"""Ghi trace: nhật ký từng bước của agent, do code ghi ngay khi việc xảy ra, mỗi bước một dòng JSON.

Trace chỉ có email_id. Không ghi email, thư trả lời, input của tool hay kết quả của tool, vì đó là thông tin của khách.
"""
import json
import secrets
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware


def cost(usage, prices):
    return (usage.get("input_tokens", 0) * prices[0] + usage.get("output_tokens", 0) * prices[1]) / 1e6


class Trace:
    """Dùng với with: có lỗi bất ngờ thì trace vẫn có dòng cuối. Mỗi lần xử lý email là một file riêng trong folder."""

    def __init__(self, email_id=None, folder=None):
        now = datetime.now(timezone.utc)
        self.run = f"{now:%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"
        self.path = Path(folder) / f"{self.run}.jsonl" if folder else None
        self.events, self.started, self.lock = [], time.monotonic(), threading.Lock()
        self.add("start", email_id=email_id, time=now.isoformat(timespec="seconds"))

    def add(self, type, **fields):
        with self.lock:  # các tool của cùng một lượt chạy song song
            event = {"run": self.run, "step": len(self.events) + 1, "type": type, **fields}
            self.events.append(event)
            if self.path:  # ghi ngay từng dòng, để chương trình chết giữa chừng thì vẫn còn các bước trước
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8", newline="\n") as file:
                    file.write(json.dumps(event, ensure_ascii=False) + "\n")

    def end(self, result, reasons=(), **fields):
        self.add("end", result=result, reasons=list(reasons), seconds=round(time.monotonic() - self.started, 2), **fields)

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback):
        if self.events[-1]["type"] != "end":  # chỉ ghi tên loại lỗi, vì nội dung lỗi có thể chứa dữ liệu khách
            self.end("crash", [kind.__name__ if kind else "không rõ"])


class TraceTools(AgentMiddleware):
    """Đặt ngoài cùng, để thấy cả những lần gọi tool bị các lớp bên trong chặn."""

    def __init__(self, trace):
        super().__init__()
        self.trace = trace

    def wrap_tool_call(self, request, handler):
        name = request.tool_call["name"] if request.tool else "(không có trong danh sách)"  # tên lạ là do model viết
        started, status, blocked_by = time.monotonic(), "crash", None
        try:
            message = handler(request)
            status = getattr(message, "status", "success")
            blocked_by = (getattr(message, "artifact", None) or {}).get("blocked_by") if status == "error" else None
            return message
        finally:
            self.trace.add("tool", name=name, status="blocked" if blocked_by else status,
                           **({"blocked_by": blocked_by} if blocked_by else {}), seconds=round(time.monotonic() - started, 2))


class TraceModel(AgentMiddleware):
    """Đặt trong cùng, sát model nhất, để thấy cả những lần gọi lại."""

    def __init__(self, trace, prices):
        super().__init__()
        self.trace, self.prices = trace, prices

    def wrap_model_call(self, request, handler):
        started, fields = time.monotonic(), {}
        try:
            response = handler(request)
            message = response.result[-1]
            usage = message.usage_metadata or {}
            fields = {"stop_reason": message.response_metadata.get("stop_reason"), "input_tokens": usage.get("input_tokens", 0),
                      "output_tokens": usage.get("output_tokens", 0), "usd": round(cost(usage, self.prices), 6)}
            return response
        except Exception as error:
            fields = {"error": type(error).__name__}
            raise
        finally:
            self.trace.add("model", max_tokens=request.model_settings.get("max_tokens"), **fields,
                           seconds=round(time.monotonic() - started, 2))
