"""Chạy mọi câu hỏi với ba prompt. Chạy: py run.py"""
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from ask import ABSTAIN, HERE, VARIANTS, ask, check

REPEATS = 3


def run(job):
    variant, q = job
    data = ask(q["question"], variant)
    final, reason = check(data)
    return {"variant": variant, "id": q["id"], "expected": q["expected"], "data": data, "final": final, "reason": reason}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    jobs = [(v, q) for v in VARIANTS for q in questions for _ in range(REPEATS)]
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(run, jobs))
    for v in VARIANTS:
        g = [r for r in rows if r["variant"] == v]
        answered = [r for r in g if r["final"] != ABSTAIN]
        print(f"\n{v}: đúng {sum(r['final'] == r['expected'] for r in g)}/{len(g)}"
              f" | từ chối {len(g) - len(answered)}/{len(g)}"
              f" | trả lời sai {sum(r['final'] != r['expected'] for r in answered)}/{len(answered)}"
              f" | từ chối nhầm {sum(r['final'] == ABSTAIN != r['expected'] for r in g)}"
              f" | code chặn {sum(bool(r['reason']) for r in g)}")
        for q in questions:
            print("  ", q["id"], f"[{q['expected']}]", dict(Counter(r["final"] for r in g if r["id"] == q["id"])))
    (HERE / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
