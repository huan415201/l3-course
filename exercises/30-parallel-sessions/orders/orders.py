"""Agent con tra đơn hàng. Chỉ đọc, chỉ dùng get_order. Giới hạn, evidence log và trace nằm ở reader.py."""
import sys
from pathlib import Path
from typing import Annotated

from pydantic import Field

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from reader import Ask, Reader  # noqa: E402  (thêm đường dẫn tới phần nền chung)


class OrderReader(Reader):
    definition = HERE / "look-up-order.md"
    agent = "orders"

    def delegate(self, order_numbers: Annotated[list[str], Field(description="Các mã đơn cần tra, chép như khách viết. Không tự đoán mã.")]):
        return self.look_up([(Ask(number, "order"), {}) for number in order_numbers])
