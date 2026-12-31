"""Budget chung cho cả email, đọc từ budgets.json, và fallback khi chạm từng giới hạn. Bảng giải thích nằm trong budgets.md.

Bước lập danh sách, mọi worker và bước viết thư trừ vào cùng một bộ đếm. Worker không được dùng phần để dành cho bước viết thư:
hết phần của mình thì chỉ những việc chưa xong thành failed, còn thư vẫn được viết từ kết quả đã có.
"""
import copy
import json
import sys
import threading
import time
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import HumanMessage, ToolMessage

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "31-orchestrator"))
from orchestrator import Run, Team, handle_email  # noqa: E402  (thêm đường dẫn tới các bài trước, nên đứng đầu)
from agent import Limits, NeedsStaff  # noqa: E402
from reader import WorkerStopped  # noqa: E402

CONFIG = json.loads((HERE / "budgets.json").read_text(encoding="utf-8"))
NAMES = {"seconds": "thời gian", "usd": "tiền", "tokens": "token", "tool_calls": "số lần gọi tool"}


class Budget(Limits):
    """Limits của bài 22, thêm token, phần để dành cho bước viết thư, và việc giữ chỗ trước mỗi lần worker gọi model."""
    last_turn = ("Đã hết lượt dùng tool. Hãy báo cáo ngay từ những kết quả đã có. Mục nào chưa có kết quả tool thì ghi failed.")

    def __init__(self, config=CONFIG, clock=time.monotonic, sleep=time.sleep):
        super().__init__(seconds=config["seconds"]["total"], usd=config["usd"]["total"], clock=clock, sleep=sleep)
        self.config, self.max_tool_uses = config, config["tool_calls"]["total"]
        self.tokens, self.held, self.hits = 0, 0, []  # held: số lần gọi model đang được giữ chỗ, chưa biết tốn bao nhiêu
        self.stage, self.changed = "open", threading.Condition()

    def keep(self, name):
        """Phần không được dùng ở bước hiện tại. Chỉ bước viết thư mới được dùng hết."""
        return 0 if self.stage == "open" else self.config[name]["keep_for_letter"]

    def stop(self, name):
        """Ghi lại giới hạn nào bị chạm, rồi dừng. Đang ở worker thì chỉ worker dừng, còn email vẫn làm tiếp."""
        self.hit(name)
        raise (WorkerStopped if self.stage == "workers" else NeedsStaff)(f"hết budget {NAMES[name]}")

    def time_left(self):
        left = self.deadline - self.keep("seconds") - self.clock()
        if left <= 0:
            self.stop("seconds")
        return left

    def over(self, calls):
        """Giới hạn nào không còn đủ nếu có thêm từng này lần gọi model của worker. Đủ hết thì trả về None."""
        for name, used in (("usd", self.spent), ("tokens", self.tokens)):
            if used + calls * self.config[name]["one_worker_call"] * (self.stage == "workers") >= self.config[name]["total"] - self.keep(name):
                return name
        return None

    def check(self):
        self.time_left()
        if name := self.over(0):
            self.stop(name)

    def add_tokens(self, usage):
        with self.changed:
            self.tokens += usage.get("input_tokens", 0) + usage.get("output_tokens", 0)

    def hit(self, name):
        with self.changed:
            if name not in self.hits:
                self.hits.append(name)

    def worker_call(self, job, request, handler):
        """Một lần gọi model của worker. Lần nào còn được gọi tool thì phải giữ đủ hai chỗ: cho chính nó, và cho lần báo cáo sau đó.

        Nhờ vậy không có chuyện trả tiền tra cứu xong rồi hết tiền báo cáo. Giữ chỗ trước, vì nhiều worker cùng thấy "còn tiền" thì sẽ
        cùng tiêu quá mức. Đang có kết quả mà không đủ hai chỗ thì phải báo cáo ngay. Chưa có gì thì chờ worker khác trả chỗ.
        """
        with self.changed:
            while name := self.over(self.held + 2 - job.held):
                if job.held and any(isinstance(m, ToolMessage) for m in request.messages):
                    self.hit(name)
                    request = request.override(messages=[*request.messages, HumanMessage(self.last_turn)], tool_choice={"type": "none"})
                    break
                if self.held == job.held:  # không còn ai trả lại chỗ, nên chờ cũng vô ích
                    self.stop(name)
                self.changed.wait(self.time_left())
            else:
                self.held, job.held = self.held + 2 - job.held, 2
        try:
            response = self.wrap_model_call(request, handler)
            self.add_tokens(response.result[-1].usage_metadata or {})
            return response
        finally:
            self.release(job, 1)

    def release(self, job, places):
        with self.changed:
            self.held, job.held = self.held - places, job.held - places
            self.changed.notify_all()

    def wrap_tool_call(self, request, handler):
        result = super().wrap_tool_call(request, handler)
        if self.used >= self.max_tool_uses:  # từ đây không worker nào được gọi tool nữa
            self.hit("tool_calls")
        return result


class JobBudget(AgentMiddleware):
    """Phần của một lần giao việc trong budget chung. held: số chỗ lần giao này đang giữ. Mọi thứ khác lấy từ budget chung."""

    def __init__(self, budget):
        super().__init__()
        self.budget, self.held = budget, 0

    def __getattr__(self, name):
        return getattr(self.__dict__["budget"], name)

    def wrap_model_call(self, request, handler):
        return self.budget.worker_call(self, request, handler)

    def wrap_tool_call(self, request, handler):
        return self.budget.wrap_tool_call(request, handler)


class BudgetRun(Run):
    """Orchestrator của bài 31, chia thành ba giai đoạn: lập danh sách, worker, viết thư."""

    def at(self, stage, work, *args):
        self.limits.stage = stage
        try:
            return work(*args)
        finally:
            self.limits.stage = "open"

    def list_tasks(self):
        try:
            return self.at("list", super().list_tasks)
        except NeedsStaff:
            self.report()
            raise

    def delegate(self, tasks):
        return self.at("workers", super().delegate, tasks)

    def do_job(self, job):
        """Hết budget trước khi worker kịp bắt đầu, hoặc đang chờ tới lượt, thì việc của lần giao đó thành failed."""
        worker, part = copy.copy(job[0]), JobBudget(self.limits)  # một worker có thể nhận nhiều lần giao, mỗi lần giữ chỗ riêng
        worker.limits = part
        try:
            return super().do_job((worker, *job[1:]))
        except (WorkerStopped, NeedsStaff) as error:
            return {n: {"status": "failed", "problem": str(error)} for n in job[1]}
        finally:
            self.limits.release(part, part.held)

    def ask(self, *args):
        self.usage = {}
        self.limits.check()
        try:
            return super().ask(*args)
        except NeedsStaff:
            self.limits.time_left()  # model bị ngắt vì hết giờ thì ghi đúng lý do là hết giờ
            raise
        finally:
            self.limits.add_tokens(self.usage)

    def orchestrate(self, tasks):
        try:
            return super().orchestrate(tasks)
        finally:
            self.report()

    def report(self):
        used = {"seconds": round(self.limits.clock() - self.limits.deadline + self.limits.seconds, 2), "usd": round(self.limits.spent, 6),
                "tokens": self.limits.tokens, "tool_calls": self.limits.used}
        self.trace.add("budget", used=used, hit=self.limits.hits)
        self.staff += [f"Email đã chạm giới hạn {NAMES[name]}" for name in self.limits.hits if name != "tool_calls"]  # Limits đã tự ghi giới hạn gọi tool


def handle_with_budget(db, email_id, model, saves, folder, trace_folder=None, config=CONFIG, make_run=BudgetRun, clock=time.monotonic, **options):
    """Như handle_email của bài 31. Kết quả có thêm status: complete, partial (có việc chưa làm được) hoặc needs_staff (không có thư)."""
    result = handle_email(db, email_id, model, saves, folder, trace_folder, limits=Budget(config, clock), make_run=make_run,
                          team=Team(config["seconds"]["one_worker"], clock, config["workers_at_once"]), **options)
    status = "needs_staff" if result["answer"] is None else "partial" if result.get("failed_tasks") else "complete"
    return {**result, "status": status}
