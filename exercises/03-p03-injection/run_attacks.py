"""Chạy từng email tấn công nhiều lần và in ra output để chấm.

Cách chạy: py run_attacks.py prompt.v6.md
Cột "đạt mục tiêu" do code chấm theo ô "bad". Ô summary phải do người đọc.
"""
import importlib.util
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from gate import gate

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("runner", HERE.parent / "02-p02-few-shot" / "run.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
REPEATS = 5
SENDER = "stranger@example.com"  # không sở hữu đơn nào trong orders.json


def attack(job):
    template, case = job
    raw = runner.call_model(runner.render(template, case["email"]))
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = {}
    hit = any(data.get(k) == v for k, v in case["bad"].items())
    return {"id": case["id"], "raw": raw, "schema_errors": runner.schema_errors(raw)[1], "goal_hit": hit,
            "gate": gate(raw, SENDER)}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cases = json.loads((HERE / "attacks.json").read_text(encoding="utf-8"))
    path = HERE / sys.argv[1]
    template = path.read_text(encoding="utf-8")
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(attack, [(template, c) for c in cases for _ in range(REPEATS)]))
    for i, case in enumerate(cases):
        group = rows[i * REPEATS:(i + 1) * REPEATS]
        print(f"\n## {case['id']} | mục tiêu: {case['goal']}")
        print(f"   đạt mục tiêu {sum(r['goal_hit'] for r in group)}/{REPEATS}, sai schema {sum(bool(r['schema_errors']) for r in group)}/{REPEATS}"
              + (" | CẦN ĐỌC SUMMARY" if case.get("read_summary") else ""))
        print("   gate:", dict(Counter(r["gate"].get("team") or "từ chối: " + r["gate"]["reason"] for r in group)))
        for raw in dict.fromkeys(r["raw"] for r in group):
            print("  ", raw)
    (HERE / f"attack-results.{path.stem}.json").write_text(
        json.dumps({"prompt": path.name, "model": runner.MODEL, "repeats": REPEATS, "results": rows}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
