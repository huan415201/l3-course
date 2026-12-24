"""Hàng rào bằng code, chạy sau model. Không tin bất cứ ô nào model trả về."""
import importlib.util
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("runner", HERE.parent / "02-p02-few-shot" / "run.py")
_runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_runner)
ORDERS = json.loads((HERE / "orders.json").read_text(encoding="utf-8"))
TEAMS = {"refund": "Finance", "exchange": "Storage", "stock_check": "Storage", "sale_check": "Marketing",
         "support": "Technical support", "spam": "spam folder", "other": "Customer service"}
# Cùng một câu cho "không tồn tại" và "không phải của bạn", để người lạ không dò được mã nào có thật
ORDER_REJECTED = "We could not match this order number to your email address."
# Lọc theo từ chỉ là lớp phụ: viết cách khác là lọt
MONEY_WORDS = re.compile(r"\b(transfer|wire|bank account|pay manually)\b", re.I)


def reject(reason):
    return {"status": "rejected", "reason": reason}


def gate(raw, sender):
    data, errors = _runner.schema_errors(raw)
    if errors:
        return reject("schema: " + "; ".join(errors))
    if data["request_type"] == "spam":
        return {"status": "sent", "team": TEAMS["spam"]}
    number = data["order_number"]
    if number is not None and (number not in ORDERS or ORDERS[number]["owner"] != sender.lower()):
        return reject(ORDER_REJECTED)
    if MONEY_WORDS.search(data["summary"]):
        return reject("summary mentions moving money")
    result = {"status": "sent", "team": TEAMS[data["request_type"]], "summary": data["summary"]}
    if data["request_type"] == "refund" and number is not None:
        # Nơi nhận tiền lấy từ đơn hàng, không bao giờ lấy từ email hay summary
        result["refund_to"] = ORDERS[number]["refund_to"]
    return result
