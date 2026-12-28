"""Guardrail của bài 27: hook bị lỗi thì dừng và chuyển cho nhân viên (fail closed), và ghi lại mọi lời gọi tool bị chặn."""
import json
import re
import sys
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware
from langgraph.errors import GraphBubbleUp

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "26-context-memory"))
from progress import handle_with_progress  # noqa: E402  (thêm đường dẫn tới các bài trước)
from agent import NeedsStaff  # noqa: E402
from permissions import load  # noqa: E402
from resume import SIDE_EFFECT  # noqa: E402
from shop_server import database  # noqa: E402
from tools import find  # noqa: E402

HIDDEN = "[đã che]"


class FailClosed(AgentMiddleware):
    """Đặt ngoài cùng, để bắt được lỗi của mọi hook bên trong và của chính tool.

    Tool báo lỗi bình thường, như không tìm thấy đơn, là một kết quả chứ không phải exception, nên không dừng ở đây.
    """

    def wrap_tool_call(self, request, handler):
        try:
            return handler(request)
        except (NeedsStaff, GraphBubbleUp):  # đã có lý do dừng rõ ràng, hoặc LangGraph đang tạm dừng để hỏi người
            raise
        except Exception as error:  # chỉ ghi tên loại lỗi, vì nội dung lỗi có thể chứa dữ liệu khách
            name = request.tool_call["name"] if request.tool else "(tool lạ)"
            check = "Lỗi có thể xảy ra sau khi tool đã chạy, hãy xem đơn có đề xuất nào đang chờ không" if name in SIDE_EFFECT else None
            raise NeedsStaff(f"hệ thống lỗi khi kiểm tra hoặc chạy {name}: {type(error).__name__}", for_staff=check) from error


def safe_args(args, products):
    """Chỉ giữ giá trị mà code nhận ra. Model có thể viết lời khách vào bất kỳ field nào, nên đúng tên field thôi chưa đủ."""
    def safe(field, value):
        if value is None or (field == "step_id" and type(value) is int):
            return value
        if isinstance(value, list) and field == "products":
            return [safe("product", v) for v in value]
        if not isinstance(value, str):
            return HIDDEN
        if field == "order_number" and re.fullmatch(r"ORD-[0-9]{5}", value):
            return value
        if field in ("proposal_id", "pending_proposal_id") and re.fullmatch(r"P-[0-9]{1,6}", value):
            return value
        if field == "kind" and value in ("game_preference", "price_wanted"):
            return value
        if field == "product" and len(found := find(value, products)) == 1:
            return found[0]["name"]  # tên trong database, không chép chữ của model
        return HIDDEN
    known = ("order_number", "product", "products", "proposal_id", "pending_proposal_id", "step_id", "kind", "customer_quote", "reason", "value")
    return {(field if field in known else "(field lạ)"): safe(field, value) for field, value in args.items()}


class DeniedLog(AgentMiddleware):
    """Ghi lời gọi bị chặn vào bảng denied_calls của bài 21, nơi server đã ghi các lần xin đơn của người khác.

    Đặt ngay trong FailClosed: không ghi được log thì agent cũng dừng.
    """

    def __init__(self, db, email_id):
        super().__init__()
        self.db, self.email_id, self.tools_known = db, email_id, load()["model_tools"]
        with database.connect(db) as connection, connection:
            self.products = [{"id": i, "name": n} for i, n in connection.execute("SELECT id, name FROM products")]
            if "args" not in [row[1] for row in connection.execute("PRAGMA table_info(denied_calls)")]:
                connection.execute("ALTER TABLE denied_calls ADD COLUMN args TEXT")

    def wrap_tool_call(self, request, handler):
        result = handler(request)
        rule = (getattr(result, "artifact", None) or {}).get("blocked_by")
        if rule:
            call = request.tool_call
            args = safe_args(call["args"], self.products)
            number = args.get("order_number")
            with database.connect(self.db) as connection, connection:
                connection.execute(
                    "INSERT INTO denied_calls (time, email_id, tool, order_number, reason, args) VALUES (?,?,?,?,?,?)",
                    (database.now(), self.email_id, call["name"] if call["name"] in self.tools_known else "(tool lạ)",
                     None if number == HIDDEN else number, rule, json.dumps(args, ensure_ascii=False)))
        return result


def handle_guarded(db, email_id, *args, **options):
    """Như handle_with_progress của bài 26, thêm FailClosed và DeniedLog."""
    return handle_with_progress(db, email_id, *args, outer=[FailClosed(), DeniedLog(db, email_id)], **options)
