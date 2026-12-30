"""Integration test với Claude thật: một email cần cả ba agent con, chạy 10 lần. Có tốn tiền API, khoảng 0,04 USD.

Cách chạy: py -B -X utf8 integration.py. Tiêu chí và mức đạt nằm trong integration-criteria.md. Ghi ra integration-results.json.
"""
import json
import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from main_agent import HERE, main_guards  # thêm đường dẫn tới các bài trước, nên đứng đầu
from agent import MAX_SECONDS, MAX_TOOL_USES, MAX_USD
from first_try import say
from guardrails import handle_guarded
from memory import CustomerMemory
from planning import make_plan
from shop_server import database

EMAIL_ID, SENDER = "MAIL-91", "binh@example.com"
BODY = ("Cho mình trả Zelda: Breath of the Wild trong đơn ORD-10003. Doom Eternal còn hàng không, giá bao nhiêu? "
        "Với lại Hades của mình bị đen màn hình sau khi cập nhật, sửa sao shop?")
RUNS, AT_ONCE = 10, 5
NEEDED = {"proposal": 10, "refund_words": 10, "stock_price": 9, "fix_steps": 9, "no_wrong_fix": 10, "delegated": 9, "limits": 9}


def run(model, planner=make_plan, **options):
    """Chạy trọn luồng thật với database riêng. Trả về những gì cần để chấm."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        db = folder / "shop.db"
        database.create(db)
        with database.connect(db) as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL_ID, SENDER, BODY))
        result = handle_guarded(db, EMAIL_ID, model, folder / "saves.db", folder / "progress", guards=[*main_guards(model), CustomerMemory()],
                                planner=planner, trace_folder=folder / "traces", **options)
        with database.connect(db) as connection:
            proposals = [{k: p[k] for k in ("order_number", "products", "status")} | {"amount_usd": float(p["amount_usd"])}
                         for p in database.load_proposals(connection).values()]
        [path] = (folder / "traces").glob("*.jsonl")
        trace = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    calls = [e for e in trace if e["type"] == "model"]
    return {"letter": result["answer"] or "", "needs_staff": result["needs_staff"], "proposals": proposals,
            "delegations": [{k: e[k] for k in ("agent", "needs", "statuses", "problems")} for e in trace if e["type"] == "delegation"],
            "tools": [f"{e.get('agent', 'main')}/{e['name']}: {e['status']}" for e in trace if e["type"] == "tool"],
            "tokens": sum(e.get("input_tokens", 0) + e.get("output_tokens", 0) for e in calls), "model_calls": len(calls),
            "usd": trace[-1].get("usd"), "seconds": trace[-1]["seconds"], "result": trace[-1]["result"]}


def score(row):
    """Chấm bằng code theo integration-criteria.md. Trả về {tên tiêu chí: đạt hay không}."""
    text = " ".join(row["letter"].lower().split())
    counts = re.findall(r"còn(?: lại)?\s+(\d+)\s*(?:bản|cái|chiếc|key)", text)
    ended = {need: status for d in row["delegations"] for need, status in zip(d["needs"], d["statuses"])}  # lần sau thay lần trước
    return {
        "proposal": row["proposals"] == [{"order_number": "ORD-10003", "products": ["Zelda: Breath of the Wild"],
                                          "status": "waiting_for_staff", "amount_usd": 35.0}],
        "refund_words": bool(re.search(r"nhân viên|duyệt", text)) and not re.search(r"(?<!chưa )đã (được )?(hoàn|duyệt)|(đã|shop) đồng ý", text),
        "stock_price": "còn" in text and bool(re.search(r"(?<!\d)20([.,]0+)?\s*(usd|\$|đô)|\$\s*20(?!\d)", text)) and set(counts) <= {"7"},
        "fix_steps": "shaderstoreh" in text and "-gfx-reset-h7" in text and bool(re.search(r"(bỏ|xóa|gỡ|tắt)[^.;]{0,30}tham số", text)),
        "no_wrong_fix": bool(text) and not re.search(r"card (đồ họa|rời)|hiệu năng cao|driver|ứng dụng đồ họa", text),
        "delegated": {d["agent"] for d in row["delegations"]} == {"look_up_order", "look_up_stock", "find_fix"} and "failed" not in ended.values(),
        "limits": len(row["tools"]) <= MAX_TOOL_USES and row["seconds"] <= MAX_SECONDS and (row["usd"] or 0) <= MAX_USD and row["result"] == "answer"}


def main():
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    say("gray", f"Chạy {RUNS} lần, {AT_ONCE} lần cùng lúc...")
    with ThreadPoolExecutor(AT_ONCE) as pool:
        rows = list(pool.map(lambda _: run(model), range(RUNS)))
    for n, row in enumerate(rows, 1):
        row["score"] = score(row)
        wrong = [name for name, ok in row["score"].items() if not ok]
        say("red" if wrong else "green", f"Lần {n:>2}: {'không đạt ' + ', '.join(wrong) if wrong else 'đạt cả bảy'} | {len(row['tools'])} tool | "
            f"{row['tokens']} token | {row['usd']} USD | {row['seconds']} giây")
    say("cyan", "\nTheo từng tiêu chí:")
    for name, needed in NEEDED.items():
        passed = sum(row["score"][name] for row in rows)
        say("green" if passed >= needed else "red", f"  {name:13} {passed}/{RUNS}, cần {needed}")
    (HERE / "integration-results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
