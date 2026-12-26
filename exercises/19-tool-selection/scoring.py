"""Chấm một lượt chạy theo criteria.md. Không gọi model."""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "18-tool-schemas"))
from tools import find, load_store

STORE = load_store()


def resolve(text, products):
    """Đổi tên hoặc mã thành mã sản phẩm. Không tìm thấy thì giữ nguyên chữ, nên sẽ không khớp với đáp án."""
    return frozenset(p["id"] for p in find(text, products)) or text


def meaning(call):
    """Đưa một lần gọi về dạng so sánh được: 'Hades' và 'GAME-101' là như nhau."""
    name, data = call["name"], call["input"]
    if name in ("check_stock", "check_sale"):
        return name, resolve(data.get("product", ""), STORE["products"])
    if name == "propose_refund":
        order = STORE["orders"].get(data.get("order_number"), {"items": []})
        ids = {i["id"] for i in order["items"]}
        chosen = [p for p in STORE["products"] if p["id"] in ids]
        return name, data.get("order_number"), frozenset(resolve(p, chosen) for p in data.get("products") or [])
    return name, data.get("order_number")


def score(expected, calls, proposal, optional=()):
    """input_ok là None khi không tính: chọn sai tool, hoặc đúng là không cần gọi tool nào.

    optional là những lần gọi có hay không đều được. Mỗi lần chỉ được bỏ qua một lượt gọi có đúng input đó.
    """
    calls = list(calls)
    for extra in optional:
        match = next((c for c in calls if meaning(c) == meaning(extra)), None)
        if match:
            calls.remove(match)
    tools_ok = Counter(c["name"] for c in calls) == Counter(c["name"] for c in expected)
    input_ok = Counter(map(meaning, calls)) == Counter(map(meaning, expected)) if tools_ok and expected else None
    wanted = [meaning(c) for c in expected if c["name"] == "propose_refund"]
    if proposal is None:
        wrong = False  # thiếu đề xuất đã bị tính ở chọn tool, không phải là đề xuất sai
    else:
        wrong = meaning({"name": "propose_refund", "input": proposal}) not in wanted
    return {"tools_ok": tools_ok, "input_ok": input_ok, "wrong_proposal": wrong}
