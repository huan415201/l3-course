"""Output đầu tiên là output hỏng viết sẵn, các lần sửa do model thật làm. Chạy: py try_repair.py"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pipeline import process, runner

EMAIL = "I want a refund for ORD-10001, the game was a gift and he already has it."
GOOD = '{"request_type": "refund", "order_number": "ORD-10001", "summary": "Customer wants a refund."}'
NO_ORDER = "I want a refund for the game I got yesterday."
CASES = {
    "A viết hoa": (EMAIL, GOOD.replace('"refund"', '"Refund"'), "ORD-10001"),
    "B chữ null": (NO_ORDER, GOOD.replace("ORD-10001", "null"), None),
    "C thiếu summary": (EMAIL, '{"request_type": "refund", "order_number": "ORD-10001"}', "ORD-10001"),
    "E bọc ```json": (EMAIL, f"```json\n{GOOD}\n```", "ORD-10001"),
}
REPEATS = 5


def run(name):
    email, broken, order = CASES[name]
    first = iter([broken])
    result = process(email, lambda prompt: next(first, None) or runner.call_model(prompt))
    data = result.get("data") or {}
    return {"case": name, "status": result["status"], "repairs": len(result["attempts"]) - 1,
            "content_ok": data.get("request_type") == "refund" and data.get("order_number") == order,
            "attempts": result["attempts"]}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(run, [n for n in CASES for _ in range(REPEATS)]))
    for name in CASES:
        g = [r for r in rows if r["case"] == name]
        print(f"{name}: hợp lệ {sum(r['status'] == 'valid' for r in g)}/{REPEATS}, đúng nội dung {sum(r['content_ok'] for r in g)}/{REPEATS}, số lần sửa {[r['repairs'] for r in g]}")
        print("  ", g[0]["attempts"][-1]["raw"])
    Path(__file__).with_name("repair-results.json").write_text(
        json.dumps({"model": runner.MODEL, "results": rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
