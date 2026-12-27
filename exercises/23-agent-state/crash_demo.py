"""Tắt ngang agent giữa chừng, rồi bật lại. Gọi Claude thật, có tốn tiền API.

Cách chạy: py -B -X utf8 crash_demo.py          tắt trước khi tạo đề xuất, bật lại khi giá vẫn như cũ
           py -B -X utf8 crash_demo.py changed  tắt trước khi tạo đề xuất, bật lại khi đã hết giảm giá
           py -B -X utf8 crash_demo.py acted    tắt sau khi tạo đề xuất, bật lại khi đã hết giảm giá
           py -B -X utf8 crash_demo.py save     như cách đầu, và lưu trace của hai lần chạy vào recovery-trace.jsonl
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from resume import handle_saved
from first_try import say
from shop_server import database

EMAIL = json.loads((Path(__file__).resolve().parent.parent / "22-agent-loop" / "pair_emails.json").read_text(encoding="utf-8"))["cases"][0]


def power_cut(note):
    say("red", f"*** MẤT ĐIỆN: tắt ngang chương trình, {note} ***")
    sys.stdout.flush()
    os._exit(1)  # tắt ngay, không dọn dẹp gì, giống mất điện


def show_counters(folder):
    with closing(sqlite3.connect(folder / "saves.db")) as db:
        c = json.loads(db.execute("SELECT data FROM counters").fetchone()[0])
    say("yellow", f"Bộ đếm đã lưu: lần bật thứ {c['starts']}, {c['spent']:.6f} USD, {c['used']} lần gọi tool, {c['seconds']:.1f} giây")


def run(folder, crash):
    def show(message, *_):
        before, after = any(c["name"] == "propose_refund" for c in message.tool_calls), not message.tool_calls
        if crash == "acted" and after:
            power_cut("đề xuất đã tạo, thư chưa kịp lưu")
        calls = [f"{c['name']} {json.dumps(c['args'], ensure_ascii=False)}" for c in message.tool_calls]
        say("cyan", "[MODEL] " + ("gọi tool:" if calls else "viết thư:"))
        print("\n".join(calls) or message.text, flush=True)
        if crash == "before" and before:
            power_cut("propose_refund chưa kịp chạy")

    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    result = handle_saved(folder / "shop.db", EMAIL["email_id"], model, folder / "saves.db", trace_folder=folder / "traces", notify=show)
    if result["needs_staff"]:
        say("yellow", f"\nBáo nhân viên: {'; '.join(result['needs_staff'])}")


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        database.create(folder / "shop.db")
        with database.connect(folder / "shop.db") as db, db:
            db.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL["email_id"], EMAIL["sender"], EMAIL["body"]))
        print("EMAIL:", EMAIL["body"])
        say("yellow", "\n===== LẦN CHẠY 1")
        subprocess.run([sys.executable, "-B", "-X", "utf8", __file__, "child", name, "acted" if sys.argv[1:] == ["acted"] else "before"])
        show_counters(folder)
        if sys.argv[1:] in (["changed"], ["acted"]):
            with database.connect(folder / "shop.db") as db, db:
                db.execute("UPDATE products SET sale_price_cents = NULL WHERE name = 'Doom Eternal'")
            say("yellow", "\n(Trong lúc máy tắt, Doom Eternal hết giảm giá, quay về 40 USD)")
        say("yellow", "\n===== LẦN CHẠY 2: bật máy lại")
        subprocess.run([sys.executable, "-B", "-X", "utf8", __file__, "child", name, "normal"])
        show_counters(folder)
        traces = sorted((folder / "traces").glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
        newest = traces[-1]
        if sys.argv[1:] == ["save"]:
            text = "".join(t.read_text(encoding="utf-8") for t in traces)
            (Path(__file__).resolve().parent / "recovery-trace.jsonl").write_text(text, encoding="utf-8", newline="\n")
        found = next(e["found"] for e in map(json.loads, newest.read_text(encoding="utf-8").splitlines()) if e["type"] == "checkpoint")
        with database.connect(folder / "shop.db") as db:
            proposals = [f"{p['proposal_id']} {p['amount_usd']} USD" for p in database.load_proposals(db).values()]
        say("green", f"\nCheckpoint khi bật lại: {found}. Đề xuất trong database: {proposals or 'không có'}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["child"]:
        run(Path(sys.argv[2]), sys.argv[3])
    else:
        main()
