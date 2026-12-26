"""Các tool của cửa hàng và phần kiểm tra trước khi chạy. File này không gọi model.

Quy tắc nằm trong code ở đây (hard limit), không dựa vào lời dặn trong description.
"""
import html
import json
import re
import threading
import unicodedata
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFINITIONS = json.loads((HERE / "tools.json").read_text(encoding="utf-8"))
MAX_MATCHES = 3
NO_REFUND = ("Đơn này đã được hoàn một lần nên không hoàn thêm được nữa. Đây là quyết định cuối cùng của cửa hàng. "
             "Hãy báo khách như vậy. Không hứa nhân viên sẽ xem lại, và không mời khách liên hệ nhân viên về việc này.")
STAFF_ONLY = ("customer_quotes", "warnings")  # nhân viên thấy khi duyệt, không gửi cho model
TYPES = {"string": str, "array": list, "null": type(None)}


class ToolError(Exception):
    """Lỗi model hiểu được: nói rõ việc đã xảy ra chưa, sai ở đâu và nên làm gì tiếp.

    needs_staff=True thì host phải báo nhân viên, để câu "nhân viên sẽ xem" trong thư là sự thật.
    """

    def __init__(self, message, needs_staff=False):
        super().__init__(message)
        self.needs_staff = needs_staff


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


def plain(text):
    """Bỏ khác biệt về khoảng trắng, chữ hoa, cách mã hóa dấu tiếng Việt và ký tự HTML đã escape."""
    return " ".join(unicodedata.normalize("NFC", html.unescape(text)).casefold().split())


def mentions(quotes, product):
    """Có câu trích nào nhắc mã, hoặc một từ từ 4 chữ cái trở lên trong tên game không."""
    text = plain(" ".join(quotes))
    words = {w for w in normalize(product["name"]).split() if len(w) >= 4}
    return product["id"].casefold() in text or bool(words & set(normalize(text).split()))


def no_accents(text):
    text = unicodedata.normalize("NFD", plain(text)).replace("đ", "d")
    return "".join(c for c in text if not unicodedata.combining(c))


# Khách hay viết không dấu, nên so sau khi bỏ dấu. "hết" phải đi kèm "trả/hoàn" vì "hết hàng" có nghĩa khác.
WHOLE_ORDER = re.compile(r"\b(ca don|nguyen don|toan bo|tat ca|ca (hai|ba|2|3)|(tra|hoan) (lai |tien )?het)\b")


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
    def __init__(self, store=None, definitions=DEFINITIONS):
        self.store = store or load_store()
        self.schemas = {tool["name"]: tool["input_schema"] for tool in definitions}  # chỉ chạy tool có trong danh sách này
        self.names = {p["id"]: p["name"] for p in self.store["products"]}
        # Ba phần dưới chỉ nằm trong bộ nhớ, tắt chương trình là mất.
        self.proposals = {}  # mã đơn -> đề xuất. Mỗi đơn chỉ có một đề xuất.
        self.answered = {}  # idempotency key -> (input, kết quả)
        self.staff_tasks = {}  # idempotency key -> việc chờ nhân viên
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
        with self._lock:
            pending = self.proposals.get(order_number)
            pending = pending and {k: pending[k] for k in ("proposal_id", "status", "products", "amount_usd")}
        return {"order_number": order_number,
                "items": [{"id": i["id"], "name": self.names[i["id"]], "paid_usd": i["paid_usd"]} for i in order["items"]],
                "paid_usd": sum(i["paid_usd"] for i in order["items"]), "refunded_usd": order["refunded_usd"],
                "pending_proposal": pending, **({"refund_note": NO_REFUND} if order["refunded_usd"] > 0 else {})}

    def check_stock(self, product):
        return self._search(product, lambda p: {"id": p["id"], "name": p["name"], "stock": p["stock"]})

    def check_sale(self, product):
        return self._search(product, lambda p: {
            "id": p["id"], "name": p["name"], "on_sale": p["sale_price_usd"] is not None, "regular_price_usd": p["price_usd"],
            "current_price_usd": p["price_usd"] if p["sale_price_usd"] is None else p["sale_price_usd"]})

    def start_review(self, order_number):
        """Nhân viên mở đề xuất ra xem. Đây không phải tool của model."""
        with self._lock:
            self.proposals[order_number]["status"] = "in_review"

    def ask_staff(self, order_number, reason, key):
        """Ghi một việc vào danh sách chờ của nhân viên. Không gửi gì cho khách."""
        # Code gắn thông tin đơn cho nhân viên, nên không phụ thuộc vào việc model có nhớ gọi get_order hay không.
        order = None if order_number is None else self.get_order(order_number)
        if not reason.strip():
            raise ToolError("Chưa chuyển cho nhân viên vì reason đang trống. Hãy ghi khách cần gì và phần nào chưa kiểm tra được.")
        with self._lock:
            # Cùng key là host đang thử lại cùng một tool_use, nên không ghi thêm việc mới. key bắt đầu bằng mã email.
            task = self.staff_tasks.setdefault(key, {"task_id": f"S-{len(self.staff_tasks) + 1:03d}", "status": "waiting_for_staff",
                                                     "key": key, "order_number": order_number, "order": order, "reason": reason})
        return {"task_id": task["task_id"], "status": task["status"]}

    def propose_refund(self, order_number, products, pending_proposal_id, customer_quote, key, email):
        with self._lock:  # hai lần gọi cùng lúc không thể cùng tạo đề xuất
            request = (order_number, products, pending_proposal_id, customer_quote)
            if key in self.answered:
                old_request, result = self.answered[key]
                if old_request != request:
                    raise ToolError("Chưa tạo đề xuất mới vì mã yêu cầu này đã dùng cho nội dung khác. Hãy báo khách rằng nhân viên sẽ xem.",
                                    needs_staff=True)
                return result
            action, proposal = self._save_proposal(order_number, products, pending_proposal_id, customer_quote, email)
            result = {"action": action, **{k: v for k, v in proposal.items() if k not in STAFF_ONLY}}  # bản sao, nên lần cập nhật sau không làm đổi kết quả đã trả
            self.answered[key] = (request, result)
            return result

    def _save_proposal(self, order_number, products, pending_id, quote, email):
        """Trả về (action, đề xuất). action là created, updated hoặc unchanged."""
        amount, names = self._refund_amount(order_number, products)
        if not quote or not plain(quote) or plain(quote) not in plain(email):
            raise ToolError("Chưa thay đổi gì vì customer_quote không phải câu nguyên văn trong email. Hãy chép đúng câu khách nói muốn "
                            "trả game nào. Nếu email không có câu như vậy, đừng gọi lại mà hãy hỏi khách muốn trả game nào.")
        chosen = [p for p in self.store["products"] if p["name"] in names]
        if not WHOLE_ORDER.search(no_accents(quote)) and not any(mentions([quote], p) for p in chosen):
            raise ToolError("Chưa thay đổi gì vì câu trích không nêu tên game nào, cũng không nói trả cả đơn. Đừng gọi lại và đừng tự chọn "
                            "game thay khách. Hãy hỏi khách muốn trả game nào.")
        pending = self.proposals.get(order_number)
        if pending is None:
            if pending_id is not None:
                raise ToolError(f"Chưa tạo đề xuất. Đơn {order_number} không có đề xuất nào đang chờ, nên pending_proposal_id phải "
                                "là null. Hãy xem lại đơn bằng get_order.")
            self.proposals[order_number] = {
                "proposal_id": f"P-{len(self.proposals) + 1:03d}", "status": "waiting_for_staff",
                "order_number": order_number, "products": names, "amount_usd": amount,
                "customer_quotes": [quote], "warnings": self._warnings(names, [quote])}
            return "created", self.proposals[order_number]
        if set(names) == set(pending["products"]):
            return "unchanged", pending
        if pending["status"] != "waiting_for_staff":
            raise ToolError(f"Chưa thay đổi gì. Nhân viên đang xem đề xuất {pending['proposal_id']} nên không sửa được nữa. "
                            "Đừng gọi lại. Hãy báo khách rằng nhân viên sẽ xem thêm yêu cầu mới này.", needs_staff=True)
        if pending_id != pending["proposal_id"]:  # model chưa xem đề xuất cũ, nên danh sách này có thể bị thiếu
            raise ToolError(f"Chưa thay đổi gì. Đơn {order_number} đã có đề xuất {pending['proposal_id']} đang chờ, gồm: "
                            f"{', '.join(pending['products'])}. Nếu khách muốn trả thêm, hãy gửi danh sách gồm cả game cũ và game mới. "
                            "Nếu khách muốn đổi, chỉ gửi game mới. Ghi mã đề xuất đó vào pending_proposal_id. "
                            "Nếu không rõ khách muốn thêm hay đổi, hãy hỏi lại khách.")
        pending.update(products=names, amount_usd=amount)
        pending["customer_quotes"].append(quote)
        pending["warnings"] = self._warnings(names, pending["customer_quotes"])
        return "updated", pending

    def _warnings(self, names, quotes):
        """Chỗ code không đủ chắc để từ chối thì chỉ ra cho nhân viên xem kỹ."""
        chosen = [p for p in self.store["products"] if p["name"] in names]
        return [f"Câu trích không nhắc tên {p['name']}, hãy kiểm tra lại với khách." for p in chosen if not mentions(quotes, p)]

    def _refund_amount(self, order_number, products):
        """Kiểm tra yêu cầu và trả về (số tiền, tên các game)."""
        order = self._order(order_number)
        if order["refunded_usd"] > 0:
            raise ToolError(f"Chưa tạo đề xuất. Đơn {order_number} đã được hoàn {order['refunded_usd']} USD trước đây. Cửa hàng chỉ "
                            "hoàn một lần cho mỗi đơn, nên không hoàn thêm. Đừng gọi lại. Hãy báo khách như vậy, và đừng hứa nhân viên sẽ xem lại.")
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
        return sum(paid[i] for i in chosen), list(chosen.values())

    def run(self, name, arguments, key=None, email=""):
        """Cửa duy nhất để chạy tool. key và email do host truyền, không phải do model. Trả về {"content", "is_error", "needs_staff"}."""
        try:
            if name not in self.schemas:
                raise ToolError(f"Không có tool tên '{name}'. Chỉ dùng: {', '.join(self.schemas)}.")
            if not isinstance(arguments, dict):
                raise ToolError("Chưa chạy tool. Input phải là một object.")
            errors = schema_errors(self.schemas[name], arguments)
            if errors:
                raise ToolError(f"Chưa chạy {name} vì input sai: {'; '.join(errors)}. Hãy sửa rồi gọi lại.")
            if name in ("propose_refund", "ask_staff"):
                if not key:
                    raise ValueError("host phải truyền idempotency key cho tool ghi dữ liệu")
                arguments = {**arguments, "key": key}
            if name == "propose_refund":
                arguments["email"] = email
            result = getattr(self, name)(**arguments)
        except ToolError as error:
            return {"content": str(error), "is_error": True, "needs_staff": error.needs_staff}
        return {"content": json.dumps(result, ensure_ascii=False, default=float), "is_error": False, "needs_staff": name == "ask_staff"}
