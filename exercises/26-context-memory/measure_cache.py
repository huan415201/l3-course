"""So sánh có và không có prompt cache bằng Claude thật. Có tốn tiền API.

Cách chạy: py -B -X utf8 measure_cache.py. 18 lần chạy, mất khoảng một phút, ghi ra cache-results.json. Tiêu chí: cache-criteria.md.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "28-subagents"))
from measure import DATA, run  # noqa: E402  (thêm đường dẫn tới các bài trước)
from agent import PRICES  # noqa: E402
from first_try import say  # noqa: E402
from prompt_cache import PromptCache  # noqa: E402
from tracing import CACHE_READ, CACHE_WRITE  # noqa: E402


def one(job):
    case, cached = job
    cache = PromptCache()
    row = run((case, True), full=True, extra=[cache] if cached else [], cache=False)  # tự thêm cache để đọc được số token
    return {"cached": cached, **row, "calls": cache.calls}


def cold_usd(row):
    """Tiền nếu cache còn trống: phần mà lần gọi đầu tiên đọc được thì phải lưu, các lần sau vẫn đọc lại được."""
    first = row["calls"][0]["read"] if row["calls"] else 0
    return row["usd"] + first * (CACHE_WRITE - CACHE_READ) * PRICES[0] / 1e6


def main():
    cases = [case for case in DATA["cases"] if case["task"] == "đọc tài liệu"]
    plain, cached = ([(case, use) for _ in range(DATA["runs"]) for case in cases] for use in (False, True))
    say("gray", "Đợt 1: 5 lần, để có một email lưu phần đầu chung vào cache...")
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(one, cached[:1] + plain[:4]))
        say("gray", "Đợt 2: 13 lần, chạy xen kẽ có cache và không...")
        rest = [job for pair in zip(cached[1:6], plain[4:]) for job in pair] + cached[6:]
        rows += pool.map(one, rest)
    (HERE / "cache-results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")

    for r in rows:
        calls = " ; ".join(f"đọc {c['read']}, lưu {c['write']}, thường {c['input'] - c['read'] - c['write']}" for c in r["calls"])
        say("green" if r["ok"] else "red", f"{'có cache ' if r['cached'] else 'không    '} {'đạt' if r['ok'] else 'không đạt'} | {r['usd']} USD | {r['seconds']} giây | {calls}")
    without, with_cache = [r for r in rows if not r["cached"]], [r for r in rows if r["cached"]]
    warm = [r for r in with_cache if r["calls"] and r["calls"][0]["read"]]
    base = mean(r["usd"] for r in without)
    say("cyan", f"\nKhông cache:       {base:.6f} USD | đạt {sum(r['ok'] for r in without)}/{len(without)} | {mean(r['seconds'] for r in without):.1f} giây")
    say("cyan", f"Có cache:          đạt {sum(r['ok'] for r in with_cache)}/{len(with_cache)} | {mean(r['seconds'] for r in with_cache):.1f} giây")
    for name, prices in (("Cache còn trống", [cold_usd(r) for r in with_cache]), ("Cache đã có sẵn", [r["usd"] for r in warm])):
        if prices:
            say("cyan", f"{name}:   {mean(prices):.6f} USD, thay đổi {mean(prices) / base - 1:+.0%} ({len(prices)} lần)")


if __name__ == "__main__":
    main()
