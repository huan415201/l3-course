"""Chạy create_agent nguyên bản, chưa thêm kiểm tra stop_reason, để xem nó dừng lúc nào. Có tốn tiền API.

Cách chạy: py -B -X utf8 first_try.py [max_tokens]
Cần: py -m pip install -r requirements.txt, và API key trong environment variable L3_COURSE_API_KEY.
"""
import json
import os
import sys
from pathlib import Path

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_anthropic import ChatAnthropic
from langgraph.errors import GraphRecursionError

LESSON_18 = Path(__file__).resolve().parent.parent / "18-tool-schemas"
sys.path.append(str(LESSON_18))  # thêm vào cuối, để file trùng tên thì lấy file của bài này
from tools import Shop  # noqa: E402

SAFETY_STEPS = 12  # mỗi lần gọi model hoặc chạy tool là một bước. Mặc định của LangChain là 9999

shop = Shop()


@tool
def get_order(order_number: str) -> str:
    """Xem một đơn hàng: các game trong đơn và số tiền khách đã trả. Mã đơn có dạng ORD-10001."""
    return json.dumps(shop.get_order(order_number), ensure_ascii=False, default=float)


COLORS = {"gray": 90, "red": 91, "green": 92, "yellow": 93, "blue": 94, "cyan": 96}


def say(color, text):
    """In có màu khi chạy trong Terminal. Ghi ra file thì bỏ màu để file không lẫn mã lạ."""
    print(f"\033[{COLORS[color]}m{text}\033[0m" if sys.stdout.isatty() else text, flush=True)


def show(message):
    if message.type == "tool":
        say("yellow", "\n[TOOL] LangChain đã chạy tool, kết quả:")
        print(message.text)
        say("gray", "\nĐang gọi lại model...")
        return
    reason = message.response_metadata.get("stop_reason")
    say("cyan", f"\n[MODEL] số token viết ra: {message.usage_metadata['output_tokens']}")
    # Xanh lá: viết xong. Xanh dương: chờ tool. Đỏ: mọi lý do khác, phải xem lại.
    say({"end_turn": "green", "tool_use": "blue"}.get(reason, "red"), f"stop_reason: {reason}")
    for call in message.tool_calls:
        print("Yêu cầu chạy tool:", call["name"], call["args"])
    if message.text:
        print(message.text)


def main():
    max_tokens = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_tokens=max_tokens)
    agent = create_agent(model, tools=[get_order], system_prompt=(LESSON_18 / "system.v1.md").read_text(encoding="utf-8"))
    email = "Đơn ORD-10001 của mình gồm những game nào, mỗi game mình đã trả bao nhiêu tiền?"
    print("EMAIL:", email)
    say("gray", f"(max_tokens = {max_tokens})\n\nĐang gọi model...")
    # stream trả về từng bước ngay khi bước đó xong, thay vì chờ cả vòng lặp kết thúc như invoke
    start = {"messages": [{"role": "user", "content": f"<email>\n{email}\n</email>"}]}
    try:
        for step in agent.stream(start, {"recursion_limit": SAFETY_STEPS}, stream_mode="updates"):
            for update in step.values():
                for message in update["messages"]:
                    show(message)
    except GraphRecursionError:
        say("red", f"\nBỊ NGẮT vì đã đủ {SAFETY_STEPS} bước, vòng lặp chưa tự dừng.")
    else:
        say("gray", "\nVÒNG LẶP KẾT THÚC, không có lỗi nào được báo.")


if __name__ == "__main__":
    main()
