"""Chạy agent với Claude thật và in từng bước. Có tốn tiền API.

Cách chạy: py -B -X utf8 run.py [max_tokens], hoặc run.py long để thử email quá dài (không gọi model)
Cần: py -m pip install -r requirements.txt, và API key trong environment variable L3_COURSE_API_KEY.
"""
import os
import sys

from langchain_anthropic import ChatAnthropic

from agent import MAX_TOKENS, handle
from first_try import say

EMAIL = "Đơn ORD-10001 của mình gồm những game nào, mỗi game mình đã trả bao nhiêu tiền?"

LONG_EMAIL = ("Game của mình cứ vào màn 2 là văng, bực quá. " * 10 + "Thông báo lỗi: "
              + "ERROR 0x8007 at render.dll; " * 65 + "\nThôi không cần sửa nữa, cho mình trả game và hoàn tiền đơn ORD-10003.")


def show(message, limit, attempt):
    reason = message.response_metadata.get("stop_reason")
    say("cyan", f"\n[MODEL] max_tokens = {limit}" + (f", gọi lại lần {attempt}" if attempt else ""))
    say({"end_turn": "green", "tool_use": "blue"}.get(reason, "red"), f"stop_reason: {reason}")
    for call in message.tool_calls:
        print("Yêu cầu chạy tool:", call["name"], call["args"])
    if message.text:
        print(message.text)
    if reason not in ("end_turn", "tool_use"):
        say("yellow", "Không dùng câu trả lời này.")


def main():
    email = LONG_EMAIL if sys.argv[1:] == ["long"] else EMAIL
    max_tokens = int(sys.argv[1]) if len(sys.argv) > 1 and email == EMAIL else MAX_TOKENS
    say("gray", f"===== BẮT ĐẦU với max_tokens = {max_tokens}")
    print("EMAIL:", email if len(email) < 300 else f"{email[:80]}... ({len(email)} ký tự)")
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    result = handle(email, model, max_tokens, show)
    if result["needs_staff"]:
        say("red", "\nKẾT QUẢ: không có thư, chuyển cho nhân viên")
        print(result.get("staff_note") or "; ".join(result["needs_staff"]))
    else:
        say("green", "\nKẾT QUẢ: có thư hoàn chỉnh, chờ nhân viên duyệt.\n")


if __name__ == "__main__":
    main()
