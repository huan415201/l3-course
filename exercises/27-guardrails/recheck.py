"""Khi nhân viên đồng ý gửi thư, code tra lại những gì agent đã tra. Có gì đổi thì chưa gửi và báo nhân viên. Không gọi model."""
import json

from guardrails import HERE, database  # noqa: F401  (thêm đường dẫn tới các bài trước, nên đứng đầu)
from langchain_core.messages import ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from resume import READ_ONLY, saved_messages
from send_reply import Refused, answer_prompt
from shop_server import SecureShop

LABELS = {"stock": "tồn kho", "on_sale": "đang giảm giá", "regular_price_usd": "giá gốc", "current_price_usd": "giá bán", "paid_usd": "đã trả",
          "refunded_usd": "đã hoàn", "status": "trạng thái", "amount_usd": "số tiền", "products": "các game"}


class Changed(Refused):
    """Chưa gửi, vì thông tin đã đổi từ lúc agent tra. changes là danh sách để nhân viên xem."""

    def __init__(self, changes):
        super().__init__("thông tin đã đổi từ lúc viết thư: " + "; ".join(changes))
        self.changes = changes


def differences(old, new, where):
    """Các chỗ khác nhau giữa hai kết quả, viết cho người đọc."""
    if isinstance(old, dict) and isinstance(new, dict):
        lines = []
        for key in [*old, *(k for k in new if k not in old)]:
            if key not in ("pending_proposal", "total_matches"):  # đề xuất được so riêng, còn số game khớp thì đã thấy ở matches
                lines += differences(old.get(key), new.get(key), where if key in ("matches", "items") else f"{where}, {LABELS.get(key, key)}")
        return lines
    if isinstance(old, list) and isinstance(new, list) and all(isinstance(x, dict) for x in old + new):  # so từng game theo mã, không theo thứ tự
        before, after = {x["id"]: x for x in old}, {x["id"]: x for x in new}
        lines = [f"{where}: không còn {x['name']}" for i, x in before.items() if i not in after]
        lines += [f"{where}: có thêm {x['name']}" for i, x in after.items() if i not in before]
        return lines + [line for i in before if i in after for line in differences(before[i], after[i], before[i]["name"])]
    return [] if old == new else [f"{where}: {show(old)} → {show(new)}"]


def show(value):
    return {True: "có", False: "không", None: "không có"}[value] if value is None or isinstance(value, bool) else str(value)


def parsed(text):
    try:
        return json.loads(text)
    except ValueError:  # câu báo lỗi, không phải JSON
        return text


def find_changes(db, saves, email_id):
    with SqliteSaver.from_conn_string(str(saves)) as saver:
        messages = saved_messages(saver, email_id)
    if not messages:  # không có gì để so thì không được coi là không đổi
        raise Refused("không tìm thấy những gì agent đã tra, nên không kiểm tra lại được")
    shop = SecureShop(db, email_id)
    calls = {c["id"]: c for m in messages for c in getattr(m, "tool_calls", [])}
    with database.connect(db) as connection:
        proposals = {p["proposal_id"]: p for p in database.load_proposals(connection).values()}
    changes, proposed = [], {}
    for message in [m for m in messages if isinstance(m, ToolMessage) and not (m.artifact or {}).get("blocked_by")]:
        call = calls[message.tool_call_id]
        if call["name"] == "propose_refund" and message.status == "success":
            proposed[parsed(message.content)["proposal_id"]] = parsed(message.content)  # lần sau thay lần trước
        elif call["name"] in READ_ONLY and (message.status == "success" or call["name"] != "get_order"):  # đơn bị từ chối thì không hỏi lại
            args = call["args"]
            changes += differences(parsed(message.content), parsed(shop.run(call["name"], args)["content"]),
                                   str(args.get("order_number") or args.get("product")))
    for id, old in proposed.items():
        new = proposals.get(id, {})
        changes += differences({k: old[k] for k in ("status", "products", "amount_usd")},
                               {"status": new.get("status"), "products": new.get("products"), "amount_usd": float(new["amount_usd"]) if new else None},
                               f"Đề xuất {id}")
    return list(dict.fromkeys(changes))


def approve(db, saves, email_id, staff_id, reason="", seen_changes=(), trace_folder=None):
    """Đồng ý gửi. Có thay đổi thì nhân viên phải xem đúng danh sách thay đổi đó và ghi lý do, nếu vẫn muốn gửi."""
    changes = find_changes(db, saves, email_id)
    if changes != list(seen_changes):
        raise Changed(changes)
    if changes and not reason.strip():
        raise Refused("gửi thư dù thông tin đã đổi thì phải ghi lý do")
    if changes:
        reason = f"{reason} [đã xem: {'; '.join(changes)}]"
    answer_prompt(db, saves, email_id, staff_id, "approved", reason, trace_folder)


def read_log(db):
    with database.connect(db) as connection:
        rows = connection.execute("SELECT email_id, time, staff_id, decision, reason, letter_sha256 FROM reply_decisions ORDER BY rowid").fetchall()
    return [dict(zip(("email_id", "time", "staff_id", "decision", "reason", "letter_sha256"), row)) for row in rows]
