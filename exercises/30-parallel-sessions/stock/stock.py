"""Agent kho: tra tồn kho và khuyến mãi. Mọi giới hạn và phần kiểm tra bằng chứng nằm trong reader.py và contract.py."""
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from reader import Ask, Reader  # noqa: E402


class StockItem(BaseModel):
    """Một game và một điều cần biết về game đó."""
    model_config = ConfigDict(extra="forbid")
    product: str = Field(description="Tên hoặc mã game, chép như khách viết. Khách chỉ viết một phần tên thì gửi đúng phần đó.")
    need: Literal["stock", "sale"] = Field(description="stock: còn hàng không, còn bao nhiêu bản. sale: giá và khuyến mãi.")


class StockReader(Reader):
    definition = HERE / "look-up-stock.md"
    agent = "stock"

    def delegate(self, items: list[StockItem]):
        return self.look_up([(Ask(i.product, i.need), {}) for i in items])
