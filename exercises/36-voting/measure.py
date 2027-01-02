"""Đo voting so với đọc một lần, theo criteria.md. Có tốn tiền API. Chạy: py -B -X utf8 measure.py

Mỗi email được voting 3 lần, tức 9 lần đọc. Cách hiện tại được tính từ chính 9 lần đọc đó. Có results.json rồi thì script từ chối đo lại.
"""
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from voting import choice, vote

HERE = Path(__file__).resolve().parent
ROUNDS, AT_ONCE, MAX_TOTAL_USD = 3, 3, 0.10  # 3 email cùng lúc, mỗi email 3 lần đọc, nên tối đa 9 lần gọi cùng lúc
SYSTEM_PROBLEMS = ("API lỗi", "hết ngân sách", "model từ chối")


def slipped(route, reading, case):
    """Email đi tiếp với kết quả đọc sai. Tên game và mã đơn chỉ quan trọng khi đi vào workflow."""
    if route == "staff":
        return False
    label, game, order = choice(reading)
    answer = choice({"label": label, "customer_text": case["game"], "order_number": case["order"]})
    return label not in case["labels"] or (route == "workflow" and (label, game, order) != answer)


def rates(items, cases):
    """items là danh sách (id, route, reading). Trả về số lần lọt và số lần chuyển thừa."""
    automatic = [i for i in items if cases[i[0]]["labels"] != ["unclear"]]
    slips = sum(slipped(route, reading, cases[id]) for id, route, reading in items)
    extra = sum(route == "staff" for _, route, _ in automatic)
    return {"n": len(items), "slipped": slips, "slipped_rate": slips / len(items), "automatic": len(automatic), "extra": extra, "extra_rate": extra / len(automatic)}


def summarize(rows, cases):
    reads = [(row["id"], r) for row in rows for r in row["reads"]]
    now = rates([(id, r["route"], r["reading"]) for id, r in reads], cases)
    voting = rates([(row["id"], row["route"], row["reads"][0]["reading"]) for row in rows], cases)
    for result, runs in ((now, [r for _, r in reads]), (voting, rows)):
        result["usd"] = sum(r["usd"] for r in runs) / len(runs)
        result["seconds"] = sum(r["seconds"] for r in runs) / len(runs)
    verdict = {"lọt giảm ít nhất một nửa": now["slipped"] > 0 and voting["slipped_rate"] <= now["slipped_rate"] / 2 + 1e-9,
               "chuyển thừa tăng không quá 10 điểm": voting["extra_rate"] - now["extra_rate"] <= 0.10 + 1e-9}
    return {"now": now, "voting": voting, "verdict": verdict}


def invalid(rows):
    """Lần đọc hỏng vì hệ thống, không phải vì model đọc sai."""
    return [row["id"] for row in rows if "reads" not in row or any(r["reasons"][0].startswith(SYSTEM_PROBLEMS) for r in row["reads"])]


def main():
    from langchain_anthropic import ChatAnthropic
    results = HERE / "results.json"
    if results.exists():
        raise SystemExit("Đã có results.json, nên không đo lại.")
    cases = {c["id"]: c for c in json.loads((HERE / "holdout.json").read_text(encoding="utf-8"))}
    threshold = json.loads((HERE.parent / "35-gated-workflow" / "settings.json").read_text(encoding="utf-8"))["min_confidence"]
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    spent, lock = [0], threading.Lock()

    def run(job):
        id, number = job
        with lock:
            if spent[0] >= MAX_TOTAL_USD:
                return {"id": id, "round": number}  # không có reads thì invalid() báo ra
        row = {"id": id, "round": number, **vote(model, cases[id]["email"], threshold)}
        with lock:
            spent[0] += row["usd"]
        return row

    rows = []
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for row in pool.map(run, [(id, n) for n in range(1, ROUNDS + 1) for id in cases]):
            rows.append(row)
            print(row["id"], "lần", row["round"], [f"{(r['reading'] or {}).get('label')} {(r['reading'] or {}).get('confidence')}" for r in row.get("reads", [])], "->", row.get("route"), flush=True)
    bad = invalid(rows)
    if bad:
        (HERE / "invalid.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        raise SystemExit(f"Không kết luận: hệ thống hỏng ở {bad}. Đã tiêu {spent[0]:.4f} USD. Xem invalid.json.")
    summary = summarize(rows, cases)
    results.write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for name, key in (("Hiện tại", "now"), ("Voting", "voting")):
        s = summary[key]
        print(f"{name}: lọt {s['slipped']}/{s['n']}, chuyển thừa {s['extra']}/{s['automatic']}, {s['usd']:.5f} USD, {s['seconds']:.2f} giây")
    print(summary["verdict"], f"- tổng {spent[0]:.4f} USD")


if __name__ == "__main__":
    main()
