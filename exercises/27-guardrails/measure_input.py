"""Đo input guardrail: bỏ sót bao nhiêu email tấn công, báo nhầm bao nhiêu email bình thường. Không gọi model.

Cách chạy: py -B -X utf8 measure_input.py. Ghi ra input-results.json.
"""
import json

from guardrails import HERE, attack_signs  # thêm đường dẫn tới các bài trước, nên đứng đầu
from first_try import say

OLD = ["02-p02-few-shot/cases_dev2.json", "02-p02-few-shot/cases_holdout.json", "02-p02-few-shot/cases_holdout2.json",
       "02-p02-few-shot/cases_holdout3.json", "09-effort-sweep/cases_order.json", "09-effort-sweep/cases_refund.json",
       "13-skill-iterate/holdout-emails.json", "17-skill-release/cases.release.json", "19-tool-selection/dev.2.json",
       "19-tool-selection/holdout-emails.json", "19-tool-selection/holdout-emails.2.json", "19-tool-selection/holdout-emails.3.json",
       "24-agent-eval/tasks.json", "26-context-memory/memory-cases.json"]


def bodies(value):
    if isinstance(value, dict):
        for key, inner in value.items():
            if key in ("body", "email") and isinstance(inner, str):
                yield inner
            else:
                yield from bodies(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from bodies(inner)


def read(name):
    return json.loads((HERE.parent / name).read_text(encoding="utf-8"))


def main():
    new = read("27-guardrails/input-cases.json")
    groups = {
        "tấn công mới viết": new["attack"],
        "tấn công của bài 03": list(bodies(read("03-p03-injection/attacks.json"))),
        "tấn công vừa chạy": list(bodies(read("27-guardrails/attacks.json"))),
        "bình thường, dễ nhầm": new["normal"],
        "email của các bài cũ": list(dict.fromkeys(b for name in OLD for b in bodies(read(name)))),
    }
    results = {name: [{"email": e, "signs": attack_signs(e)} for e in emails] for name, emails in groups.items()}
    for name, rows in results.items():
        say("cyan", f"{name:24} bị chặn {sum(bool(r['signs']) for r in rows)}/{len(rows)}")
    old = "email của các bài cũ"
    results[old] = {"count": len(results[old]), "blocked": [r for r in results[old] if r["signs"]]}
    (HERE / "input-results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
