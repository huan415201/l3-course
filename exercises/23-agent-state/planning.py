"""Plan của agent: danh sách việc phải làm, và cửa kiểm tra trước khi cho agent kết thúc.

Model lập plan và được xin bỏ qua một việc kèm lý do. Chỉ code mới xác nhận một việc đã xong.
"""
import html
import json
import re
import sys
import time
from pathlib import Path
from typing import Literal, NotRequired

from langchain.agents.middleware import AgentMiddleware, AgentState, hook_config
from langchain.tools import tool
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

sys.path.append(str(Path(__file__).resolve().parent.parent / "22-agent-loop"))
from agent import NeedsStaff  # noqa: E402
from tools import find  # noqa: E402
from tracing import cost  # noqa: E402

from answer import read_answer  # noqa: E402
from calls import finished_calls  # noqa: E402
from structured import ask_structured  # noqa: E402

PROMPT = (Path(__file__).resolve().parent / "plan.v2.md").read_text(encoding="utf-8")
MAX_GATE_RETRIES = 1  # số lần được làm lại khi plan còn việc chưa xong
MAX_LETTER_RETRIES = 1  # số lần được viết lại khi thư có thẻ, tính riêng với số ở trên
MAX_STEPS = 8
MAX_PLAN_TOKENS = 2000  # một plan bình thường dùng vài trăm token


class DoneWhen(BaseModel):
    tool: Literal["get_order", "check_stock", "check_sale", "propose_refund", "none"]
    order_number: str | None
    products: list[str]


class Step(BaseModel):
    task: str
    done_when: DoneWhen


class Plan(BaseModel):
    steps: list[Step]


class PlanState(AgentState):
    plan: NotRequired[list[dict]]
    gate_retries: NotRequired[int]
    letter_retries: NotRequired[int]
    replans: NotRequired[int]


def make_plan(model, email, timeout):
    """Gọi model một lần để lập plan. Trả về (plan, usage)."""
    plan, raw = ask_structured(model, Plan, [("system", PROMPT), ("human", f"<email>\n{html.escape(email, quote=False)}\n</email>")],
                               timeout, MAX_PLAN_TOKENS)
    if plan is None:
        raise NeedsStaff("không lập được plan")
    return plan, raw.usage_metadata or {}


@tool
def skip_step(step_id: int, reason: str) -> str:
    """Báo rằng một việc trong danh sách không cần làm hoặc chưa làm được, kèm lý do. Nhân viên sẽ đọc lý do này.

    Dùng khi điều kiện khách đặt ra không đúng, khi phải hỏi lại khách, hoặc khi cửa hàng không làm được việc đó.
    Không dùng cho việc vẫn làm được.
    """
    return f"Đã ghi việc {step_id} là bỏ qua."


def has_tags(letter):
    """Thẻ như <email> luôn có cùng một dạng, nên code bắt được. Gặp thẻ thì thư thường lẫn cả lời không dành cho khách."""
    return re.search(r"</?[A-Za-z_]+>", letter) is not None


def digits(text):
    return re.sub(r"\D", "", text or "")


class PlanGate(AgentMiddleware):
    """Lập plan trước khi agent chạy. Khi agent định kết thúc thì đối chiếu plan với những gì đã làm thật."""

    state_schema = PlanState
    tools = [skip_step]

    def __init__(self, email, shop, model, limits, trace, planner=make_plan, replanner=None):
        super().__init__()
        self.replanner = replanner  # bài 26: viết lại những việc không thể xong theo plan cũ. None thì không lập lại plan
        self.email, self.shop, self.model, self.limits, self.trace, self.planner = email, shop, model, limits, trace, planner

    def before_agent(self, state, runtime):
        if "plan" in state:  # đang chạy tiếp từ checkpoint
            return None
        started = time.monotonic()
        plan, usage = self.planner(self.model, self.email, self.limits.time_left())
        self.limits.spent += cost(usage, self.limits.prices)
        self.limits.save()
        steps = [{"id": n, **step.model_dump()} for n, step in enumerate(plan.steps, 1)]
        self.trace.add("plan", tools=[s["done_when"]["tool"] for s in steps], usd=round(cost(usage, self.limits.prices), 6),
                       seconds=round(time.monotonic() - started, 2))
        if len(steps) > MAX_STEPS:
            raise NeedsStaff(f"email có {len(steps)} việc, vượt giới hạn {MAX_STEPS}")
        listed = "\n".join(f"{s['id']}. {html.escape(s['task'], quote=False)}" for s in steps)
        note = ("Các việc cần làm, ghi lại từ email ở trên:\n<plan>\n" + listed + "\n</plan>\n"
                "Làm hết các việc rồi mới viết thư. Việc nào không cần làm nữa hoặc phải hỏi lại khách thì gọi skip_step.")
        return {"plan": steps, "gate_retries": 0, "messages": [HumanMessage(note)]}

    def ids(self, products):
        """Tên hay mã game đều đổi thành mã, vì model có thể ghi mỗi lần một kiểu."""
        return {p["id"] for text in products for p in find(text, self.shop.store["products"])}

    def is_done(self, want, messages):
        """So done_when với kết quả thật."""
        if want["tool"] == "propose_refund":  # có side effect, nên hỏi thẳng database
            result = self.shop.run("get_order", {"order_number": f"ORD-{digits(want['order_number'])}"})
            order = {} if result["is_error"] else json.loads(result["content"])
            if not order.get("pending_proposal"):
                return False
            # Khách trả cả đơn mà không kể tên thì plan không có game nào. Khi đó đề xuất phải gồm mọi game trong đơn
            wanted = want["products"] or [item["name"] for item in order["items"]]
            return self.ids(order["pending_proposal"]["products"]) == self.ids(wanted)
        calls = [c["args"] for c, result in finished_calls(messages) if c["name"] == want["tool"] and self.answered(result)]
        if want["tool"] == "get_order":
            return any(digits(args.get("order_number")) == digits(want["order_number"]) for args in calls)
        wanted, seen = self.ids(want["products"]), [self.ids([args.get("product", "")]) for args in calls]
        return bool(seen) and (wanted <= set().union(*seen) if wanted else set() in seen)

    @staticmethod
    def answered(message):
        """Tool đã trả lời dứt khoát. "Không tìm thấy" cũng là một câu trả lời, còn lỗi hay bị chặn thì không."""
        return message.status == "success" or message.text.startswith(("Không tìm thấy đơn", "Không có sản phẩm nào khớp"))

    def statuses(self, state):
        """Trạng thái từng việc: done do code xác nhận, skipped do model xin kèm lý do, unchecked là code không kiểm tra được."""
        skipped = {c["args"].get("step_id"): c["args"].get("reason", "") for m in state["messages"]
                   for c in getattr(m, "tool_calls", []) if c["name"] == "skip_step"}
        out = []
        for step in state["plan"]:
            if step["done_when"]["tool"] == "none":
                status = "unchecked"
            elif self.is_done(step["done_when"], state["messages"]):
                status = "done"
            else:
                status = "skipped" if str(skipped.get(step["id"], "")).strip() else "pending"
            out.append({**step, "status": status, "reason": skipped.get(step["id"])})
        return out

    @hook_config(can_jump_to=["model"])
    def after_model(self, state, runtime):
        if state["messages"][-1].tool_calls:  # chưa kết thúc, còn tool phải chạy
            return None
        steps = self.statuses(state)
        self.trace.add("gate", statuses=[s["status"] for s in steps])
        missing = [s for s in steps if s["status"] == "pending"]
        if not missing:
            return self.check_letter(state)
        no_more_tries = state.get("gate_retries", 0) >= MAX_GATE_RETRIES
        if self.replanner and not state.get("replans") and (no_more_tries or any(self.unknown_product(s) for s in missing)):
            return self.replan(state, missing)
        if no_more_tries:
            self.give_up(missing)
        return {"gate_retries": state.get("gate_retries", 0) + 1, **self.ask_again(missing)}

    @staticmethod
    def give_up(missing):
        raise NeedsStaff(f"agent kết thúc khi còn việc chưa xong: {', '.join(str(s['id']) for s in missing)}",
                         for_staff="Việc chưa xong: " + "; ".join(s["task"] for s in missing))

    def ask_again(self, missing):
        listed = "\n".join(f"- Việc {s['id']} chưa xong: {html.escape(s['task'], quote=False)} (cần {s['done_when']['tool']})" for s in missing)
        return {"jump_to": "model", "messages": [HumanMessage(
            "Hệ thống kiểm tra và thấy còn việc chưa có kết quả:\n" + listed + "\nHãy làm những việc này, hoặc gọi skip_step kèm lý do. "
            "Các việc khác không cần làm lại. Sau đó viết lại toàn bộ thư cho khách.")]}

    def unknown_product(self, step):
        """Lúc lập plan chưa biết tên game, nên không lời gọi tool nào làm việc này xong được."""
        return step["done_when"]["tool"] in ("check_stock", "check_sale") and not self.ids(step["done_when"]["products"])

    def replan(self, state, missing):
        """Viết lại các việc chưa xong, tối đa một lần. Việc đã xong giữ nguyên, và không việc nào được biến mất."""
        started = time.monotonic()
        new, usage = self.replanner(self.model, self.email, missing, state["messages"], self.limits.time_left())
        self.limits.spent += cost(usage, self.limits.prices)
        self.limits.save()
        plan = [{**s, **new.get(s["id"], {})} for s in state["plan"]]
        self.trace.add("replan", changed=sorted(new), usd=round(cost(usage, self.limits.prices), 6), seconds=round(time.monotonic() - started, 2))
        updated = {**state, "plan": plan}
        saved = {"plan": plan, "replans": 1, "gate_retries": MAX_GATE_RETRIES}  # sau lần này mà vẫn thiếu thì chuyển cho nhân viên
        steps = self.statuses(updated)
        self.trace.add("gate", statuses=[s["status"] for s in steps])
        missing = [s for s in steps if s["status"] == "pending"]
        if missing and not new and state.get("gate_retries", 0) >= MAX_GATE_RETRIES:  # không đổi được gì và đã nhắc rồi
            self.give_up(missing)
        return {**saved, **(self.ask_again(missing) if missing else self.check_letter(updated) or {})}

    def check_letter(self, state):
        """Đủ việc rồi thì xem lá thư. Có thẻ thì trả lại cho model kèm lý do cụ thể, tối đa một lần."""
        letter = read_answer(state["messages"][-1].text)[0]
        if not letter:
            raise NeedsStaff("model kết thúc mà không viết thư")
        if not has_tags(letter):
            return None
        self.trace.add("letter_check", problem="tags")
        if state.get("letter_retries", 0) >= MAX_LETTER_RETRIES:
            raise NeedsStaff("thư vẫn có thẻ sau khi đã viết lại")
        return {"letter_retries": state.get("letter_retries", 0) + 1, "jump_to": "model", "messages": [HumanMessage(
            "Hệ thống kiểm tra và thấy field letter có thẻ như <email>, nên chưa gửi được. Hãy viết lại: letter bỏ mọi thẻ, bỏ câu giới thiệu "
            "lá thư, và giữ nguyên thông tin cho khách. Câu nói với nhân viên hoặc nói về các bước làm việc thì chuyển sang note_for_staff. "
            "Không cần gọi thêm tool.")]}

    def staff_notes(self, state):
        """Việc bị bỏ qua hoặc code không kiểm tra được thì nói cho nhân viên biết khi họ duyệt thư."""
        notes = []
        for s in self.statuses(state):
            if s.get("old_task"):
                notes.append(f"Plan đã đổi việc {s['id']}: từ \"{s['old_task']}\" thành \"{s['task']}\"")
            if s["status"] == "skipped":
                notes.append(f"Việc bị bỏ qua: {s['task']}. Lý do agent ghi: {s['reason']}")
            elif s["status"] == "unchecked":
                notes.append(f"Việc code không kiểm tra được: {s['task']}")
        return notes
