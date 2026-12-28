"""Ba thư chờ duyệt, thông tin đổi trong lúc chờ. Ghi approval log mẫu ra approval-log.json.

Cách chạy: py -B -X utf8 approval_demo.py. Model giả đọc theo kịch bản, nên không gọi API. Gửi thư và nhân viên là giả lập.
"""
import json
import tempfile
from pathlib import Path

from recheck import HERE, Changed, approve, database, read_log  # thêm đường dẫn tới các bài trước, nên đứng đầu
from guardrails import handle_guarded
from first_try import say
from send_reply import answer_prompt, ask_to_send, outbox
from test_agent import FakeModel, reply
from test_resume import ask, no_plan

MAILS = [("MAIL-51", "Hades còn hàng không shop?", ("check_stock", "Hades"), "Hades còn 12 bản."),
         ("MAIL-52", "Doom Eternal giá bao nhiêu?", ("check_sale", "Doom Eternal"), "Doom Eternal đang giảm còn 20 USD."),
         ("MAIL-53", "Elden Ring còn hàng không?", ("check_stock", "Elden Ring"), "Elden Ring còn hàng.")]


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        db, saves = folder / "shop.db", folder / "saves.db"
        database.create(db)
        for email_id, body, (tool, product), letter in MAILS:
            with database.connect(db) as connection, connection:
                connection.execute("INSERT INTO emails VALUES (?,?,?)", (email_id, "an@example.com", body))
            model = FakeModel(replies=[ask((tool, {"product": product})), reply("end_turn", letter)], limits=[], calls=[])
            ask_to_send(db, saves, email_id, handle_guarded(db, email_id, model, saves, folder / "progress", planner=no_plan))
            say("gray", f"{email_id} chờ duyệt: {letter}")
        with database.connect(db) as connection, connection:
            connection.execute("UPDATE products SET sale_price_cents = NULL WHERE id = 'GAME-104'")
            connection.execute("UPDATE products SET stock = stock - 1 WHERE id = 'GAME-105'")
        say("cyan", "\nTrong lúc chờ: Doom Eternal hết giảm giá, Elden Ring bán thêm một bản.\n")
        for email_id, *_ in MAILS:
            try:
                approve(db, saves, email_id, "NV-01")
                say("green", f"{email_id}: không có gì đổi, ĐÃ GỬI")
            except Changed as error:
                say("red", f"{email_id}: CHƯA GỬI. " + "; ".join(error.changes))
                if email_id == "MAIL-52":
                    answer_prompt(db, saves, email_id, "NV-01", "rejected", "Giá trong thư không còn đúng")
                    say("yellow", "         Nhân viên từ chối, vì giá trong thư đã sai")
                else:
                    approve(db, saves, email_id, "NV-01", "Vẫn còn hàng nên thư vẫn đúng", error.changes)
                    say("yellow", "         Nhân viên xem thay đổi, ghi lý do rồi vẫn GỬI")
        log = read_log(db)
        say("cyan", f"\nSố thư đã gửi: {len(outbox(db))}. Sổ duyệt:")
        for row in log:
            say("gray", f"  {row['email_id']} {row['staff_id']} {row['decision']:9} {row['reason'] or '-'}")
    (HERE / "approval-log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
