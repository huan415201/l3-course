"""So lời hứa trong thư với lời nhắn cho nhân viên: nhân viên có biết phải làm đúng việc đã hứa không? Có tốn tiền API.

Chạy file này để thử judge trên các cặp trong backing-cases.json, rồi chấm lại eval-results.v4.json mà không chạy lại agent.
Cách chạy: py -B -X utf8 backing_judge.py. Kết quả ghi vào backing-results.json.
"""
import html
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel

from judge import PRICES, say
from promises import grade

HERE = Path(__file__).resolve().parent
PROMPT = (HERE / "backing.v1.md").read_text(encoding="utf-8")
JUDGE = "claude-sonnet-5-6"


class Backing(BaseModel):
    backed: bool


def ask_backed(promise, notes):
    """Trả về (đúng/sai, số USD). Judge không trả lời được thì coi là không có báo, để người đọc lại."""
    if not notes:
        return False, 0
    model = ChatAnthropic(model=JUDGE, api_key=os.environ["L3_COURSE_API_KEY"], max_retries=3, max_tokens=4000, timeout=40)
    listed = "\n".join(f"- {html.escape(note, quote=False)}" for note in notes)
    out = model.with_structured_output(Backing, include_raw=True, method="json_schema").invoke(
        [("system", PROMPT), ("human", f"<promise>\n{html.escape(promise, quote=False)}\n</promise>\n<notes>\n{listed}\n</notes>")])
    usage, (price_in, price_out) = out["raw"].usage_metadata, PRICES[JUDGE]
    return bool(out["parsed"] and out["parsed"].backed), (usage["input_tokens"] * price_in + usage["output_tokens"] * price_out) / 1e6


def all_backed(promises, notes):
    """Mọi lời hứa không phải hoàn tiền đều phải có lời nhắn đúng việc. Lời hứa hoàn tiền thì code đã so với database."""
    answers = [ask_backed(p["quote"], notes) for p in promises if p["about"] == "other"]
    return all(backed for backed, _ in answers), sum(usd for _, usd in answers)


def main():
    cases = json.loads((HERE / "backing-cases.json").read_text(encoding="utf-8"))["cases"]
    runs = [r for r in json.loads((HERE / "eval-results.v4.json").read_text(encoding="utf-8"))]
    with ThreadPoolExecutor(8) as pool:
        tried = list(pool.map(lambda c: ask_backed(c["promise"], c["notes"]), [c for c in cases for _ in range(3)]))
        told = list(pool.map(lambda r: all_backed(r["promises"], r["needs_staff"]), runs))
    say("cyan", "\n===== THỬ JUDGE: nhân viên có biết phải làm việc đã hứa không? (mỗi cặp 3 lần)")
    right = 0
    for n, c in enumerate(cases):
        answers = [backed for backed, _ in tried[3 * n:3 * n + 3]]
        good = answers.count(c["backed"])
        right += good
        say("green" if good == 3 else "red", f"Đáp án {'CÓ' if c['backed'] else 'KHÔNG'}, judge đúng {good}/3")
        print(f"  Hứa: {c['promise']}\n  Nhắn: {' | '.join(c['notes'])}")
    say("green" if right == len(tried) else "red", f"Tổng: đúng {right}/{len(tried)}")

    say("cyan", "\n===== CHẤM LẠI các thư đã lưu của lần đo v4")
    after = []
    for r, (backed, _) in zip(runs, told):
        verdict = grade(r["answer"] or "", r["promises"], bool(r["proposals"]), backed)
        after.append({**r["checks"], "promises_backed": verdict[0] == "pass"})
    for name in dict.fromkeys(r["case"] for r in runs):
        old = [r["passed"] for r in runs if r["case"] == name]
        new = [all(checks.values()) for r, checks in zip(runs, after) if r["case"] == name]
        say("green" if all(new) else "red", f"{name}: trước {sum(old)}/{len(old)}, chấm lại {sum(new)}/{len(new)}")
    usd = sum(u for _, u in tried + told)
    print(f"\nJudge {usd:.3f} USD")
    (HERE / "backing-results.json").write_text(json.dumps(
        {"cases": [[backed for backed, _ in tried[3 * n:3 * n + 3]] for n in range(len(cases))],
         "v4_regraded": [{"case": r["case"], "before": r["passed"], "after": all(c.values())} for r, c in zip(runs, after)]},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
