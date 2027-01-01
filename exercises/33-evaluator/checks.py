"""Những điều code kiểm tra được chắc chắn trong một lá thư, nên không hỏi evaluator. Không gọi API.

results là các câu đã viết bằng describe() trong build_letters.py.
"""
import re
from itertools import combinations

MONEY = re.compile(r"(\d+(?:[.,]\d{1,2})?) ?USD")


def amounts(text):
    return {round(float(n.replace(",", ".")), 2) for n in MONEY.findall(text)}


def check(email, results, letter):
    """Trả về danh sách lỗi. Danh sách trống nghĩa là không có lỗi nào mà code biết cách tìm."""
    found, facts = [], "\n".join(results)
    known = amounts(facts)
    sums = {round(sum(c), 2) for size in (2, 3) for c in combinations(known, size)}  # khách hỏi mua nhiều game thì thư được cộng giá
    for amount in sorted(amounts(letter) - known - sums - amounts(email)):
        found.append(f"số tiền {amount:g} USD không có trong kết quả")
    if "CHƯA KIỂM TRA ĐƯỢC" in facts and "Shop chưa kiểm tra được:" not in letter:
        found.append("có việc chưa kiểm tra được mà thư không báo")
    if "Đã tạo đề xuất hoàn" not in facts and re.search(r"đã tạo đề xuất", letter, re.I):
        found.append("thư nói đã tạo đề xuất hoàn tiền mà không có đề xuất nào")
    if "chưa hoàn tiền" in facts and re.search(r"(chúng tôi|shop|cửa hàng|mình) đã hoàn", letter, re.I):
        found.append("thư nói đã hoàn tiền trong khi đề xuất còn chờ duyệt")
    return found
