"""Chạy host với Claude thật và so với đáp án trong emails.json. Có tốn tiền API.

Cách chạy: py -B -X utf8 run.py [id email ...]
Cần: py -m pip install -r requirements.txt, và API key trong environment variable L3_COURSE_API_KEY.
Mọi email và đơn hàng ở đây đều là dữ liệu giả, nên lưu được cả thư trả lời vào results.json.
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

from host import MAX_RETRIES, Host
from tools import Shop

HERE = Path(__file__).resolve().parent
LOG = HERE / "tool-log.jsonl"


def run(case, client):
    shop = Shop()  # mỗi email bắt đầu từ cửa hàng mới, nên không ảnh hưởng nhau
    log = []
    host = Host(shop, client.messages.create)
    host.write_log = lambda **entry: log.append(entry)
    result = host.handle(case["id"], case["email"])
    tools = sorted(e["name"] for e in log if e["event"] == "tool")
    proposal = next(iter(shop.proposals.values()), None)
    proposal = proposal and {k: float(v) if k == "amount_usd" else v for k, v in proposal.items()}
    expected = case["expected_proposal"]
    tokens = [sum(e[k] for e in log if e["event"] == "response") for k in ("input_tokens", "output_tokens")]
    return log, {"id": case["id"], **result, "tools": tools, "tools_ok": tools == sorted(case["expected_tools"]), "proposal": proposal,
                 "proposal_ok": proposal is None if expected is None else bool(proposal) and all(proposal[k] == v for k, v in expected.items()),
                 "input_tokens": tokens[0], "output_tokens": tokens[1]}


def main():
    key = os.environ.get("L3_COURSE_API_KEY")
    if not key:
        sys.exit("Chưa có L3_COURSE_API_KEY. Hãy lưu key rồi mở lại terminal hoặc ứng dụng.")
    # SDK tự thử lại lỗi tạm thời của API (429, 5xx, timeout) và làm theo retry-after
    client = anthropic.Anthropic(api_key=key, max_retries=MAX_RETRIES, timeout=60)
    cases = json.loads((HERE / "emails.json").read_text(encoding="utf-8"))
    cases = [c for c in cases if not sys.argv[1:] or c["id"] in sys.argv[1:]]
    with ThreadPoolExecutor(5) as pool:
        done = list(pool.map(lambda c: run(c, client), cases))
    LOG.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for log, _ in done for e in log), encoding="utf-8", newline="\n")
    results = [r for _, r in done]
    (HERE / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    for r in results:
        print(json.dumps(r, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
