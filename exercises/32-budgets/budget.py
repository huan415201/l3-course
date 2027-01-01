"""Budget chung cho cả email, đọc từ budgets.json, và fallback khi chạm từng giới hạn. Bảng giải thích nằm trong budgets.md.

Bước lập danh sách, mọi worker và bước viết thư trừ vào cùng một bộ đếm. Worker không được dùng phần để dành cho bước viết thư:
hết phần của mình thì chỉ những việc chưa xong thành failed, còn thư vẫn được viết từ kết quả đã có.
"""
import copy
import json
import random
import sys
import threading
import time
from pathlib import Path

import anthropic
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import HumanMessage, ToolMessage

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "31-orchestrator"))
from orchestrator import Run, Team, handle_email  # noqa: E402  (thêm đường dẫn tới các bài trước, nên đứng đầu)
from agent import Limits, NeedsStaff, cost, temporary  # noqa: E402
from failures import API, RULES  # noqa: E402
from reader import WorkerStopped  # noqa: E402

CONFIG = json.loads((HERE / "budgets.json").read_text(encoding="utf-8"))
NAMES = {"seconds": "thời gian", "usd": "tiền", "tokens": "token", "tool_calls": "số lần gọi tool"}


def asked_to_wait(error):
    """Số giây API yêu cầu chờ, trong header retry-after. Không có, hoặc không phải số, thì trả về 0."""
    try:
        return float(error.response.headers["retry-after"])
    except (AttributeError, KeyError, ValueError):
        return 0


class Budget(Limits):
    """Limits của bài 22, thêm token, phần để dành cho bước viết thư, và việc giữ chỗ trước mỗi lần worker gọi model."""
    last_turn = ("Đã hết lượt dùng tool. Hãy báo cáo ngay từ những kết quả đã có. Mục nào chưa có kết quả tool thì ghi failed.")

    trace = None  # BudgetRun gắn vào

    def __init__(self, config=CONFIG, clock=time.monotonic, sleep=time.sleep, retries=RULES["retries_per_email"], breaker=API):
        super().__init__(seconds=config["seconds"]["total"], usd=config["usd"]["total"], clock=clock, sleep=sleep, retries=retries)
        self.breaker, self.first_retries = breaker, retries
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
        if job.asked == len(request.messages) and not self.take_retry(job.agent, "câu trả lời bị cắt", 0):
            raise WorkerStopped("câu trả lời của agent con bị cắt, không còn lượt gọi lại")  # CheckStopReason đang gọi lại cùng nội dung
        job.asked = len(request.messages)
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
            return self.call(job.agent, lambda: self.send(request, handler))
        finally:
            self.release(job, 1)

    def send(self, request, handler):
        """Gọi model đúng một lần cho worker, rồi cộng tiền và token."""
        if self.used >= self.max_tool_uses:
            request = request.override(messages=[*request.messages, HumanMessage(self.last_turn)], tool_choice={"type": "none"})
        response = handler(request.override(model_settings={**request.model_settings, "timeout": self.time_left()}))
        usage = response.result[-1].usage_metadata or {}
        with self.lock:
            self.spent += cost(usage, self.prices)
        self.add_tokens(usage)
        return response

    def call(self, step, send):
        """Nơi duy nhất được gọi lại khi API lỗi. send: hàm gọi API một lần. Hỏng ở worker thì chỉ worker đó dừng."""
        stop = WorkerStopped if self.stage == "workers" else NeedsStaff
        while True:
            allowed = self.time_left()
            if not self.breaker.allow():
                self.trace.add("breaker", agent=step, state="open")
                raise stop("API hỏng liên tiếp nên đang tạm ngừng gọi")
            result = "unknown"
            try:
                answer = send()
                result = "ok"
                return answer
            except anthropic.APIError as error:
                # Hết giờ vì email chỉ còn rất ít thời gian thì không phải lỗi của API
                cut_short = isinstance(error, anthropic.APITimeoutError) and allowed < self.config["seconds"]["one_worker"]
                result = "unknown" if cut_short else "failed" if temporary(error) else "ok"  # key sai thì API vẫn đang trả lời
                problem = type(error).__name__
                again, asked = temporary(error), asked_to_wait(error)
            finally:
                self.breaker.record(result)
            self.time_left()  # hết giờ thì lý do là hết giờ
            if not again:
                raise stop(f"API lỗi ở bước {step}: {problem}, gọi lại cũng vô ích")
            wait = max(asked, 1) + random.random()  # một chút ngẫu nhiên, để nhiều nơi không gọi lại cùng một lúc
            if self.breaker.state == "open" or not self.take_retry(step, problem, wait):
                raise stop(f"API lỗi ở bước {step}: {problem}, không được gọi lại nữa")
            self.sleep(wait)

    def take_retry(self, step, problem, wait):
        """Lấy lượt gọi lại chung của email. Hết lượt, hoặc không đủ thời gian để chờ, thì trả về False."""
        if wait >= self.time_left():
            return False
        with self.lock:
            if self.retries <= 0:
                return False
            self.retries -= 1
        self.trace.add("retry", agent=step, problem=problem, wait=round(wait, 2))
        return True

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

    def __init__(self, budget, agent):
        super().__init__()
        self.budget, self.agent, self.held, self.asked = budget, agent, 0, None  # asked: số message của lần gọi trước

    def __getattr__(self, name):
        return getattr(self.__dict__["budget"], name)

    def wrap_model_call(self, request, handler):
        return self.budget.worker_call(self, request, handler)

    def wrap_tool_call(self, request, handler):
        return self.budget.wrap_tool_call(request, handler)


class BudgetRun(Run):
    """Orchestrator của bài 31, chia thành ba giai đoạn: lập danh sách, worker, viết thư."""

    def __init__(self, *args):
        super().__init__(*args)
        self.limits.trace = self.trace

    def one_agent_limits(self):
        return {**super().one_agent_limits(), "retries": self.limits.retries}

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
        worker, part = copy.copy(job[0]), JobBudget(self.limits, job[0].spec["name"])  # một worker có thể nhận nhiều lần giao, mỗi lần giữ chỗ riêng
        worker.limits = part
        try:
            return super().do_job((worker, *job[1:]))
        except (WorkerStopped, NeedsStaff) as error:
            return {n: {"status": "failed", "problem": str(error)} for n in job[1]}
        finally:
            self.limits.release(part, part.held)

    def ask(self, role, *args):
        def send():
            self.usage = {}
            try:
                return super(BudgetRun, self).ask(role, *args)
            except NeedsStaff as error:
                raise error.__cause__ if isinstance(error.__cause__, anthropic.APIError) else error
            finally:
                self.limits.add_tokens(self.usage)
        self.limits.check()
        return self.limits.call(role, send)

    def orchestrate(self, tasks):
        try:
            return super().orchestrate(tasks)
        finally:
            self.report()

    def report(self):
        used = {"seconds": round(self.limits.clock() - self.limits.deadline + self.limits.seconds, 2), "usd": round(self.limits.spent, 6),
                "tokens": self.limits.tokens, "tool_calls": self.limits.used,
                "retries": self.limits.first_retries - self.limits.retries}
        self.trace.add("budget", used=used, hit=self.limits.hits)
        if self.failed_tasks:  # worker chỉ phải báo cáo sớm mà vẫn đủ kết quả thì không cần báo nhân viên
            self.staff += [f"Email đã chạm giới hạn {NAMES[name]}" for name in self.limits.hits if name != "tool_calls"]  # Limits đã tự ghi


def handle_with_budget(db, email_id, model, saves, folder, trace_folder=None, config=CONFIG, make_run=BudgetRun, clock=time.monotonic,
                       sleep=time.sleep, breaker=API, **options):
    """Như handle_email của bài 31. Kết quả có thêm status: complete, partial (có việc chưa làm được) hoặc needs_staff (không có thư)."""
    result = handle_email(db, email_id, model, saves, folder, trace_folder, limits=Budget(config, clock, sleep, breaker=breaker), make_run=make_run,
                          team=Team(config["seconds"]["one_worker"], clock, config["workers_at_once"]), **options)
    status = "needs_staff" if result["answer"] is None else "partial" if result.get("failed_tasks") else "complete"
    return {**result, "status": status}
