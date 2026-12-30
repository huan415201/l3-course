"""Subagent của bài 28. Mỗi subagent là một tool của agent chính, có context riêng, và chỉ trả về một kết quả ngắn.

Subagent dùng chung giới hạn, trace và các lớp kiểm tra với agent chính, để giao việc không trở thành cách đi vòng qua guardrail.
"""
import contextvars
import html
import json
import sys
import threading
from pathlib import Path
from typing import Literal, get_args

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain.tools import tool
from langchain_core.messages import ToolMessage
from langchain_core.tools import StructuredTool, ToolException
from langsmith.run_helpers import get_tracing_context, tracing_context

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "27-guardrails"))
from guardrails import DeniedLog, FailClosed, handle_guarded  # noqa: E402, F401  (thêm đường dẫn tới các bài trước)
from agent import CheckStopReason, OrderFromEmail, blocked  # noqa: E402
from permissions import Permissions  # noqa: E402
from secure_shop import DEFINITIONS  # noqa: E402
from tracing import TraceModel, TraceTools  # noqa: E402

GUIDES = HERE / "guides"
Game = Literal["hades", "elden-ring", "doom-eternal", "stardew-valley"]
MAX_LINES = 12  # một mục trong tài liệu dài khoảng 8 dòng
LOOK_UP_TOOLS = ("get_order", "check_stock", "check_sale")


def load(name):
    """Đọc subagent definition: phần đầu là cấu hình, phần sau là system prompt."""
    _, head, prompt = (HERE / "agents" / name).read_text(encoding="utf-8").split("---\n", 2)
    fields = dict(line.split(": ", 1) for line in head.strip().splitlines())
    return {**fields, "tools": fields["tools"].split(", "), "max_tool_calls": int(fields["max_tool_calls"]), "prompt": prompt.strip()}


def lines_of(game):
    return (GUIDES / f"{game}.md").read_text(encoding="utf-8").splitlines()


@tool
def read_guide(game: Game) -> str:
    """Đọc toàn bộ tài liệu sửa lỗi của một game. Mỗi dòng có số thứ tự ở đầu. Dùng khi khách nói game bị lỗi và muốn biết cách sửa."""
    return "\n".join(f"{n}: {line}" for n, line in enumerate(lines_of(game), 1))


class Output(AgentMiddleware):
    """Yêu cầu câu trả lời cuối của subagent đúng schema."""

    def __init__(self, schema):
        super().__init__()
        self.config = {"format": {"type": "json_schema", "schema": {**schema, "type": "object", "required": list(schema["properties"]),
                                                                     "additionalProperties": False}}}

    def wrap_model_call(self, request, handler):
        return handler(request.override(model_settings={**request.model_settings, "output_config": self.config}))


class CallCap(AgentMiddleware):
    """Giới hạn số lần gọi tool riêng của subagent, ngoài giới hạn chung của email."""

    def __init__(self, most):
        super().__init__()
        self.most, self.used, self.lock = most, 0, threading.Lock()

    def wrap_model_call(self, request, handler):
        return handler(request.override(tool_choice={"type": "none"}) if self.used >= self.most else request)

    def wrap_tool_call(self, request, handler):
        with self.lock:  # các lời gọi của cùng một lượt chạy song song
            self.used += 1
            over = self.used > self.most
        if over:
            return blocked(request.tool_call, "Chưa chạy vì đã hết lượt dùng tool của việc này.", "subagent_limit")
        return handler(request)


class SubTrace:
    """Ghi vào cùng trace, thêm tên subagent để tách được token của hai bên."""

    def __init__(self, trace, agent):
        self.trace, self.agent = trace, agent

    def add(self, type, **fields):
        self.trace.add(type, agent=self.agent, **fields)


class Subagent(AgentMiddleware):
    """Phần chung: tạo tool cho agent chính, và chạy subagent với một brief."""
    trace = limits = gate = None  # handle_saved gắn vào
    definition = schema = None

    def __init__(self, model):
        super().__init__()
        self.spec, self.model, self.briefs = load(self.definition), model, []
        delegate = StructuredTool.from_function(self.delegate, name=self.spec["name"], description=self.spec["description"], handle_tool_error=True)
        self.tools = [delegate]

    def run(self, brief, tools):
        """Trả về (kết quả, các message của subagent). NeedsStaff trong subagent cũng dừng agent chính."""
        shop, trace = self.gate.shop, SubTrace(self.trace, self.spec["name"])
        tools = [t for t in tools if t.name in self.spec["tools"]]
        agent = create_agent(self.model, tools=tools, system_prompt=self.spec["prompt"], middleware=[
            FailClosed(), DeniedLog(shop.db_path, shop.email_id), TraceTools(trace), CheckStopReason(), self.limits, OrderFromEmail(shop.body),
            TraceModel(trace, self.limits.prices), Permissions(), CallCap(self.spec["max_tool_calls"]), Output(self.schema)])
        text = "\n".join(f"{field}: {value}" for field, value in brief.items())
        self.briefs.append(brief)
        question = {"messages": [{"role": "user", "content": f"<brief>\n{html.escape(text, quote=False)}\n</brief>"}]}
        # Chạy trong context Python trống, vì nếu không LangGraph coi đây là một phần của agent chính và dùng chung cách lưu checkpoint.
        # Bị tắt giữa chừng thì subagent làm lại từ đầu. Không sao, vì nó chỉ đọc.
        # Riêng phần trace của LangSmith (bài 29) thì vẫn truyền vào, để các bước của subagent nằm đúng chỗ trong trace của agent chính.
        messages = contextvars.Context().run(self.invoke_traced, agent, question, get_tracing_context())["messages"]
        try:
            return json.loads(messages[-1].text), messages
        except ValueError:
            raise ToolException("Chưa tìm được. Hãy nói với khách là chưa kiểm tra được.") from None

    @staticmethod
    def invoke_traced(agent, question, parent):
        with tracing_context(**parent):
            return agent.invoke(question)

    def staff_notes(self, state):
        return []


class FixFinder(Subagent):
    definition = "fix-finder.md"
    schema = {"properties": {"found": {"type": "boolean"},
                             "file": {"enum": [*get_args(Game), None], "description": "Tên game đã đưa cho read_guide. found là false thì null."},
                             "first_line": {"type": ["integer", "null"]}, "last_line": {"type": ["integer", "null"]}}}

    def __init__(self, model):
        super().__init__(model)
        self.sources = []

    def delegate(self, game: str, symptom: str, already_tried: str) -> str:
        """game: tên game. symptom: lỗi khách mô tả, kể cả khi nào xảy ra và trên thiết bị nào. already_tried: những gì khách đã thử, không có thì ghi "không rõ"."""
        found, messages = self.run({"game": game, "symptom": symptom, "already_tried": already_tried}, [read_guide])
        if not found["found"]:
            self.sources.append(f"Không tìm thấy cách sửa trong tài liệu cho lỗi của {game}")
            return json.dumps({"found": False, "note": "Tài liệu không có lỗi này. Không tự nghĩ ra cách sửa."}, ensure_ascii=False)
        return self.quote(found, messages)

    def quote(self, found, messages):
        """Model chỉ chỉ chỗ, còn code chép nội dung. Chỉ nhận file mà subagent đã thật sự mở."""
        opened = {c["args"].get("game") for m in messages for c in getattr(m, "tool_calls", [])
                  if any(isinstance(r, ToolMessage) and r.tool_call_id == c["id"] and r.status == "success" for r in messages)}
        file, first, last = (found["file"] or "").removesuffix(".md"), found["first_line"], found["last_line"]
        lines = lines_of(file) if file in opened else []
        if not (first and last and 1 <= first <= last <= len(lines) and last - first < MAX_LINES and "\n".join(lines[first - 1:last]).strip()):
            self.sources.append("Subagent chỉ sai chỗ trong tài liệu, nên cách sửa không được dùng")
            raise ToolException("Kết quả tìm được không kiểm chứng được nên đã bị bỏ. Hãy nói với khách là chưa tìm được cách sửa.")
        self.sources.append(f"Cách sửa lấy từ guides/{file}.md, dòng {first}-{last}")
        return json.dumps({"found": True, "file": f"{file}.md", "lines": f"{first}-{last}", "content": "\n".join(lines[first - 1:last])}, ensure_ascii=False)

    def staff_notes(self, state):
        return list(dict.fromkeys(self.sources))


class OrderLookup(Subagent):
    """Bản thử: giao cả việc tra đơn. Agent chính không còn thấy ba tool tra cứu."""
    definition = "order-lookup.md"
    schema = {"properties": {"summary": {"type": "string"}}}

    def delegate(self, order_numbers: list[str], products: list[str], questions: str) -> str:
        """order_numbers, products: mã đơn và tên game khách viết, không có thì để trống. questions: cần biết điều gì về chúng."""
        found, _ = self.run({"order_numbers": ", ".join(order_numbers) or "không có", "products": ", ".join(products) or "không có",
                             "questions": questions}, self.shop_tools())
        return found["summary"]

    def shop_tools(self):
        shop = self.gate.shop

        def make(info):
            def call(**arguments):
                result = shop.run(info["name"], arguments)  # vẫn kiểm tra chủ đơn như MCP server
                if result["is_error"]:
                    raise ToolException(result["content"])
                return result["content"]
            return StructuredTool.from_function(call, name=info["name"], description=info["description"], args_schema=info["input_schema"],
                                                handle_tool_error=True)
        return [make(info) for info in DEFINITIONS]

    def wrap_model_call(self, request, handler):
        return handler(request.override(tools=[t for t in request.tools if t.name not in LOOK_UP_TOOLS]))


class GuideReader(AgentMiddleware):
    """Bản không có subagent: agent chính tự đọc tài liệu."""
    trace = limits = gate = None
    tools = [read_guide]

    def staff_notes(self, state):
        return []
