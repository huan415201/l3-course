"""Agent con tra đơn hàng. Chỉ đọc, chỉ dùng get_order. Giới hạn, evidence log và trace nằm ở reader.py."""
import re
import sys
from pathlib import Path
from typing import Annotated

from langchain_core.tools import ToolException
from pydantic import Field

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from reader import Ask, Reader  # noqa: E402  (thêm đường dẫn tới phần nền chung)


def full_number(text):
    """Thêm phần chữ còn thiếu: "10003", "#10003", "ord 10003" thành ORD-10003. Dạng khác thì trả về None, không đoán chữ số."""
    match = re.fullmatch(r"(?:đơn\s*)?(?:ORD)?[\s#-]*([0-9]{5})", text.strip(), re.IGNORECASE)
    return f"ORD-{match[1]}" if match else None


class OrderReader(Reader):
    definition = HERE / "look-up-order.md"
    agent = "orders"

    def delegate(self, order_numbers: Annotated[list[str], Field(description="Các mã đơn cần tra, chép như khách viết. Không tự đoán mã.")]):
        numbers = {text: full_number(text) for text in order_numbers}
        wrong = [text for text, number in numbers.items() if number is None]
        if wrong:
            raise ToolException(f"Chưa tra đơn nào vì mã sai định dạng: {', '.join(wrong)}. Mã đúng có dạng ORD-10001. "
                                "Hãy gọi lại chỉ với các mã đúng dạng, và hỏi lại khách về mã sai.")
        return self.look_up([(Ask(number, "order"), {}) for number in dict.fromkeys(numbers.values())])
