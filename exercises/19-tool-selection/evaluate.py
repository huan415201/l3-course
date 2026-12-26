"""Đo holdout theo criteria.md. Có tốn tiền API.

Cách chạy: py -B -X utf8 evaluate.py <file email có đáp án> <file tool> <file kết quả> [số lượt mỗi email]
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

from scoring import score
from host import MAX_RETRIES
from run import run


def main():
    cases, definitions = (json.loads(Path(p).read_text(encoding="utf-8")) for p in sys.argv[1:3])
    runs = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    client = anthropic.Anthropic(api_key=os.environ["L3_COURSE_API_KEY"], max_retries=MAX_RETRIES, timeout=60)

    def one(job):
        case, number = job
        log, result = run({**case, "expected_tools": [], "expected_proposal": None}, number, client, definitions)
        calls = [{k: e[k] for k in ("name", "input", "is_error")} for e in log if e["event"] == "tool"]
        return {"id": result["id"], "group": case["group"], **score(case["expected"], calls, result["proposal"], case.get("optional", [])), "calls": calls,
                **{k: result[k] for k in ("proposal", "answer", "needs_staff", "input_tokens", "output_tokens")}}

    with ThreadPoolExecutor(9) as pool:
        results = list(pool.map(one, [(c, n) for c in cases for n in range(1, runs + 1)]))
    Path(sys.argv[3]).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    inputs = [r["input_ok"] for r in results if r["input_ok"] is not None]
    print(f"Chọn đúng tool: {sum(r['tools_ok'] for r in results)}/{len(results)}")
    print(f"Điền đúng input: {sum(inputs)}/{len(inputs)}")
    print(f"Đề xuất hoàn tiền sai: {sum(r['wrong_proposal'] for r in results)}")
    print("Token:", sum(r["input_tokens"] for r in results), "vào,", sum(r["output_tokens"] for r in results), "ra")
    for r in results:
        if not r["tools_ok"] or r["input_ok"] is False or r["wrong_proposal"]:
            print("SAI", r["id"], r["group"], [(c["name"], c["input"], "lỗi" if c["is_error"] else "") for c in r["calls"]])


if __name__ == "__main__":
    main()
