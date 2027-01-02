"""Gate 1 và router: kiểm tra kết quả model đọc email, rồi chọn đường đi. File này không gọi model."""
import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "18-tool-schemas"))
from tools import WHOLE_ORDER, no_accents, plain  # noqa: E402

ROUTES = {"stock": "workflow", "sale": "workflow", "refund": "workflow", "many": "agent", "fix": "agent", "unclear": "staff"}
TEXT_FIELDS = ("order_number", "customer_text", "customer_quote")  # được phép là None khi email không nhắc tới
MAX_REDO = 1  # số lần cho model đọc lại


def in_email(text, email):
    """Chữ này có trong email không, tính theo trọn từ, để "Mario" không khớp với "Mariogame"."""
    return re.search(rf"(?<!\w){re.escape(plain(text))}(?!\w)", plain(email)) is not None


def reading_errors(reading, email):
    """Danh sách lỗi của kết quả đọc. Lời lỗi được gửi lại cho model, nên phải nói rõ sai ở đâu."""
    missing = [f for f in ("label", "confidence", *TEXT_FIELDS) if f not in reading]
    if missing:
        return [f"thiếu field {', '.join(missing)}"]
    errors = []
    if not isinstance(reading["label"], str) or reading["label"] not in ROUTES:
        errors.append(f"label phải là một trong: {', '.join(ROUTES)}")
    confidence = reading["confidence"]
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
        errors.append("confidence phải là số từ 0 tới 1")
    for field in TEXT_FIELDS:
        value = reading[field]
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field} phải là chữ có nội dung, hoặc null")
        elif field == "order_number":  # khách có thể viết "ord 10001", nên chỉ so phần số
            digits = re.sub(r"\D", "", value)
            if not digits or not re.search(rf"(?<!\d){digits}(?!\d)", email):
                errors.append("order_number không có trong email")
        elif not in_email(value, email):
            errors.append(f"{field} không có trong email, phải chép đúng chữ khách viết")
    if reading["customer_quote"] is None and reading["label"] != "unclear":
        errors.append("customer_quote không được để trống khi khách có yêu cầu")
    if not errors and reading["label"] == "refund" and reading["customer_text"] and not in_email(reading["customer_text"], reading["customer_quote"]):
        if not WHOLE_ORDER.search(no_accents(reading["customer_quote"])):  # tool hoàn tiền từ chối câu trích không có tên game
            errors.append("customer_quote phải chứa cả tên game khách muốn trả. Hãy chép một đoạn liền nhau dài hơn, từ tên game tới chỗ khách nói muốn trả")
    return errors


def choose_route(reading, email, threshold, redone=0):
    """Trả về (đường đi, lý do). Đường đi là redo, staff, agent hoặc workflow."""
    errors = reading_errors(reading, email)
    if errors:
        return ("redo" if redone < MAX_REDO else "staff"), errors
    if ROUTES[reading["label"]] == "staff":  # xét trước ngưỡng, để nhân viên thấy lý do thật là email không rõ yêu cầu
        return "staff", [f"email không rõ yêu cầu hoặc chưa có đường xử lý (nhãn {reading['label']})"]
    if reading["confidence"] < threshold:
        return "staff", [f"confidence {reading['confidence']} thấp hơn ngưỡng {threshold}"]
    return ROUTES[reading["label"]], [f"nhãn {reading['label']}"]
