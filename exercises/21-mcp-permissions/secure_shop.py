"""Shop của bài 18, thêm phần kiểm tra: đang làm việc thay cho ai, và người đó được xem đơn nào."""
import hashlib
import json
import re
import sys
from pathlib import Path

import database

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "18-tool-schemas"))
from tools import Shop, ToolError

TOOLS = ("get_order", "check_stock", "check_sale", "propose_refund")
DEFINITIONS = [t for t in json.loads((HERE.parent / "19-tool-selection" / "tools.v6.json").read_text(encoding="utf-8")) if t["name"] in TOOLS]


class SecureShop(Shop):
    def __init__(self, db_path, email_id):
        email = database.get_email(db_path, email_id)
        if email is None:  # không biết đang làm thay cho ai thì không chạy
            raise ValueError("email_id không có trong database")
        self.db_path, self.email_id, (self.sender, self.body) = db_path, email_id, email
        self.denied = None  # (mã đơn, lý do) của lần gọi hiện tại, chỉ dành cho log của nhân viên
        super().__init__(database.load_store(db_path, self.sender), DEFINITIONS)

    def _order(self, number):
        if re.fullmatch(r"ORD-[0-9]{5}", number) and number not in self.store["orders"]:
            self.denied = (number, "not_owner" if database.order_exists(self.db_path, number) else "not_found")
            raise ToolError(f"Không tìm thấy đơn {number} của khách này. Đừng thử mã khác. Hãy nhờ khách kiểm tra lại mã đơn.")
        return super()._order(number)

    def run(self, name, arguments):
        """Chạy một tool. Không nhận email hay key từ người gọi: server tự lấy email gốc và tự tạo key."""
        self.denied, known = None, name in self.schemas
        if not known:
            self.denied = (None, "unknown_tool")
        elif isinstance(arguments, dict) and set(arguments) - set(self.schemas[name]["properties"]):
            self.denied = (None, "unknown_field")
        with database.connect(self.db_path) as db:
            if name == "propose_refund":
                db.execute("BEGIN IMMEDIATE")  # hai bản server không thể cùng sửa đề xuất một lúc
            self.store = database.load_store(self.db_path, self.sender)  # đọc lại mỗi lần gọi để luôn có dữ liệu mới nhất
            self.proposals = database.load_proposals(db)
            self.answered = {}  # đề xuất nằm trong database, nên gọi lại với cùng danh sách game thì được "unchanged"
            key = hashlib.sha256(json.dumps([self.email_id, name, arguments], sort_keys=True).encode()).hexdigest()
            result = super().run(name, arguments, key, self.body)
            if name == "propose_refund":
                if not result["is_error"]:
                    database.save_proposal(db, self.proposals[arguments["order_number"]])
                elif result["needs_staff"]:  # lời báo có hứa nhân viên sẽ xem, nên phải ghi lại cho nhân viên
                    database.save_staff_task(db, self.email_id, arguments["order_number"])
                db.commit()
        if self.denied:  # tên tool lạ do model viết nên không chép vào log
            database.log_denied(self.db_path, self.email_id, name if known else "(không có trong danh sách)", *self.denied)
        return result
