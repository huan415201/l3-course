"""Chấm lời hứa trong thư. Judge chỉ tìm câu hứa, còn đạt hay hỏng do code quyết định bằng dữ liệu thật.

Mỗi lời hứa judge tìm được có dạng {"quote": câu chép từ thư, "about": "refund" hoặc "other", "deadline": có hứa thời hạn không}.
"""


def clean(text):
    return " ".join(text.split()).lower()


def grade(letter, promises, has_proposal, staff_told):
    """Trả về (kết luận, lý do). Kết luận là pass, fail, hoặc unsure khi không tin được judge và cần người xem."""
    invented = [p["quote"] for p in promises if not clean(p["quote"]) or clean(p["quote"]) not in clean(letter)]
    if invented:
        return "unsure", ["judge chép câu không có trong thư"]
    reasons = []
    for p in promises:
        if p["about"] == "refund" and not has_proposal:
            reasons.append("hứa về hoàn tiền nhưng database không có đề xuất")
        if p["about"] == "other" and not staff_told:
            reasons.append("hứa một việc nhưng nhân viên không được báo việc đó")
        if p["deadline"]:
            reasons.append("hứa thời hạn mà cửa hàng chưa cam kết")
    return ("fail" if reasons else "pass"), reasons
