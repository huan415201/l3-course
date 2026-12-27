"""Kết quả cuối của agent gồm hai field: thư cho khách và lời nhắn cho nhân viên. Thêm ở bài 24.

Trước đó agent chỉ có một chỗ để viết là lá thư, nên điều muốn nói với nhân viên hay bị lẫn vào thư.
"""
import json

from langchain.agents.middleware import AgentMiddleware

AGENT_NOTE = "Agent nhắn: "  # để phân biệt với những điều do code ghi nhận
SCHEMA = {
    "type": "object",
    "properties": {
        "letter": {"type": "string", "description": "Toàn bộ thư gửi khách, và chỉ có thư. Khách đọc được mọi chữ ở đây."},
        "note_for_staff": {"type": "string", "description": "Chỉ ghi khi nhân viên phải làm một việc cụ thể, và ghi rõ việc đó. "
                                                            "Không kể lại việc đã làm hay kết quả tra cứu. Không nhắc việc duyệt đề xuất hoàn tiền, "
                                                            "vì hệ thống đã báo. Không có việc gì thì để chuỗi rỗng. Khách không đọc được."},
    },
    "required": ["letter", "note_for_staff"],
    "additionalProperties": False,
}


class AnswerFields(AgentMiddleware):
    """Yêu cầu API trả câu cuối đúng khuôn SCHEMA. Các lượt gọi tool không bị ảnh hưởng.

    Không dùng response_format của create_agent, vì nó đọc JSON trước khi CheckStopReason kịp bỏ bản bị cắt.
    """

    def wrap_model_call(self, request, handler):
        config = {"format": {"type": "json_schema", "schema": SCHEMA}}
        return handler(request.override(model_settings={**request.model_settings, "output_config": config}))

    def staff_notes(self, state):
        note = read_answer(state["messages"][-1].text)[1].strip()
        return [AGENT_NOTE + note] if note else []


def read_answer(text):
    """Trả về (thư, lời nhắn cho nhân viên). Không phải JSON thì coi cả đoạn là thư. JSON hỏng thì thư rỗng, để không gửi nhầm."""
    if not text.lstrip().startswith("{"):
        return text.strip(), ""
    try:
        data = json.loads(text)
        return data["letter"].strip(), data["note_for_staff"]
    except (ValueError, KeyError, AttributeError):
        return "", ""
