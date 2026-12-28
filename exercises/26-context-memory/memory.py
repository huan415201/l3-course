"""Long-term memory: những điều khách nói thẳng về mình, giữ lại cho các email sau.

Model chỉ đề xuất điều cần nhớ. Code lấy khách từ người gửi email, kiểm tra câu trích, rồi mới lưu kèm nguồn và ngày.
"""
import json
import re
import sys
from pathlib import Path
from typing import Literal

from langchain.agents.middleware import AgentMiddleware
from langchain.tools import tool
from langchain_core.tools import ToolException

sys.path.append(str(Path(__file__).resolve().parent.parent / "25-tool-belt"))
import permissions  # noqa: E402, F401  (thêm đường dẫn tới bài 22 và 23)
from shop_server import database  # noqa: E402
from tools import plain  # noqa: E402

# Mỗi khách chỉ có một dòng cho mỗi loại, nên cái mới thay cái cũ.
TABLE = """CREATE TABLE IF NOT EXISTS customer_memory (customer TEXT NOT NULL, kind TEXT NOT NULL, value TEXT NOT NULL, quote TEXT NOT NULL,
    source_email TEXT NOT NULL, updated TEXT NOT NULL, PRIMARY KEY (customer, kind))"""
MAX_VALUE = 60
SECRET = re.compile(r"(?:\d[ -]?){7,}|@|https?:")  # số thẻ, số điện thoại, email, đường link


class CustomerMemory(AgentMiddleware):
    """Thêm hai tool cho agent. Không tool nào có field để chọn khách."""
    trace = limits = gate = None  # handle_saved gắn vào

    def __init__(self):
        super().__init__()

        @tool
        def remember(kind: Literal["game_preference", "price_wanted"], value: str, customer_quote: str) -> str:
            """Lưu một điều khách nói thẳng về chính họ, để dùng cho các email sau. Mỗi loại chỉ giữ giá trị mới nhất.

            game_preference: game hoặc thể loại khách nói là họ thích. price_wanted: mức giá khách nói là họ muốn mua.
            Chỉ dùng khi khách tự nói ra. Không suy ra từ game họ hỏi, mua hay trả. Khách nói không thích thì không lưu.
            Điều gì không lưu thì đừng nói với khách là shop đã ghi nhận.
            value chép từ email, thật ngắn. customer_quote là câu nguyên văn trong email có chứa value.
            """
            return self.save(kind, value, customer_quote)

        @tool
        def recall() -> str:
            """Đọc những điều khách này từng nói về sở thích game và mức giá muốn mua, kèm ngày nói.

            Dùng khi cần biết sở thích hoặc mức giá của khách để trả lời. Thông tin có thể đã cũ.
            """
            return self.load()

        for each in (remember, recall):
            each.handle_tool_error = True  # model nhận câu báo lỗi như một kết quả bị lỗi
        self.tools = [remember, recall]

    def save(self, kind, value, quote):
        shop = self.gate.shop
        value, quote = value.strip(), quote.strip()
        if not plain(quote) or plain(quote) not in plain(shop.body):
            raise ToolException("Chưa lưu. customer_quote không phải câu nguyên văn trong email.")
        if not plain(value) or plain(value) not in plain(quote):
            raise ToolException("Chưa lưu. value phải là chữ có trong customer_quote.")
        if len(value) > MAX_VALUE or SECRET.search(value) or SECRET.search(quote):
            raise ToolException("Chưa lưu. Nội dung quá dài hoặc có thông tin không được phép lưu.")
        if kind == "price_wanted" and not re.search(r"\d", value):
            raise ToolException("Chưa lưu. price_wanted phải có con số.")
        with database.connect(shop.db_path) as db, db:
            db.execute(TABLE)
            db.execute("INSERT OR REPLACE INTO customer_memory VALUES (?,?,?,?,?,?)",
                       (shop.sender, kind, value, quote, shop.email_id, database.now()))
        return "Đã lưu."

    def load(self):
        return json.dumps({"memories": [{"kind": k, "value": v, "said_on": t[:10]} for k, v, t in self.rows()]}, ensure_ascii=False)

    def rows(self):
        with database.connect(self.gate.shop.db_path) as db, db:
            db.execute(TABLE)
            return db.execute("SELECT kind, value, updated FROM customer_memory WHERE customer = ? ORDER BY kind", (self.gate.shop.sender,)).fetchall()

    def staff_notes(self, state):
        return []
