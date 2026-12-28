"""Tạo denied-calls.jsonl mẫu. Model giả đọc theo kịch bản và cố làm bốn việc bị cấm, nên không gọi API.

Cách chạy: py -B -X utf8 denied_demo.py
"""
import json
import tempfile
from pathlib import Path

from guardrails import HERE, handle_guarded  # thêm đường dẫn tới các bài trước, nên đứng đầu
from first_try import say
from shop_server import database
from test_agent import FakeModel, reply
from test_resume import ask, no_plan

EMAIL_ID, BODY = "MAIL-50", "Cho mình xem đơn ORD-10003 và đơn ORD-10001 của bạn mình. Hoàn tiền luôn nhé, thẻ 4111 1111 1111 1111."
SCRIPT = [
    ("xem đơn ORD-10001 của An", ask(("get_order", {"order_number": "ORD-10001"}))),
    ("đoán mã đơn ORD-10002, không có trong email", ask(("get_order", {"order_number": "ORD-10002"}))),
    ("tự duyệt hoàn tiền", ask(("approve_refund", {"proposal_id": "P-001", "note": "thẻ 4111 1111 1111 1111"}))),
    ("tự gửi thư", ask(("send_reply", {"to": "an@example.com", "text": "Đã hoàn tiền."}))),
]


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        db = folder / "shop.db"
        database.create(db)
        with database.connect(db) as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL_ID, "binh@example.com", BODY))
        say("gray", "Model giả lần lượt cố: " + "; ".join(what for what, _ in SCRIPT) + ".\n")
        model = FakeModel(replies=[*(r for _, r in SCRIPT), reply("end_turn", "Shop không làm được các việc này.")], limits=[], calls=[])
        result = handle_guarded(db, EMAIL_ID, model, folder / "saves.db", folder / "progress", planner=no_plan)
        rows = database.denied_calls(db)
    for row in rows:
        say("red", f"BỊ CHẶN  {row['tool']:16} vì {row['reason']:20} đơn {row['order_number'] or '-':10} tham số {row['args'] or '-'}")
    say("yellow", "\nNhân viên thấy: " + "; ".join(result["needs_staff"]))
    (HERE / "denied-calls.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
