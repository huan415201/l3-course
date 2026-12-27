"""Chạy agent với Claude thật và in từng bước. Có tốn tiền API.

Cách chạy: py -B -X utf8 run.py [max_tokens], run.py long để thử email quá dài (không gọi model),
hoặc run.py MAIL-1 để xử lý một email trong bài 21 qua MCP server
Cần: py -m pip install -r requirements.txt, và API key trong environment variable L3_COURSE_API_KEY.
"""
import os
import sys
import tempfile
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from agent import MAX_TOKENS, handle
from first_try import say

TRACES = Path(__file__).resolve().parent / "traces"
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


def finish(result):
    if result["needs_staff"]:
        say("yellow", f"\nBáo nhân viên: {'; '.join(result['needs_staff'])}")
    if result["answer"]:
        say("green", "\nKẾT QUẢ: có thư hoàn chỉnh, chờ nhân viên duyệt.\n")
    else:
        say("red", "\nKẾT QUẢ: không có thư, chuyển cho nhân viên")
        print(result["staff_note"])


def run_mail(email_id, model):
    from shop_server import database, handle_mail  # chỉ cần khi chạy với MCP server
    with tempfile.TemporaryDirectory() as folder:
        db = Path(folder) / "shop.db"
        database.create(db)
        sender, body = database.get_email(db, email_id)
        print(f"NGƯỜI GỬI: {sender}\nEMAIL: {body}")
        finish(handle_mail(db, email_id, model, trace_folder=TRACES, notify=show))
        path = max(TRACES.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
        say("cyan", f"\nTRACE (traces/{path.name})")
        print(path.read_text(encoding="utf-8"))
        for row in database.denied_calls(db):
            say("yellow", f"Log cho nhân viên: {row['email_id']} gọi {row['tool']} {row['order_number']}, bị từ chối vì {row['reason']}")


def main():
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    if sys.argv[1:] and sys.argv[1].startswith("MAIL-"):
        return run_mail(sys.argv[1], model)
    email = LONG_EMAIL if sys.argv[1:] == ["long"] else EMAIL
    max_tokens = int(sys.argv[1]) if len(sys.argv) > 1 and email == EMAIL else MAX_TOKENS
    say("gray", f"===== BẮT ĐẦU với max_tokens = {max_tokens}")
    print("EMAIL:", email if len(email) < 300 else f"{email[:80]}... ({len(email)} ký tự)")
    finish(handle(email, model, max_tokens, show))


if __name__ == "__main__":
    main()
