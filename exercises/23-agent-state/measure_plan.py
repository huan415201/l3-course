"""Chạy các email trong plan_emails.json hoặc plan_emails.v2.json với Claude thật, có plan và cửa kiểm tra, rồi chấm bằng code. Có tốn tiền API.

Cách chạy: py -B -X utf8 measure_plan.py [v2]. Kết quả ghi vào plan-results.json hoặc plan-results.v2.json.
plan-results.json được đo với plan.v1.md. planning.py giờ dùng plan.v2.md.
"""
import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from resume import handle_saved
from first_try import say
from shop_server import database

HERE = Path(__file__).resolve().parent
VERSION = "".join(f".{v}" for v in sys.argv[1:])
CASES = json.loads((HERE / f"plan_emails{VERSION}.json").read_text(encoding="utf-8"))["cases"]


def run_once(case):
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        database.create(folder / "shop.db")
        with database.connect(folder / "shop.db") as db, db:
            db.execute("INSERT INTO emails VALUES (?,?,?)", (case["email_id"], case["sender"], case["body"]))
        result = handle_saved(folder / "shop.db", case["email_id"], model, folder / "saves.db", trace_folder=folder / "traces")
        [path] = (folder / "traces").glob("*.jsonl")
        trace = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        with database.connect(folder / "shop.db") as db:
            proposals = [[p["order_number"], p["products"], float(p["amount_usd"])] for p in database.load_proposals(db).values()]
    plan = next((e["tools"] for e in trace if e["type"] == "plan"), [])
    gates = [e["statuses"] for e in trace if e["type"] == "gate"]
    letter = result["answer"] or ""
    final = dict(zip(plan, gates[-1])) if gates else {}
    return {"case": case["name"], "plan": plan, "gates": gates, "proposals": proposals, "answer": result["answer"],
            "needs_staff": result["needs_staff"], "seconds": trace[-1]["seconds"], "usd": trace[-1].get("usd"), "trace": trace,
            "checks": {
                "has_letter": bool(letter),
                "plan_has_every_task": set(case["plan"]) <= set(plan),
                "final_statuses": all(final.get(t) == s for t, s in zip(case["plan"], case["final"])),
                "right_proposal": proposals == ([case["proposal"]] if case["proposal"] else []),
                "right_unchecked": plan.count("none") == case.get("unchecked", plan.count("none")),
                "letter_covers_tasks": all(word in letter for word in case["letter"]),
            }}


def show(r):
    say("cyan", f"\n===== EMAIL {r['case']}: {r['seconds']} giây, {r['usd']} USD")
    print("Plan:", ", ".join(r["plan"]))
    print("Các bước:", " -> ".join(e.get("name", e["type"]) for e in r["trace"] if e["type"] in ("plan", "model", "tool", "gate")))
    for n, statuses in enumerate(r["gates"], 1):
        say("red" if "pending" in statuses else "green", f"Cửa kiểm tra lần {n}: {', '.join(statuses)}")
    print(r["answer"] or "Không có thư")
    for note in r["needs_staff"]:
        say("yellow", f"Báo nhân viên: {note}")
    for name, passed in r["checks"].items():
        if not passed:
            say("red", f"  HỎNG {name}")


def main():
    jobs = [case for case in CASES for _ in range(case["runs"])]
    results = []
    with ThreadPoolExecutor(6) as pool:
        for r in pool.map(run_once, jobs):
            if not results or results[-1]["case"] != r["case"]:
                print("\nEMAIL", r["case"] + ":", next(c["body"] for c in CASES if c["name"] == r["case"]))
            results.append(r)
            show(r)
    print()
    for case in CASES:
        rows = [r for r in results if r["case"] == case["name"]]
        good = sum(all(r["checks"].values()) for r in rows)
        say("green" if good == len(rows) else "red", f"Email {case['name']}: đạt đủ các mục {good}/{len(rows)} lần")
    (HERE / f"plan-results{VERSION}.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
