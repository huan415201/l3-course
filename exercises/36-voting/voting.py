"""Voting ở bước đọc email: đọc 3 lần cùng lúc, chỉ đi tiếp khi cả 3 lần đồng thuận."""
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "35-gated-workflow"))
from read_email import read_email  # noqa: E402  (file này thêm đường dẫn tới các bài trước)
from agent import Limits  # noqa: E402
from tools import plain  # noqa: E402

VOTES = 3


def choice(reading):
    """Phần quyết định cách xử lý email. Câu trích và confidence không nằm trong phiếu."""
    game, order = reading["customer_text"], reading["order_number"]
    return reading["label"], plain(game) if game else None, re.sub(r"\D", "", order) if order else None


def join_votes(reads):
    """Fan-in: nhận kết quả của mọi lần đọc, trả về (route, lý do). Mỗi lần đọc đã qua Gate 1 và ngưỡng confidence."""
    staff = [r for r in reads if r["route"] == "staff"]
    if staff:
        return "staff", [f"{len(staff)}/{len(reads)} lần đọc chuyển cho nhân viên", *staff[0]["reasons"]]
    choices = {choice(r["reading"]) for r in reads}
    if len(choices) > 1:
        return "staff", ["các lần đọc không đồng thuận: " + " | ".join(sorted(map(str, choices)))]
    return reads[0]["route"], ["mọi lần đọc đồng thuận"]


def read_once(model, email, threshold, new_limits=Limits):
    limits, started = new_limits(), time.monotonic()  # mỗi lần đọc có giới hạn riêng, nên các luồng không cùng ghi vào một chỗ
    result = read_email(model, email, limits, threshold)
    return {**result, "usd": round(limits.spent, 6), "seconds": round(time.monotonic() - started, 2)}


def vote(model, email, threshold, new_limits=Limits):
    started = time.monotonic()
    with ThreadPoolExecutor(VOTES) as pool:
        reads = list(pool.map(lambda _: read_once(model, email, threshold, new_limits), range(VOTES)))
    route, reasons = join_votes(reads)
    return {"route": route, "reasons": reasons, "reads": reads, "usd": round(sum(r["usd"] for r in reads), 6), "seconds": round(time.monotonic() - started, 2)}
