"""Bước 3 và Gate 3: model viết thư từ kết quả tra cứu, code kiểm tra, chưa đạt thì viết lại một lần kèm lý do."""
import html
import json
import re
import time
from pathlib import Path

from pydantic import BaseModel

from read_email import NeedsStaff, call_model  # thêm đường dẫn tới các bài trước, nên đứng đầu
from planning import has_tags
from tools import plain

PROMPT = (Path(__file__).resolve().parent / "write-letter.v1.md").read_text(encoding="utf-8")
MAX_LETTER_TOKENS, MAX_REWRITE = 2000, 1
MONEY = re.compile(r"(?:\$\s*)(\d+(?:[.,]\d+)?)|(\d+(?:[.,]\d+)?)\s*(?:usd|\$|đô|dollars?)", re.I)


class Letter(BaseModel):
    letter: str


def money(text):
    return {round(float((a or b).replace(",", ".")), 2) for a, b in MONEY.findall(plain(text))}


def letter_errors(letter, result):
    """Những chỗ code kiểm tra được chắc chắn. Câu chữ có đúng ý hay không thì nhân viên đọc khi duyệt."""
    if not letter.strip():
        return ["thư đang trống"]
    errors, status, content = [], result["status"], result.get("content") or []
    text = plain(letter)
    if has_tags(letter):
        errors.append("thư có thẻ như <email>")
    allowed = {round(float(item[k]), 2) for item in content for k in ("regular_price_usd", "sale_price_usd", "amount_usd") if item.get(k) is not None}
    errors += [f"số tiền {n:g} USD không có trong kết quả tra cứu" for n in sorted(money(letter) - allowed)]
    for item in content:
        names = item.get("products") or [item["name"]]
        errors += [f"thư thiếu tên game {name}" for name in names if plain(name) not in text]
        now = next(item[k] for k in ("amount_usd", "sale_price_usd", "regular_price_usd") if item.get(k) is not None)
        if round(now, 2) not in money(letter):
            errors.append(f"thư thiếu số tiền {now:g} USD")
    stocks = [item["stock"] for item in content if "stock" in item]
    if stocks:
        said_out = "hết hàng" in text or "không còn hàng" in text
        if 0 in stocks and not said_out:
            errors.append("có game hết hàng mà thư không nói")
        if 0 not in stocks and said_out:
            errors.append("thư nói hết hàng trong khi game vẫn còn")
    if status == "ask_customer":
        if "?" not in letter:
            errors.append("thư phải có câu hỏi lại khách")
        if result.get("match") == "guess" and not all(plain(name) in text for name in result["suggestions"]):
            errors.append("thư phải nêu tên game gợi ý để khách xác nhận")
    if status != "refused" and re.search(r"(chúng tôi|shop|cửa hàng|mình) đã hoàn", text):  # refused là đơn đã được hoàn thật từ trước
        errors.append("thư nói cửa hàng đã hoàn tiền")
    if "đề xuất" in text and not any("amount_usd" in item for item in content):
        errors.append("thư nhắc tới đề xuất hoàn tiền mà không có đề xuất nào")
    return errors


def write_letter(model, email, result, limits, sleep=time.sleep):
    """Trả về (thư, lỗi của bản đầu). Viết lại một lần vẫn chưa đạt thì raise NeedsStaff."""
    shown = {k: v for k, v in result.items() if k != "match"}
    user = f"<email>\n{html.escape(email, quote=False)}\n</email>\n<result>\n{html.escape(json.dumps(shown, ensure_ascii=False), quote=False)}\n</result>"
    first, note = None, ""
    for attempt in range(MAX_REWRITE + 1):
        answer = call_model(model, Letter, [("system", PROMPT), ("human", user + note)], limits, MAX_LETTER_TOKENS, sleep)
        letter = answer.get("letter", "")
        errors = letter_errors(letter, result)
        first = errors if first is None else first
        if not errors:
            return letter, first
        note = ("\n\nBản thư trước chưa đạt khi code kiểm tra:\n" + "\n".join(f"- {e}" for e in errors) + "\nBản thư đó:\n<draft>\n"
                + html.escape(letter, quote=False) + "\n</draft>\nHãy viết lại toàn bộ thư.")
    raise NeedsStaff("thư chưa qua Gate 3: " + "; ".join(errors))
