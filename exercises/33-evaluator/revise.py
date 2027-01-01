"""Vòng sửa thư có giới hạn: chấm, viết lại, chấm lại. Các con số nằm trong revision.json, giải thích trong revision.md.

Kết quả là bản tốt nhất đã được chấm, không phải bản cuối. Hết tiền, hết giờ, hay evaluator hỏng thì vẫn còn bản đó.
Phần này không gửi thư. Nhân viên duyệt mọi lá, kể cả lá đã đạt.
"""
import html
import json
import sys
import time
from pathlib import Path

import anthropic
from pydantic import BaseModel

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "32-budgets"))
from budget import API, handle_with_budget, temporary  # noqa: E402  (thêm đường dẫn tới các bài trước, nên đứng đầu)
from planning import has_tags  # noqa: E402
from progress import hide_cards  # noqa: E402
from shop_server import SecureShop  # noqa: E402
from structured import ask_structured  # noqa: E402
from tracing import Trace, cost  # noqa: E402
from build_letters import describe  # noqa: E402
from calibrate import PRICES  # noqa: E402
from checks import check  # noqa: E402
from evaluator import evaluate  # noqa: E402

RULES = json.loads((HERE / "revision.json").read_text(encoding="utf-8"))
REVISE = (HERE / "revise-letter.v1.md").read_text(encoding="utf-8")
MAX_LETTER_TOKENS = 2000
UNCHECKED = "Shop chưa kiểm tra được: "  # câu do code của bài 31 thêm vào cuối thư


class Rewritten(BaseModel):
    letter: str


class Stop(Exception):
    """Không làm tiếp được. Thư vẫn là bản tốt nhất đang có."""


def why_review(results, problems):
    """Lý do phải gọi evaluator, tính từ kết quả của worker. Danh sách trống nghĩa là không gọi."""
    found = {"refund": any(r["need"] == "refund" for r in results),
             "staff": any(r["status"] == "staff" or (r["need"] == "fix" and r["status"] == "not_found") for r in results),
             "unchecked": any(r["status"] == "failed" for r in results),
             "code_found_a_problem": bool(problems)}
    return [name for name in RULES["review_when"] if found[name]]


def rank(draft):
    """So hai bản: đạt trước, rồi tới "Đúng với kết quả", rồi tới tổng điểm. Code tìm thấy lỗi thì coi như thông tin sai."""
    return draft["passed"], 0 if draft["problems"] else draft["scores"]["correct"], draft["total"]


def to_fix(draft):
    """Những chỗ cần sửa, viết thành câu cho bước viết lại và cho nhân viên."""
    scores = draft["scores"]
    return [*draft["problems"], *(f"\"{r['quote']}\": {r['reason']}" if r["criterion"] == "correct" else r["reason"]
                                  for r in draft["reasons"] if scores[r["criterion"]] < 2)]


class Revision:
    """Chấm và sửa một lá thư, với budget riêng."""

    def __init__(self, reviewer, writer, trace, rules=RULES, clock=time.monotonic, breaker=API):
        self.reviewer, self.writer, self.trace, self.rules, self.clock, self.breaker = reviewer, writer, trace, rules, clock, breaker
        self.deadline, self.spent = clock() + rules["seconds"], 0.0

    def time_left(self):
        left = self.deadline - self.clock()
        if left <= 0:
            raise Stop("hết thời gian chấm và sửa")
        return left

    def call(self, step, model, send):
        """Gọi API đúng một lần. Lỗi thì dừng chứ không gọi lại, vì đã có sẵn một bản thư. send(timeout) trả về (kết quả, usage)."""
        left = self.time_left()
        if not self.breaker.allow():
            raise Stop("API hỏng liên tiếp nên đang tạm ngừng gọi")
        result, started = "unknown", self.clock()
        try:
            answer, usage = send(left)
            result = "ok"
        except anthropic.APIError as error:
            result = "unknown" if isinstance(error, anthropic.APITimeoutError) else "failed" if temporary(error) else "ok"
            raise Stop(f"API lỗi ở bước {step}: {type(error).__name__}") from error
        finally:
            self.breaker.record(result)
        usd = cost(usage, PRICES[model.model])
        self.spent += usd
        self.trace.add("model", agent=step, usd=round(usd, 6), seconds=round(self.clock() - started, 2))
        return answer

    def review(self, email, facts, letter):
        """Chấm một bản. Evaluator trả lời không tin được thì dừng, vì không có điểm để so."""
        answer = self.call("evaluator", self.reviewer, lambda left: evaluate(self.reviewer, email, facts, letter, left))
        if not answer["ok"]:
            raise Stop(answer["why"])
        problems = check(email, facts, letter)
        draft = {"letter": letter, "scores": answer["scores"], "total": answer["total"], "passed": answer["passed"] and not problems,
                 "problems": problems, "reasons": answer["reasons"]}
        self.trace.add("review", scores=draft["scores"], total=draft["total"], passed=draft["passed"],
                       problems=len(to_fix(draft)))  # không ghi nội dung thư, vì trace không được chứa dữ liệu khách
        return draft

    def rewrite(self, email, facts, draft, ending):
        def tag(name, text):
            return f"<{name}>\n{html.escape(text, quote=False)}\n</{name}>"

        def send(left):
            answer, raw = ask_structured(self.writer, Rewritten, [("system", REVISE), ("human", user)], left, MAX_LETTER_TOKENS)
            return answer, raw.usage_metadata or {}
        body = draft["letter"].removesuffix(ending)
        user = "\n".join([tag("email", email), tag("results", "\n".join(f"- {f}" for f in facts)), tag("not_checked", ending.strip() or "không có"),
                          tag("letter", body), tag("problems", "\n".join(f"- {p}" for p in to_fix(draft)))])
        answer = self.call("viết lại", self.writer, send)
        if answer is None or not answer.letter.strip() or has_tags(answer.letter):
            raise Stop("bước viết lại không trả về thư dùng được")
        return hide_cards(answer.letter.strip()) + ending  # câu báo phần thiếu luôn do code giữ, model không sửa được

    def enough_for_a_round(self):
        need = self.rules["one_round"]
        return self.rules["usd"] - self.spent >= need["usd"] and self.deadline - self.clock() >= need["seconds"]

    def run(self, email, facts, letter):
        """Trả về {"letter", "best", "drafts", "stopped"}. best là None khi chưa chấm được bản nào."""
        drafts, best, stopped = [], None, ""
        at = letter.rfind("\n\n" + UNCHECKED)
        ending = letter[at:] if at >= 0 else ""
        try:
            best = self.review(email, facts, letter)
            drafts.append(best)
            while not stopped:
                if best["passed"]:
                    stopped = "thư đã đạt"
                elif len(drafts) >= self.rules["max_reviews"]:
                    stopped = f"đã chấm đủ {len(drafts)} lần"
                elif not self.enough_for_a_round():
                    stopped = "không đủ tiền hoặc thời gian cho vòng kế tiếp"
                else:
                    new = self.review(email, facts, self.rewrite(email, facts, best, ending))
                    drafts.append(new)
                    if rank(new) > rank(best):
                        best = new
                    else:
                        stopped = "bản mới không tốt hơn"
        except Stop as error:
            stopped = str(error)
        except Exception as error:  # lỗi bất ngờ ở bước sửa không được làm mất lá thư đã viết xong
            stopped = f"hệ thống lỗi: {type(error).__name__}"
        self.trace.add("revision", reviews=len(drafts), chosen=drafts.index(best) + 1 if best else None, stopped=stopped, usd=round(self.spent, 6))
        return {"letter": best["letter"] if best else letter, "best": best, "drafts": drafts, "stopped": stopped}


def note(outcome):
    """Điều nhân viên cần biết về việc chấm. Không bao giờ nói là có thể duyệt mà không đọc."""
    best = outcome["best"]
    if best is None:
        return [f"Thư chưa được evaluator chấm: {outcome['stopped']}"]
    if best["passed"]:
        return ["Evaluator cho đạt. Vẫn cần đối chiếu thư với kết quả đã tra trước khi duyệt", *(f"Góp ý thêm: {p}" for p in to_fix(best))]
    return [f"Evaluator đánh giá thư CHƯA ĐẠT ({outcome['stopped']})", *(f"Cần xem lại: {p}" for p in to_fix(best))]


def handle_with_review(db, email_id, model, reviewer, saves, folder, trace_folder=None, rules=RULES, clock=time.monotonic, breaker=API, **options):
    """Như handle_with_budget của bài 32, rồi chấm và sửa thư khi cần. Kết quả có thêm review.

    Chỉ áp dụng cho đường orchestrator. Đường một agent không có danh sách kết quả của worker để đối chiếu, nên chỉ có ghi chú là chưa chấm.
    """
    result = handle_with_budget(db, email_id, model, saves, folder, trace_folder, clock=clock, breaker=breaker, **options)
    if result["answer"] is None:
        return {**result, "review": None}
    if "results" not in result:
        return {**result, "review": None, "needs_staff": [*result["needs_staff"], "Thư chưa được evaluator chấm: thư do một agent viết"]}
    email, facts = SecureShop(db, email_id).body, [describe(r) for r in result["results"]]
    reasons = why_review(result["results"], check(email, facts, result["answer"]))
    if not reasons:
        return {**result, "review": None, "needs_staff": [*result["needs_staff"], "Thư chưa được evaluator chấm: không có việc nào thuộc diện phải chấm"]}
    with Trace(email_id, trace_folder) as trace:
        trace.add("needs_review", reasons=reasons)
        outcome = Revision(reviewer, model, trace, rules, clock, breaker).run(email, facts, result["answer"])
        trace.end("reviewed")
    return {**result, "answer": outcome["letter"], "review": {"reasons": reasons, **outcome}, "needs_staff": [*result["needs_staff"], *map(hide_cards, note(outcome))]}
