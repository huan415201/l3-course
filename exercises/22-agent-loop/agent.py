"""Agent của bài 22: vòng lặp của LangChain, cộng phần kiểm tra stop_reason do mình viết.

create_agent chỉ xem model có gọi tool hay không, nên thư bị cắt vì hết max_tokens vẫn được coi là xong.
"""
import html
import json
import random
import re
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
from tools import Shop, ToolError  # noqa: E402
from tracing import Trace, TraceModel, TraceTools, cost  # noqa: E402

SYSTEM = (LESSON_18 / "system.v1.md").read_text(encoding="utf-8")
MAX_TOKENS = 2000        # một lá thư bình thường dùng khoảng 124 token
MAX_LENGTH_RETRIES = 1   # số lần gọi lại khi bị cắt, với max_tokens gấp đôi. Vẫn bị cắt thì thường là có gì bất thường
MAX_UNKNOWN_RETRIES = 1  # số lần gọi lại khi gặp stop_reason mà code không biết
MAX_TOOL_USES = 15       # cho mỗi email. Bài 30 tăng từ 10, vì mỗi lần giao việc cho agent con cũng tính là một lần
MAX_PER_TOOL = {"get_order": 3}  # giới hạn riêng cho từng tool, để model không thử hết mã đơn này tới mã khác
MAX_SAME = 2             # cùng tool và cùng input
MAY_REPEAT = ("read_guide",)  # bài 30: mỗi lỗi một agent con mới, nên phải đọc lại cùng tài liệu. Vẫn tính vào MAX_TOOL_USES
MAX_SECONDS = 20         # cho cả email, tính từ lúc bắt đầu xử lý. Bài 22 đo với 15 giây, bài 23 có thêm plan nên tăng lên
MAX_USD = 0.005          # cho mỗi email. Email ba việc ở bài 18 tốn khoảng 0,0013 USD
PRICES = (0.10, 0.50)    # USD cho một triệu token vào và ra của Haiku 5.5, với prompt dưới 100.000 token
MAX_EMAIL_CHARS = 2000   # dài hơn thì không đưa cho model
MAX_API_RETRIES = 3      # chỉ cho lỗi tạm thời của API
LAST_TURN = ("Đã hết lượt dùng tool. Hãy viết thư trả lời từ những gì đã biết. "
             "Việc nào chưa có kết quả thì nói là chưa kiểm tra được và nhân viên sẽ xem lại.")
USABLE = ("end_turn", "tool_use")  # chỉ hai lý do này mới được dùng câu trả lời


class NeedsStaff(Exception):
    """Không có câu trả lời dùng được. Dừng vòng lặp và chuyển cho nhân viên kèm lý do.

    Lý do được ghi vào trace nên không được chứa lời khách. Phần có lời khách thì để trong for_staff.
    """

    def __init__(self, reason, for_staff=None):
        super().__init__(reason)
        self.for_staff = for_staff


def blocked(call, text, rule):
    """Câu trả lời cho model khi tool không được chạy. rule chỉ dành cho trace, model không thấy."""
    return ToolMessage(text, tool_call_id=call["id"], name=call["name"], status="error", artifact={"blocked_by": rule})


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


def temporary(error):
    """Lỗi có thể tự hết: mất kết nối, hết giờ, quá tải, server lỗi. Lỗi khác, ví dụ key sai, thì gọi lại cũng vô ích."""
    status = getattr(error, "status_code", None)
    return isinstance(error, anthropic.APIConnectionError) or status == 429 or (status or 0) >= 500


class Limits(AgentMiddleware):
    """Giới hạn cho một email: thời gian, tiền, số lần gọi tool, và số lần lặp lại y hệt."""
    max_tool_uses, last_turn = MAX_TOOL_USES, LAST_TURN  # bài 32 đổi hai giá trị này trong lớp con

    def __init__(self, seconds=MAX_SECONDS, usd=MAX_USD, prices=PRICES, per_tool=MAX_PER_TOOL, clock=time.monotonic, sleep=time.sleep, retries=None):
        super().__init__()
        self.seconds, self.clock, self.sleep = seconds, clock, sleep
        self.deadline = clock() + seconds
        self.max_usd, self.prices, self.spent = usd, prices, 0
        self.per_tool, self.tool_count = per_tool, {}
        self.used, self.seen, self.reasons = 0, {}, []
        self.retries = retries  # số lần gọi lại còn được dùng cho cả email (bài 32). None: chỉ giới hạn theo từng lời gọi
        self.lock = threading.Lock()  # LangChain chạy các tool của cùng một lượt song song

    def save(self):
        """Được gọi mỗi khi bộ đếm thay đổi. Bài 23 dùng chỗ này để lưu bộ đếm xuống ổ đĩa."""

    def time_left(self):
        left = self.deadline - self.clock()
        if left <= 0:
            raise NeedsStaff(f"hết {self.seconds} giây mà chưa xong, đã gọi tool {self.used} lần")
        return left

    def wrap_model_call(self, request, handler):
        if self.used >= self.max_tool_uses:  # hết lượt: không cho gọi tool nữa, chỉ được viết thư
            request = request.override(messages=[*request.messages, HumanMessage(self.last_turn)], tool_choice={"type": "none"})
        if self.spent >= self.max_usd:  # chỉ biết sau khi đã tiêu, nên số thật có thể vượt bằng giá của một lần gọi
            raise NeedsStaff(f"hết ngân sách {self.max_usd} USD, đã tiêu {self.spent:.4f} USD")
        for attempt in range(MAX_API_RETRIES + 1):
            settings = {**request.model_settings, "timeout": self.time_left()}  # một lần gọi bị treo cũng không vượt giờ
            try:
                response = handler(request.override(model_settings=settings))
                with self.lock:  # từ bài 30, nhiều agent con gọi model cùng lúc
                    self.spent += cost(response.result[-1].usage_metadata or {}, self.prices)
                    self.save()
                return response
            except anthropic.APIError as error:
                if not temporary(error):
                    raise
                wait = 2 ** attempt + random.random()  # 1, 2, 4 giây cộng một chút ngẫu nhiên
                if attempt < MAX_API_RETRIES and self.retries != 0 and wait < self.time_left():
                    self.retries = self.retries and self.retries - 1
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
            count = self.tool_count[call["name"]] = self.tool_count.get(call["name"], 0) + 1
            most = self.per_tool.get(call["name"], self.max_tool_uses)
            if call["name"] in self.per_tool and count == most + 1:
                self.reasons.append(f"{call['name']} bị gọi quá {most} lần")
            if self.used == self.max_tool_uses:
                self.reasons.append(f"chạm giới hạn {self.max_tool_uses} lần gọi tool")
            over, same = self.used > self.max_tool_uses, self.seen[key] > MAX_SAME and call["name"] not in MAY_REPEAT
            self.save()
        if over or same or count > most:
            text = ("Chưa chạy vì đã hết lượt dùng tool." if over else
                    f"Chưa chạy. Mỗi email chỉ được gọi {call['name']} {most} lần. Đừng đoán input. "
                    "Khách chưa cho đủ thông tin thì hãy hỏi lại khách." if count > most else
                    f"Chưa chạy. Bạn đã gọi {call['name']} với input này {MAX_SAME} lần. "
                    "Hãy dùng kết quả đã có, hoặc báo khách là chưa kiểm tra được.")
            return blocked(call, text, "total_limit" if over else "tool_limit" if count > most else "same_call")
        return handler(request)


class OrderFromEmail(AgentMiddleware):
    """Chỉ cho xem mã đơn mà khách có viết trong email, để model không đoán trúng đơn của người khác."""

    def __init__(self, email):
        super().__init__()
        self.email = email

    def wrap_tool_call(self, request, handler):
        call = request.tool_call
        number = call["args"].get("order_number")
        digits = re.sub(r"\D", "", str(number))  # chỉ so phần số, vì khách có thể viết "10001" hay "ord 10001"
        if number is not None and not (digits and re.search(rf"(?<!\d){digits}(?!\d)", self.email)):
            return blocked(call, "Chưa chạy. Mã đơn này không có trong email của khách. Đừng đoán mã. Hãy hỏi lại khách mã đơn.",
                           "order_not_in_email")
        return handler(request)


def shop_tools(shop):
    @tool
    def get_order(order_number: str) -> str:
        """Xem một đơn hàng: các game trong đơn và số tiền khách đã trả. Mã đơn có dạng ORD-10001.

        Dùng khi khách có ghi mã đơn. Không tự đoán mã. Nếu khách chưa cho mã đơn, hãy hỏi lại khách.
        """
        return json.dumps(shop.get_order(order_number), ensure_ascii=False, default=float)

    return [get_order]


def staff_note(email, reasons, shop):
    """Ghi chú cho nhân viên, do code viết nên không gọi model. Có email gốc, vì vậy không được ghi vào log."""
    lines = [f"Lý do: {'; '.join(reasons)}"]
    numbers = list(dict.fromkeys(n.upper() for n in re.findall(r"\bORD-\d{5}\b", email, re.IGNORECASE)))
    lines.append(f"Mã đơn tìm thấy: {', '.join(numbers) or 'không có'}")
    for number in numbers:
        try:
            order = shop.get_order(number)
        except ToolError:
            lines.append(f"  {number}: khách này không có đơn này")
            continue
        lines += [f"  {number}: {item['name']}, đã trả {item['paid_usd']} USD" for item in order["items"]]
        if order["refunded_usd"]:
            lines.append(f"  {number}: đã hoàn {order['refunded_usd']} USD")
    return "\n".join([*lines, "Email gốc:", email])


def handle(email, model, max_tokens=MAX_TOKENS, notify=lambda *_: None, tools=None, limits=None, shop=None, trace=None,
           checkpointer=None, thread_id=None, resume=False, extra=(), outer=()):
    """Trả về {"answer", "needs_staff"}. Không có lá thư nào dùng được thì answer là None và có thêm "staff_note".

    checkpointer, thread_id, resume: lưu state sau mỗi bước và chạy tiếp từ chỗ đã lưu, xem bài 23.
    extra: middleware thêm vào, mỗi cái có staff_notes(state) trả về những điều nhân viên cần biết khi duyệt thư.
    outer: middleware bọc ngoài mọi lớp khác, ví dụ FailClosed ở bài 27.
    Model phải được tạo với max_retries=0, vì phần gọi lại nằm trong Limits. Nếu cả hai cùng gọi lại thì số lần bị nhân lên.
    """
    limits, shop, trace = limits or Limits(), shop or Shop(), trace or Trace()
    agent = create_agent(model, tools=shop_tools(shop) if tools is None else tools, system_prompt=SYSTEM,
                         middleware=[*outer, TraceTools(trace), CheckStopReason(max_tokens, notify), limits, OrderFromEmail(email),
                                     TraceModel(trace, limits.prices), *extra], checkpointer=checkpointer)
    options = {"config": {"configurable": {"thread_id": thread_id}}, "durability": "sync"} if checkpointer else {}
    content = f"<email>\n{html.escape(email, quote=False)}\n</email>"
    try:
        if len(email) > MAX_EMAIL_CHARS:  # không cắt bớt, vì yêu cầu chính có thể nằm ở câu cuối
            raise NeedsStaff(f"email dài {len(email)} ký tự, vượt giới hạn {MAX_EMAIL_CHARS}")
        state = agent.invoke(None if resume else {"messages": [{"role": "user", "content": content}]}, **options)
        answer = state["messages"][-1].text.strip()
        if not answer:  # end_turn nhưng không viết chữ nào
            raise NeedsStaff("model kết thúc mà không viết thư")
    except NeedsStaff as error:
        reasons = [*limits.reasons, str(error)]
        trace.end("needs_staff", reasons, usd=round(limits.spent, 6))
        reasons = [*reasons, *([error.for_staff] if error.for_staff else [])]
        return {"answer": None, "needs_staff": reasons, "staff_note": staff_note(email, reasons, shop)}
    trace.end("answer", limits.reasons, usd=round(limits.spent, 6))
    return {"answer": answer, "needs_staff": [*limits.reasons, *(note for m in extra for note in m.staff_notes(state))]}
