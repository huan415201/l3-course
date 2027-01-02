"""Bước 2 và Gate 2: code tra cứu theo kết quả đọc email, không gọi model.

Kết quả luôn có status:
  found         có dữ liệu thật trong content
  not_found     đã tra được, và thực tế là không có
  ask_customer  thiếu thông tin hoặc tên chỉ gần đúng, nên thư phải hỏi lại. Không kèm giá, tồn kho hay đề xuất
  refused       quy tắc của cửa hàng không cho làm
  agent         khách muốn trả nhiều game trong đơn, nên giao cho agent hiện tại
  staff         hệ thống hỏng hoặc code không đủ chắc, nên dừng workflow
"""
import json
import random
import sqlite3
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "22-agent-loop"))
from shop_server import SecureShop, database  # noqa: E402
from tools import MAX_MATCHES, WHOLE_ORDER, mentions, no_accents  # noqa: E402

from find_game import find_game  # noqa: E402

MAX_RETRIES = 3
KEYS = {"found": {"content"}, "not_found": {"note"}, "ask_customer": {"note"}, "refused": {"note"}, "agent": {"note"}, "staff": {"note"}}


def full_number(text):
    """"10003" hay "ord 10003" thành ORD-10003. Gate 1 đã kiểm tra phần số có trong email."""
    digits = "".join(c for c in text if c.isdigit())
    return f"ORD-{digits}" if len(digits) == 5 else None


def ask(note, match=None, suggestions=()):
    return {"status": "ask_customer", "match": match, "note": note, "suggestions": [p["name"] for p in suggestions]}


def look_up_game(reading, shop, min_similarity):
    """Hỏi tồn kho hay giá đều trả về cả hai, vì tra thêm không tốn lần gọi model nào."""
    text = reading["customer_text"]
    if text is None:
        return ask("Khách chưa cho biết tên game.")
    match, games = find_game(text, database.load_store(shop.db_path, shop.sender)["products"], min_similarity)
    if match == "not_found":
        return {"status": "not_found", "match": match, "note": f"Cửa hàng không tìm thấy game tên '{text}'."}
    if match == "guess":
        return ask(f"Không có game nào tên đúng là '{text}'. Hỏi khách có phải muốn nói tới game gợi ý không.", match, games)
    if len(games) > MAX_MATCHES:
        return ask(f"Có {len(games)} game khớp với '{text}'. Hỏi khách muốn xem game nào.", match)
    return {"status": "found", "match": match, "content": [
        {"name": g["name"], "stock": g["stock"], "regular_price_usd": float(g["price_usd"]),
         "sale_price_usd": None if g["sale_price_usd"] is None else float(g["sale_price_usd"])} for g in games]}


def propose_refund(reading, shop, min_similarity):
    """Chọn game muốn trả rồi tạo đề xuất. Tiền, chủ đơn và câu trích vẫn do tool của bài 18 và 21 kiểm tra."""
    number = full_number(reading["order_number"] or "")
    if number is None:
        return ask("Khách chưa cho biết mã đơn, hoặc mã đơn sai dạng. Mã đúng có dạng ORD-10001.")
    answer = shop.run("get_order", {"order_number": number})
    if answer["is_error"]:  # đơn của người khác và đơn không tồn tại nhận cùng một câu, để không lộ đơn nào có thật
        return {"status": "not_found", "match": None, "note": f"Không tìm thấy đơn {number} của khách này. Nhờ khách kiểm tra lại mã đơn."}
    order = json.loads(answer["content"])
    if order["refunded_usd"] > 0:
        return {"status": "refused", "match": None, "note": f"Đơn {number} đã được hoàn tiền một lần nên không hoàn thêm được."}
    text, match = reading["customer_text"], None
    whole = WHOLE_ORDER.search(no_accents(reading["customer_quote"]))
    if text is not None and whole and len(order["items"]) > 1:  # "trả cả đơn" mà lại nêu một game thì không rõ khách muốn bên nào
        return {"status": "agent", "match": None, "note": "câu trích vừa nói cả đơn vừa nêu một game"}
    if text is None and whole:
        names = [i["name"] for i in order["items"]]
    elif text is None:
        if any(mentions([shop.body], i) for i in order["items"]):  # khách có nhắc game nhưng bước đọc không chốt được một game
            return {"status": "agent", "match": None, "note": "khách có thể muốn trả nhiều game trong đơn"}
        return ask(f"Khách chưa nói muốn trả game nào trong đơn {number}.", None, order["items"])
    else:
        match, games = find_game(text, order["items"], min_similarity)
        if match == "not_found":
            return ask(f"Đơn {number} không có game nào tên '{text}'. Hỏi lại khách muốn trả game nào.", match)
        if match == "guess":
            return ask(f"Đơn {number} không có game tên đúng là '{text}'. Hỏi khách có phải muốn trả game gợi ý không.", match, games)
        if len(games) > 1:
            return ask(f"Có nhiều game trong đơn {number} khớp với '{text}'. Hỏi khách muốn trả game nào.", match, games)
        names = [games[0]["name"]]
    result = shop.run("propose_refund", {"order_number": number, "products": names, "pending_proposal_id": None,
                                         "customer_quote": reading["customer_quote"]})
    if result["is_error"]:
        return {"status": "staff", "match": match, "note": "chưa tạo được đề xuất hoàn tiền, hoặc đơn đã có đề xuất khác"}
    proposal = json.loads(result["content"])
    return {"status": "found", "match": match, "content": [{k: proposal[k] for k in ("order_number", "products", "amount_usd")}]}


STEPS = {"stock": look_up_game, "sale": look_up_game, "refund": propose_refund}


def temporary(error):
    """Database đang bận thì lát sau có thể hết bận. Mất file hay sai cấu trúc thì gọi lại cũng vô ích."""
    return isinstance(error, sqlite3.OperationalError) and getattr(error, "sqlite_errorcode", None) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)


def gate_lookup(result):
    """Gate 2: kết quả phải đủ phần của status, và không được kèm dữ liệu khi mới chỉ là phỏng đoán. Trả về danh sách lỗi."""
    status = result.get("status")
    if status not in KEYS:
        return ["status lạ"]
    errors = [f"status {status} thiếu {key}" for key in KEYS[status] if not result.get(key)]
    if status != "found" and "content" in result:
        errors.append(f"status {status} không được có content")
    if status == "found" and result.get("match") == "guess":
        errors.append("tên gần đúng thì phải hỏi lại khách")
    return errors


def look_up(reading, db, email_id, min_similarity, time_left=lambda: 20, sleep=time.sleep):
    """Chạy lại được an toàn: tra cứu không đổi dữ liệu, còn tạo lại cùng một đề xuất thì tool trả về đề xuất cũ."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            result = STEPS[reading["label"]](reading, SecureShop(db, email_id), min_similarity)
            break
        except Exception as error:  # hỏng không có nghĩa là "không có", nên không bao giờ biến thành not_found
            wait = 2 ** attempt + random.random()
            if not temporary(error) or attempt == MAX_RETRIES or wait >= time_left():
                return {"status": "staff", "match": None, "note": f"hệ thống lỗi khi tra cứu: {type(error).__name__}"}
            sleep(wait)
    errors = gate_lookup(result)
    return {"status": "staff", "match": None, "note": "Gate 2 chặn: " + "; ".join(errors)} if errors else result
