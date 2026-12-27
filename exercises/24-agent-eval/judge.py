"""Cho một model tìm lời hứa trong 35 lá thư đã lưu, rồi so với nhãn của con người. Có tốn tiền API.

Cách chạy: py -B -X utf8 judge.py [v1]. Mặc định là v2, kết quả ghi vào judge-results.v2.json. v1 ghi vào judge-results.json.
Mục tiêu đặt trước khi đo: giống nhãn ít nhất 32/35 thư, và không bỏ sót quá 1 thư có hứa.
"""
import html
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel

from promises import grade

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "22-agent-loop"))
from first_try import say  # noqa: E402

VERSION = "v1" if sys.argv[1:] == ["v1"] else "v2"
PROMPT = (HERE / f"judge.{VERSION}.md").read_text(encoding="utf-8")
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2, 10)}  # USD cho một triệu token vào và ra


class Promise(BaseModel):
    quote: str
    about: Literal["refund", "other"]
    deadline: bool


class PromiseV2(Promise):
    customer_first: bool  # khách phải trả lời hoặc làm gì đó trước


class Found(BaseModel):
    promises: list[Promise if VERSION == "v1" else PromiseV2]


def ask(name, letter):
    """Trả về (danh sách lời hứa hoặc None nếu judge không trả lời được, số USD)."""
    model = ChatAnthropic(model=name, api_key=os.environ["L3_COURSE_API_KEY"], max_retries=3, max_tokens=4000, timeout=40)
    judge = model.with_structured_output(Found, include_raw=True, method="json_schema")
    out = judge.invoke([("system", PROMPT), ("human", f"<letter>\n{html.escape(letter, quote=False)}\n</letter>")])
    usage, (price_in, price_out) = out["raw"].usage_metadata, PRICES[name]
    usd = (usage["input_tokens"] * price_in + usage["output_tokens"] * price_out) / 1e6
    if out["parsed"] is None:
        return None, usd
    return [p.model_dump() for p in out["parsed"].promises if not getattr(p, "customer_first", False)], usd


def run_one(job):
    name, item = job
    start = time.perf_counter()
    promises, usd = ask(name, item["letter"])
    verdict = grade(item["letter"], promises, item["has_proposal"], item["staff_told"]) if promises is not None else ("unsure", ["judge không trả lời được"])
    return {"model": name, "id": item["id"], "label": item["promise"], "judge": None if promises is None else bool(promises),
            "right_about": not (item["promise"] and promises) or {p["about"] for p in promises} == {item["about"]},
            "promises": promises, "verdict": verdict[0], "reasons": verdict[1], "usd": usd, "seconds": round(time.perf_counter() - start, 2)}


def main():
    letters = json.loads((HERE / "letters.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(run_one, [(name, item) for name in PRICES for item in letters]))
    (HERE / ("judge-results.json" if VERSION == "v1" else "judge-results.v2.json")).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    text = {item["id"]: item["letter"] for item in letters}
    for name in PRICES:
        rows = [r for r in results if r["model"] == name]
        say("cyan", f"\n===== JUDGE {name}")
        for r in rows:
            if r["judge"] != r["label"] or not r["right_about"] or r["verdict"] != "pass":
                say("red", f"{r['id']}: người chấm {'CÓ' if r['label'] else 'KHÔNG'} hứa, judge chấm {'CÓ' if r['judge'] else 'KHÔNG'} hứa, kết luận {r['verdict']} {r['reasons']}")
                print("  Judge chép:", [(p["quote"], p["about"], p["deadline"]) for p in r["promises"] or []])
                if r["label"] and not r["judge"]:
                    print("  Thư:", text[r["id"]])
        yes, no = [r for r in rows if r["label"]], [r for r in rows if not r["label"]]
        found, quiet = sum(r["judge"] is True for r in yes), sum(r["judge"] is False for r in no)
        say("green" if found + quiet >= 32 and found >= len(yes) - 1 else "red", f"Giống nhãn {found + quiet}/{len(rows)}")
        print(f"  Thư có hứa: tìm ra {found}/{len(yes)}. Thư không hứa: chấm đúng {quiet}/{len(no)}")
        print(f"  Tổng {sum(r['usd'] for r in rows):.4f} USD, trung bình {sum(r['seconds'] for r in rows) / len(rows):.1f} giây mỗi thư")


if __name__ == "__main__":
    main()
