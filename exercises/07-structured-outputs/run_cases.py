"""Chạy 4 email với schema có lối thoát, và email B với schema không có lối thoát. Chạy: py run_cases.py"""
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from extract import HERE, NoStructuredOutput, decide, extract

REPEATS = 5


def run(job):
    case, hatch = job
    try:
        data = extract(case["email"]) if hatch else extract(case["email"], "prompt.no-hatch.md", "schema.no-hatch.json")
    except NoStructuredOutput as error:
        return {"id": case["id"], "hatch": hatch, "data": None, "refused": str(error), "decision": ("review", "no structured output")}
    return {"id": case["id"], "hatch": hatch, "data": data, "decision": decide(data if hatch else {"status": "ok", **data})}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    jobs = [(c, True) for c in cases for _ in range(REPEATS)] + [(cases[1], False)] * REPEATS
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(run, jobs))
    for c, hatch in [(c, True) for c in cases] + [(cases[1], False)]:
        g = [r for r in rows if r["id"] == c["id"] and r["hatch"] == hatch]
        print(f"{c['id']} | lối thoát: {'có' if hatch else 'KHÔNG'} | đúng {sum(r['data'] == c['expected'] for r in g) if hatch else '-'}/{REPEATS}")
        for text, n in Counter(json.dumps(r["data"]) + "  ->  " + ": ".join(r["decision"]) for r in g).items():
            print(f"   {n}x {text}")
    (HERE / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
