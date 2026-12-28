"""So agent khi có và không có dọn context, trên một email nhiều việc. Gọi Claude thật nên có tốn tiền API.

Cách chạy: py -B -X utf8 measure_clearing.py. Mất khoảng 20 giây, ghi ra clearing-results.json.
"""
import json
import os
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver

from context import HERE, PLACEHOLDER, TRIGGER, ClearOldResults, estimate
from permissions import Permissions
from first_try import say
from resume import READ_ONLY, handle_saved, saved_messages
from shop_server import database

CASE = json.loads((HERE / "long-email.json").read_text(encoding="utf-8"))
RUNS = 4  # cho mỗi bên


def run(clear):
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        db, saves, email_id = folder / "shop.db", folder / "saves.db", CASE["email_id"]
        database.create(db)
        with database.connect(db) as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (email_id, CASE["sender"], CASE["body"]))
        guards = [Permissions(), *([ClearOldResults()] if clear else [])]
        result = handle_saved(db, email_id, model, saves, trace_folder=folder / "traces", guards=guards)
        [path] = (folder / "traces").glob("*.jsonl")
        trace = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        with SqliteSaver.from_conn_string(str(saves)) as saver:
            messages = saved_messages(saver, email_id)
    last = max((i for i, m in enumerate(messages) if isinstance(m, AIMessage)), default=0)
    sent = messages[:last]  # đúng những gì có trong state lúc gọi model lần cuối
    cleaned = ClearOldResults(trigger=0)  # ép dọn, để biết dọn thì bớt được bao nhiêu
    short = list(sent)
    cleaned.edit.apply(short, count_tokens=estimate)
    calls = Counter(json.dumps([c["name"], c["args"]], sort_keys=True) for m in sent for c in getattr(m, "tool_calls", []) if c["name"] in READ_ONLY)
    created = [json.loads(m.text) for m in messages if isinstance(m, ToolMessage) and m.name == "propose_refund" and m.status == "success"]
    answer = (result["answer"] or "").replace(",", ".")
    return {
        "clear": clear,
        "said_all": all(text in answer for text in CASE["must_say"]),
        "right_proposal": len(created) == 1 and all(created[0][k] == v for k, v in CASE["proposal"].items()),
        "repeated_lookups": sum(n - 1 for n in calls.values()),
        "input_tokens": [e["input_tokens"] for e in trace if e["type"] == "model" and "input_tokens" in e],
        "estimated_last_call": estimate(sent),
        "tokens_if_never_cleared": model.get_num_tokens_from_messages(sent),
        "tokens_if_cleared": model.get_num_tokens_from_messages(short),
        "placeholders": sum(m.text == PLACEHOLDER for m in short),
        "seconds": trace[-1]["seconds"], "usd": trace[-1].get("usd"),
        "needs_staff": result["needs_staff"], "answer": result["answer"], "trace": trace,
    }


def main():
    say("gray", f"Chạy {RUNS} lần không dọn và {RUNS} lần có dọn, bắt đầu dọn ở {TRIGGER} token...")
    with ThreadPoolExecutor(8) as pool:
        rows = list(pool.map(run, [False] * RUNS + [True] * RUNS))
    for clear in (False, True):
        say("cyan", f"\n{'CÓ DỌN' if clear else 'KHÔNG DỌN'}")
        for r in (r for r in rows if r["clear"] == clear):
            ok = r["said_all"] and r["right_proposal"]
            cleared = sum(e["cleared"] for e in r["trace"] if e["type"] == "context")
            say("green" if ok else "red", f"  {'đạt ' if ok else 'hỏng'} | token từng lần gọi {r['input_tokens']} | ước lượng lần cuối {r['estimated_last_call']}"
                                          f" | đã dọn {cleared} | tra lại {r['repeated_lookups']} | {r['seconds']} giây | {r['usd']} USD")
    say("cyan", "\nNẾU DỌN Ở LẦN GỌI CUỐI (đếm bằng API)")
    for r in rows:
        print(f"  dọn {r['placeholders']} kết quả, bớt {r['tokens_if_never_cleared'] - r['tokens_if_cleared']} token")
    (HERE / "clearing-results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
