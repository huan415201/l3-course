"""Agent xử lý một email giả với Claude thật, rồi dừng lại chờ bạn duyệt thư ngay trong Terminal. Có tốn tiền API.

Cách chạy: py -B -X utf8 try_approval.py. Trace được ghi vào trace-example.jsonl. Gửi thư là giả lập.
"""
import json
import os
import tempfile
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from permissions import HERE, Permissions
from first_try import say
from resume import handle_saved
from send_reply import answer_prompt, ask_to_send, database, outbox

EMAIL = "MAIL-6"
STAFF = "NV-01"
CASE = json.loads((HERE.parent / "22-agent-loop" / "pair_emails.json").read_text(encoding="utf-8"))["cases"][0]


def ask_person():
    while True:
        choice = input("\nBạn là nhân viên NV-01. Gõ 1 để GỬI, gõ 2 để TỪ CHỐI, rồi Enter: ").strip()
        if choice == "1":
            return "approved", ""
        if choice == "2" and (reason := input("Lý do từ chối: ").strip()):
            return "rejected", reason


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        db, saves, traces = folder / "shop.db", folder / "saves.db", folder / "traces"
        database.create(db)
        with database.connect(db) as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL, CASE["sender"], CASE["body"]))
        say("cyan", "\nEMAIL CỦA KHÁCH")
        print(CASE["body"])
        say("gray", "\nAgent đang xử lý...")
        model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
        result = handle_saved(db, EMAIL, model, saves, trace_folder=traces, guards=[Permissions()])
        prompt = ask_to_send(db, saves, EMAIL, result, traces)
        if prompt is None:
            say("red", f"Agent không viết được thư: {result['needs_staff']}")
            return
        say("yellow", "\n===== CẦN BẠN DUYỆT: gửi thư này cho khách?")
        print(prompt["letter"])
        for note in prompt["notes"]:
            say("gray", f"  Ghi chú cho nhân viên: {note}")
        print(f"\nSố thư đã gửi tới lúc này: {len(outbox(db))}")
        decision, reason = ask_person()
        answer_prompt(db, saves, EMAIL, STAFF, decision, reason, traces)
        say("green" if decision == "approved" else "red", f"\nSố thư đã gửi: {len(outbox(db))}")
        lines = [line for path in sorted(traces.glob("*.jsonl"), key=lambda p: p.stat().st_mtime) for line in path.read_text(encoding="utf-8").splitlines()]
        (HERE / "trace-example.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        say("cyan", "\nTRACE")
        for event in map(json.loads, lines):
            fields = {k: v for k, v in event.items() if k not in ("run", "step", "type", "email_id", "time") and v not in ([], None)}
            say("yellow" if event["type"].startswith("approval") else "gray", f"  {event['type']:18}{fields}")


if __name__ == "__main__":
    main()
