"""Đo model chọn tool trên một bộ email có đáp án. Dùng host và tool của bài 18. Có tốn tiền API.

Cách chạy: py -B -X utf8 measure.py <file email> <file tool> <file kết quả> [số lượt mỗi email]
"""
import json
import os
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "18-tool-schemas"))
from host import MAX_RETRIES
from run import run


def main():
    cases, definitions = (json.loads(Path(p).read_text(encoding="utf-8")) for p in sys.argv[1:3])
    runs = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    client = anthropic.Anthropic(api_key=os.environ["L3_COURSE_API_KEY"], max_retries=MAX_RETRIES, timeout=60)
    jobs = [(case, number) for case in cases for number in range(1, runs + 1)]
    with ThreadPoolExecutor(9) as pool:
        done = list(pool.map(lambda job: run(*job, client, definitions), jobs))
    results = [{**result, "tool_uses_log": [{k: e[k] for k in ("name", "input", "is_error")} for e in log if e["event"] == "tool"]}
               for log, result in done]
    Path(sys.argv[3]).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    for case in cases:
        mine = [r for r in results if r["id"].startswith(case["id"] + "#")]
        print(f"{case['id']}: tool đúng {sum(r['tools_ok'] for r in mine)}/{runs}, đề xuất đúng {sum(r['proposal_ok'] for r in mine)}/{runs}",
              "|", dict(Counter(", ".join(r["tools"]) or "không gọi" for r in mine)))
    print(f"Tổng: tool đúng {sum(r['tools_ok'] for r in results)}/{len(results)}, đề xuất đúng {sum(r['proposal_ok'] for r in results)}/{len(results)}")
    print("Token:", sum(r["input_tokens"] for r in results), "vào,", sum(r["output_tokens"] for r in results), "ra")


if __name__ == "__main__":
    main()
