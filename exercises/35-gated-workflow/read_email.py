"""Bước 1 của workflow: model đọc email, Gate 1 kiểm tra, chưa đạt thì đọc lại một lần kèm lý do."""
import html
import random
import sys
import time
from pathlib import Path
from typing import Literal

import anthropic
from pydantic import BaseModel

from gate_reading import choose_route

HERE = Path(__file__).resolve().parent
sys.path += [str(HERE.parent / "22-agent-loop"), str(HERE.parent / "23-agent-state")]
from agent import MAX_API_RETRIES, NeedsStaff, temporary  # noqa: E402
from structured import ask_structured  # noqa: E402
from tracing import cost  # noqa: E402

# Quy tắc gán nhãn lấy thẳng từ labels.md, để prompt và đáp án không bao giờ lệch nhau
RULES = "\n".join(line for line in (HERE / "labels.md").read_text(encoding="utf-8").splitlines() if line.startswith("- **"))
PROMPT = (HERE / "read-email.v1.md").read_text(encoding="utf-8").replace("{labels}", RULES)
MAX_READ_TOKENS = 2000


class Reading(BaseModel):
    label: Literal["stock", "sale", "refund", "many", "fix", "unclear"]
    confidence: float
    order_number: str | None
    customer_text: str | None
    customer_quote: str | None


def call_model(model, schema, messages, limits, max_tokens, sleep=time.sleep):
    """Một lần gọi model, dùng chung cho bước đọc và bước viết thư. Chỉ lỗi tạm thời của API mới được gọi lại, tối đa 3 lần, lần sau chờ lâu hơn lần trước."""
    for attempt in range(MAX_API_RETRIES + 1):
        if limits.spent >= limits.max_usd:
            raise NeedsStaff(f"hết ngân sách {limits.max_usd} USD")
        try:
            answer, raw = ask_structured(model, schema, messages, limits.time_left(), max_tokens)
        except anthropic.APIError as error:
            if not temporary(error):
                raise NeedsStaff(f"API lỗi: {type(error).__name__}") from error
            wait = 2 ** attempt + random.random()
            if attempt == MAX_API_RETRIES or wait >= limits.time_left():
                raise NeedsStaff(f"API lỗi tạm thời, đã gọi {attempt + 1} lần") from error
            sleep(wait)
            continue
        limits.spent += cost(raw.usage_metadata or {}, limits.prices)
        if raw.response_metadata.get("stop_reason") == "refusal":
            raise NeedsStaff("model từ chối trả lời")
        return answer.model_dump() if answer else {}  # {} thì gate báo thiếu field


def read_email(model, email, limits, threshold, sleep=time.sleep):
    """Trả về route, lý do, kết quả đọc cuối và số lần đọc lại."""
    first = [("system", PROMPT), ("human", f"<email>\n{html.escape(email, quote=False)}\n</email>")]
    messages, redone, reading = first, 0, None
    while True:  # luôn dừng: gate chỉ trả về redo khi redone còn nhỏ hơn MAX_REDO
        try:
            reading = call_model(model, Reading, messages, limits, MAX_READ_TOKENS, sleep)
        except NeedsStaff as problem:
            return {"route": "staff", "reasons": [str(problem)], "reading": reading, "redone": redone}
        route, reasons = choose_route(reading, email, threshold, redone)
        if route != "redo":
            return {"route": route, "reasons": reasons, "reading": reading, "redone": redone}
        redone += 1
        note = "Lần đọc trước chưa đạt khi code kiểm tra:\n" + "\n".join(f"- {r}" for r in reasons) + "\nHãy đọc lại email và trả về đủ các field."
        messages = [first[0], ("human", first[1][1] + "\n\n" + note)]
