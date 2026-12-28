"""Tắt ngang agent sau khi đã tạo đề xuất, rồi bật lại. Gọi Claude thật nên có tốn tiền API.

Cách chạy: py -B -X utf8 resume_demo.py. Ghi trace của hai lần chạy vào resume-trace.jsonl và progress file vào progress-example.md.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from progress import HERE, handle_with_progress
from crash_demo import EMAIL, power_cut, show_counters
from first_try import say
from shop_server import database


def child(folder, crash):
    def show(message, *_):
        if message.tool_calls:
            say("cyan", "[MODEL] gọi tool: " + ", ".join(c["name"] for c in message.tool_calls))
        elif crash:
            power_cut("đề xuất đã tạo, thư chưa kịp lưu")
        else:
            say("cyan", "[MODEL] viết xong thư")
        sys.stdout.flush()

    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    handle_with_progress(folder / "shop.db", EMAIL["email_id"], model, folder / "saves.db", folder / "progress",
                         trace_folder=folder / "traces", notify=show)


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        note = folder / "progress" / f"{EMAIL['email_id']}.md"
        database.create(folder / "shop.db")
        with database.connect(folder / "shop.db") as db, db:
            db.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL["email_id"], EMAIL["sender"], EMAIL["body"]))
        print("EMAIL:", EMAIL["body"], flush=True)
        for title, mode in (("LẦN CHẠY 1", "crash"), ("LẦN CHẠY 2: bật máy lại", "normal")):
            say("yellow", f"\n===== {title}")
            sys.stdout.flush()
            subprocess.run([sys.executable, "-B", "-X", "utf8", __file__, "child", name, mode])
            show_counters(folder)
            with database.connect(folder / "shop.db") as db:
                print(f"Đề xuất trong database: {len(database.load_proposals(db))}. Progress file: {'có' if note.exists() else 'chưa có'}", flush=True)
        text = "".join(p.read_text(encoding="utf-8") for p in sorted((folder / "traces").glob("*.jsonl"), key=lambda p: p.stat().st_mtime))
        (HERE / "resume-trace.jsonl").write_text(text, encoding="utf-8", newline="\n")
        say("cyan", "\nTRACE")
        for e in map(json.loads, text.splitlines()):
            print(f"  {e['run'][-6:]}  {e['type']:10} {e.get('name') or e.get('found') or e.get('stop_reason') or e.get('result') or ''}")
        if note.exists():
            say("cyan", "\nPROGRESS FILE")
            print(note.read_text(encoding="utf-8"))
            (HERE / "progress-example.md").write_text(note.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if sys.argv[1:2] == ["child"]:
        child(Path(sys.argv[2]), sys.argv[3] == "crash")
    else:
        main()
