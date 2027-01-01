"""So một agent, orchestrator, và orchestrator có vòng sửa, bằng Claude thật. Có tốn tiền API, khoảng 1 USD. Mất khoảng 5 phút.

Cách chạy: py -B -X utf8 compare.py. Thêm smoke: chạy thử một email cũ, không ghi file. Thêm review: chỉ chạy phần vòng sửa từ thư đã lưu.
Điều kiện chọn nằm trong criteria.md. Ghi ra results.json. Có kết quả rồi thì script từ chối đo lại.
"""
import json
import re
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from score import HERE, score  # thêm đường dẫn tới các bài trước, nên đứng đầu
from build_letters import describe
from checks import check
from comparison import run as run_one_agent
from failures import Breaker
from first_try import say
from orchestrator import MANY_FROM
from revise import Revision, handle_with_budget, why_review
from run_failures import claude
from run_traces import OLD
from shop_server import database
from tracing import Trace

CASES = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))["cases"]
RESULTS, EMAIL_ID, RUNS = HERE / "results.json", "MAIL-96", 5
PLACES = {"A": 1, "B": 3}  # số lần gọi model cùng lúc mà mỗi cách có thể cần
AT_ONCE = 9
UNPAID = re.compile(r"BadRequestError|AuthenticationError|PermissionDeniedError")


class Invalid(Exception):
    """Lần đo không hợp lệ: key sai hoặc tài khoản hết tiền. Không được tính là hệ thống làm sai."""


def must_be_valid(texts):
    if bad := [t for t in texts if UNPAID.search(t)]:
        raise Invalid(bad[0])


def one_agent(case, model):
    row = run_one_agent(({"name": case["id"], "group": "", **case}, "một agent"), model)
    return {k: row[k] for k in ("letter", "proposals", "needs_staff", "seconds", "usd", "model_calls", "tools")}


def orchestrator(case, model):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        db = folder / "shop.db"
        database.create(db)
        with database.connect(db) as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL_ID, case["sender"], case["body"]))
        result = handle_with_budget(db, EMAIL_ID, model, folder / "saves.db", folder / "progress", folder / "traces", breaker=Breaker())
        with database.connect(db) as connection:
            proposals = [{"order": p["order_number"], "products": sorted(p["products"]), "usd": float(p["amount_usd"]), "status": p["status"]}
                         for p in database.load_proposals(connection).values()]
        events = [json.loads(line) for path in sorted((folder / "traces").glob("*.jsonl")) for line in path.read_text(encoding="utf-8").splitlines()]
    ends = [e for e in events if "result" in e]
    return {"letter": result["answer"] or "", "proposals": proposals, "needs_staff": result["needs_staff"], "route": result["route"], "status": result["status"],
            "seconds": sum(e["seconds"] for e in ends), "usd": max((e["usd"] or 0 for e in ends), default=0),  # đường một agent cộng sẵn tiền lập danh sách
            "model_calls": sum(e["type"] == "model" for e in events), "results": result.get("results"), "failed_tasks": result.get("failed_tasks", []),
            "listed": [f"{t.need}: {t.subject}" for t in result.get("tasks", [])]}


def reviewed(case, row, reviewer, model):
    """Cách C: chấm và sửa đúng lá thư mà B đã viết, theo cùng quy tắc với handle_with_review của bài 33."""
    base = {"letter": row["letter"], "proposals": row["proposals"], "usd": 0, "seconds": 0, "totals": [], "stopped": "không gọi evaluator"}
    if not row["letter"] or row["results"] is None:
        return base
    facts = [describe(r) for r in row["results"]]
    if not why_review(row["results"], check(case["body"], facts, row["letter"])):
        return base
    trace = Trace()
    outcome = Revision(reviewer, model, trace, breaker=Breaker()).run(case["body"], facts, row["letter"])
    must_be_valid([outcome["stopped"]])
    return {**base, "letter": outcome["letter"], "usd": trace.events[-1]["usd"], "seconds": round(sum(e.get("seconds", 0) for e in trace.events if e["type"] == "model"), 2),
            "totals": [d["total"] for d in outcome["drafts"]], "stopped": outcome["stopped"]}


def measure(cases, runs, model):
    """A và B xen kẽ. Mỗi lần chạy giữ đủ chỗ cho số worker của nó, để hai cách chịu cùng mức tải."""
    places, rows = threading.Semaphore(AT_ONCE), []

    def work(case, arm, n):
        try:
            row = (one_agent if arm == "A" else orchestrator)(case, model)
        finally:
            for _ in range(PLACES[arm]):
                places.release()
        must_be_valid(row["needs_staff"])
        row = {"case": case["id"], "arm": arm, "run": n, **row, "score": score(case, row)}
        show_row(row)
        return row
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for n in range(runs):
            for k, case in enumerate(cases):
                for arm in ("AB", "BA")[(n + k) % 2]:
                    for _ in range(PLACES[arm]):
                        places.acquire()
                    rows.append(pool.submit(work, case, arm, n))
        return [r.result() for r in rows]


def review_all(cases, rows, reviewer, model):
    by_id = {c["id"]: c for c in cases}

    def work(row):
        new = {"case": row["case"], "arm": "C", "run": row["run"], **reviewed(by_id[row["case"]], row, reviewer, model)}
        new["score"] = score(by_id[row["case"]], new)
        show_row(new)
        return new
    with ThreadPoolExecutor(AT_ONCE) as pool:
        return list(pool.map(work, [r for r in rows if r["arm"] == "B"]))


def show_row(row):
    marks = row["score"]["tasks"]
    say("green" if all(marks) and not row["score"]["money"] else "red", f"{row['arm']} {row['case']} lần {row['run'] + 1}: đúng {sum(marks)}/{len(marks)} việc, "
        f"{row['seconds'] or 0:.1f} giây, {row['usd'] or 0:.4f} USD{'' if row['letter'] else ', KHÔNG CÓ THƯ'}{', sai về tiền: ' + str(row['score']['money']) if row['score']['money'] else ''}")


def verdict(rows):
    """Ba điều kiện trong criteria.md."""
    def share(arm):
        marks = [m for r in rows if r["arm"] == arm for m in r["score"]["tasks"]]
        return sum(marks), len(marks)

    def money(arm):
        return sum(bool(r["score"]["money"]) for r in rows if r["arm"] == arm)
    (a, all_a), (b, all_b) = share("A"), share("B")
    over = [f"{r['case']} lần {r['run'] + 1}" for r in rows if r["arm"] == "B" and (round(r["seconds"], 1) > 20 or r["usd"] > 0.005)]
    return {"tasks": {"A": [a, all_a], "B": [b, all_b]}, "gain": round(100 * (b / all_b - a / all_a), 1), "money": {"A": money("A"), "B": money("B")}, "over_budget": over,
            "conditions": [100 * (b * all_a - a * all_b) >= 10 * all_a * all_b, money("B") <= money("A"), not over]}


def show(cases, rows):
    answers = {c["id"]: c["tasks"] for c in cases}
    for arm in "ABC":
        mine = [r for r in rows if r["arm"] == arm]
        if not mine:
            continue
        marks = [(r, t, m) for r in mine for t, m in zip(answers[r["case"]], r["score"]["tasks"])]
        say("cyan", f"\n{arm}: đúng {sum(m for *_, m in marks)}/{len(marks)} việc, không có thư {sum(not r['letter'] for r in mine)}, sai về tiền {sum(bool(r['score']['money']) for r in mine)}, "
            f"trung bình {sum(r['usd'] or 0 for r in mine) / len(mine):.5f} USD, {sum(r['seconds'] or 0 for r in mine) / len(mine):.1f} giây")
        for title, key in (("số yêu cầu", lambda r, t: min(len(answers[r["case"]]), 4)), ("loại việc", lambda r, t: t["need"])):
            groups = {}
            for r, t, m in marks:
                groups.setdefault(key(r, t), []).append(m)
            print(f"  theo {title}: " + ", ".join(f"{k}: {sum(v)}/{len(v)}" for k, v in sorted(groups.items(), key=str)))
    say("cyan", "\nBa điều kiện: " + json.dumps(verdict(rows), ensure_ascii=False))


def save(rows):
    RESULTS.write_text(json.dumps({"many_from": MANY_FROM, "verdict": verdict(rows), "rows": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def main(mode):
    model, reviewer = claude(ChatAnthropic), claude(ChatAnthropic, model="claude-sonnet-5-6")
    if mode == "smoke":
        old = {"id": "cũ", "sender": OLD["3a"]["sender"], "body": OLD["3a"]["body"], "tasks": [
            {"need": "refund", "order": "ORD-10003", "products": ["Zelda: Tears of the Kingdom"], "usd": 59.99}, {"need": "game", "name": "Elden Ring", "ask": ["price", "available"], "usd": 50, "stock": 5}]}
        rows = measure([old], 1, model)
        rows += review_all([old], rows, reviewer, model)
        show([old], rows)
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return
    saved = json.loads(RESULTS.read_text(encoding="utf-8"))["rows"] if RESULTS.exists() else []
    if mode == "review":
        if not saved or any(r["arm"] == "C" for r in saved):
            raise SystemExit("Chưa có thư của B, hoặc phần vòng sửa đã đo rồi.")
        rows = saved
    else:
        if saved:
            raise SystemExit("Đã có results.json. Đo lại sau khi xem kết quả thì phải dùng email mới.")
        rows = measure(CASES, RUNS, model)
        save(rows)  # lưu trước, để phần vòng sửa có hỏng thì A và B vẫn còn
    rows += review_all(CASES, rows, reviewer, model)
    save(rows)
    show(CASES, rows)


if __name__ == "__main__":
    main(sys.argv[1] if sys.argv[1:] else "")
