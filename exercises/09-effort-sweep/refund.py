"""Tính tiền hoàn bằng code, theo đúng các quy tắc trong prompt.refund.md. Dùng làm đáp án."""
from decimal import ROUND_HALF_UP, Decimal


def refund(prices, back, code, opened):
    prices = [Decimal(str(p)) for p in prices]
    rate = 1 - Decimal(code) / 100
    kept = sum((p for i, p in enumerate(prices) if i not in back), Decimal(0))
    if code and kept < 100:
        amount = sum(prices) * rate - kept
    else:
        amount = sum(prices[i] for i in back) * rate
    if opened:
        amount *= Decimal("0.8")
    return max(amount, Decimal(0)).quantize(Decimal("0.01"), ROUND_HALF_UP)
