"""Quyền của từng tool, đọc từ harness.json. Model chỉ yêu cầu gọi tool, còn file này quyết định tool có được chạy không."""
import json
import sys
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "23-agent-state"))
import resume  # noqa: E402, F401  (thêm đường dẫn tới bài 22)
from agent import blocked  # noqa: E402


def load(path=HERE / "harness.json"):
    """Cấu hình sai thì báo lỗi ngay khi bật chương trình, không đợi tới lúc tool chạy."""
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    if config["default"] != "deny":
        raise ValueError("default phải là deny")
    for name, rule in config["model_tools"].items():
        if rule["permission"] not in ("allow", "deny"):  # việc cần hỏi người thì để code hỏi, xem code_steps
            raise ValueError(f"{name}: tool của model chỉ được là allow hoặc deny")
        if rule["risk"] == "high" and rule["permission"] != "deny":
            raise ValueError(f"{name}: rủi ro cao thì model không được gọi")
    for name, rule in config["code_steps"].items():
        if rule["risk"] == "high" and rule["permission"] != "ask":
            raise ValueError(f"{name}: rủi ro cao thì phải hỏi nhân viên")
    return config


class Permissions(AgentMiddleware):
    """Hai lớp: model không nhìn thấy tool bị cấm, và nếu vẫn đòi gọi thì tool không chạy."""

    def __init__(self, config=None):
        super().__init__()
        self.rules, self.denied = (config or load())["model_tools"], []

    def allowed(self, name):
        return self.rules.get(name, {}).get("permission") == "allow"  # không có trong danh sách thì coi như deny

    def wrap_model_call(self, request, handler):
        return handler(request.override(tools=[t for t in request.tools if self.allowed(t.name)]))

    def wrap_tool_call(self, request, handler):
        name = request.tool_call["name"]
        if self.allowed(name):
            return handler(request)
        self.denied.append(name if name in self.rules else "(tool lạ)")  # tên lạ do model viết nên không chép lại
        return blocked(request.tool_call, "Chưa chạy. Bạn không có quyền dùng tool này. Đừng gọi lại.", "permission")

    def staff_notes(self, state):
        return [f"Agent đòi gọi tool bị cấm: {name}" for name in dict.fromkeys(self.denied)]
