"""Voting ở bước đọc email: đọc 3 lần cùng lúc, chỉ đi tiếp khi cả 3 lần đồng thuận."""
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "35-gated-workflow"))
from read_email import read_email  # noqa: E402  (file này thêm đường dẫn tới các bài trước)
from agent import Limits  # noqa: E402
from workflow import handle_workflow  # noqa: E402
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


def read_once(model, email, threshold, limits, sleep):
    started = time.monotonic()
    result = read_email(model, email, limits, threshold, sleep)
    return {**result, "usd": round(limits.spent, 6), "seconds": round(time.monotonic() - started, 2)}


def vote(model, email, threshold, shared=None, sleep=time.sleep):
    """shared là giới hạn chung của email: 3 lần đọc chia đều phần tiền còn lại, và tiền đã tiêu được cộng về đó."""
    started, shared = time.monotonic(), shared or Limits()
    budget = (shared.max_usd - shared.spent) / VOTES
    limits = [Limits(seconds=shared.time_left(), usd=budget, prices=shared.prices) for _ in range(VOTES)]  # mỗi luồng ghi vào một bản riêng
    with ThreadPoolExecutor(VOTES) as pool:
        jobs = [pool.submit(read_once, model, email, threshold, one, sleep) for one in limits]
    shared.spent += sum(one.spent for one in limits)  # cộng trước khi lấy kết quả, để lần đọc bị lỗi vẫn được tính tiền
    reads = [job.result() for job in jobs]
    route, reasons = join_votes(reads)
    return {"route": route, "reasons": reasons, "reads": reads, "usd": round(sum(r["usd"] for r in reads), 6), "seconds": round(time.monotonic() - started, 2)}


def read_with_votes(model, email, limits, threshold, sleep=time.sleep):
    """Thay cho read_email trong workflow. votes được ghi vào trace, nên không có chữ nào của khách."""
    result = vote(model, email, threshold, limits, sleep)
    readings = [r["reading"] or {} for r in result["reads"]]
    return {"route": result["route"], "reasons": result["reasons"], "reading": result["reads"][0]["reading"],
            "redone": sum(r["redone"] for r in result["reads"]),
            "votes": [{"label": r.get("label"), "confidence": r.get("confidence")} for r in readings]}


def handle_email(*args, **options):
    """Workflow đang dùng: như bài 35, nhưng bước đọc email có voting."""
    return handle_workflow(*args, read_step=read_with_votes, **options)
