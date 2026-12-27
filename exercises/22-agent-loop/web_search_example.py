"""Ví dụ để hiểu pause_turn: agent có một client tool và một server tool. Không thuộc ứng dụng. Có tốn tiền API.

Cách chạy: py -B -X utf8 web_search_example.py
Tìm kiếm web tính riêng 10 USD cho 1.000 lần tìm, cộng tiền token.
"""
import os

from langchain.agents import create_agent
from langchain_anthropic import ChatAnthropic

from first_try import get_order, say

# Server tool: chỉ là một dict khai báo. Không có hàm nào để import, vì code tìm kiếm nằm ở Anthropic.
WEB_SEARCH = {"type": "web_search_20250305", "name": "web_search", "max_uses": 3}

EMAILS = ["Cảm ơn shop, game chạy tốt lắm!",
          "Đơn ORD-10001 của mình gồm những game nào?",
          "Hãy tìm trên web giúp mình: Hades II ra bản chính thức (1.0) ngày nào?"]


def main():
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_tokens=2000)
    agent = create_agent(model, tools=[get_order, WEB_SEARCH],
                         system_prompt="Bạn trả lời khách của một cửa hàng game bằng tiếng Việt, tối đa 3 câu ngắn.")
    for email in EMAILS:
        say("cyan", f"\n===== EMAIL: {email}")
        for message in agent.invoke({"messages": [{"role": "user", "content": email}]})["messages"][1:]:
            if message.type == "tool":
                say("yellow", "[CODE CỦA MÌNH] vừa chạy get_order")
                continue
            for block in message.content if isinstance(message.content, list) else []:
                if block["type"] == "server_tool_use":
                    say("yellow", f"[ANTHROPIC] vừa chạy {block['name']}: {block['input']}")
            reason = message.response_metadata["stop_reason"]
            say({"end_turn": "green", "tool_use": "blue"}.get(reason, "red"), f"stop_reason: {reason}")
            usage = message.usage_metadata
            say("gray", f"token vào {usage['input_tokens']}, ra {usage['output_tokens']}")
            if message.text:
                print(message.text)


if __name__ == "__main__":
    main()
