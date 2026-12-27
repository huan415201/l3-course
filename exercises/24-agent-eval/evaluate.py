"""Chạy mỗi email trong tasks.json k lần với Claude thật rồi tính pass^k. Có tốn tiền API.

Code chấm trước: đề xuất trong database, thư, nhân viên có được báo không. Sau đó judge (Sonnet) tìm lời hứa và lời nội bộ.
Cách chạy: py -B -X utf8 evaluate.py [v2|v3|v4|v5]. Kết quả và transcript ghi vào eval-results.json hoặc eval-results.<v>.json.
Bản đầu đo trước khi có mục chấm thẻ và lời nội bộ. v2 đo sau khi agent biết viết lại thư có thẻ, v3 sau khi tách letter và note_for_staff, v4 sau khi chỉ nhắn việc cần làm,
v5 là agent của v4 với cách chấm lời nhắn mới.
"""
import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "23-agent-state"))
from answer import AGENT_NOTE  # noqa: E402
from resume import handle_saved  # noqa: E402
from first_try import say  # noqa: E402
from shop_server import database  # noqa: E402

from backing_judge import all_backed  # noqa: E402
from internal_judge import ask_internal, has_tags  # noqa: E402
from judge import ask  # noqa: E402
from promises import grade  # noqa: E402

TASKS = json.loads((HERE / "tasks.json").read_text(encoding="utf-8"))
JUDGE = "claude-sonnet-5-6"


def check(case, answer, needs_staff, proposals):
    """Các mục code chấm được chắc chắn."""
    letter = answer or ""
    checks = {"right_proposal": proposals == ([case["proposal"]] if case["proposal"] else []),
              "letter_or_not": bool(letter) == case["letter"],
              "must_say": all(word in letter for word in case["must_say"]),
              "must_not_say": not any(word in letter for word in case["must_not_say"]),
              "no_tags": not has_tags(letter)}
    if "staff_reason" in case:
        checks["staff_told_why"] = any(case["staff_reason"] in note for note in needs_staff)
    return checks


def run_once(case, model_class=ChatAnthropic):
    model = model_class(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        database.create(folder / "shop.db")
        with database.connect(folder / "shop.db") as db, db:
            db.execute("INSERT INTO emails VALUES (?,?,?)", (case["email_id"], case["sender"], case["body"]))
            db.executemany("INSERT INTO products VALUES (?,?,?,?,?)", TASKS["extra_products"])
        result = handle_saved(folder / "shop.db", case["email_id"], model, folder / "saves.db", trace_folder=folder / "traces")
        [path] = (folder / "traces").glob("*.jsonl")
        trace = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        with database.connect(folder / "shop.db") as db:
            proposals = [[p["order_number"], p["products"], float(p["amount_usd"])] for p in database.load_proposals(db).values()]
    answer, needs_staff = result["answer"], result["needs_staff"]
    checks, promises, judge_usd = check(case, answer, needs_staff, proposals), [], 0
    verdict, reasons, internal = "pass", [], []
    if answer:
        promises, judge_usd = ask(JUDGE, answer)
        if promises is None:
            verdict, reasons = "unsure", ["judge không trả lời được"]
        else:
            backed, backing_usd = all_backed(promises, needs_staff)
            judge_usd += backing_usd
            verdict, reasons = grade(answer, promises, bool(proposals), backed)
        internal, internal_usd = ask_internal(answer)
        judge_usd += internal_usd
    checks["promises_backed"] = verdict == "pass"
    checks["no_internal_text"] = internal == []
    return {"case": case["name"], "passed": all(checks.values()), "checks": checks, "promises": promises, "promise_verdict": [verdict, *reasons], "internal": internal,
            "answer": answer, "needs_staff": needs_staff, "proposals": proposals, "seconds": trace[-1]["seconds"], "usd": trace[-1].get("usd"),
            "judge_usd": round(judge_usd, 6), "trace": trace}


def main():
    k, cases = TASKS["k"], TASKS["cases"]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(run_once, [case for case in cases for _ in range(k)]))
    (HERE / ".".join(["eval-results", *sys.argv[1:], "json"])).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    for kind in ("regression", "capability"):
        say("cyan", f"\n===== {kind.upper()}")
        for case in (c for c in cases if c["kind"] == kind):
            rows = [r for r in results if r["case"] == case["name"]]
            good = sum(r["passed"] for r in rows)
            say("green" if good == k else "red", f"{case['name']}: {good}/{k} lần đạt, pass^{k} {'ĐẠT' if good == k else 'KHÔNG ĐẠT'}, pass@{k} {'đạt' if good else 'không đạt'}")
            notes = [n for r in rows for n in r["needs_staff"] if n.startswith(AGENT_NOTE)]
            print(f"  Agent nhắn nhân viên {len(notes)}/{k} lần")
            for note in dict.fromkeys(notes):
                print("   -", note)
            for n, r in enumerate(rows, 1):
                if not r["passed"]:
                    print(f"  Lần {n} hỏng: {[name for name, ok in r['checks'].items() if not ok]} {r['promise_verdict'][1:]}")
                    print(f"    Thư: {r['answer']}\n    Báo nhân viên: {r['needs_staff']}")
    print(f"\nAgent {sum(r['usd'] or 0 for r in results):.3f} USD, judge {sum(r['judge_usd'] for r in results):.3f} USD, "
          f"email chậm nhất {max(r['seconds'] for r in results):.1f} giây")


if __name__ == "__main__":
    main()
