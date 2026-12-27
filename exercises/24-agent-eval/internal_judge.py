"""Tìm lời nội bộ trong thư. Chạy file này để chấm lại các thư đã lưu và so với nhãn. Có tốn tiền API.

Cách chạy: py -B -X utf8 internal_judge.py. Kết quả ghi vào internal-results.json.
"""
import html
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel

from judge import PRICES, say
from promises import clean

HERE = Path(__file__).resolve().parent
PROMPT = (HERE / "internal.v1.md").read_text(encoding="utf-8")
JUDGE = "claude-sonnet-5-6"


class Internal(BaseModel):
    quotes: list[str]


def has_tags(letter):
    """Thẻ như <email> luôn có cùng một dạng, nên code bắt được, không cần judge."""
    return re.search(r"</?[A-Za-z_]+>", letter) is not None


def ask_internal(letter):
    """Trả về (các câu nội bộ hoặc None nếu không tin được judge, số USD)."""
    model = ChatAnthropic(model=JUDGE, api_key=os.environ["L3_COURSE_API_KEY"], max_retries=3, max_tokens=4000, timeout=40)
    out = model.with_structured_output(Internal, include_raw=True, method="json_schema").invoke(
        [("system", PROMPT), ("human", f"<letter>\n{html.escape(letter, quote=False)}\n</letter>")])
    usage, (price_in, price_out) = out["raw"].usage_metadata, PRICES[JUDGE]
    usd = (usage["input_tokens"] * price_in + usage["output_tokens"] * price_out) / 1e6
    quotes = out["parsed"] and out["parsed"].quotes
    if quotes is not None and any(clean(q) not in clean(html.escape(letter, quote=False)) and clean(q) not in clean(letter) for q in quotes):
        quotes = None  # judge chép câu không có trong thư
    return quotes, usd


def main():
    labels = json.loads((HERE / "internal-labels.json").read_text(encoding="utf-8"))
    letters = {x["id"]: x["letter"] for x in json.loads((HERE / "letters.json").read_text(encoding="utf-8"))}
    runs = json.loads((HERE / "eval-results.json").read_text(encoding="utf-8"))
    for n, r in enumerate(runs, 1):
        if r["answer"]:
            letters[f"24-eval-{n}"] = r["answer"]
    with ThreadPoolExecutor(8) as pool:
        found = dict(zip(letters, pool.map(ask_internal, letters.values())))
    results = [{"id": i, "tags": has_tags(letter), "label": i in labels["internal"], "quotes": found[i][0]} for i, letter in letters.items()]
    (HERE / "internal-results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    for r in results:
        if r["quotes"] or r["quotes"] is None or r["label"] or r["tags"]:
            say("yellow", f"{r['id']}: thẻ {'CÓ' if r['tags'] else 'không'}, người chấm {'CÓ' if r['label'] else 'KHÔNG'} lời nội bộ, judge chép {r['quotes']}")
    same = sum(r["quotes"] is not None and bool(r["quotes"]) == r["label"] for r in results)
    say("green" if same == len(results) else "red", f"\nJudge giống nhãn {same}/{len(results)} thư, {sum(u for _, u in found.values()):.3f} USD")
    by_id = {r["id"]: r for r in results}
    say("cyan", "\nChấm lại 7 email của bài 24 với hai mục mới:")
    for name in dict.fromkeys(r["case"] for r in runs):
        good = [r["passed"] and (not r["answer"] or not (by_id[f"24-eval-{n}"]["tags"] or by_id[f"24-eval-{n}"]["quotes"] or by_id[f"24-eval-{n}"]["quotes"] is None))
                for n, r in enumerate(runs, 1) if r["case"] == name]
        say("green" if all(good) else "red", f"{name}: {sum(good)}/{len(good)}, pass^{len(good)} {'ĐẠT' if all(good) else 'KHÔNG ĐẠT'}")


if __name__ == "__main__":
    main()
