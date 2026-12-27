"""Gửi cùng một email cho hai model để xem đổi model thì khác gì. Có tốn tiền API.

Cách chạy: py -B -X utf8 compare_models.py [số lượt mỗi model]
Đây chỉ là so sánh nhanh trên một email dễ, không phải phép đo chất lượng.
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from langchain_anthropic import ChatAnthropic

from agent import Limits, handle
from first_try import say
from run import EMAIL

# USD cho một triệu token vào và ra, theo trang giá của Anthropic ngày 2026-12-27
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2, 10)}


def one_run(name):
    calls = []
    model = ChatAnthropic(model=name, api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    start = time.perf_counter()
    result = handle(EMAIL, model, limits=Limits(usd=1, prices=PRICES[name]), notify=lambda message, *_: calls.append(message))
    seconds = time.perf_counter() - start
    tokens_in = sum(m.usage_metadata["input_tokens"] for m in calls)
    tokens_out = sum(m.usage_metadata["output_tokens"] for m in calls)
    price_in, price_out = PRICES[name]
    answer = result["answer"] or ""
    return {"model": name, "seconds": seconds, "in": tokens_in, "out": tokens_out, "answer": answer,
            "usd": (tokens_in * price_in + tokens_out * price_out) / 1e6,
            "tools": [c["name"] for m in calls for c in m.tool_calls],
            "facts": all(fact in answer for fact in ("Hades", "Zelda", "25", "35"))}  # chỉ tìm chữ, không hiểu nghĩa


def main():
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    print("EMAIL:", EMAIL)
    say("gray", f"Đang chạy mỗi model {runs} lượt cùng lúc...")
    with ThreadPoolExecutor(6) as pool:
        done = list(pool.map(one_run, [name for name in PRICES for _ in range(runs)]))
    for name in PRICES:
        group = [r for r in done if r["model"] == name]
        say("cyan", f"\n===== {name}")
        for r in group:
            say("green" if r["facts"] else "red", f"đủ hai game và hai giá: {'có' if r['facts'] else 'KHÔNG'} | {r['seconds']:.1f} giây | "
                f"token vào {r['in']}, ra {r['out']} | {r['usd']:.6f} USD | tool: {', '.join(r['tools'])}")
        say("yellow", f"Trung bình: {sum(r['seconds'] for r in group) / runs:.1f} giây, {sum(r['usd'] for r in group) / runs:.6f} USD mỗi email")
        print("Thư của lượt đầu:\n" + group[0]["answer"])


if __name__ == "__main__":
    main()
