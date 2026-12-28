"""Guardrail của bài 27. Hook bị lỗi thì tool không chạy, agent dừng và email được chuyển cho nhân viên (fail closed)."""
import sys
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware
from langgraph.errors import GraphBubbleUp

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "26-context-memory"))
from progress import handle_with_progress  # noqa: E402  (thêm đường dẫn tới các bài trước)
from agent import NeedsStaff  # noqa: E402
from resume import SIDE_EFFECT  # noqa: E402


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


def handle_guarded(*args, **options):
    """Như handle_with_progress của bài 26, thêm FailClosed."""
    return handle_with_progress(*args, outer=[FailClosed()], **options)
