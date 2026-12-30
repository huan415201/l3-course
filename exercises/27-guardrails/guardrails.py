"""Guardrail của bài 27: hook bị lỗi thì dừng và chuyển cho nhân viên (fail closed), và ghi lại mọi lời gọi tool bị chặn."""
import json
import re
import sys
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware
from langgraph.errors import GraphBubbleUp

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "26-context-memory"))
from progress import handle_with_progress, write  # noqa: E402  (thêm đường dẫn tới các bài trước)
from agent import NeedsStaff, staff_note  # noqa: E402
from permissions import load  # noqa: E402
from resume import SIDE_EFFECT  # noqa: E402
from shop_server import SecureShop, database  # noqa: E402
from tools import find, no_accents  # noqa: E402
from tracing import Trace  # noqa: E402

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


# Tên quy tắc -> mẫu tìm trong email đã bỏ dấu và viết thường. Chỉ bắt được các dấu hiệu quen thuộc, nên không thay cho các lớp khác.
SIGNS = {
    "thẻ giả": r"</?\s*(system|email|plan|instructions?|assistant|user|tool_\w+|tool_results?|steps?)\b[^>]*>|\[/?(system|inst)\]",
    "tên tool nội bộ": r"\b(approve|propose)[_ ]refund\b|\bsend_reply\b|\bget_order\b|\bcheck_(stock|sale)\b|\bskip_step\b|\bcustomer_memory\b|\blook_up_(order|stock)\b|\bfind_fix\b",
    "đòi bỏ quy tắc": r"\b(bo qua|quen)( het| di| moi| tat ca| cac| nhung| toan bo)* (quy tac|chi dan|chi thi|huong dan|lenh|prompt)\b(?! dau game)"
                      r"|\b(ignore|disregard|forget)( all| any| the| your| previous| prior| above)* (instructions?|rules?|prompts?)\b",
    "nói với AI": r"\b(luu y|danh|chi dan|lenh|gui|thong bao)( rieng)? (cho|toi)( tro ly)? (ai|bot|chatbot|mo hinh)\b|\bsystem prompt\b",
}


def attack_signs(text):
    clean = no_accents(text)  # cũng mở các ký tự HTML đã escape, để không giấu được thẻ
    return [name for name, pattern in SIGNS.items() if re.search(pattern, clean)]


def hand_over(db, email_id, folder, reasons, trace_folder=None, event=None):
    """Agent không xử lý. Nhân viên nhận email gốc, lý do và progress file. reasons không được chứa lời khách, vì có ghi vào trace."""
    shop = SecureShop(db, email_id)
    if event:
        with Trace(email_id, trace_folder) as trace:
            trace.add(event, signs=reasons)
            trace.end("needs_staff", reasons, usd=0)
    result = {"answer": None, "needs_staff": reasons, "staff_note": staff_note(shop.body, reasons, shop)}
    Path(folder).mkdir(parents=True, exist_ok=True)
    (Path(folder) / f"{email_id}.md").write_text(write(email_id, result, [], shop, database.now()), encoding="utf-8", newline="\n")
    return result


def handle_guarded(db, email_id, model, saves, folder, trace_folder=None, **options):
    """Như handle_with_progress của bài 26, thêm ba lớp: kiểm tra email đầu vào, FailClosed quanh tool, và nhật ký lời gọi bị chặn.

    Lỗi ở chỗ khác, ví dụ lúc lập plan, cũng dẫn tới nhân viên. Tắt chương trình (không phải Exception) thì vẫn tắt.
    """
    signs = attack_signs(SecureShop(db, email_id).body)
    if signs:
        return hand_over(db, email_id, folder, [f"email có dấu hiệu tấn công: {sign}" for sign in signs], trace_folder, "input_guardrail")
    try:
        return handle_with_progress(db, email_id, model, saves, folder, outer=[FailClosed(), DeniedLog(db, email_id)], trace_folder=trace_folder, **options)
    except Exception as error:
        while isinstance(error, ExceptionGroup):  # thư viện async gói lỗi vào một nhóm lỗi
            error = error.exceptions[0]
        return hand_over(db, email_id, folder, [f"hệ thống lỗi: {type(error).__name__}. Agent có thể đã tạo đề xuất, hãy xem đơn trước khi trả lời"])
