"""Kiểm tra bản đề xuất hoàn tiền trước khi trả về. Chỉ đọc dữ liệu.

Cách chạy: validate_proposal.py, đưa JSON của bản đề xuất vào stdin.
Mã kết thúc: 0 = đạt, 1 = có lỗi sửa được, 3 = không đọc được dữ liệu đơn hàng, thử lại không giúp gì.
"""
import json
import sys

sys.dont_write_bytecode = True
from check_refund import ORDERS_FILE, build, money, order_number  # noqa: E402

FIELDS = ["status", "order_number", "amount_usd", "decision", "reason", "question_for_customer"]


def find_errors(data, orders):
    """Trả về danh sách lỗi, mỗi lỗi nói rõ field nào sai và cần giá trị gì."""
    if not isinstance(data, dict):
        return ["proposal: must be one JSON object"]
    errors = [f"{name}: field is missing" for name in FIELDS if name not in data]
    errors += [f"{name}: unknown field, remove it" for name in data if name not in FIELDS]
    number, amount = data.get("order_number"), data.get("amount_usd")
    try:
        if number is not None:
            order_number(str(number))
        if isinstance(amount, (bool, str)):
            raise ValueError("must be a number or null, without quotes")
        amount = None if amount is None else money(str(amount))
    except Exception as error:
        return errors + [f"order_number or amount_usd: {error}"]
    # So với kết quả tính lại, nên agent không thể tự đổi quyết định
    for name, value in build(number, amount, orders).items():
        if name in ("status", "decision", "reason") and name in data and data[name] != value:
            errors.append(f"{name}: must be {json.dumps(value)}, got {json.dumps(data[name], ensure_ascii=False)}")
    if "question_for_customer" in data:
        question = data["question_for_customer"]
        missing = [text for text, value in (("order number", number), ("refund amount", amount)) if value is None]
        if missing and not (isinstance(question, str) and question.strip()):
            errors.append(f"question_for_customer: must ask the customer for the {' and the '.join(missing)}")
        if not missing and question is not None:
            errors.append("question_for_customer: must be null because nothing is missing")
    return errors


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        data = json.loads(sys.stdin.read())
    except json.JSONDecodeError as error:
        print(f"FAILED\n- proposal: not valid JSON, {error}")
        sys.exit(1)
    try:
        orders = json.loads(ORDERS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"STOP\n- order data cannot be read, retrying will not help: {type(error).__name__}")
        sys.exit(3)
    errors = find_errors(data, orders)
    print("FAILED\n" + "\n".join(f"- {error}" for error in errors) if errors else "PASSED")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
