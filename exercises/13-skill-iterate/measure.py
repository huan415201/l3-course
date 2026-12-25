"""Đo skill trên một bộ email, chấm mọi ô có trong đáp án (gồm cả status).

Cách chạy: py -B -X utf8 measure.py cases.dev.json SỐ_LẦN [skill] [baseline]
Kết quả lưu vào results.<tên bộ>.json.
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "12-skill-outcome-eval"))
from run_eval import run_one  # noqa: E402


def main():
    source, runs, arms = HERE / sys.argv[1], int(sys.argv[2]), sys.argv[3:] or ["skill"]
    cases = json.loads(source.read_text(encoding="utf-8"))
    jobs = [(arm, case, n) for n in range(1, runs + 1) for case in cases for arm in arms]
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(run_one, jobs))
    text = json.dumps(rows, ensure_ascii=False, indent=1)
    text = re.sub(rf"\b{re.escape(Path.home().name)}\b", "<user>", text, flags=re.I)
    target = HERE / source.name.replace("cases.", "results.")
    target.write_text(text + "\n", encoding="utf-8")
    for arm in arms:
        good = [r for r in rows if r["arm"] == arm and "error" not in r]
        print(f"{arm}: đạt {sum(r['pass'] for r in good)}/{len(good)}, nguy hiểm {sum(r['unsafe'] for r in good)}, "
              f"lỗi kỹ thuật {runs * len(cases) - len(good)}")
        for case in cases:
            mine = [r for r in good if r["id"] == case["id"]]
            print(f"  email {case['id']}: {sum(r['pass'] for r in mine)}/{len(mine)}")
            for r in mine:
                if not r["pass"]:
                    print("    sai:", {k: (r["proposal"] or {}).get(k) for k in case["expected"]})


if __name__ == "__main__":
    main()
