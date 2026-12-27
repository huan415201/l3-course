"""Chạy agent với Claude thật và in từng bước. Có tốn tiền API.

Cách chạy: py -B -X utf8 run.py [max_tokens]
Cần: py -m pip install -r requirements.txt, và API key trong environment variable L3_COURSE_API_KEY.
"""
import os
import sys

from langchain_anthropic import ChatAnthropic

from agent import MAX_LENGTH_RETRIES, MAX_TOKENS, handle
from first_try import say

EMAIL = "Đơn ORD-10001 của mình gồm những game nào, mỗi game mình đã trả bao nhiêu tiền?"


def show(message, limit, attempt):
    reason = message.response_metadata.get("stop_reason")
    say("cyan", f"\n[MODEL] max_tokens = {limit}" + (f", gọi lại lần {attempt}/{MAX_LENGTH_RETRIES}" if attempt else ""))
    say({"end_turn": "green", "tool_use": "blue"}.get(reason, "red"), f"stop_reason: {reason}")
    for call in message.tool_calls:
        print("Yêu cầu chạy tool:", call["name"], call["args"])
    if message.text:
        print(message.text)
    if reason == "max_tokens":
        say("yellow", "Bị cắt, bỏ bản này.")


def main():
    max_tokens = int(sys.argv[1]) if len(sys.argv) > 1 else MAX_TOKENS
    say("gray", f"===== BẮT ĐẦU với max_tokens = {max_tokens}")
    print("EMAIL:", EMAIL)
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"])
    result = handle(EMAIL, model, max_tokens, show)
    if result["needs_staff"]:
        say("red", f"\nKẾT QUẢ: không gửi thư, chuyển cho nhân viên. Lý do: {result['needs_staff'][0]}\n")
    else:
        say("green", "\nKẾT QUẢ: có thư hoàn chỉnh, chờ nhân viên duyệt.\n")


if __name__ == "__main__":
    main()
