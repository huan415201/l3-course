"""Agent chính của bản nhiều agent: ba agent con, và phần chữ gọi đúng tên các tool mà agent chính đang có.

Bản một agent vẫn dùng system.v1.md của bài 18 và tools.v6.json của bài 19, nên hai bản so được với nhau.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path += [str(HERE), *(str(HERE / name) for name in ("orders", "stock", "support"))]
from reader import Team  # noqa: E402  (thêm đường dẫn tới các bài trước, nên đứng đầu)
from langchain.agents.middleware import AgentMiddleware  # noqa: E402
from langchain_core.messages import SystemMessage, ToolMessage  # noqa: E402
from orders import OrderReader  # noqa: E402
from stock import StockReader  # noqa: E402
from support import SupportReader  # noqa: E402

SYSTEM = (HERE / "main-system.v2.md").read_text(encoding="utf-8")
REFUND = json.loads((HERE / "propose-refund.v7.json").read_text(encoding="utf-8"))
NEW_NAMES = {"get_order": "look_up_order", "check_stock": "look_up_stock", "check_sale": "look_up_stock"}


def rename(text):
    return re.sub(r"\b(get_order|check_stock|check_sale)\b", lambda m: NEW_NAMES[m[1]], text)


class MainTexts(AgentMiddleware):
    """Thay system prompt và mô tả propose_refund bằng phiên bản mới, và đổi tên tool trong các câu do code viết."""
    trace = limits = gate = None  # handle_saved gắn vào

    def wrap_model_call(self, request, handler):
        tools = [t.model_copy(update={"description": REFUND["description"], "args_schema": REFUND["input_schema"]})
                 if t.name == "propose_refund" else t for t in request.tools]
        # Câu nhắc của PlanGate được lưu với tên cũ. Không đổi message đầu tiên, vì đó là email của khách.
        messages = [m.model_copy(update={"content": rename(m.content)}) if n and m.type == "human" and isinstance(m.content, str) else m
                    for n, m in enumerate(request.messages)]
        return handler(request.override(system_message=SystemMessage(SYSTEM), tools=tools, messages=messages))

    def wrap_tool_call(self, request, handler):
        result = handler(request)
        if isinstance(result, ToolMessage) and result.name == "propose_refund" and result.status == "error":
            return result.model_copy(update={"content": rename(result.text)})
        return result

    def staff_notes(self, state):
        return []


def main_guards(model, team=None):
    """Các lớp cần thêm cho bản nhiều agent. Ba agent con dùng chung một Team, nên giới hạn 3 agent cùng lúc tính cho cả ba."""
    team = team or Team()
    return [MainTexts(), *(kind(model, team) for kind in (OrderReader, StockReader, SupportReader))]
