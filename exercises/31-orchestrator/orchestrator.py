"""Orchestrator của bài 31: model viết danh sách việc, code giao cho các worker chạy song song, model viết thư một lần.

Danh sách việc cũng dùng để routing: email một việc thì chuyển cho một agent như cũ, không qua các worker.
Lý do chọn kiến trúc nằm trong architecture.md.
"""
import html
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Literal

import anthropic
from pydantic import BaseModel

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "30-parallel-sessions"))
from main_agent import OrderReader, StockReader, SupportReader  # noqa: E402  (thêm đường dẫn tới các bài trước, nên đứng đầu)
from comparison import GuideReaderWithNote  # noqa: E402
from reader import MAX_WORKERS, Ask, Team  # noqa: E402, F401
from agent import MAX_EMAIL_CHARS, Limits, NeedsStaff  # noqa: E402
from guardrails import DeniedLog, attack_signs, hand_over, handle_guarded  # noqa: E402
from memory import CustomerMemory  # noqa: E402
from orders import full_number  # noqa: E402
from planning import DoneWhen, Plan, Step, has_tags  # noqa: E402
from progress import hide_cards  # noqa: E402
from shop_server import SecureShop  # noqa: E402
from structured import ask_structured  # noqa: E402
from tools import find, normalize, plain  # noqa: E402
from tracing import Trace, cost  # noqa: E402

LIST_TASKS = (HERE / "list-tasks.v1.md").read_text(encoding="utf-8")
WRITE_LETTER = (HERE / "write-letter.v3.md").read_text(encoding="utf-8")
MANY_FROM = 2        # từ mấy yêu cầu thì dùng orchestrator. Số tạm, người học chốt trước khi đo ở bài 34
MAX_TASKS = 12       # giới hạn tổng số việc, nên cũng giới hạn tổng số lần giao. Nhiều hơn thì chuyển cho nhân viên
MAX_LIST_TOKENS, MAX_LETTER_TOKENS = 2000, 2000
OLD_TOOL = {"order": "get_order", "stock": "check_stock", "sale": "check_sale", "refund": "propose_refund", "fix": "none", "other": "none"}
# Câu báo cho khách, do code viết. Không có lý do kỹ thuật, vì khách không cần biết worker hết giờ hay API lỗi.
UNCHECKED = {"order": "thông tin đơn {}", "stock": "{} còn hàng hay không", "sale": "giá và khuyến mãi của {}",
             "refund": "yêu cầu trả game trong đơn {}", "fix": "cách sửa lỗi của {}"}


class Task(BaseModel):
    need: Literal["order", "stock", "sale", "refund", "fix", "other"]
    subject: str
    products: list[str]
    whole_order: bool
    quote: str
    details: str
    depends: bool


class TaskList(BaseModel):
    tasks: list[Task]


class Letter(BaseModel):
    letter: str
    note_for_staff: str


def tagged(name, text):
    return f"<{name}>\n{html.escape(text, quote=False)}\n</{name}>"


def request_count(tasks):
    """Đếm theo điều khách cần, không theo số lần tra: hỏi giá và tồn kho của cùng một game chỉ là một yêu cầu."""
    return len({("game", normalize(t.subject)) if t.need in ("stock", "sale") else n for n, t in enumerate(tasks)})


def choose_route(tasks):
    """Routing: code quyết định từ danh sách việc. Trả về (đường xử lý, lý do)."""
    if any(t.depends for t in tasks):  # phải chờ kết quả việc trước rồi mới quyết định, nên không chạy song song được
        return "one_agent", "có việc phụ thuộc vào việc khác"
    many = request_count(tasks) >= MANY_FROM
    return ("orchestrator", "nhiều yêu cầu độc lập") if many else ("one_agent", "chỉ có một yêu cầu")


def as_plan(tasks):
    """Đổi danh sách việc thành plan của bài 23, để đường một agent không phải trả tiền lập plan lần nữa."""
    def step(t):
        order = t.need in ("order", "refund")
        products = t.products if t.need == "refund" else [t.subject] if t.need in ("stock", "sale") and t.subject else []
        return Step(task=t.details, done_when=DoneWhen(tool=OLD_TOOL[t.need], order_number=t.subject or None if order else None, products=products))
    return Plan(steps=[step(t) for t in tasks])


class Run:
    """Một lần xử lý email nhiều việc. Mọi lần gọi model đều dùng chung một Limits."""

    def __init__(self, db, email_id, model, trace, limits=None, team=None):
        self.model, self.trace, self.limits, self.team = model, trace, limits or Limits(), team or Team()
        self.shop, self.usage = SecureShop(db, email_id), {}
        self.staff, self.failed_tasks, self.results = [], [], []
        DeniedLog(db, email_id)  # thêm cột còn thiếu vào database một lần, trước khi các worker cùng mở nó

    def ask(self, role, schema, system, user, max_tokens):
        """Gọi model một lần cho bước lập danh sách hoặc viết thư. Lỗi API thì chuyển cho nhân viên, chưa gọi lại (bài 32)."""
        if self.limits.spent >= self.limits.max_usd:
            raise NeedsStaff(f"hết ngân sách {self.limits.max_usd} USD, đã tiêu {self.limits.spent:.4f} USD")
        started, fields = time.monotonic(), {}
        try:
            answer, raw = ask_structured(self.model, schema, [("system", system), ("human", user)], self.limits.time_left(), max_tokens)
            self.usage = raw.usage_metadata or {}
            spent = cost(self.usage, self.limits.prices)
            self.limits.spent += spent
            fields = {"stop_reason": raw.response_metadata.get("stop_reason"), "input_tokens": self.usage.get("input_tokens", 0),
                      "output_tokens": self.usage.get("output_tokens", 0), "usd": round(spent, 6)}
        except anthropic.APIError as error:
            fields = {"error": type(error).__name__}
            raise NeedsStaff(f"API lỗi ở bước {role}: {type(error).__name__}") from error
        finally:
            self.trace.add("model", agent=role, max_tokens=max_tokens, **fields, seconds=round(time.monotonic() - started, 2))
        if answer is None:
            raise NeedsStaff(f"bước {role} không trả lời đúng cấu trúc")
        return answer

    def list_tasks(self):
        tasks = self.ask("lập danh sách", TaskList, LIST_TASKS, tagged("email", self.shop.body), MAX_LIST_TOKENS).tasks
        if not tasks:
            raise NeedsStaff("danh sách việc đang trống")
        if len(tasks) > MAX_TASKS:
            raise NeedsStaff(f"email có {len(tasks)} việc, vượt giới hạn {MAX_TASKS}")
        return tasks

    def one_agent_limits(self):
        return {"seconds": self.limits.time_left()}

    def reader(self, kind):
        worker = kind(self.model, self.team)
        worker.trace, worker.limits, worker.gate = self.trace, self.limits, SimpleNamespace(shop=self.shop)
        return worker

    def jobs(self, tasks):
        """Chia danh sách thành từng lần giao: [(worker, [số thứ tự], [(Ask, chi tiết)])]. Không vượt số lần gọi tool của worker."""
        orders, stock, jobs = [], [], []
        for n, t in enumerate(tasks):
            if t.need in ("order", "refund") and full_number(t.subject):
                orders.append((n, (Ask(full_number(t.subject), "order"), {})))
            elif t.need in ("stock", "sale") and t.subject:
                stock.append((n, (Ask(t.subject, t.need), {})))
            elif t.need == "fix" and t.subject:
                jobs.append((self.reader(SupportReader), [n], [(Ask(t.subject, "fix"), {"symptom": t.details, "already_tried": "xem symptom"})]))
        for kind, wanted in ((OrderReader, orders), (StockReader, stock)):
            worker = self.reader(kind)
            size = worker.spec["max_tool_calls"]
            for start in range(0, len(wanted), size):
                part = wanted[start:start + size]
                jobs.append((worker, [n for n, _ in part], [request for _, request in part]))
        return jobs

    def delegate(self, tasks):
        """Giao mọi việc cùng lúc. Trả về {số thứ tự: kết quả}. Team giới hạn số worker chạy cùng lúc."""
        jobs, results = self.jobs(tasks), {}
        self.trace.add("dispatch", workers=[worker.agent for worker, _, _ in jobs], tasks=[[n + 1 for n in numbers] for _, numbers, _ in jobs])
        with ThreadPoolExecutor(self.team.workers) as pool:
            for part in pool.map(self.do_job, jobs):
                results.update(part)
        return results

    def do_job(self, job):
        """Một lần giao việc. Trả về {số thứ tự: kết quả}."""
        worker, numbers, requests = job
        content, artifact = worker.look_up(requests)
        return {n: {**shown, "problem": item["problem"]} for n, shown, item in zip(numbers, json.loads(content), artifact["items"])}

    def finish(self, task, result):
        """Kết quả cuối của một việc. Danh sách việc là chuẩn: việc nào không có kết quả thì thành failed, không biến mất."""
        shown = {"need": task.need, "subject": task.subject}
        if task.need == "other":
            return {**shown, "status": "staff", "note": task.details}  # không phải worker hỏng, mà là việc chỉ nhân viên làm được
        if result is None and (not task.subject or task.need in ("order", "refund")):
            what = "mã đơn, có dạng ORD-10001" if task.need in ("order", "refund") else "tên game"
            return {**shown, "status": "need_info", "note": f"Khách chưa cho biết {what}."}
        if result is None:
            return {**shown, "status": "failed", "reason": "worker không trả kết quả"}
        if result["status"] == "failed":
            return {**shown, "status": "failed", "reason": result["problem"]}
        if task.need == "refund" and result["status"] == "found":
            return {**shown, **self.refund(task, result["content"][0])}
        return {**shown, **{k: result[k] for k in ("status", "content", "note") if k in result}}

    def refund(self, task, order):
        """Chỉ code của orchestrator tạo đề xuất, sau khi worker đã tra đơn. Mọi quy tắc về tiền và câu trích vẫn do tool kiểm tra."""
        if order["refunded_usd"] > 0:
            self.trace.add("refund", status="refused")
            return {"status": "refused", "note": order["refund_note"]}
        products = [i["name"] for i in order["items"]] if task.whole_order else task.products
        if not products:
            self.trace.add("refund", status="need_info")
            return {"status": "need_info", "note": "Khách chưa nói rõ muốn trả game nào trong đơn.", "content": [order]}
        result = self.shop.run("propose_refund", {"order_number": order["order_number"], "products": products, "pending_proposal_id": None,
                                                  "customer_quote": task.quote})
        self.trace.add("refund", status="error" if result["is_error"] else "proposed")
        if result["is_error"]:
            self.staff.append(f"Chưa tạo được đề xuất hoàn tiền cho {order['order_number']}: {result['content']}")
            return {"status": "failed", "reason": "chưa tạo được đề xuất hoàn tiền"}
        return {"status": "found", "content": [{"proposal": json.loads(result["content"]), "note": "Đã tạo đề xuất, đang chờ nhân viên duyệt."}]}

    def name_of(self, failed):
        """Tên để ghi vào thư. Ưu tiên tên trong database. Chữ do model viết chỉ được dùng khi có thật trong email."""
        subject = failed["subject"]
        if failed["need"] in ("order", "refund"):
            return full_number(subject)
        games = find(subject, self.shop.store["products"])
        if len(games) == 1:
            return games[0]["name"]
        return subject if plain(subject) in plain(self.shop.body) else "game bạn hỏi"

    def unchecked(self, failed_tasks):
        """Câu cho khách, viết từ failed_tasks, nên hai chỗ không thể nói khác nhau. Không có việc hỏng thì trả về chuỗi rỗng."""
        if not failed_tasks:
            return ""
        parts = dict.fromkeys(UNCHECKED[f["need"]].format(self.name_of(f)) for f in failed_tasks)
        return f"Shop chưa kiểm tra được: {'; '.join(parts)}. Nhân viên sẽ xem lại phần này."

    def write_letter(self, results, unchecked):
        """Model chỉ thấy việc có kết quả. Việc hỏng do code thêm vào cuối thư."""
        lines = "\n".join(json.dumps(r, ensure_ascii=False) for r in results)
        user = "\n".join([tagged("email", self.shop.body), tagged("results", lines), tagged("not_checked", unchecked or "không có")])
        answer = self.ask("viết thư", Letter, WRITE_LETTER, user, MAX_LETTER_TOKENS)
        letter = "\n\n".join(part for part in (answer.letter.strip(), unchecked) if part)
        if not answer.letter.strip() or has_tags(letter):
            raise NeedsStaff("thư trống hoặc còn thẻ")
        return answer, letter

    def orchestrate(self, tasks):
        found = self.delegate(tasks)
        results = self.results = [self.finish(task, found.get(n)) for n, task in enumerate(tasks)]
        self.trace.add("results", needs=[r["need"] for r in results], statuses=[r["status"] for r in results])
        for n, (task, r) in enumerate(zip(tasks, results), 1):
            if r["status"] == "failed":
                self.failed_tasks.append({"task": n, "need": task.need, "subject": task.subject, "reason": r["reason"]})
                self.staff.append(f"Chưa làm được việc {n}: {task.need} {task.subject}. {task.details} Lý do: {r['reason']}")
            elif r["status"] == "staff" or (task.need == "fix" and r["status"] == "not_found"):
                self.staff.append(f"Việc cần nhân viên xem: {task.need} {task.subject}. {task.details}".replace("  ", " "))
        done = [r for r in results if r["status"] != "failed"]
        if not done:  # không có gì để viết, nên không gọi model
            raise NeedsStaff("mọi việc trong email đều chưa làm được")
        answer, letter = self.write_letter(done, self.unchecked(self.failed_tasks))
        known = {normalize(self.name_of(r)) for r in done if r["need"] not in ("other", "refund", "order") and r["subject"]}
        for name in {self.name_of(f) for f in self.failed_tasks if f["need"] not in ("refund", "order")}:
            if normalize(name) not in known and normalize(name) in normalize(answer.letter):
                self.staff.append(f"Model có viết về {name} dù việc đó chưa kiểm tra được, hãy đọc kỹ thư")
        if answer.note_for_staff.strip():
            self.staff.append(f"Agent nhắn: {answer.note_for_staff.strip()}")
        return {"answer": letter, "failed_tasks": self.failed_tasks, "tasks": tasks, "results": results}


def handle_email(db, email_id, model, saves, folder, trace_folder=None, limits=None, team=None, make_run=Run, **options):
    """Lớp ngoài cùng. Trả về {"route", "answer", "needs_staff", ...}. Lỗi bất ngờ thì chuyển cho nhân viên (fail closed).

    failed_tasks: những việc chưa làm được, do code điền từ trạng thái của từng việc. Chỉ có ở đường orchestrator.
    """
    shop = SecureShop(db, email_id)
    signs = attack_signs(shop.body)
    if signs:
        return {"route": None, **hand_over(db, email_id, folder, [f"email có dấu hiệu tấn công: {s}" for s in signs], trace_folder, "input_guardrail")}
    route = None
    with Trace(email_id, trace_folder) as trace:
        run = make_run(db, email_id, model, trace, limits, team)
        try:
            if len(shop.body) > MAX_EMAIL_CHARS:
                raise NeedsStaff(f"email dài {len(shop.body)} ký tự, vượt giới hạn {MAX_EMAIL_CHARS}")
            tasks = run.list_tasks()
            route, why = choose_route(tasks)
            trace.add("route", to=route, why=why, needs=[t.need for t in tasks], requests=request_count(tasks))
            if route == "orchestrator":
                result = run.orchestrate(tasks)
                trace.end("answer", run.limits.reasons, usd=round(run.limits.spent, 6))
                notes = [hide_cards(n) for n in (*run.limits.reasons, *run.staff)]
                return {"route": route, **result, "answer": hide_cards(result["answer"]), "needs_staff": notes}
        except Exception as error:
            reason = str(error) if isinstance(error, NeedsStaff) else f"hệ thống lỗi: {type(error).__name__}"  # nội dung lỗi có thể có lời khách
            reasons = [*run.limits.reasons, reason]
            trace.end("needs_staff", reasons, usd=round(run.limits.spent, 6))
            known = [f"Đã tra được việc {n}: {r['need']} {r['subject']}: {json.dumps(r['content'], ensure_ascii=False)}"
                     for n, r in enumerate(run.results, 1) if r["status"] == "found"]  # đã trả tiền để có, nên không bắt nhân viên tra lại
            notes = [hide_cards(n) for n in (*reasons, *run.staff, *known, "Có thể đã có đề xuất hoàn tiền, hãy xem đơn trước khi trả lời")]
            return {"route": route, **hand_over(db, email_id, folder, notes), "failed_tasks": run.failed_tasks}
        trace.end("one_agent", usd=round(run.limits.spent, 6))
    # Một agent chạy tiếp với phần thời gian còn lại. Tiền của bước lập danh sách được PlanGate cộng vào giới hạn mới qua usage.
    result = handle_guarded(db, email_id, model, saves, folder, trace_folder=trace_folder, guards=[GuideReaderWithNote(), CustomerMemory()],
                            planner=lambda *_: (as_plan(tasks), run.usage), limit_options=run.one_agent_limits(), **options)
    return {"route": route, "tasks": tasks, **result}
