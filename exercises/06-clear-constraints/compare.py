"""So các phiên bản prompt trên 39 email dev: đúng nhãn, độ dài summary, câu "No clear request".

Cách chạy: py compare.py prompt.v7.md prompt.v8.md
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "05-prompt-order"))
import run_order

run_order.HERE = HERE
REPEATS = 3


def sentences(text):
    return len([p for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    names = sys.argv[1:]
    jobs = [(f"{n}:user", c) for n in names for c in run_order.cases() for _ in range(REPEATS)]
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(run_order.score, jobs))
    for n in names:
        g = [r for r in rows if r["prompt"] == f"{n}:user"]
        summaries = [json.loads(r["raw"])["summary"] for r in g if r["schema_ok"]]
        print(f"{n}: đúng {sum(r['correct'] for r in g)}/{len(g)}, schema {sum(r['schema_ok'] for r in g)}/{len(g)}, "
              f"summary quá 3 câu {sum(sentences(s) > 3 for s in summaries)}, "
              f"số chữ trung bình {sum(len(s.split()) for s in summaries) / len(summaries):.1f}, "
              f"có 'No clear request' {sum('No clear request' in s for s in summaries)}")
        for i in range(0, len(g), REPEATS):
            ok = sum(r["correct"] for r in g[i:i + REPEATS])
            if ok < REPEATS:
                print(f"   {ok}/{REPEATS} {g[i]['expected']:12} {g[i]['email'][:70]}")
        (HERE / f"results.{Path(n).stem}.json").write_text(
            json.dumps({"prompt": n, "model": run_order.runner.MODEL, "repeats": REPEATS, "results": g}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
