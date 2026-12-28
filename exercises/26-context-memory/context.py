"""Dọn context: khi gần hết context budget thì bỏ nội dung kết quả tool cũ khỏi phần gửi cho model.

Chỉ sửa bản gửi cho model. State trong checkpoint vẫn giữ kết quả đầy đủ, nên cửa kiểm tra plan không bị ảnh hưởng.
"""
import math
import sys
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware, ClearToolUsesEdit
from langchain_core.messages import AIMessage

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "25-tool-belt"))
import permissions  # noqa: E402, F401  (thêm đường dẫn tới bài 22 và 23)

BUDGET = 8000            # token cho mỗi lần gọi model. Người học chọn
TRIGGER = BUDGET * 3 // 4  # bắt đầu dọn ở 75%
KEEP = 3                 # số kết quả gần nhất luôn được giữ
NEVER_CLEAR = ("propose_refund",)  # bằng chứng của việc đã làm, và rất ngắn
PLACEHOLDER = "[đã dọn, cần thì gọi lại tool]"
CHARS_PER_TOKEN = 1.4    # đo trên kết quả tool thật: 1,4 đến 2,05. Lấy số thấp để thà đếm dư còn hơn đếm thiếu


def estimate(messages):
    """Ước lượng số token input. Không gọi API nên không tốn thời gian.

    Lần trả lời đầu tiên của model cho biết số thật của system prompt, mô tả tool, email và plan. Từ đó cộng dần:
    phần model viết thì API đã báo số token, còn kết quả tool và lời nhắn của code thì ước lượng theo số ký tự.
    """
    start = next((i for i, m in enumerate(messages) if isinstance(m, AIMessage) and m.usage_metadata), None)
    if start is None:  # model chưa trả lời lần nào, nên cũng chưa có kết quả tool nào để dọn
        return 0
    total = messages[start].usage_metadata["input_tokens"]
    for m in messages[start:]:
        if isinstance(m, AIMessage) and m.usage_metadata:
            total += m.usage_metadata["output_tokens"]
        else:
            total += math.ceil(len(m.text) / CHARS_PER_TOKEN)
    return total


class ClearOldResults(AgentMiddleware):
    """Dùng quy tắc xóa có sẵn của LangChain, thêm cách đếm token ở trên và một dòng trace cho mỗi lần dọn."""

    def __init__(self, trigger=TRIGGER, keep=KEEP):
        super().__init__()
        self.edit = ClearToolUsesEdit(trigger=trigger, keep=keep, exclude_tools=NEVER_CLEAR, placeholder=PLACEHOLDER)
        self.trace = None  # handle_saved gắn vào

    def wrap_model_call(self, request, handler):
        messages = list(request.messages)
        self.edit.apply(messages, count_tokens=estimate)  # thay message trong danh sách mới, không sửa message gốc
        cleared = sum(new is not old for new, old in zip(messages, request.messages))
        if cleared and self.trace:
            self.trace.add("context", action="clear_tool_results", cleared=cleared,
                           tokens_before=estimate(request.messages), tokens_after=estimate(messages))
        return handler(request.override(messages=messages))

    def staff_notes(self, state):
        return []
