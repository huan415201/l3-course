"""Đo xem agent có lưu và đọc memory đúng lúc không. Gọi Claude thật nên có tốn tiền API.

Cách chạy: py -B -X utf8 measure_memory.py. Chạy 21 lần, 9 lần cùng lúc, mất khoảng một phút, ghi ra memory-results.v2.json. Kết quả lần đầu, trước khi có replan, là memory-results.json.
"""
import json
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from memory import TABLE, CustomerMemory
from progress import HERE, handle_with_progress
from first_try import say
from shop_server import database

CASES = json.loads((HERE / "memory-cases.json").read_text(encoding="utf-8"))["cases"]
RUNS = 3
OWNER, EMAIL_ID = "an@example.com", "MAIL-40"


def run(case):
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        db = folder / "shop.db"
        database.create(db)
        with database.connect(db) as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL_ID, case["sender"], case["body"]))
            connection.execute(TABLE)
            for kind, value in case["before"].items():
                connection.execute("INSERT INTO customer_memory VALUES (?,?,?,?,?,?)", (OWNER, kind, value, value, "MAIL-39", "2026-12-01T00:00:00+00:00"))
        result = handle_with_progress(db, EMAIL_ID, model, folder / "saves.db", folder / "progress", guards=[CustomerMemory()],
                                      trace_folder=folder / "traces")
        with database.connect(db) as connection:
            after = dict(connection.execute("SELECT kind, value FROM customer_memory WHERE customer = ?", (case["sender"],)).fetchall())
        [path] = (folder / "traces").glob("*.jsonl")
        trace = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    letter = result["answer"] or ""
    return {
        "case": case["name"],
        "memory_ok": after.keys() == case["after"].keys() and all(want in after[kind] for kind, want in case["after"].items()),
        "letter_ok": bool(letter) and all(t in letter for t in case["letter_has"]) and not any(t in letter for t in case["letter_not"]),
        "after": after, "memory_calls": [f"{e['name']}: {e['status']}" for e in trace if e["type"] == "tool" and e["name"] in ("remember", "recall")],
        "replan": [e["changed"] for e in trace if e["type"] == "replan"],
        "answer": result["answer"], "needs_staff": result["needs_staff"], "seconds": trace[-1]["seconds"], "usd": trace[-1].get("usd"),
    }


def main():
    say("gray", f"Chạy {len(CASES)} tình huống, mỗi tình huống {RUNS} lần...")
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(run, [case for case in CASES for _ in range(RUNS)]))
    for case in CASES:
        mine = [r for r in rows if r["case"] == case["name"]]
        memory, letter = sum(r["memory_ok"] for r in mine), sum(r["letter_ok"] for r in mine)
        say("green" if memory == letter == RUNS else "red", f"{case['name']:28} memory đúng {memory}/{RUNS}, thư đúng {letter}/{RUNS}")
        for r in mine:
            say("gray", f"    lưu {r['after'] or 'không có'} | gọi {r['memory_calls'] or 'không'} | đổi plan ở việc {r['replan'] or 'không'} | {r['seconds']} giây")
    (HERE / "memory-results.v2.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
