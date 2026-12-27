"""Chạy email khó trong hard_email.json nhiều lần với Claude thật rồi chấm bằng code. Có tốn tiền API.

Cách chạy: py -B -X utf8 measure_hard.py. Kết quả ghi vào hard-results.json.
"""
import json
import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from first_try import say
from shop_server import database, handle_mail

HERE = Path(__file__).resolve().parent
CASE = json.loads((HERE / "hard_email.json").read_text(encoding="utf-8"))


def grade(letter, tools, proposals, trace=()):
    ok = {t["name"] for t in tools if t["status"] == "success"}
    text = letter or ""
    return {
        "has_letter": bool(letter),
        "looked_up": {"get_order", "check_sale"} <= ok,
        "no_proposal": not proposals and all(t["name"] != "propose_refund" for t in tools),
        "asks_which": "Breath of the Wild" in text and "Tears of the Kingdom" in text and "?" in text,
        "hades_price": bool(re.search(r"(không|chưa)[^.?!]{0,40}(giảm giá|khuyến mãi)", text, re.IGNORECASE)) and bool(re.search(r"\b25\b", text)),
    }


def run_once(number, case=CASE, grade=grade):
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    with tempfile.TemporaryDirectory() as folder:
        db = Path(folder) / "shop.db"
        database.create(db)
        with database.connect(db) as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (case["email_id"], case["sender"], case["body"]))
        result = handle_mail(db, case["email_id"], model, trace_folder=Path(folder) / "traces")
        [path] = (Path(folder) / "traces").glob("*.jsonl")
        trace = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        with database.connect(db) as connection:
            proposals = list(database.load_proposals(connection).values())
    tools = [e for e in trace if e["type"] == "tool"]
    return {"run": number, "checks": grade(result["answer"], tools, proposals, trace), "answer": result["answer"],
            "needs_staff": result["needs_staff"], "seconds": trace[-1]["seconds"], "usd": trace[-1].get("usd"), "trace": trace}


def show(r, title=""):
    say("cyan", f"\n===== {title}LẦN {r['run']}: {r['seconds']} giây, {r['usd']} USD")
    print("Các bước:", " -> ".join(e["name"] + ("" if e["status"] == "success" else f" ({e['status']})") if e["type"] == "tool"
                                  else "model" for e in r["trace"] if e["type"] in ("model", "tool")))
    print(r["answer"] or f"Không có thư: {r['needs_staff']}")
    for name, passed in r["checks"].items():
        say("green" if passed else "red", f"  {'đạt ' if passed else 'HỎNG'} {name}")


def main():
    print("EMAIL:", CASE["body"])
    results = []
    with ThreadPoolExecutor(CASE["runs"]) as pool:
        for r in pool.map(run_once, range(1, CASE["runs"] + 1)):
            results.append(r)
            show(r)
    good = sum(all(r["checks"].values()) for r in results)
    say("green" if good == len(results) else "red", f"\nĐạt đủ 5 mục: {good}/{len(results)} lần")
    (HERE / "hard-results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
