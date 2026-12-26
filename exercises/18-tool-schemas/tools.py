"""Bốn tool của cửa hàng và phần kiểm tra trước khi chạy. File này không gọi model.

Quy tắc nằm trong code ở đây (hard limit), không dựa vào lời dặn trong description.
"""
import json
import re
import threading
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFINITIONS = json.loads((HERE / "tools.json").read_text(encoding="utf-8"))
SCHEMAS = {tool["name"]: tool["input_schema"] for tool in DEFINITIONS}
MAX_MATCHES = 3
TYPES = {"string": str, "array": list, "null": type(None)}


class ToolError(Exception):
    """Lỗi model hiểu được: nói rõ việc đã xảy ra chưa, sai ở đâu và nên làm gì tiếp."""


def load_store():
    return json.loads((HERE / "store.json").read_text(encoding="utf-8"), parse_float=Decimal)


def schema_errors(schema, value):
    """Kiểm tra những phần của JSON Schema mà tools.json có dùng."""
    errors = []
    for field in schema["required"]:
        if field not in value:
            errors.append(f"thiếu field {field}")
    for field, item in value.items():
        rule = schema["properties"].get(field)
        if rule is None:
            errors.append(f"field {field} không có trong schema")
            continue
        allowed = rule["type"] if isinstance(rule["type"], list) else [rule["type"]]
        if not isinstance(item, tuple(TYPES[name] for name in allowed)):
            errors.append(f"field {field} phải có kiểu {' hoặc '.join(allowed)}")
        elif isinstance(item, list) and not all(isinstance(x, TYPES[rule["items"]["type"]]) for x in item):
            errors.append(f"mỗi phần tử của {field} phải có kiểu {rule['items']['type']}")
    return errors


def normalize(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def find(text, products):
    """Tìm theo mã trước, rồi đúng cả tên, rồi một phần của tên. Trả về mọi sản phẩm khớp."""
    code = text.strip().upper()
    by_id = [p for p in products if p["id"] == code]
    if by_id:
        return by_id
    words = normalize(text)
    if not words:
        return []
    exact = [p for p in products if normalize(p["name"]) == words]
    return exact or [p for p in products if f" {words} " in f" {normalize(p['name'])} "]


class Shop:
    def __init__(self, store=None):
        self.store = store or load_store()
        self.names = {p["id"]: p["name"] for p in self.store["products"]}
        self.proposals = {}  # idempotency key -> (input, kết quả). Chỉ nằm trong bộ nhớ.
        self._lock = threading.Lock()

    def _order(self, number):
        if not re.fullmatch(r"ORD-[0-9]{5}", number):
            raise ToolError(f"Mã đơn '{number}' sai định dạng. Mã đúng có dạng ORD-10001. Hãy hỏi lại khách mã đơn.")
        if number not in self.store["orders"]:
            raise ToolError(f"Không có đơn {number}. Đừng thử mã khác. Hãy nhờ khách kiểm tra lại mã đơn.")
        return self.store["orders"][number]

    def _search(self, text, fields):
        found = find(text, self.store["products"])
        if not found:
            raise ToolError(f"Không có sản phẩm nào khớp với '{text}'. Hãy hỏi lại khách tên hoặc mã sản phẩm.")
        if len(found) > MAX_MATCHES:
            return {"total_matches": len(found), "matches": [],
                    "message": f"Có {len(found)} sản phẩm khớp với '{text}'. Hãy hỏi khách muốn xem game nào."}
        return {"total_matches": len(found), "matches": [fields(p) for p in found]}

    def get_order(self, order_number):
        order = self._order(order_number)
        return {"order_number": order_number,
                "items": [{"id": i["id"], "name": self.names[i["id"]], "paid_usd": i["paid_usd"]} for i in order["items"]],
                "paid_usd": sum(i["paid_usd"] for i in order["items"]), "refunded_usd": order["refunded_usd"]}

    def check_stock(self, product):
        return self._search(product, lambda p: {"id": p["id"], "name": p["name"], "stock": p["stock"]})

    def check_sale(self, product):
        return self._search(product, lambda p: {
            "id": p["id"], "name": p["name"], "on_sale": p["sale_price_usd"] is not None, "regular_price_usd": p["price_usd"],
            "current_price_usd": p["price_usd"] if p["sale_price_usd"] is None else p["sale_price_usd"]})

    def propose_refund(self, order_number, products, key):
        with self._lock:  # hai lần gọi cùng lúc không thể cùng tạo đề xuất
            request = (order_number, products)
            if key in self.proposals:
                old_request, result = self.proposals[key]
                if old_request != request:
                    raise ToolError("Chưa tạo đề xuất mới vì mã yêu cầu này đã dùng cho nội dung khác. Hãy báo khách rằng nhân viên sẽ xem.")
                return result
            result = self._build_proposal(order_number, products)
            self.proposals[key] = (request, result)
            return result

    def _build_proposal(self, order_number, products):
        order = self._order(order_number)
        if order["refunded_usd"] > 0:
            raise ToolError(f"Chưa tạo đề xuất. Đơn {order_number} đã được hoàn {order['refunded_usd']} USD trước đây, và mỗi đơn "
                            "chỉ hoàn một lần. Đừng gọi lại. Hãy báo khách rằng nhân viên cần xem yêu cầu này.")
        if not products:
            raise ToolError("Chưa tạo đề xuất vì khách chưa nói rõ muốn trả game nào. Hãy hỏi lại khách.")
        paid = {i["id"]: i["paid_usd"] for i in order["items"]}
        in_order = [p for p in self.store["products"] if p["id"] in paid]
        chosen = {}
        for text in products:
            found = find(text, in_order)
            if not found:
                raise ToolError(f"Chưa tạo đề xuất. Đơn {order_number} không có game nào khớp với '{text}'. Hãy hỏi lại khách.")
            if len(found) > 1:
                names = ", ".join(p["name"] for p in found[:MAX_MATCHES])
                raise ToolError(f"Chưa tạo đề xuất. '{text}' khớp với nhiều game trong đơn: {names}. Hãy hỏi khách muốn trả game nào.")
            chosen[found[0]["id"]] = found[0]["name"]  # khách ghi trùng một game thì chỉ tính một lần
        return {"proposal_id": f"P-{len(self.proposals) + 1:03d}", "status": "waiting_for_staff", "order_number": order_number,
                "products": list(chosen.values()), "amount_usd": sum(paid[i] for i in chosen)}

    def run(self, name, arguments, key=None):
        """Cửa duy nhất để chạy tool. key do host tạo, không phải do model. Luôn trả về {"content", "is_error"}."""
        try:
            if name not in SCHEMAS:
                raise ToolError(f"Không có tool tên '{name}'. Chỉ dùng: {', '.join(SCHEMAS)}.")
            if not isinstance(arguments, dict):
                raise ToolError("Chưa chạy tool. Input phải là một object.")
            errors = schema_errors(SCHEMAS[name], arguments)
            if errors:
                raise ToolError(f"Chưa chạy {name} vì input sai: {'; '.join(errors)}. Hãy sửa rồi gọi lại.")
            if name == "propose_refund":
                if not key:
                    raise ValueError("host phải truyền idempotency key cho tool ghi dữ liệu")
                arguments = {**arguments, "key": key}
            result = getattr(self, name)(**arguments)
        except ToolError as error:
            return {"content": str(error), "is_error": True}
        return {"content": json.dumps(result, ensure_ascii=False, default=float), "is_error": False}
