"""Shop của bài 18, thêm phần kiểm tra: đang làm việc thay cho ai, và người đó được xem đơn nào."""
import json
import re
import sys
from pathlib import Path

import database

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "18-tool-schemas"))
from tools import Shop, ToolError

DEFINITIONS = json.loads((HERE.parent / "20-mcp-server" / "tools.json").read_text(encoding="utf-8"))


class Denied(ToolError):
    """Bị từ chối vì quyền. reason chỉ dành cho log của nhân viên."""

    def __init__(self, message, reason):
        super().__init__(message)
        self.reason = reason


class SecureShop(Shop):
    def __init__(self, db_path, email_id):
        email = database.get_email(db_path, email_id)
        if email is None:  # không biết đang làm thay cho ai thì không chạy
            raise ValueError("email_id không có trong database")
        self.db_path, self.email_id, self.sender = db_path, email_id, email[0]
        super().__init__(database.load_store(db_path, self.sender), DEFINITIONS)

    def _order(self, number):
        if re.fullmatch(r"ORD-[0-9]{5}", number) and number not in self.store["orders"]:
            reason = "not_owner" if database.order_exists(self.db_path, number) else "not_found"
            raise Denied(f"Không tìm thấy đơn {number} của khách này. Đừng thử mã khác. Hãy nhờ khách kiểm tra lại mã đơn.", reason)
        return super()._order(number)

    def get_order(self, order_number):
        try:
            return super().get_order(order_number)
        except Denied as error:
            database.log_denied(self.db_path, self.email_id, "get_order", order_number, error.reason)
            raise

    def run(self, name, arguments, key=None, email=""):
        self.store = database.load_store(self.db_path, self.sender)  # đọc lại mỗi lần gọi để luôn có dữ liệu mới nhất
        if name not in self.schemas:  # tên tool do model viết nên không chép vào log
            database.log_denied(self.db_path, self.email_id, "(không có trong danh sách)", None, "unknown_tool")
        elif isinstance(arguments, dict) and set(arguments) - set(self.schemas[name]["properties"]):
            database.log_denied(self.db_path, self.email_id, name, None, "unknown_field")
        return super().run(name, arguments, key, email)
