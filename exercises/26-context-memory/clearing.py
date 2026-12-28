"""Bản thử KHÔNG được dùng: bỏ nội dung kết quả tool cũ khi context vượt mức cho phép.

Đo bằng measure_clearing.py thì thư kém đi, vì agent còn cần mọi kết quả lúc viết thư. Agent dùng compaction.py.

Việc xóa do Claude API làm (context editing, đang beta), không do code của mình sửa message. Lý do: model Haiku 5.5 gắn phần
suy nghĩ của nó với đúng những gì đứng trước. Tự sửa kết quả tool cũ thì API từ chối cả lần gọi với lỗi 400.
State trong checkpoint vẫn giữ kết quả đầy đủ, nên cửa kiểm tra plan không bị ảnh hưởng.
"""
import sys
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import ToolMessage

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "25-tool-belt"))
import permissions  # noqa: E402, F401  (thêm đường dẫn tới bài 22 và 23)

TRIGGER = 6000  # 75% của budget 8.000, là budget lúc thử
KEEP = 3        # số kết quả gần nhất luôn được giữ
NEVER_CLEAR = ("propose_refund",)  # rất ngắn, và thư cần đúng số tiền trong đó
BETA = "context-management-2025-06-27"


def rules(trigger=TRIGGER, keep=KEEP):
    return {"edits": [{"type": "clear_tool_uses_20250919", "trigger": {"type": "input_tokens", "value": trigger},
                       "keep": {"type": "tool_uses", "value": keep}, "exclude_tools": list(NEVER_CLEAR)}]}


def unread(messages):
    """Số kết quả tool ở cuối mà model chưa đọc lần nào. Model có thể gọi nhiều tool cùng lúc, nhiều hơn KEEP."""
    count = 0
    for message in reversed(messages):
        if not isinstance(message, ToolMessage):
            break
        count += 1
    return count


class ClearOldResults(AgentMiddleware):
    """Gửi quy tắc xóa kèm mỗi lần gọi, và ghi vào trace khi API có xóa thật."""

    def __init__(self, trigger=TRIGGER, keep=KEEP):
        super().__init__()
        self.trigger, self.keep = trigger, keep
        self.trace = None  # handle_saved gắn vào

    def wrap_model_call(self, request, handler):
        keep = max(self.keep, unread(request.messages))
        settings = {**request.model_settings, "context_management": rules(self.trigger, keep),
                    "betas": [*request.model_settings.get("betas", []), BETA]}
        response = handler(request.override(model_settings=settings))
        done = (response.result[-1].response_metadata.get("context_management") or {}).get("applied_edits", [])
        for edit in done:
            if self.trace and edit.get("cleared_tool_uses"):
                self.trace.add("context", action="clear_tool_results", cleared=edit["cleared_tool_uses"],
                               tokens_cleared=edit["cleared_input_tokens"])
        return response

    def staff_notes(self, state):
        return []
