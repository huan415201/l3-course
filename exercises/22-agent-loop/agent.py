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
MAX_UNKNOWN_RETRIES = 1  # số lần gọi lại khi gặp stop_reason mà code không biết
USABLE = ("end_turn", "tool_use")  # chỉ hai lý do này mới được dùng câu trả lời


class NeedsStaff(Exception):
    """Không có câu trả lời dùng được. Dừng vòng lặp và chuyển cho nhân viên kèm lý do."""


class CheckStopReason(AgentMiddleware):
    """Đứng giữa vòng lặp và model, đọc stop_reason trước khi vòng lặp được dùng câu trả lời.

    max_tokens: bỏ bản cụt, tăng giới hạn rồi gọi lại.
    refusal: dừng ngay, vì gọi lại cùng model thì thường vẫn bị từ chối.
    giá trị lạ, kể cả pause_turn: gọi lại một lần, vẫn lạ thì dừng.
    """

    def __init__(self, max_tokens=MAX_TOKENS, notify=lambda *_: None):
        super().__init__()
        self.max_tokens = max_tokens
        self.notify = notify  # hàm được báo sau mỗi lần model trả lời, để in ra hoặc ghi log

    def wrap_model_call(self, request, handler):
        limit, cut, unknown = self.max_tokens, 0, 0
        while True:  # luôn dừng: mỗi lần quay lại đều tăng cut hoặc unknown, và cả hai có giới hạn
            response = handler(request.override(model_settings={**request.model_settings, "max_tokens": limit}))
            message = response.result[-1]
            self.notify(message, limit, cut + unknown)
            reason = message.response_metadata.get("stop_reason")
            if reason in USABLE:
                return response
            if reason == "refusal":
                category = (message.response_metadata.get("stop_details") or {}).get("category")
                raise NeedsStaff(f"model từ chối trả lời (category: {category or 'không rõ'})")
            # Không trả bản dở dang về cho vòng lặp, vì tool_use trong đó cũng có thể bị đem đi chạy.
            if reason == "max_tokens":
                if cut == MAX_LENGTH_RETRIES:
                    raise NeedsStaff(f"thư vẫn bị cắt sau {MAX_LENGTH_RETRIES} lần gọi lại")
                cut += 1
                limit *= 2
            else:
                if unknown == MAX_UNKNOWN_RETRIES:
                    raise NeedsStaff(f"stop_reason lạ: {reason}, đã gọi lại {MAX_UNKNOWN_RETRIES} lần")
                unknown += 1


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
    answer = state["messages"][-1].text.strip()
    if not answer:  # end_turn nhưng không viết chữ nào
        return {"answer": None, "needs_staff": ["model kết thúc mà không viết thư"]}
    return {"answer": answer, "needs_staff": []}
