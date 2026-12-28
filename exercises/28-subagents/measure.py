"""So sánh có và không có subagent bằng Claude thật. Có tốn tiền API.

Cách chạy: py -B -X utf8 measure.py. 30 lần chạy, 9 lần cùng lúc, mất khoảng một phút, ghi ra results.json.
Thêm chữ full: chạy subagent đọc tài liệu trong luồng đầy đủ, có plan, memory và giới hạn như thật. 9 lần, ghi ra full-results.json.
"""
import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

from langchain_anthropic import ChatAnthropic

from subagents import HERE, FixFinder, GuideReader, OrderLookup, handle_guarded  # thêm đường dẫn tới các bài trước, nên đứng đầu
from first_try import say
from memory import CustomerMemory
from planning import make_plan
from shop_server import database
from test_resume import no_plan

DATA = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
EMAIL_ID = "MAIL-70"


def guard(task, delegated, model):
    """Agent chính không có subagent thì tự đọc tài liệu, hoặc tự tra đơn như cũ."""
    if task == "đọc tài liệu":
        return [FixFinder(model) if delegated else GuideReader()]
    return [OrderLookup(model)] if delegated else []


def run(job, full=False, extra=(), **options):
    case, delegated = job
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        db = folder / "shop.db"
        database.create(db)
        with database.connect(db) as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL_ID, case["sender"], case["body"]))
        guards = guard(case["task"], delegated, model) + ([CustomerMemory()] if full else []) + list(extra)
        result = handle_guarded(db, EMAIL_ID, model, folder / "saves.db", folder / "progress", guards=guards, planner=make_plan if full else no_plan,
                                trace_folder=folder / "traces", limit_options={} if full else {"seconds": 60}, **options)
        [path] = (folder / "traces").glob("*.jsonl")
        trace = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    calls = [e for e in trace if e["type"] == "model" and "input_tokens" in e]
    main_calls = [e for e in calls if "agent" not in e]
    letter = result["answer"] or ""
    text = letter.lower().replace(",", ".")
    return {"case": case["name"], "task": case["task"], "delegated": delegated,
            "ok": bool(letter) and all(m in text for m in case["must"]) and not any(m in text for m in case["must_not"]),
            "last_input": main_calls[-1]["input_tokens"] if main_calls else 0,
            "main_input": sum(e["input_tokens"] for e in main_calls), "all_input": sum(e["input_tokens"] for e in calls),
            "all_output": sum(e["output_tokens"] for e in calls), "main_calls": len(main_calls), "sub_calls": len(calls) - len(main_calls),
            "usd": trace[-1].get("usd"), "seconds": trace[-1]["seconds"],
            "tools": [f"{e.get('agent', 'main')}/{e['name']}: {e['status']}" for e in trace if e["type"] == "tool"],
            "briefs": getattr(guards[0], "briefs", []) if guards else [], "letter": letter, "needs_staff": result["needs_staff"]}


def main_full():
    jobs = [(case, True) for case in DATA["cases"] if case["task"] == "đọc tài liệu" for _ in range(DATA["runs"])]
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(lambda job: run(job, full=True), jobs))
    for r in rows:
        say("green" if r["ok"] else "red", f"{r['case']:28} {'đạt' if r['ok'] else 'không đạt'} | context cuối {r['last_input']} | {r['usd']} USD | {r['seconds']} giây")
    (HERE / "full-results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def main():
    jobs = [(case, delegated) for case in DATA["cases"] for delegated in (False, True) for _ in range(DATA["runs"])]
    say("gray", f"Chạy {len(jobs)} lần...")
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(run, jobs))
    for case in DATA["cases"]:
        say("cyan", f"\n{case['task']}: {case['name']}")
        for delegated in (False, True):
            mine = [r for r in rows if r["case"] == case["name"] and r["delegated"] == delegated]
            ok = sum(r["ok"] for r in mine)
            say("green" if ok == len(mine) else "red",
                f"  {'có subagent' if delegated else 'không có':12} đạt {ok}/{len(mine)} | context cuối {mean(r['last_input'] for r in mine):6.0f} | "
                f"tổng token {mean(r['all_input'] + r['all_output'] for r in mine):6.0f} | {mean(r['usd'] or 0 for r in mine):.5f} USD | "
                f"{mean(r['seconds'] for r in mine):4.1f} giây")
    (HERE / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main_full() if sys.argv[1:] == ["full"] else main()
