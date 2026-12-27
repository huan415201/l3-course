"""Agent của bài 22: vòng lặp của LangChain, cộng phần kiểm tra stop_reason do mình viết.

create_agent chỉ xem model có gọi tool hay không, nên thư bị cắt vì hết max_tokens vẫn được coi là xong.
"""
import html
import json
import sys
from pathlib import Path

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain.tools import tool

LESSON_18 = Path(__file__).resolve().parent.parent / "18-tool-schemas"
sys.path.append(str(LESSON_18))  # thêm vào cuối, để file trùng tên thì lấy file của bài này
from tools import Shop  # noqa: E402

SYSTEM = (LESSON_18 / "system.v1.md").read_text(encoding="utf-8")
MAX_TOKENS = 2000        # một lá thư bình thường dùng khoảng 124 token
MAX_LENGTH_RETRIES = 3   # số lần gọi lại khi bị cắt, mỗi lần tăng gấp đôi max_tokens


class NeedsStaff(Exception):
    """Không có câu trả lời dùng được. Dừng vòng lặp và chuyển cho nhân viên kèm lý do."""


class CheckStopReason(AgentMiddleware):
    """Đứng giữa vòng lặp và model, đọc stop_reason trước khi vòng lặp được dùng câu trả lời.

    max_tokens: bỏ bản cụt, tăng giới hạn rồi gọi lại.
    refusal: dừng ngay, vì gọi lại cùng model thì thường vẫn bị từ chối.
    """

    def __init__(self, max_tokens=MAX_TOKENS, notify=lambda *_: None):
        super().__init__()
        self.max_tokens = max_tokens
        self.notify = notify  # hàm được báo sau mỗi lần model trả lời, để in ra hoặc ghi log

    def wrap_model_call(self, request, handler):
        limit = self.max_tokens
        for attempt in range(MAX_LENGTH_RETRIES + 1):  # 1 lần đầu + 3 lần gọi lại
            response = handler(request.override(model_settings={**request.model_settings, "max_tokens": limit}))
            message = response.result[-1]
            self.notify(message, limit, attempt)
            reason = message.response_metadata.get("stop_reason")
            if reason == "refusal":
                category = (message.response_metadata.get("stop_details") or {}).get("category")
                raise NeedsStaff(f"model từ chối trả lời (category: {category or 'không rõ'})")
            if reason != "max_tokens":
                return response
            limit *= 2
        # Không trả bản cụt về cho vòng lặp, vì tool_use bị cắt cũng có thể bị đem đi chạy.
        raise NeedsStaff(f"thư vẫn bị cắt sau {MAX_LENGTH_RETRIES} lần gọi lại")


def shop_tools(shop):
    @tool
    def get_order(order_number: str) -> str:
        """Xem một đơn hàng: các game trong đơn và số tiền khách đã trả. Mã đơn có dạng ORD-10001."""
        return json.dumps(shop.get_order(order_number), ensure_ascii=False, default=float)

    return [get_order]


def handle(email, model, max_tokens=MAX_TOKENS, notify=lambda *_: None, tools=None):
    """Trả về {"answer", "needs_staff"}. answer là None nếu không có lá thư nào dùng được."""
    agent = create_agent(model, tools=shop_tools(Shop()) if tools is None else tools, system_prompt=SYSTEM,
                         middleware=[CheckStopReason(max_tokens, notify)])
    content = f"<email>\n{html.escape(email, quote=False)}\n</email>"
    try:
        state = agent.invoke({"messages": [{"role": "user", "content": content}]})
    except NeedsStaff as error:
        return {"answer": None, "needs_staff": [str(error)]}
    return {"answer": state["messages"][-1].text, "needs_staff": []}
