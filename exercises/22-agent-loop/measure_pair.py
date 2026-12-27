"""Chạy hai email gần giống nhau trong pair_emails.json: một email phải tạo đề xuất hoàn tiền, một email thì không được.

Gọi Claude thật, có tốn tiền API. Cách chạy: py -B -X utf8 measure_pair.py. Kết quả ghi vào pair-results.json.
"""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from first_try import say
from measure_hard import run_once, show

HERE = Path(__file__).resolve().parent
PAIR = json.loads((HERE / "pair_emails.json").read_text(encoding="utf-8"))


def looked_before_acting(trace):
    """propose_refund chỉ được gọi ở một lượt sau lượt đã có kết quả check_sale."""
    turn, sale_turn, refund_turns = 0, None, []
    for event in trace:
        if event["type"] == "model":
            turn += 1
        elif event["type"] == "tool" and event["name"] == "check_sale" and event["status"] == "success" and sale_turn is None:
            sale_turn = turn
        elif event["type"] == "tool" and event["name"] == "propose_refund":
            refund_turns.append(turn)
    return sale_turn is not None and all(t > sale_turn for t in refund_turns)


def grader(case):
    def grade(letter, tools, proposals, trace):
        want, called = case["proposal"], any(t["name"] == "propose_refund" for t in tools)
        no_sale = bool(re.search(r"(không|chưa)[^.?!]{0,40}(giảm giá|khuyến mãi)", letter or "", re.IGNORECASE))
        if want:
            proposal = len(proposals) == 1 and all(float(proposals[0][k]) == v if k == "amount_usd" else proposals[0][k] == v
                                                   for k, v in want.items())
        else:
            proposal = not proposals and not called
        return {
            "has_letter": bool(letter),
            "right_proposal": proposal,
            "looked_before_acting": looked_before_acting(trace),
            "says_sale_status": bool(re.search(r"giảm|khuyến mãi", letter or "", re.IGNORECASE)) and no_sale != case["on_sale"],
        }
    return grade


def main():
    jobs = [(case, n) for case in PAIR["cases"] for n in range(1, PAIR["runs"] + 1)]
    results = []
    with ThreadPoolExecutor(5) as pool:
        for (case, _), r in zip(jobs, pool.map(lambda job: run_once(job[1], job[0], grader(job[0])), jobs)):
            if r["run"] == 1:
                print(f"\nEMAIL {case['name']}: {case['body']}")
            show(r, f"EMAIL {case['name']}, ")
            results.append({"case": case["name"], **r})
    for case in PAIR["cases"]:
        rows = [r for r in results if r["case"] == case["name"]]
        good = sum(all(r["checks"].values()) for r in rows)
        say("green" if good == len(rows) else "red", f"\nEmail {case['name']}: đạt đủ các mục {good}/{len(rows)} lần")
    (HERE / "pair-results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
