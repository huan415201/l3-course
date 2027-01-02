"""Chạy thử workflow với Claude thật trên vài email dev, mỗi kiểu đường đi một email, và giữ lại trace. Có tốn tiền API.

Cách chạy: py -B -X utf8 run_traces.py. Trace nằm trong traces/<mã email>/, thư nằm trong traces/letters.json.
Đây là chạy thử, không phải phép đo. Mỗi email dừng khi tiêu khoảng 0,005 USD, theo giới hạn có từ bài 22.
"""
import json
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from workflow import HERE, handle_workflow  # thêm đường dẫn tới các bài trước, nên đứng đầu
from first_try import say
from shop_server import database

CHOSEN = ["d01", "d02", "d04", "d07", "d09", "d10", "d17", "d21"]
SENDERS = {"d10": "binh@example.com"}  # chủ đơn ORD-10003. Các đơn còn lại là của an@example.com
TRACES = HERE / "traces"


def run_once(case):
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    name, folder = case["id"], TRACES / case["id"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        db = Path(work) / "shop.db"
        database.create(db)
        with database.connect(db) as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (name, SENDERS.get(name, "an@example.com"), case["email"]))
        result = handle_workflow(db, name, model, Path(work) / "work", folder)
    # đường agent có hai trace: của workflow và của agent
    traces = [[json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] for path in sorted(folder.glob("*.jsonl"))]
    return {"id": name, "email": case["email"], "route": result["route"], "answer": result["answer"], "needs_staff": result["needs_staff"],
            "usd": round(sum(t[-1].get("usd") or 0 for t in traces), 6)}, traces


def main():
    if TRACES.exists():
        raise SystemExit("Đã có thư mục traces. Hãy tự đổi tên hoặc xóa nếu muốn chạy lại.")
    cases = {c["id"]: c for c in json.loads((HERE / "dev.json").read_text(encoding="utf-8"))}
    rows = []
    with ThreadPoolExecutor(4) as pool:
        for row, traces in pool.map(run_once, [cases[name] for name in CHOSEN]):
            rows.append(row)
            say("cyan", f"\n===== {row['id']}: {row['email']}")
            for e in (e for t in traces for e in t):
                shown = {k: v for k, v in e.items() if k not in ("run", "step", "type", "email_id", "time") and v not in (None, [], False)}
                print(f"  {e['type']}: {json.dumps(shown, ensure_ascii=False)}")
            say("green" if row["answer"] else "yellow", f"-> {row['route']}, {row['usd']:.4f} USD\n{row['answer'] or 'Không có thư, nhân viên xử lý'}")
            for note in row["needs_staff"]:
                say("yellow", f"Báo nhân viên: {note}")
    (TRACES / "letters.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"\nTổng: {sum(r['usd'] for r in rows):.4f} USD")


if __name__ == "__main__":
    main()
