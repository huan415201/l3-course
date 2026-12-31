"""Phần nền chung của ba agent con chỉ đọc. Mỗi agent con là một lớp kế thừa Reader, nằm trong thư mục của một session.

Lớp con chỉ cần: file định nghĩa (definition), tên trong log (agent), và hàm delegate gọi self.look_up.
Các giới hạn nằm hết ở đây, nên không agent con nào tự bỏ được.
"""
import contextvars
import html
import json
import sys
import threading
import time
from pathlib import Path

import anthropic
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.tools import StructuredTool, ToolException
from langsmith.run_helpers import get_tracing_context
from pydantic import ValidationError

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "28-subagents"))
from subagents import CallCap, DeniedLog, FailClosed, Output, Subagent, SubTrace, load  # noqa: E402  (thêm đường dẫn tới các bài trước)
from agent import CheckStopReason, NeedsStaff, OrderFromEmail  # noqa: E402
from permissions import Permissions  # noqa: E402
from secure_shop import DEFINITIONS, SecureShop  # noqa: E402
from tools import normalize  # noqa: E402
from tracing import TraceModel, TraceTools  # noqa: E402

from contract import READS_DOCUMENT, TOOL_FOR, Ask, EvidenceLog, Report, accept, cited, failed  # noqa: E402, F401

MAX_WORKERS = 3       # số agent con chạy cùng lúc cho một email
WORKER_SECONDS = 8    # cho mỗi lần giao việc. Người học chọn
MAX_FAILURES = 2      # hỏng lần đầu thì được giao lại một lần
RULES = (HERE / "report-rules.md").read_text(encoding="utf-8")
NOT_FOUND = {"order": "Không tìm thấy đơn này của khách. Đừng thử mã khác. Hãy nhờ khách kiểm tra lại mã đơn.",
             "stock": "Không có sản phẩm nào khớp. Hãy hỏi lại khách tên hoặc mã sản phẩm.",
             "sale": "Không có sản phẩm nào khớp. Hãy hỏi lại khách tên hoặc mã sản phẩm.",
             "fix": "Tài liệu không có lỗi này. Không tự nghĩ ra cách sửa."}


class WorkerStopped(Exception):
    """Một agent con dừng, nhưng email vẫn làm tiếp được. Các mục của nó thành failed."""


class WorkerClock(AgentMiddleware):
    """Đặt trong Limits: thời gian cho một lần gọi model là số nhỏ hơn giữa phần còn lại của email và của agent con."""

    def __init__(self, seconds, clock):
        super().__init__()
        self.clock, self.deadline = clock, clock() + seconds

    def wrap_model_call(self, request, handler):
        left = self.deadline - self.clock()
        if left <= 0:
            raise WorkerStopped("agent con hết giờ")
        timeout = min(left, request.model_settings.get("timeout", left))
        try:
            return handler(request.override(model_settings={**request.model_settings, "timeout": timeout}))
        except anthropic.APITimeoutError as error:  # nếu hết giờ riêng thì dừng luôn, không để Limits chờ rồi gọi lại
            if self.deadline - self.clock() <= 0:
                raise WorkerStopped("agent con hết giờ") from error
            raise


class WorkerErrors(AgentMiddleware):
    """Model của agent con từ chối hoặc bị cắt thì chỉ hỏng việc đó. Hết giờ hay hết tiền của cả email thì vẫn dừng tất cả."""

    def __init__(self, limits):
        super().__init__()
        self.limits = limits

    def wrap_model_call(self, request, handler):
        try:
            return handler(request)
        except NeedsStaff as error:
            self.limits.time_left()
            if self.limits.spent >= self.limits.max_usd:
                raise
            raise WorkerStopped("model của agent con không trả lời được") from error


class Team:
    """Dùng chung cho mọi agent con của một email: giới hạn số agent chạy cùng lúc và số lần hỏng của mỗi mục.

    Đếm lần hỏng, không đếm lần giao: ba lỗi khác nhau của một game đều được tra. Không phân biệt theo lời mô tả lỗi,
    vì khi giao lại agent chính viết rõ hơn, và mỗi cách viết mới sẽ được tính là một việc mới.
    """

    def __init__(self, seconds=WORKER_SECONDS, clock=time.monotonic, workers=MAX_WORKERS):
        self.seconds, self.clock, self.workers = seconds, clock, workers
        self.slots, self.lock, self.failures = threading.BoundedSemaphore(workers), threading.Lock(), {}

    def can_start(self, ask):
        return self.failures.get((normalize(ask.subject), ask.need), 0) < MAX_FAILURES

    def failed(self, ask):
        key = (normalize(ask.subject), ask.need)
        with self.lock:
            self.failures[key] = self.failures.get(key, 0) + 1


def read_definition(path):
    """Agent con chỉ được có tool đọc. Nhờ vậy nó không ghi dữ liệu và không giao việc tiếp được (chỉ có một tầng)."""
    spec = load(Path(path).resolve())
    extra = set(spec["tools"]) - set(TOOL_FOR.values())
    if extra:
        raise ValueError(f"{spec['name']}: agent con không được dùng {', '.join(sorted(extra))}")
    return spec


class Reader(AgentMiddleware):
    trace = limits = gate = None  # handle_saved gắn vào
    definition = None  # đường dẫn tới file định nghĩa
    agent = None       # tên trong evidence log

    def __init__(self, model, team):
        super().__init__()
        self.spec, self.model, self.team = read_definition(self.definition), model, team
        self.tools = [StructuredTool.from_function(self.delegate, name=self.spec["name"], description=self.spec["description"],
                                                   handle_tool_error=True, response_format="content_and_artifact")]

    def wrap_model_call(self, request, handler):
        """Agent chính không còn thấy các tool đã giao cho agent con, nên không tự tra."""
        return handler(request.override(tools=[t for t in request.tools if t.name not in self.spec["tools"]]))

    def delegate(self, **fields):
        """Lớp con viết: đổi các field agent chính gửi thành danh sách (Ask, chi tiết thêm) rồi gọi self.look_up."""
        raise NotImplementedError

    def sources(self, shop):
        """Các tool đọc, dạng {tên: (schema, mô tả, hàm)}. Hàm trả về (nội dung, có lỗi không). Lớp con được thêm tool khác."""
        def make(name):
            def call(**arguments):
                result = shop.run(name, arguments)  # vẫn kiểm tra chủ đơn như MCP server
                return result["content"], result["is_error"]
            return call
        return {d["name"]: (d["input_schema"], d["description"], make(d["name"])) for d in DEFINITIONS}

    def look_up(self, requests):
        """requests: [(Ask, {chi tiết})]. Trả về (nội dung cho agent chính, artifact cho các bước kiểm tra)."""
        if not requests:
            raise ToolException("Chưa giao việc nào vì danh sách đang trống.")
        asked = {n: ask for n, (ask, _) in enumerate(requests, 1)}
        allowed = {n: ask for n, ask in asked.items() if self.team.can_start(ask)}
        log = EvidenceLog()
        results = {n: failed(n, "đã giao đủ số lần cho phép") for n in asked}
        if allowed:
            for result in self.run(allowed, {n: requests[n - 1][1] for n in allowed}, log):
                results[result["item"]] = result
                if result["status"] == "failed":
                    self.team.failed(asked[result["item"]])
        items = [{"subject": ask.subject, "need": ask.need, "symptom": requests[n - 1][1].get("symptom", ""),
                  "status": results[n]["status"], "problem": results[n]["problem"]} for n, ask in asked.items()]
        self.trace.add("delegation", agent=self.spec["name"], needs=[i["need"] for i in items], statuses=[i["status"] for i in items],
                       problems=[i["problem"] for i in items if i["problem"]])
        content = [self.show(ask, results[n]) for n, ask in asked.items()]
        return json.dumps(content, ensure_ascii=False), {"evidence": cited(results.values(), log), "items": items}

    def run(self, asked, details, log):
        while not self.team.slots.acquire(timeout=self.limits.time_left()):  # hết giờ của email thì time_left dừng tất cả
            pass
        try:
            return accept(self.ask_worker(asked, details, log), asked, self.agent, log, self.gate.shop.store["products"])
        except WorkerStopped as error:
            return [failed(n, str(error)) for n in asked]
        except (ValueError, ValidationError):  # báo cáo không đúng schema
            return [failed(n, "báo cáo không đúng dạng") for n in asked]
        finally:
            self.team.slots.release()

    def ask_worker(self, asked, details, log):
        shop = SecureShop(self.gate.shop.db_path, self.gate.shop.email_id)  # riêng cho mỗi lần chạy, vì Shop không dùng chung giữa các luồng được
        trace = SubTrace(self.trace, self.spec["name"])
        worker = create_agent(self.model, tools=self.worker_tools(shop, log), system_prompt=f"{self.spec['prompt']}\n\n{RULES}", middleware=[
            FailClosed(), DeniedLog(shop.db_path, shop.email_id), TraceTools(trace), WorkerErrors(self.limits), CheckStopReason(),
            CallCap(self.spec["max_tool_calls"]), self.limits,  # CallCap đứng trước, để lời gọi bị limits chặn vẫn tính vào lượt của worker (bài 31)
            OrderFromEmail(shop.body), WorkerClock(self.team.seconds, self.team.clock), TraceModel(trace, self.limits.prices), Permissions(),
            Output(Report.model_json_schema())])
        lines = [json.dumps({"item": n, "need": ask.need, "subject": ask.subject, **details[n]}, ensure_ascii=False) for n, ask in asked.items()]
        question = {"messages": [{"role": "user", "content": "<brief>\n" + html.escape("\n".join(lines), quote=False) + "\n</brief>"}]}
        # Chạy trong context Python trống, vì nếu không LangGraph coi đây là một phần của agent chính. Lý do đầy đủ ở bài 28.
        state = contextvars.Context().run(Subagent.invoke_traced, worker, question, get_tracing_context())
        return Report.model_validate_json(state["messages"][-1].text)

    def worker_tools(self, shop, log):
        """Mỗi lời gọi được ghi vào evidence log trước, rồi agent con mới thấy kết quả kèm mã."""
        def make(name, schema, description, function):
            def call(**arguments):
                content, is_error = function(**arguments)
                call_id = log.add(self.agent, name, arguments, content, is_error)
                if name in READS_DOCUMENT and not is_error:
                    content = "\n".join(f"{n}: {line}" for n, line in enumerate(content.splitlines(), 1))
                if is_error:
                    raise ToolException(f"[{call_id}]\n{content}")
                return f"[{call_id}]\n{content}"
            return StructuredTool.from_function(call, name=name, description=description, args_schema=schema, handle_tool_error=True)
        return [make(name, *source) for name, source in self.sources(shop).items() if name in self.spec["tools"]]

    def show(self, ask, result):
        """Điều agent chính nhìn thấy. Chỉ có chữ của agent chính, của tool và của code, không có chữ của agent con."""
        shown = {"subject": ask.subject, "need": ask.need, "status": result["status"]}
        if result["status"] == "found":
            return {**shown, "content": [parsed(s["content"]) for s in result["sources"]]}
        if result["status"] == "not_found":
            return {**shown, "note": NOT_FOUND[ask.need]}
        again = "Được giao lại một lần, hãy ghi rõ hơn." if self.team.can_start(ask) else "Đừng giao lại."
        return {**shown, "note": f"Chưa tra được: {result['problem']}. {again} Nếu vẫn chưa có kết quả thì nói với khách là chưa kiểm tra được và nhân viên sẽ xem."}

    def staff_notes(self, state):
        """Đọc từ các message đã lưu, nên bật lại chương trình thì ghi chú vẫn còn. Mỗi mục chỉ tính lần cuối.

        Hai lỗi khác nhau của một game là hai mục. Lần giao lại có mô tả khác thì ghi chú cũ vẫn còn, để thừa còn hơn mất.
        """
        last = {}
        for m in state["messages"]:
            if getattr(m, "name", None) == self.spec["name"]:
                for i in (getattr(m, "artifact", None) or {}).get("items", []):
                    last[normalize(i["subject"]), i["need"], normalize(i.get("symptom", ""))] = i
        return [f"Agent con chưa tra được {i['need']} của {i['subject']}{' (' + i['symptom'] + ')' if i.get('symptom') else ''}: {i['problem']}"
                for i in last.values() if i["status"] == "failed"]


def parsed(text):
    try:
        return json.loads(text)
    except ValueError:
        return text
