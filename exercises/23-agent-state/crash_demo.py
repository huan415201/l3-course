"""Tắt ngang agent đúng lúc sắp tạo đề xuất hoàn tiền, rồi bật lại. Gọi Claude thật, có tốn tiền API.

Cách chạy: py -B -X utf8 crash_demo.py          bật lại khi giá vẫn như cũ
           py -B -X utf8 crash_demo.py changed  bật lại sau khi chương trình giảm giá đã kết thúc
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from resume import handle_saved
from first_try import say
from shop_server import database

EMAIL = json.loads((Path(__file__).resolve().parent.parent / "22-agent-loop" / "pair_emails.json").read_text(encoding="utf-8"))["cases"][0]


def run(folder, crash):
    def show(message, *_):
        calls = [f"{c['name']} {json.dumps(c['args'], ensure_ascii=False)}" for c in message.tool_calls]
        say("cyan", "[MODEL] " + ("gọi tool:" if calls else "viết thư:"))
        print("\n".join(calls) or message.text, flush=True)
        if crash and any(c["name"] == "propose_refund" for c in message.tool_calls):
            say("red", "*** MẤT ĐIỆN: tắt ngang chương trình, propose_refund chưa kịp chạy ***")
            sys.stdout.flush()
            os._exit(1)  # tắt ngay, không dọn dẹp gì, giống mất điện

    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    handle_saved(folder / "shop.db", EMAIL["email_id"], model, folder / "saves.db", trace_folder=folder / "traces", notify=show)


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        database.create(folder / "shop.db")
        with database.connect(folder / "shop.db") as db, db:
            db.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL["email_id"], EMAIL["sender"], EMAIL["body"]))
        print("EMAIL:", EMAIL["body"])
        say("yellow", "\n===== LẦN CHẠY 1")
        subprocess.run([sys.executable, "-B", "-X", "utf8", __file__, "child", name, "crash"])
        if sys.argv[1:] == ["changed"]:
            with database.connect(folder / "shop.db") as db, db:
                db.execute("UPDATE products SET sale_price_cents = NULL WHERE name = 'Doom Eternal'")
            say("yellow", "\n(Trong lúc máy tắt, Doom Eternal hết giảm giá, quay về 40 USD)")
        say("yellow", "\n===== LẦN CHẠY 2: bật máy lại")
        subprocess.run([sys.executable, "-B", "-X", "utf8", __file__, "child", name, "normal"])
        newest = max((folder / "traces").glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
        found = next(e["found"] for e in map(json.loads, newest.read_text(encoding="utf-8").splitlines()) if e["type"] == "checkpoint")
        with database.connect(folder / "shop.db") as db:
            proposals = [f"{p['proposal_id']} {p['amount_usd']} USD" for p in database.load_proposals(db).values()]
        say("green", f"\nCheckpoint khi bật lại: {found}. Đề xuất trong database: {proposals or 'không có'}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["child"]:
        run(Path(sys.argv[2]), sys.argv[3] == "crash")
    else:
        main()
