"""Agent con tìm cách sửa lỗi game. Nó chỉ đọc tài liệu và chỉ ra số dòng, còn code chép nội dung cho agent chính."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from reader import Ask, Reader  # noqa: E402  (thêm đường dẫn tới các bài trước, nên đứng đầu)
from tools import find, normalize, schema_errors  # noqa: E402

GUIDES = HERE.parent.parent / "28-subagents" / "guides"
SCHEMA = {"type": "object", "properties": {"game": {"type": "string", "description": "Tên hoặc mã game, chép đúng `subject` trong brief."}},
          "required": ["game"], "additionalProperties": False}
DESCRIPTION = "Đọc toàn bộ tài liệu sửa lỗi của một game. Mỗi dòng có số thứ tự ở đầu."


def read_guide(products, arguments):
    """Trả về (nội dung gốc, có lỗi không). Tên file lấy từ danh sách sản phẩm, không lấy từ chữ của model."""
    errors = schema_errors(SCHEMA, arguments)
    if errors:
        return f"Chưa mở tài liệu vì input sai: {'; '.join(errors)}.", True
    games = find(arguments["game"], products)
    if len(games) > 1:  # không chọn thay khách
        return f"Chưa mở tài liệu vì tên này khớp với {len(games)} game. Hãy báo failed.", True
    path = GUIDES / f"{normalize(games[0]['name']).replace(' ', '-')}.md" if games else None
    if path is None or not path.is_file():
        return "Cửa hàng không có tài liệu cho game này. Hãy báo failed.", True
    return path.read_text(encoding="utf-8"), False


class SupportReader(Reader):
    definition = HERE / "find-fix.md"
    agent = "support"

    def delegate(self, game: str, symptom: str, already_tried: str):
        """game: tên hoặc mã game, chép như khách viết. symptom: lỗi khách mô tả, kể cả khi nào xảy ra và trên thiết bị nào. already_tried: những gì khách đã thử, không có thì ghi "không rõ"."""
        return self.look_up([(Ask(game, "fix"), {"symptom": symptom, "already_tried": already_tried})])

    def sources(self, shop):
        return {**super().sources(shop), "read_guide": (SCHEMA, DESCRIPTION, lambda **arguments: read_guide(shop.store["products"], arguments))}
