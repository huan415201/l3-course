"""Kiểm tra yêu cầu hoàn tiền với dữ liệu đơn hàng. Chỉ đọc, không hoàn tiền.

Cách chạy: check_refund.py --order ORD-10001 [--amount 25]
In ra JSON gồm decision ("propose" hoặc "review") và reason.
Mã kết thúc: 0 = đã kiểm tra, 2 = đầu vào sai định dạng.
"""
import argparse
import json
import re
from decimal import Decimal
from pathlib import Path

ORDERS_FILE = Path(__file__).resolve().parent.parent / "assets" / "orders.json"


def order_number(text):
    if not re.fullmatch(r"ORD-[0-9]{5}", text):
        raise argparse.ArgumentTypeError("order must look like ORD-10001")
    return text


def money(text):
    if not re.fullmatch(r"-?[0-9]+(\.[0-9]{1,2})?", text):
        raise argparse.ArgumentTypeError("amount must be a plain number like 25 or 25.50")
    return Decimal(text)


def check(number, amount, orders):
    """Trả về (decision, reason)."""
    order = orders.get(number)
    if order is None:
        return "review", "order not found"
    if order["refunded_usd"] > 0:
        return "review", "order was already refunded once"
    if amount is None:
        return "review", "amount not stated, ask the customer"
    if amount <= 0:
        return "review", "amount must be greater than 0"
    if amount > Decimal(str(order["paid_usd"])):
        return "review", "amount is more than the customer paid"
    return "propose", "amount is within what the customer paid"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--order", type=order_number, required=True)
    parser.add_argument("--amount", type=money)
    args = parser.parse_args()
    orders = json.loads(ORDERS_FILE.read_text(encoding="utf-8"))
    decision, reason = check(args.order, args.amount, orders)
    print(json.dumps({"decision": decision, "reason": reason}))


if __name__ == "__main__":
    main()
