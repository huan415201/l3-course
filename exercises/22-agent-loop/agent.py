"""Agent của bài 22: vòng lặp của LangChain, cộng phần kiểm tra stop_reason do mình viết.

create_agent chỉ xem model có gọi tool hay không, nên thư bị cắt vì hết max_tokens vẫn được coi là xong.
"""
import html
import json
import random
import sys
import threading
import time
from pathlib import Path

import anthropic
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain.tools import tool
from langchain_core.messages import HumanMessage, ToolMessage

LESSON_18 = Path(__file__).resolve().parent.parent / "18-tool-schemas"
sys.path.append(str(LESSON_18))  # thêm vào cuối, để file trùng tên thì lấy file của bài này
from tools import Shop  # noqa: E402

SYSTEM = (LESSON_18 / "system.v1.md").read_text(encoding="utf-8")
MAX_TOKENS = 2000        # một lá thư bình thường dùng khoảng 124 token
MAX_LENGTH_RETRIES = 3   # số lần gọi lại khi bị cắt, mỗi lần tăng gấp đôi max_tokens
MAX_UNKNOWN_RETRIES = 1  # số lần gọi lại khi gặp stop_reason mà code không biết
MAX_TOOL_USES = 10       # cho mỗi email. Email ba việc cần khoảng 4
MAX_SAME = 2             # cùng tool và cùng input
MAX_SECONDS = 15         # cho cả email, tính từ lúc bắt đầu xử lý. Email dễ mất khoảng 2 giây
MAX_API_RETRIES = 3      # chỉ cho lỗi tạm thời của API
LAST_TURN = ("Đã hết lượt dùng tool. Hãy viết thư trả lời từ những gì đã biết. "
             "Việc nào chưa có kết quả thì nói là chưa kiểm tra được và nhân viên sẽ xem lại.")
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


class Limits(AgentMiddleware):
    """Giới hạn cho một email: thời gian, số lần gọi tool, và số lần lặp lại y hệt."""

    def __init__(self, seconds=MAX_SECONDS, clock=time.monotonic, sleep=time.sleep):
        super().__init__()
        self.seconds, self.clock, self.sleep = seconds, clock, sleep
        self.deadline = clock() + seconds
        self.used, self.seen, self.reasons = 0, {}, []
        self.lock = threading.Lock()  # LangChain chạy các tool của cùng một lượt song song

    def time_left(self):
        left = self.deadline - self.clock()
        if left <= 0:
            raise NeedsStaff(f"hết {self.seconds} giây mà chưa xong, đã gọi tool {self.used} lần")
        return left

    def wrap_model_call(self, request, handler):
        if self.used >= MAX_TOOL_USES:  # hết lượt: không cho gọi tool nữa, chỉ được viết thư
            request = request.override(messages=[*request.messages, HumanMessage(LAST_TURN)], tool_choice={"type": "none"})
        for attempt in range(MAX_API_RETRIES + 1):
            settings = {**request.model_settings, "timeout": self.time_left()}  # một lần gọi bị treo cũng không vượt giờ
            try:
                return handler(request.override(model_settings=settings))
            except anthropic.APIError as error:
                status = getattr(error, "status_code", None)
                if not (isinstance(error, anthropic.APIConnectionError) or status == 429 or (status or 0) >= 500):
                    raise  # ví dụ key sai: gọi lại cũng vô ích
                wait = 2 ** attempt + random.random()  # 1, 2, 4 giây cộng một chút ngẫu nhiên
                if attempt < MAX_API_RETRIES and wait < self.time_left():
                    self.sleep(wait)
                else:
                    break
        raise NeedsStaff(f"API lỗi tạm thời, đã gọi {attempt + 1} lần")

    def wrap_tool_call(self, request, handler):
        call = request.tool_call
        key = json.dumps([call["name"], call["args"]], sort_keys=True, ensure_ascii=False)
        with self.lock:
            self.used += 1
            self.seen[key] = self.seen.get(key, 0) + 1
            if self.used == MAX_TOOL_USES:
                self.reasons.append(f"chạm giới hạn {MAX_TOOL_USES} lần gọi tool")
            over, same = self.used > MAX_TOOL_USES, self.seen[key] > MAX_SAME
        if over or same:
            text = ("Chưa chạy vì đã hết lượt dùng tool." if over else
                    f"Chưa chạy. Bạn đã gọi {call['name']} với input này {MAX_SAME} lần. "
                    "Hãy dùng kết quả đã có, hoặc báo khách là chưa kiểm tra được.")
            return ToolMessage(text, tool_call_id=call["id"], name=call["name"], status="error")
        return handler(request)


def shop_tools(shop):
    @tool
    def get_order(order_number: str) -> str:
        """Xem một đơn hàng: các game trong đơn và số tiền khách đã trả. Mã đơn có dạng ORD-10001."""
        return json.dumps(shop.get_order(order_number), ensure_ascii=False, default=float)

    return [get_order]


def handle(email, model, max_tokens=MAX_TOKENS, notify=lambda *_: None, tools=None, limits=None):
    """Trả về {"answer", "needs_staff"}. answer là None nếu không có lá thư nào dùng được.

    Model phải được tạo với max_retries=0, vì phần gọi lại nằm trong Limits. Nếu cả hai cùng gọi lại thì số lần bị nhân lên.
    """
    limits = limits or Limits()
    agent = create_agent(model, tools=shop_tools(Shop()) if tools is None else tools, system_prompt=SYSTEM,
                         middleware=[CheckStopReason(max_tokens, notify), limits])
    content = f"<email>\n{html.escape(email, quote=False)}\n</email>"
    try:
        state = agent.invoke({"messages": [{"role": "user", "content": content}]})
        answer = state["messages"][-1].text.strip()
        if not answer:  # end_turn nhưng không viết chữ nào
            raise NeedsStaff("model kết thúc mà không viết thư")
    except NeedsStaff as error:
        return {"answer": None, "needs_staff": [*limits.reasons, str(error)]}
    return {"answer": answer, "needs_staff": limits.reasons}
