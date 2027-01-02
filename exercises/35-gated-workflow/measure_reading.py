"""Cho Claude thật đọc bộ email có đáp án rồi so nhãn. Có tốn tiền API. Chạy: py -B -X utf8 measure_reading.py dev

Ghi kết quả vào reading-<bộ>.json. Ngưỡng để 0, vì bước này thu thập confidence để người học chọn ngưỡng sau.
"""
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from read_email import read_email  # thêm đường dẫn tới các bài trước
from agent import Limits
from first_try import say

HERE = Path(__file__).resolve().parent
RUNS, MAX_TOTAL_USD = 3, 0.08  # mỗi email đọc 3 lần. Tiêu tới mức này thì không đọc thêm email nào
spent, lock = 0, threading.Lock()


def run_once(model, case, run):
    global spent
    with lock:
        if spent >= MAX_TOTAL_USD:
            return {"id": case["id"], "run": run, "skipped": True}
    limits, started = Limits(), time.monotonic()
    result = read_email(model, case["email"], limits, threshold=0)
    with lock:
        spent += limits.spent
    label = (result["reading"] or {}).get("label")
    return {"id": case["id"], "run": run, **result, "right": label in case["labels"], "usd": round(limits.spent, 6),
            "seconds": round(time.monotonic() - started, 2)}


def main(name):
    cases = json.loads((HERE / f"{name}.json").read_text(encoding="utf-8"))
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    jobs, rows = [(c, r) for c in cases for r in range(1, RUNS + 1)], []
    with ThreadPoolExecutor(6) as pool:
        for (case, run), row in zip(jobs, pool.map(lambda job: run_once(model, *job), jobs)):
            rows.append(row)
            if row.get("skipped"):
                say("red", f"{case['id']} lần {run}: bỏ qua vì đã tiêu hết {MAX_TOTAL_USD} USD")
                continue
            reading = row["reading"] or {}
            say("green" if row["right"] else "red", f"{case['id']} lần {run}: {reading.get('label')} (đáp án {'/'.join(case['labels'])}), "
                f"confidence {reading.get('confidence')}, đọc lại {row['redone']} lần -> {row['route']}")
    (HERE / f"reading-{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    done = [r for r in rows if not r.get("skipped")]
    print(f"\nNhãn đúng: {sum(r['right'] for r in done)}/{len(done)} lần đọc. Phải đọc lại: {sum(r['redone'] for r in done)} lần. Tiền: {spent:.4f} USD")


if __name__ == "__main__":
    main(sys.argv[1])
