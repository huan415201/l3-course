"""Code kiểm tra mã đơn mà model trả về. Mã sai format thì coi như không có."""
import re


def clean_order_number(value):
    return value if value and re.fullmatch(r"ORD-[0-9]{5}", value) else None
