"""Ép agent compaction một lần giữa chừng, rồi xem thư còn đúng không. Gọi Claude thật nên có tốn tiền API.

Ép sớm, vì email thật chưa bao giờ chạm mức 9.000. Vậy nên phép đo này xem bản tóm tắt có đủ thông tin không,
chứ không cho biết compaction tiết kiệm được bao nhiêu. Tiêu chí: cả 8 lần đạt, và không lần nào phải tra lại.

Cách chạy: py -B -X utf8 measure_compaction.py. Mất khoảng 20 giây, ghi ra compaction-results.json và compaction-summary.md.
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

from compaction import HERE, TRIGGER, Compact
from permissions import Permissions
from planning import Plan
from first_try import say
from resume import READ_ONLY, handle_saved, saved_messages
from shop_server import database

CASE = json.loads((HERE / "long-email.json").read_text(encoding="utf-8"))
PLAN = Plan.model_validate(CASE["plan"])
POINTS = {1: "sau khi tra cứu", 2: "ngay trước khi viết thư"}  # số lần model đã trả lời -> lúc bị ép tóm tắt
RUNS = 4  # cho mỗi điểm


class ForcedOnce(Compact):
    def __init__(self, after):
        super().__init__()
        self.after = after

    def wrap_model_call(self, request, handler):
        replies = sum(isinstance(m, AIMessage) for m in request.state["messages"])
        self.trigger = 0 if replies == self.after and not self.saved else TRIGGER
        return super().wrap_model_call(request, handler)


def run(after):
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    compact = ForcedOnce(after)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        db, saves, email_id = folder / "shop.db", folder / "saves.db", CASE["email_id"]
        database.create(db)
        with database.connect(db) as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (email_id, CASE["sender"], CASE["body"]))
        result = handle_saved(db, email_id, model, saves, trace_folder=folder / "traces", guards=[Permissions(), compact],
                              planner=lambda *_: (PLAN, {}))
        [path] = (folder / "traces").glob("*.jsonl")
        trace = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        with SqliteSaver.from_conn_string(str(saves)) as saver:
            messages = saved_messages(saver, email_id)
    calls = Counter(json.dumps([c["name"], c["args"]], sort_keys=True) for m in messages for c in getattr(m, "tool_calls", []) if c["name"] in READ_ONLY)
    created = [json.loads(m.text) for m in messages if isinstance(m, ToolMessage) and m.name == "propose_refund" and m.status == "success"]
    answer = (result["answer"] or "").replace(",", ".")
    return {
        "compacted": POINTS[after],
        "said_all": all(text in answer for text in CASE["must_say"]),
        "right_proposal": len(created) == 1 and all(created[0][k] == v for k, v in CASE["proposal"].items()),
        "repeated_lookups": sum(n - 1 for n in calls.values()),
        "input_tokens": [e["input_tokens"] for e in trace if e["type"] == "model" and "input_tokens" in e],
        "context": [e for e in trace if e["type"] == "context"],
        "seconds": trace[-1]["seconds"], "usd": trace[-1].get("usd"),
        "needs_staff": result["needs_staff"], "answer": result["answer"], "summary": (compact.saved or {}).get("text"), "trace": trace,
    }


def main():
    say("gray", f"Ép compaction ở hai thời điểm, mỗi thời điểm {RUNS} lần...")
    with ThreadPoolExecutor(8) as pool:
        rows = list(pool.map(run, [1] * RUNS + [2] * RUNS))
    for point in POINTS.values():
        say("cyan", f"\nTÓM TẮT {point.upper()}")
        for r in (r for r in rows if r["compacted"] == point):
            ok = r["said_all"] and r["right_proposal"]
            say("green" if ok else "red", f"  {'đạt ' if ok else 'hỏng'} | token từng lần gọi {r['input_tokens']} | lý do {[e['reasons'] for e in r['context']]}"
                                          f" | tra lại {r['repeated_lookups']} | {r['seconds']} giây | {r['usd']} USD")
    sample = next((r["summary"] for r in rows if r["compacted"] == POINTS[2] and r["summary"]), "")
    say("cyan", "\nBẢN TÓM TẮT MẪU")
    print(sample)
    (HERE / "compaction-results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    (HERE / "compaction-summary.md").write_text("# Bản compaction summary mẫu\n\nLấy từ một lần chạy thật trên email giả `long-email.json`.\n\n```text\n"
                                                + sample + "\n```\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
