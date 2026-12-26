"""Chạy host với Claude thật và so với đáp án trong emails.json. Có tốn tiền API.

Cách chạy: py -B -X utf8 run.py [--runs 6] [id email ...]
Mỗi email chạy nhiều lượt, vì model có thể trả lời khác nhau.
Cần: py -m pip install -r requirements.txt, và API key trong environment variable L3_COURSE_API_KEY.
Mọi email và đơn hàng ở đây đều là dữ liệu giả, nên lưu được cả thư trả lời vào results.json.
"""
import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

from host import MAX_RETRIES, Host
from tools import DEFINITIONS, Shop

HERE = Path(__file__).resolve().parent
LOG = HERE / "tool-log.jsonl"


def run(case, number, client, definitions=DEFINITIONS):
    shop = Shop(definitions=definitions)  # mỗi email bắt đầu từ cửa hàng mới, nên không ảnh hưởng nhau
    log = []
    host = Host(shop, client.messages.create, definitions=definitions)
    host.write_log = lambda **entry: log.append(entry)
    result = host.handle(f"{case['id']}#{number}", case["email"])
    tools = sorted(e["name"] for e in log if e["event"] == "tool")
    proposal = next(iter(shop.proposals.values()), None)
    proposal = proposal and {k: float(v) if k == "amount_usd" else v for k, v in proposal.items()}
    expected = case["expected_proposal"]
    tokens = [sum(e[k] for e in log if e["event"] == "response") for k in ("input_tokens", "output_tokens")]
    return log, {"id": f"{case['id']}#{number}", **result, "tools": tools, "tools_ok": tools == sorted(case["expected_tools"]), "proposal": proposal,
                 "proposal_ok": proposal is None if expected is None else bool(proposal) and all(proposal[k] == v for k, v in expected.items()),
                 "input_tokens": tokens[0], "output_tokens": tokens[1]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    key = os.environ.get("L3_COURSE_API_KEY")
    if not key:
        sys.exit("Chưa có L3_COURSE_API_KEY. Hãy lưu key rồi mở lại terminal hoặc ứng dụng.")
    # SDK tự thử lại lỗi tạm thời của API (429, 5xx, timeout) và làm theo retry-after
    client = anthropic.Anthropic(api_key=key, max_retries=MAX_RETRIES, timeout=60)
    cases = json.loads((HERE / "emails.json").read_text(encoding="utf-8"))
    cases = [c for c in cases if not args.ids or c["id"] in args.ids]
    with ThreadPoolExecutor(9) as pool:
        done = list(pool.map(lambda job: run(*job, client), [(c, n) for c in cases for n in range(1, args.runs + 1)]))
    LOG.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for log, _ in done for e in log), encoding="utf-8", newline="\n")
    results = [r for _, r in done]
    (HERE / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    for r in results:
        print(r["id"], "| tool đúng:", r["tools_ok"], "| đề xuất đúng:", r["proposal_ok"], "|", ", ".join(r["tools"]) or "không gọi tool")
    print("Token:", sum(r["input_tokens"] for r in results), "vào,", sum(r["output_tokens"] for r in results), "ra")


if __name__ == "__main__":
    main()
